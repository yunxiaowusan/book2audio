"""支付宝渠道实现

支持支付宝接口，包括：
- 当面付（二维码支付）
- 手机网站支付
- 电脑网站支付
参考 jeepay 的 AlipayPaymentService 设计。
"""

import json
import time
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
from urllib.parse import urlencode

import httpx

from core.channel import BaseChannel, ChannelResult
from models.order import PaymentOrder
from models.payment import PaymentResponse, PaymentStatus
from models.refund import RefundRecord, RefundResponse, RefundStatus
from config import get_config
from utils.sign import SignUtil
from utils.logger import get_logger

logger = get_logger(__name__)


# 支付宝支付方式编码
ALI_QR_CODE = "ALI_QR_CODE"    # 当面付（扫码支付）
ALI_WAP = "ALI_WAP"            # 手机网站支付
ALI_PC = "ALI_PC"              # 电脑网站支付

# 支付宝 API 方法名
ALIPAY_TRADE_PRECREATE = "alipay.trade.precreate"
ALIPAY_TRADE_WAP_PAY = "alipay.trade.wap.pay"
ALIPAY_TRADE_PAGE_PAY = "alipay.trade.page.pay"
ALIPAY_TRADE_QUERY = "alipay.trade.query"
ALIPAY_TRADE_CLOSE = "alipay.trade.close"
ALIPAY_TRADE_REFUND = "alipay.trade.refund"


class AlipayChannel(BaseChannel):
    """支付宝渠道

    实现支付宝开放平台接口，支持当面付、手机网站支付、电脑网站支付。
    """

    def __init__(self):
        self._config = get_config().alipay

    def get_channel_code(self) -> str:
        return "alipay"

    def get_channel_name(self) -> str:
        return "支付宝"

    def is_support(self, way_code: str) -> bool:
        return way_code in (ALI_QR_CODE, ALI_WAP, ALI_PC)

    async def unified_order(self, order: PaymentOrder, extra: Optional[Dict] = None) -> PaymentResponse:
        """统一下单

        Args:
            order: 支付订单
            extra: 扩展参数

        Returns:
            支付响应
        """
        extra = extra or {}

        if order.way_code == ALI_QR_CODE:
            return await self._precreate(order, extra)
        elif order.way_code == ALI_WAP:
            return await self._wap_pay(order, extra)
        elif order.way_code == ALI_PC:
            return await self._page_pay(order, extra)
        else:
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="alipay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code="WAY_CODE_ERROR",
                err_msg=f"不支持的支付方式: {order.way_code}",
            )

    async def _precreate(self, order: PaymentOrder, extra: Dict) -> PaymentResponse:
        """当面付预下单（二维码支付）

        Args:
            order: 支付订单
            extra: 扩展参数

        Returns:
            支付响应，包含二维码链接
        """
        biz_content = {
            "out_trade_no": order.pay_order_id,
            "total_amount": self._fen_to_yuan(order.amount),
            "subject": order.subject,
        }

        if order.body:
            biz_content["body"] = order.body

        if order.expire_time:
            biz_content["time_expire"] = order.expire_time.strftime("%Y-%m-%d %H:%M:%S")

        # 扩展参数
        if extra.get("seller_id"):
            biz_content["seller_id"] = extra["seller_id"]

        params = self._build_common_params(ALIPAY_TRADE_PRECREATE, biz_content)

        try:
            result = await self._request(params)
        except Exception as e:
            logger.error(f"支付宝预下单请求失败: {e}")
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="alipay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code="REQUEST_ERROR",
                err_msg=str(e),
            )

        # 解析响应
        response_key = "alipay_trade_precreate_response"
        resp = result.get(response_key, {})

        if resp.get("code") != "10000":
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="alipay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code=resp.get("code"),
                err_msg=resp.get("sub_msg") or resp.get("msg"),
            )

        # 验证签名
        if not self._verify_sign(result, response_key):
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="alipay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code="SIGN_ERROR",
                err_msg="返回签名验证失败",
            )

        return PaymentResponse(
            pay_order_id=order.pay_order_id,
            channel_code="alipay",
            way_code=order.way_code,
            qr_code=resp.get("qr_code"),
            status=PaymentStatus.SUCCESS,
        )

    async def _wap_pay(self, order: PaymentOrder, extra: Dict) -> PaymentResponse:
        """手机网站支付

        Args:
            order: 支付订单
            extra: 扩展参数

        Returns:
            支付响应，包含支付链接
        """
        biz_content = {
            "out_trade_no": order.pay_order_id,
            "total_amount": self._fen_to_yuan(order.amount),
            "subject": order.subject,
            "product_code": "QUICK_WAP_WAY",
        }

        if order.body:
            biz_content["body"] = order.body

        if order.expire_time:
            biz_content["time_expire"] = order.expire_time.strftime("%Y-%m-%d %H:%M:%S")

        if order.return_url:
            biz_content["return_url"] = order.return_url

        params = self._build_common_params(ALIPAY_TRADE_WAP_PAY, biz_content)

        # WAP 支付返回表单 URL
        pay_url = self._build_form_url(params)

        return PaymentResponse(
            pay_order_id=order.pay_order_id,
            channel_code="alipay",
            way_code=order.way_code,
            pay_url=pay_url,
            status=PaymentStatus.SUCCESS,
        )

    async def _page_pay(self, order: PaymentOrder, extra: Dict) -> PaymentResponse:
        """电脑网站支付

        Args:
            order: 支付订单
            extra: 扩展参数

        Returns:
            支付响应，包含支付链接
        """
        biz_content = {
            "out_trade_no": order.pay_order_id,
            "total_amount": self._fen_to_yuan(order.amount),
            "subject": order.subject,
            "product_code": "FAST_INSTANT_TRADE_PAY",
        }

        if order.body:
            biz_content["body"] = order.body

        if order.expire_time:
            biz_content["time_expire"] = order.expire_time.strftime("%Y-%m-%d %H:%M:%S")

        if order.return_url:
            biz_content["return_url"] = order.return_url

        params = self._build_common_params(ALIPAY_TRADE_PAGE_PAY, biz_content)

        # PC 支付返回表单 URL
        pay_url = self._build_form_url(params)

        return PaymentResponse(
            pay_order_id=order.pay_order_id,
            channel_code="alipay",
            way_code=order.way_code,
            pay_url=pay_url,
            status=PaymentStatus.SUCCESS,
        )

    async def query_order(self, order: PaymentOrder) -> ChannelResult:
        """查询订单

        Args:
            order: 支付订单

        Returns:
            渠道调用结果
        """
        biz_content = {
            "out_trade_no": order.pay_order_id,
        }

        params = self._build_common_params(ALIPAY_TRADE_QUERY, biz_content)

        try:
            result = await self._request(params)
        except Exception as e:
            return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

        response_key = "alipay_trade_query_response"
        resp = result.get(response_key, {})

        if resp.get("code") != "10000":
            # 交易不存在
            if resp.get("sub_code") == "ACQ.TRADE_NOT_EXIST":
                return ChannelResult(
                    success=True,
                    extra={"status": "NOT_EXIST", "trade_status": "TRADE_NOT_EXIST"},
                )
            return ChannelResult(
                success=False,
                err_code=resp.get("code"),
                err_msg=resp.get("sub_msg") or resp.get("msg"),
            )

        # 映射交易状态
        trade_status = resp.get("trade_status", "")
        status_map = {
            "WAIT_BUYER_PAY": "CREATED",
            "TRADE_SUCCESS": "SUCCESS",
            "TRADE_FINISHED": "SUCCESS",
            "TRADE_CLOSED": "CLOSED",
        }

        return ChannelResult(
            success=True,
            channel_order_no=resp.get("trade_no"),
            extra={
                "status": status_map.get(trade_status, "UNKNOWN"),
                "trade_status": trade_status,
                "buyer_user_id": resp.get("buyer_user_id"),
            },
        )

    async def close_order(self, order: PaymentOrder) -> ChannelResult:
        """关闭订单

        Args:
            order: 支付订单

        Returns:
            渠道调用结果
        """
        biz_content = {
            "out_trade_no": order.pay_order_id,
        }

        params = self._build_common_params(ALIPAY_TRADE_CLOSE, biz_content)

        try:
            result = await self._request(params)
        except Exception as e:
            return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

        response_key = "alipay_trade_close_response"
        resp = result.get(response_key, {})

        if resp.get("code") != "10000":
            return ChannelResult(
                success=False,
                err_code=resp.get("code"),
                err_msg=resp.get("sub_msg") or resp.get("msg"),
            )

        return ChannelResult(
            success=True,
            channel_order_no=resp.get("trade_no"),
        )

    async def refund(self, refund: RefundRecord, order: PaymentOrder) -> RefundResponse:
        """发起退款

        Args:
            refund: 退款记录
            order: 原支付订单

        Returns:
            退款响应
        """
        biz_content = {
            "out_trade_no": order.pay_order_id,
            "refund_amount": self._fen_to_yuan(refund.refund_amount),
            "out_request_no": refund.refund_order_id,
        }

        if refund.refund_reason:
            biz_content["refund_reason"] = refund.refund_reason

        params = self._build_common_params(ALIPAY_TRADE_REFUND, biz_content)

        try:
            result = await self._request(params)
        except Exception as e:
            return RefundResponse(
                refund_order_id=refund.refund_order_id,
                pay_order_id=order.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="REQUEST_ERROR",
                err_msg=str(e),
            )

        response_key = "alipay_trade_refund_response"
        resp = result.get(response_key, {})

        if resp.get("code") != "10000":
            return RefundResponse(
                refund_order_id=refund.refund_order_id,
                pay_order_id=order.pay_order_id,
                status=RefundStatus.FAILED,
                err_code=resp.get("code"),
                err_msg=resp.get("sub_msg") or resp.get("msg"),
            )

        return RefundResponse(
            refund_order_id=refund.refund_order_id,
            pay_order_id=order.pay_order_id,
            channel_order_no=resp.get("trade_no"),
            status=RefundStatus.SUCCESS,
        )

    async def query_refund(self, refund: RefundRecord) -> ChannelResult:
        """查询退款

        Args:
            refund: 退款记录

        Returns:
            渠道调用结果
        """
        biz_content = {
            "out_trade_no": refund.pay_order_id,
            "out_request_no": refund.refund_order_id,
        }

        params = self._build_common_params("alipay.trade.fastpay.refund.query", biz_content)

        try:
            result = await self._request(params)
        except Exception as e:
            return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

        response_key = "alipay_trade_fastpay_refund_query_response"
        resp = result.get(response_key, {})

        if resp.get("code") != "10000":
            return ChannelResult(
                success=False,
                err_code=resp.get("code"),
                err_msg=resp.get("sub_msg") or resp.get("msg"),
            )

        # 退款状态映射
        refund_status = resp.get("refund_status", "")
        status_map = {
            "REFUND_SUCCESS": "SUCCESS",
            "REFUND_FAIL": "FAILED",
            "PROCESSING": "REFUNDING",
        }

        return ChannelResult(
            success=True,
            extra={"status": status_map.get(refund_status, "UNKNOWN")},
        )

    async def verify_notify(self, headers: Dict[str, str], body: str) -> Dict[str, Any]:
        """验证回调通知

        Args:
            headers: HTTP 请求头
            body: 请求体（URL 编码的表单数据）

        Returns:
            解析后的通知数据
        """
        # 解析表单数据
        from urllib.parse import parse_qs
        params = {}
        for key, value_pairs in parse_qs(body).items():
            params[key] = value_pairs[0] if value_pairs else ""

        # 提取签名
        sign = params.pop("sign", "")
        sign_type = params.pop("sign_type", "RSA2")

        # 过滤空值
        filtered_params = {k: v for k, v in params.items() if v}

        # 按 key 排序
        sorted_params = sorted(filtered_params.items())
        sign_str = "&".join(f"{k}={v}" for k, v in sorted_params)

        # 验证签名
        if sign and not SignUtil.rsa_verify(sign_str, sign, self._config.alipay_public_key):
            raise ValueError("支付宝回调签名验证失败")

        # 映射交易状态
        trade_status = params.get("trade_status", "")
        status_map = {
            "TRADE_SUCCESS": "SUCCESS",
            "TRADE_FINISHED": "SUCCESS",
            "TRADE_CLOSED": "CLOSED",
            "WAIT_BUYER_PAY": "PAYING",
        }

        return {
            "pay_order_id": params.get("out_trade_no"),
            "channel_order_no": params.get("trade_no"),
            "status": status_map.get(trade_status, "UNKNOWN"),
            "total_amount": params.get("total_amount"),
            "buyer_id": params.get("buyer_id"),
            "trade_status": trade_status,
        }

    def _build_common_params(self, method: str, biz_content: Dict) -> Dict[str, str]:
        """构建公共请求参数

        Args:
            method: API 方法名
            biz_content: 业务参数

        Returns:
            完整的请求参数
        """
        params = {
            "app_id": self._config.app_id,
            "method": method,
            "format": "JSON",
            "return_url": self._config.return_url,
            "charset": "utf-8",
            "sign_type": self._config.sign_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": "1.0",
            "notify_url": self._config.notify_url,
            "biz_content": json.dumps(biz_content, ensure_ascii=False),
        }

        # 签名
        sign = self._sign_params(params)
        params["sign"] = sign

        return params

    def _sign_params(self, params: Dict[str, str]) -> str:
        """对参数进行签名

        Args:
            params: 待签名参数

        Returns:
            签名字符串
        """
        # 过滤 sign 和空值
        filtered_params = {k: v for k, v in params.items() if k != "sign" and v}
        sorted_params = sorted(filtered_params.items())
        sign_str = "&".join(f"{k}={v}" for k, v in sorted_params)

        return SignUtil.rsa_sign(sign_str, self._config.private_key)

    def _verify_sign(self, result: Dict, response_key: str) -> bool:
        """验证返回签名

        Args:
            result: 返回结果
            response_key: 响应键名

        Returns:
            签名是否有效
        """
        sign = result.get("sign", "")
        response_data = result.get(response_key, {})

        # 按 key 排序
        sorted_params = sorted(response_data.items())
        sign_str = "&".join(f"{k}={v}" for k, v in sorted_params if v is not None)

        return SignUtil.rsa_verify(sign_str, sign, self._config.alipay_public_key)

    async def _request(self, params: Dict[str, str]) -> Dict:
        """发送支付宝 API 请求

        Args:
            params: 请求参数

        Returns:
            响应数据
        """
        gateway_url = self._config.gateway_url
        if self._config.sandbox:
            gateway_url = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                gateway_url,
                data=params,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            return response.json()

    def _build_form_url(self, params: Dict[str, str]) -> str:
        """构建表单提交 URL

        用于 PC 网站支付和 WAP 支付。

        Args:
            params: 请求参数

        Returns:
            完整的支付网关 URL
        """
        gateway_url = self._config.gateway_url
        if self._config.sandbox:
            gateway_url = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"

        query_string = urlencode(params)
        return f"{gateway_url}?{query_string}"

    @staticmethod
    def _fen_to_yuan(fen: int) -> str:
        """分转元

        Args:
            fen: 金额（分）

        Returns:
            金额字符串（元），保留两位小数
        """
        return f"{fen / 100:.2f}"

    def build_notify_success_response(self) -> str:
        """构建回调成功响应"""
        return "success"

    def build_notify_fail_response(self, msg: str = "FAIL") -> str:
        """构建回调失败响应"""
        return msg
