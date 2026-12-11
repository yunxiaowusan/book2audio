"""回调通知处理模块

处理支付渠道的异步回调通知，包括签名验证、订单状态更新和商户通知。
参考 jeepay 的 AbstractChannelNoticeService 设计。
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any, Optional, Callable, Awaitable

import httpx

from models.order import PaymentOrder, OrderStatus
from models.refund import RefundRecord, RefundStatus
from utils.logger import get_logger

logger = get_logger(__name__)


def _is_notify_success(resp_text: str) -> bool:
    """判断商户响应是否表示通知成功

    支持纯文本 SUCCESS / OK，以及 JSON 形式：
    {"code": 0}（本项目 FastAPI 商户通知的返回格式）或 {"code": "SUCCESS"}。
    """
    text = (resp_text or "").strip()
    if text.upper() in ("SUCCESS", "OK"):
        return True
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return False
    if not isinstance(data, dict):
        return False
    code = data.get("code")
    return code in (0, "0", "SUCCESS", "success", "OK", "ok")


class NotifyHandler:
    """回调通知处理器

    负责：
    1. 接收并解析渠道回调
    2. 验证签名
    3. 更新订单状态
    4. 异步通知商户
    """

    def __init__(self):
        # 订单查询回调（由 PaymentManager 注入）
        self._order_query_callback: Optional[Callable[[str], Awaitable[Optional[PaymentOrder]]]] = None
        # 退款查询回调
        self._refund_query_callback: Optional[Callable[[str], Awaitable[Optional[RefundRecord]]]] = None
        # 订单更新回调
        self._order_update_callback: Optional[Callable[[str, Dict[str, Any]], Awaitable[bool]]] = None
        # 退款更新回调
        self._refund_update_callback: Optional[Callable[[str, Dict[str, Any]], Awaitable[bool]]] = None

    def set_callbacks(self,
                      order_query: Callable[[str], Awaitable[Optional[PaymentOrder]]],
                      refund_query: Callable[[str], Awaitable[Optional[RefundRecord]]],
                      order_update: Callable[[str, Dict[str, Any]], Awaitable[bool]],
                      refund_update: Callable[[str, Dict[str, Any]], Awaitable[bool]]):
        """设置回调函数

        Args:
            order_query: 订单查询函数
            refund_query: 退款查询函数
            order_update: 订单更新函数
            refund_update: 退款更新函数
        """
        self._order_query_callback = order_query
        self._refund_query_callback = refund_query
        self._order_update_callback = order_update
        self._refund_update_callback = refund_update

    async def handle_pay_notify(self, channel: Any, headers: Dict[str, str],
                                 body: str) -> Dict[str, Any]:
        """处理支付回调通知

        Args:
            channel: 支付渠道实例
            headers: HTTP 请求头
            body: 请求体

        Returns:
            处理结果 {"success": bool, "response": str}
        """
        try:
            # 1. 验证签名并解析通知数据
            notify_data = await channel.verify_notify(headers, body)
            pay_order_id = notify_data.get("pay_order_id")

            if not pay_order_id:
                logger.error("支付回调缺少订单号")
                return {"success": False, "response": channel.build_notify_fail_response("缺少订单号")}

            # 2. 查询订单
            if not self._order_query_callback:
                logger.error("订单查询回调未设置")
                return {"success": False, "response": channel.build_notify_fail_response("系统错误")}

            order = await self._order_query_callback(pay_order_id)
            if not order:
                logger.error(f"订单不存在: {pay_order_id}")
                return {"success": False, "response": channel.build_notify_fail_response("订单不存在")}

            # 3. 幂等性检查：如果订单已是终态，直接返回成功
            if order.status in (OrderStatus.SUCCESS, OrderStatus.FAILED, OrderStatus.CLOSED):
                logger.info(f"订单已处理，忽略重复通知: {pay_order_id}, 状态: {order.status}")
                return {"success": True, "response": channel.build_notify_success_response()}

            # 4. 更新订单状态
            channel_status = notify_data.get("status")
            channel_order_no = notify_data.get("channel_order_no")

            update_data = {
                "channel_order_no": channel_order_no,
                "update_time": datetime.now(),
            }

            if channel_status == "SUCCESS":
                update_data["status"] = OrderStatus.SUCCESS
            elif channel_status == "FAILED":
                update_data["status"] = OrderStatus.FAILED
            else:
                logger.warning(f"未知的渠道状态: {channel_status}")
                return {"success": False, "response": channel.build_notify_fail_response("未知状态")}

            # 执行更新
            if self._order_update_callback:
                success = await self._order_update_callback(pay_order_id, update_data)
                if not success:
                    logger.error(f"更新订单状态失败: {pay_order_id}")
                    return {"success": False, "response": channel.build_notify_fail_response("更新失败")}

            # 5. 异步通知商户
            if order.notify_url:
                await self._notify_merchant(order, update_data)

            logger.info(f"支付回调处理成功: {pay_order_id}")
            return {"success": True, "response": channel.build_notify_success_response()}

        except Exception as e:
            logger.error(f"处理支付回调异常: {e}", exc_info=True)
            return {"success": False, "response": channel.build_notify_fail_response(str(e))}

    async def handle_refund_notify(self, channel: Any, headers: Dict[str, str],
                                    body: str) -> Dict[str, Any]:
        """处理退款回调通知

        Args:
            channel: 支付渠道实例
            headers: HTTP 请求头
            body: 请求体

        Returns:
            处理结果
        """
        try:
            # 1. 验证签名并解析通知数据
            notify_data = await channel.verify_notify(headers, body)
            refund_order_id = notify_data.get("refund_order_id")

            if not refund_order_id:
                logger.error("退款回调缺少退款单号")
                return {"success": False, "response": channel.build_notify_fail_response("缺少退款单号")}

            # 2. 查询退款记录
            if not self._refund_query_callback:
                logger.error("退款查询回调未设置")
                return {"success": False, "response": channel.build_notify_fail_response("系统错误")}

            refund = await self._refund_query_callback(refund_order_id)
            if not refund:
                logger.error(f"退款记录不存在: {refund_order_id}")
                return {"success": False, "response": channel.build_notify_fail_response("退款记录不存在")}

            # 3. 幂等性检查
            if refund.status in (RefundStatus.SUCCESS, RefundStatus.FAILED, RefundStatus.CLOSED):
                logger.info(f"退款已处理，忽略重复通知: {refund_order_id}")
                return {"success": True, "response": channel.build_notify_success_response()}

            # 4. 更新退款状态
            channel_status = notify_data.get("status")
            update_data = {
                "channel_order_no": notify_data.get("channel_order_no"),
                "update_time": datetime.now(),
            }

            if channel_status == "SUCCESS":
                update_data["status"] = RefundStatus.SUCCESS
            elif channel_status == "FAILED":
                update_data["status"] = RefundStatus.FAILED
                update_data["channel_err_code"] = notify_data.get("err_code")
                update_data["channel_err_msg"] = notify_data.get("err_msg")
            else:
                return {"success": False, "response": channel.build_notify_fail_response("未知状态")}

            # 执行更新
            if self._refund_update_callback:
                success = await self._refund_update_callback(refund_order_id, update_data)
                if not success:
                    return {"success": False, "response": channel.build_notify_fail_response("更新失败")}

            # 5. 异步通知商户
            if refund.notify_url:
                await self._notify_merchant_refund(refund, update_data)

            logger.info(f"退款回调处理成功: {refund_order_id}")
            return {"success": True, "response": channel.build_notify_success_response()}

        except Exception as e:
            logger.error(f"处理退款回调异常: {e}", exc_info=True)
            return {"success": False, "response": channel.build_notify_fail_response(str(e))}

    async def _notify_merchant(self, order: PaymentOrder, update_data: Dict[str, Any]):
        """异步通知商户支付结果

        Args:
            order: 支付订单
            update_data: 更新数据
        """
        notify_data = {
            "pay_order_id": order.pay_order_id,
            "mch_order_no": order.mch_order_no,
            "mch_no": order.mch_no,
            "app_id": order.app_id,
            "amount": order.amount,
            "channel_code": order.channel_code,
            "status": update_data.get("status", order.status).value
                if hasattr(update_data.get("status"), "value") else str(update_data.get("status")),
            "channel_order_no": update_data.get("channel_order_no"),
            "notify_time": datetime.now().isoformat(),
        }

        await self._send_notify(order.notify_url, notify_data)

    async def _notify_merchant_refund(self, refund: RefundRecord, update_data: Dict[str, Any]):
        """异步通知商户退款结果

        Args:
            refund: 退款记录
            update_data: 更新数据
        """
        notify_data = {
            "refund_order_id": refund.refund_order_id,
            "pay_order_id": refund.pay_order_id,
            "mch_refund_no": refund.mch_refund_no,
            "mch_no": refund.mch_no,
            "refund_amount": refund.refund_amount,
            "status": update_data.get("status", refund.status).value
                if hasattr(update_data.get("status"), "value") else str(update_data.get("status")),
            "channel_order_no": update_data.get("channel_order_no"),
            "notify_time": datetime.now().isoformat(),
        }

        await self._send_notify(refund.notify_url, notify_data)

    async def _send_notify(self, url: str, data: Dict[str, Any], max_retries: int = 3):
        """发送通知请求

        带重试机制的 HTTP POST 通知。

        Args:
            url: 通知地址
            data: 通知数据
            max_retries: 最大重试次数
        """
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        url,
                        json=data,
                        headers={"Content-Type": "application/json"},
                    )

                    if response.status_code == 200:
                        # 检查商户响应是否表示成功
                        resp_text = response.text
                        if _is_notify_success(resp_text):
                            logger.info(f"商户通知成功: {url}")
                            return
                        else:
                            logger.warning(f"商户返回失败响应: {resp_text}")
                    else:
                        logger.warning(f"商户通知 HTTP 错误: {response.status_code}")

            except httpx.TimeoutException:
                logger.warning(f"商户通知超时（第 {attempt + 1} 次）: {url}")
            except Exception as e:
                logger.warning(f"商户通知异常（第 {attempt + 1} 次）: {e}")

            # 指数退避重试
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)

        logger.error(f"商户通知最终失败，已重试 {max_retries} 次: {url}")
