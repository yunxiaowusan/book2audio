"""支付核心逻辑模块

PaymentManager 是支付中台的核心管理器，负责：
1. 渠道注册与管理
2. 订单创建与查询
3. 支付发起与回调处理
4. 退款管理
参考 jeepay 的 ConfigContextQueryService 和支付流程设计。
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Any

import pymysql

from models.order import (
    PaymentOrder, OrderStatus, OrderCreateRequest,
    OrderQueryRequest, generate_pay_order_id,
)
from models.payment import PaymentRecord, PaymentStatus, PaymentRequest, PaymentResponse
from models.refund import RefundRecord, RefundStatus, RefundRequest, RefundResponse, generate_refund_order_id
from core.channel import BaseChannel
from core.notify import NotifyHandler
from utils.logger import get_logger

logger = get_logger(__name__)


class PaymentManager:
    """支付管理器

    核心职责：
    - 渠道注册与查找
    - 订单生命周期管理
    - 支付流程编排
    - 退款处理
    - 回调处理协调

    使用方式：
        manager = PaymentManager()
        manager.register_channel(wechat_channel)
        manager.register_channel(alipay_channel)

        # 创建订单
        order = await manager.create_order(request)

        # 发起支付
        payment_resp = await manager.pay(request)
    """

    def __init__(self):
        # 渠道注册表：channel_code -> BaseChannel
        self._channels: Dict[str, BaseChannel] = {}
        # 内存缓存（与 MySQL 双写）
        self._orders: Dict[str, PaymentOrder] = {}
        self._refunds: Dict[str, RefundRecord] = {}
        self._payment_records: Dict[str, PaymentRecord] = {}
        self._mch_order_index: Dict[str, str] = {}
        # MySQL 连接（延迟初始化）
        self._db = None
        # 回调处理器
        self._notify_handler = NotifyHandler()
        self._notify_handler.set_callbacks(
            order_query=self._query_order_by_id,
            refund_query=self._query_refund_by_id,
            order_update=self._update_order,
            refund_update=self._update_refund,
        )

        logger.info("支付管理器初始化完成")

    def _get_db(self):
        """获取 MySQL 连接（延迟初始化）

        从上层 config.json 的 database 配置段读取连接参数。
        连接失败时回退到纯内存模式并记录警告。
        """
        if self._db is not None:
            try:
                self._db.ping(reconnect=True)
                return self._db
            except Exception:
                self._db = None

        try:
            from pathlib import Path
            config_path = Path(__file__).parent.parent.parent / "config.json"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    full_config = json.load(f)
                db_config = full_config.get("database", {})
            else:
                db_config = {}

            self._db = pymysql.connect(
                host=db_config.get("host") or "127.0.0.1",
                port=db_config.get("port") or 3306,
                user=db_config.get("user") or "root",
                password=db_config.get("password") or "",
                database=db_config.get("database") or "novel_tts",
                charset="utf8mb4",
                autocommit=True,
                # /api/health 的 storage 字段也会走这里：MySQL 不可达（丢包而非拒绝）时
                # 不设超时会一直阻塞到 TCP 超时，门禁/监控会误判服务不可用
                connect_timeout=3,
            )
            logger.info("MySQL 数据库连接成功")
            return self._db
        except Exception as e:
            logger.warning(f"MySQL 连接失败，回退到内存模式: {e}")
            self._db = None
            return None

    def storage_status(self) -> str:
        """查询当前订单/退款存储模式

        复用 _get_db() 的连接逻辑判断 MySQL 是否可用，不产生写库副作用。

        Returns:
            "mysql"：MySQL 可用，订单与退款记录持久化到数据库
            "memory"：MySQL 不可用，仅保存在内存中（进程重启即丢失）
        """
        return "mysql" if self._get_db() is not None else "memory"

    def register_channel(self, channel: BaseChannel):
        """注册支付渠道

        Args:
            channel: 支付渠道实例
        """
        channel_code = channel.get_channel_code()
        self._channels[channel_code] = channel
        logger.info(f"注册支付渠道: {channel.get_channel_name()} ({channel_code})")

    def get_channel(self, channel_code: str) -> Optional[BaseChannel]:
        """获取支付渠道

        Args:
            channel_code: 渠道编码

        Returns:
            渠道实例，不存在则返回 None
        """
        return self._channels.get(channel_code)

    def get_channels(self) -> List[Dict[str, str]]:
        """获取所有已注册渠道

        Returns:
            渠道信息列表
        """
        return [
            {"code": ch.get_channel_code(), "name": ch.get_channel_name()}
            for ch in self._channels.values()
        ]

    # ==================== 订单管理 ====================

    async def create_order(self, request: OrderCreateRequest) -> PaymentOrder:
        """创建支付订单

        Args:
            request: 创建订单请求

        Returns:
            创建的支付订单

        Raises:
            ValueError: 参数校验失败
        """
        # 幂等性检查：商户订单号不能重复
        if request.mch_order_no in self._mch_order_index:
            existing_id = self._mch_order_index[request.mch_order_no]
            existing_order = self._orders.get(existing_id)
            if existing_order:
                logger.info(f"商户订单号已存在，返回已有订单: {existing_id}")
                return existing_order

        # 检查渠道是否存在
        channel = self._channels.get(request.channel_code)
        if not channel:
            raise ValueError(f"不支持的支付渠道: {request.channel_code}")

        # 检查支付方式是否支持
        if not channel.is_support(request.way_code):
            raise ValueError(f"渠道 {request.channel_code} 不支持支付方式 {request.way_code}")

        # 生成订单号
        pay_order_id = generate_pay_order_id()

        # 计算过期时间（默认 30 分钟）
        expire_time = request.expire_time or (datetime.now() + timedelta(minutes=30))

        # 创建订单对象
        order = PaymentOrder(
            pay_order_id=pay_order_id,
            mch_no=request.mch_no,
            app_id=request.app_id,
            mch_order_no=request.mch_order_no,
            channel_code=request.channel_code,
            way_code=request.way_code,
            amount=request.amount,
            currency=request.currency,
            subject=request.subject,
            body=request.body,
            notify_url=request.notify_url,
            return_url=request.return_url,
            client_ip=request.client_ip,
            status=OrderStatus.CREATED,
            channel_extra=request.channel_extra,
            expire_time=expire_time,
        )

        # 存储订单（内存 + MySQL 双写）
        self._orders[pay_order_id] = order
        self._mch_order_index[request.mch_order_no] = pay_order_id
        self._persist_order(order)

        logger.info(f"创建订单成功: {pay_order_id}, 金额: {request.amount}分, 渠道: {request.channel_code}")
        return order

    async def query_order(self, request: OrderQueryRequest) -> Optional[PaymentOrder]:
        """查询订单

        支持按支付订单号或商户订单号查询。

        Args:
            request: 查询请求

        Returns:
            订单对象，不存在则返回 None
        """
        pay_order_id = request.pay_order_id

        # 如果没有提供支付订单号，通过商户订单号查找
        if not pay_order_id and request.mch_order_no:
            pay_order_id = self._mch_order_index.get(request.mch_order_no)

        if not pay_order_id:
            return None

        order = self._orders.get(pay_order_id)

        # 验证商户号（如果提供）
        if order and request.mch_no and order.mch_no != request.mch_no:
            return None

        return order

    async def close_order(self, pay_order_id: str) -> bool:
        """关闭订单

        只有 CREATED 或 PAYING 状态的订单可以关闭。

        Args:
            pay_order_id: 支付订单号

        Returns:
            是否关闭成功
        """
        order = self._orders.get(pay_order_id)
        if not order:
            logger.warning(f"关闭订单失败，订单不存在: {pay_order_id}")
            return False

        # 只有待支付状态可以关闭
        if order.status not in (OrderStatus.CREATED, OrderStatus.PAYING):
            logger.warning(f"关闭订单失败，订单状态不允许: {pay_order_id}, 状态: {order.status}")
            return False

        # 调用渠道关闭接口
        channel = self._channels.get(order.channel_code)
        if channel:
            try:
                result = await channel.close_order(order)
                if not result.success:
                    logger.warning(f"渠道关闭订单返回失败: {result.err_msg}")
            except Exception as e:
                logger.warning(f"调用渠道关闭接口异常: {e}")

        # 更新订单状态
        order.status = OrderStatus.CLOSED
        order.update_time = datetime.now()

        logger.info(f"订单已关闭: {pay_order_id}")
        return True

    # ==================== 支付处理 ====================

    async def pay(self, request: PaymentRequest) -> PaymentResponse:
        """发起支付

        Args:
            request: 支付请求

        Returns:
            支付响应
        """
        # 查询订单
        order = self._orders.get(request.pay_order_id)
        if not order:
            return PaymentResponse(
                pay_order_id=request.pay_order_id,
                channel_code=request.channel_code,
                way_code=request.way_code,
                status=PaymentStatus.FAILED,
                err_code="ORDER_NOT_FOUND",
                err_msg="订单不存在",
            )

        # 检查订单状态
        if order.status != OrderStatus.CREATED:
            return PaymentResponse(
                pay_order_id=request.pay_order_id,
                channel_code=request.channel_code,
                way_code=request.way_code,
                status=PaymentStatus.FAILED,
                err_code="ORDER_STATUS_ERROR",
                err_msg=f"订单状态不允许支付: {order.status}",
            )

        # 检查订单是否过期
        if order.expire_time and datetime.now() > order.expire_time:
            order.status = OrderStatus.CLOSED
            return PaymentResponse(
                pay_order_id=request.pay_order_id,
                channel_code=request.channel_code,
                way_code=request.way_code,
                status=PaymentStatus.FAILED,
                err_code="ORDER_EXPIRED",
                err_msg="订单已过期",
            )

        # 获取渠道
        channel = self._channels.get(request.channel_code)
        if not channel:
            return PaymentResponse(
                pay_order_id=request.pay_order_id,
                channel_code=request.channel_code,
                way_code=request.way_code,
                status=PaymentStatus.FAILED,
                err_code="CHANNEL_NOT_FOUND",
                err_msg=f"渠道不存在: {request.channel_code}",
            )

        # 更新订单状态为支付中
        order.status = OrderStatus.PAYING
        order.update_time = datetime.now()

        # 创建支付记录
        record_id = f"PR{datetime.now().strftime('%Y%m%d%H%M%S')}{id(order) % 10000:04d}"
        record = PaymentRecord(
            record_id=record_id,
            pay_order_id=request.pay_order_id,
            channel_code=request.channel_code,
            way_code=request.way_code,
            amount=order.amount,
        )
        self._payment_records[record_id] = record

        # 解析渠道扩展参数（json 为模块级导入，此处不可再局部导入）
        extra = {}
        if request.channel_extra:
            try:
                extra = json.loads(request.channel_extra)
            except json.JSONDecodeError:
                pass

        try:
            # 调用渠道统一下单
            response = await channel.unified_order(order, extra)

            # 更新支付记录
            record.status = PaymentStatus.SUCCESS if response.status == PaymentStatus.SUCCESS else PaymentStatus.INIT
            record.channel_order_no = response.prepay_id or response.pay_url
            record.update_time = datetime.now()

            # 渠道返回失败时回滚订单状态（PAYING → CREATED）：
            # 否则再次发起支付会命中 ORDER_STATUS_ERROR，导致无法重试
            if response.status == PaymentStatus.FAILED:
                order.status = OrderStatus.CREATED
                order.update_time = datetime.now()
                record.status = PaymentStatus.FAILED
                record.channel_err_code = response.err_code
                record.channel_err_msg = response.err_msg
                record.update_time = datetime.now()
                logger.warning(
                    f"渠道返回支付失败，已回滚订单状态为 CREATED: {request.pay_order_id} "
                    f"({response.err_code} - {response.err_msg})"
                )
                return response

            # 缓存支付码到订单扩展参数，便于后续查询二维码
            if response.qr_code:
                try:
                    channel_extra = json.loads(order.channel_extra) if order.channel_extra else {}
                    if not isinstance(channel_extra, dict):
                        channel_extra = {}
                except (json.JSONDecodeError, TypeError):
                    channel_extra = {}
                channel_extra["qr_code"] = response.qr_code
                order.channel_extra = json.dumps(channel_extra, ensure_ascii=False)

            logger.info(f"发起支付成功: {request.pay_order_id}, 渠道: {request.channel_code}")
            return response

        except Exception as e:
            logger.error(f"发起支付异常: {e}", exc_info=True)

            # 恢复订单状态
            order.status = OrderStatus.CREATED
            order.update_time = datetime.now()

            # 更新支付记录
            record.status = PaymentStatus.FAILED
            record.channel_err_msg = str(e)
            record.update_time = datetime.now()

            return PaymentResponse(
                pay_order_id=request.pay_order_id,
                channel_code=request.channel_code,
                way_code=request.way_code,
                status=PaymentStatus.FAILED,
                err_code="PAY_ERROR",
                err_msg=str(e),
            )

    async def handle_notify(self, channel_code: str, headers: Dict[str, str],
                            body: str) -> Dict[str, Any]:
        """处理支付回调

        Args:
            channel_code: 渠道编码
            headers: HTTP 请求头
            body: 请求体

        Returns:
            处理结果
        """
        channel = self._channels.get(channel_code)
        if not channel:
            logger.error(f"回调处理失败，渠道不存在: {channel_code}")
            return {"success": False, "response": "渠道不存在"}

        return await self._notify_handler.handle_pay_notify(channel, headers, body)

    # ==================== 退款管理 ====================

    async def create_refund(self, request: RefundRequest) -> RefundResponse:
        """发起退款

        Args:
            request: 退款请求

        Returns:
            退款响应
        """
        # 查询原订单
        order = self._orders.get(request.pay_order_id)
        if not order:
            return RefundResponse(
                refund_order_id="",
                pay_order_id=request.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="ORDER_NOT_FOUND",
                err_msg="原订单不存在",
            )

        # 检查订单状态
        if order.status not in (OrderStatus.SUCCESS, OrderStatus.PARTIAL_REFUND):
            return RefundResponse(
                refund_order_id="",
                pay_order_id=request.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="ORDER_STATUS_ERROR",
                err_msg="订单状态不允许退款",
            )

        # 检查退款金额
        if request.refund_amount > order.amount:
            return RefundResponse(
                refund_order_id="",
                pay_order_id=request.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="AMOUNT_ERROR",
                err_msg="退款金额不能大于订单金额",
            )

        # 生成退款单号
        refund_order_id = generate_refund_order_id()

        # 创建退款记录
        refund = RefundRecord(
            refund_order_id=refund_order_id,
            pay_order_id=request.pay_order_id,
            mch_no=order.mch_no,
            app_id=order.app_id,
            mch_refund_no=request.mch_refund_no,
            channel_code=order.channel_code,
            amount=order.amount,
            refund_amount=request.refund_amount,
            currency=order.currency,
            refund_reason=request.refund_reason,
            notify_url=request.notify_url,
        )
        self._refunds[refund_order_id] = refund

        # 获取渠道
        channel = self._channels.get(order.channel_code)
        if not channel:
            refund.status = RefundStatus.FAILED
            refund.channel_err_msg = "渠道不存在"
            return RefundResponse(
                refund_order_id=refund_order_id,
                pay_order_id=request.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="CHANNEL_NOT_FOUND",
                err_msg="渠道不存在",
            )

        try:
            # 调用渠道退款接口
            response = await channel.refund(refund, order)

            # 更新退款状态
            refund.status = response.status
            refund.channel_order_no = response.channel_order_no
            refund.channel_err_code = response.err_code
            refund.channel_err_msg = response.err_msg
            refund.update_time = datetime.now()

            # 更新订单状态
            if response.status == RefundStatus.SUCCESS:
                if request.refund_amount >= order.amount:
                    order.status = OrderStatus.REFUNDED
                else:
                    order.status = OrderStatus.PARTIAL_REFUND
                order.update_time = datetime.now()

            logger.info(f"退款申请成功: {refund_order_id}, 原订单: {request.pay_order_id}")
            return response

        except Exception as e:
            logger.error(f"退款异常: {e}", exc_info=True)
            refund.status = RefundStatus.FAILED
            refund.channel_err_msg = str(e)
            refund.update_time = datetime.now()

            return RefundResponse(
                refund_order_id=refund_order_id,
                pay_order_id=request.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="REFUND_ERROR",
                err_msg=str(e),
            )

    async def query_refund(self, refund_order_id: str) -> Optional[RefundRecord]:
        """查询退款记录

        Args:
            refund_order_id: 退款订单号

        Returns:
            退款记录，不存在则返回 None
        """
        return self._refunds.get(refund_order_id)

    # ==================== 内部方法 ====================

    async def _query_order_by_id(self, pay_order_id: str) -> Optional[PaymentOrder]:
        """内部查询订单"""
        return self._orders.get(pay_order_id)

    async def _query_refund_by_id(self, refund_order_id: str) -> Optional[RefundRecord]:
        """内部查询退款记录"""
        return self._refunds.get(refund_order_id)

    async def _update_order(self, pay_order_id: str, update_data: Dict[str, Any]) -> bool:
        """内部更新订单"""
        order = self._orders.get(pay_order_id)
        if not order:
            return False

        for key, value in update_data.items():
            if hasattr(order, key):
                setattr(order, key, value)

        return True

    async def _update_refund(self, refund_order_id: str, update_data: Dict[str, Any]) -> bool:
        """内部更新退款记录"""
        refund = self._refunds.get(refund_order_id)
        if not refund:
            return False

        for key, value in update_data.items():
            if hasattr(refund, key):
                setattr(refund, key, value)

        return True

    def _persist_order(self, order: PaymentOrder):
        """将订单持久化到 MySQL

        内存模式下（MySQL 不可用）仅记录警告，不影响业务流程。
        """
        db = self._get_db()
        if db is None:
            return

        try:
            with db.cursor() as cursor:
                sql = """
                    INSERT INTO payment_orders
                        (pay_order_id, mch_no, app_id, mch_order_no,
                         channel_code, way_code, amount, currency,
                         subject, body, notify_url, return_url,
                         client_ip, status, channel_extra, expire_time,
                         create_time, update_time)
                    VALUES
                        (%s, %s, %s, %s,
                         %s, %s, %s, %s,
                         %s, %s, %s, %s,
                         %s, %s, %s, %s,
                         %s, %s)
                    ON DUPLICATE KEY UPDATE
                        status = VALUES(status),
                        update_time = VALUES(update_time)
                """
                cursor.execute(sql, (
                    order.pay_order_id, order.mch_no, order.app_id,
                    order.mch_order_no, order.channel_code, order.way_code,
                    order.amount, order.currency, order.subject, order.body,
                    order.notify_url, order.return_url, order.client_ip,
                    order.status.value if hasattr(order.status, 'value') else order.status,
                    json.dumps(order.channel_extra) if order.channel_extra else None,
                    order.expire_time, order.create_time, order.update_time,
                ))
            logger.debug(f"订单已持久化到 MySQL: {order.pay_order_id}")
        except Exception as e:
            logger.warning(f"订单持久化失败（不影响内存缓存）: {e}")
