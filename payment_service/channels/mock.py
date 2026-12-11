"""Mock 支付渠道（仅开发/演示用）

⚠️⚠️ 警告 ⚠️⚠️
本模块仅用于本地开发与演示环境，**绝不能在生产环境启用**。

它不与任何真实支付机构通信，不产生真实资金流水：
- unified_order 直接返回一个包含订单号的伪支付码
- query_order 默认返回支付成功，用于打通「下单 → 轮询 → 入账」链路；
  配置 pay_delay_seconds > 0 时，订单创建后该秒数内返回 PAYING（模拟真实渠道时序）
- verify_notify 不做任何签名校验

启用方式：config.json 的 payment.dev_mode = true，且对应渠道的真实密钥为空。
"""

import json
from datetime import datetime
from typing import Any, Dict, Optional

from core.channel import BaseChannel, ChannelResult
from models.order import PaymentOrder
from models.payment import PaymentResponse, PaymentStatus
from models.refund import RefundRecord, RefundResponse, RefundStatus
from utils.logger import get_logger

logger = get_logger(__name__)


class MockChannel(BaseChannel):
    """模拟支付渠道

    仅开发/演示用：所有支付结果都是本地模拟。
    """

    def __init__(self, channel_code: str = "wxpay", way_codes: Optional[list] = None,
                 pay_delay_seconds: float = 0):
        """
        Args:
            channel_code: 渠道编码（wxpay / alipay）
            way_codes: 该渠道支持的 way_code 列表
            pay_delay_seconds: 模拟「下单成功但尚未支付」的延迟秒数；
                > 0 时订单创建后该秒数内查单返回 PAYING，超时后才返回 SUCCESS；
                0 表示查单立即成功（保持旧行为）
        """
        self._channel_code = channel_code
        self._way_codes = way_codes or ["WX_NATIVE"]
        self._channel_name = f"模拟支付-{channel_code}（开发模式）"
        self._pay_delay_seconds = float(pay_delay_seconds or 0)

    # ============================================================
    # 渠道标识
    # ============================================================

    def get_channel_code(self) -> str:
        return self._channel_code

    def get_channel_name(self) -> str:
        return self._channel_name

    def is_support(self, way_code: str) -> bool:
        return way_code in self._way_codes

    # ============================================================
    # 支付
    # ============================================================

    async def unified_order(self, order: PaymentOrder,
                            extra: Optional[Dict[str, Any]] = None) -> PaymentResponse:
        """统一下单（模拟）

        不发起任何网络请求，返回一个包含订单号的伪支付码。
        状态返回 INIT（表示下单成功、等待支付），由 query_order 推进为 SUCCESS。
        """
        channel_order_no = f"MOCK{order.pay_order_id}"
        qr_text = f"mock://pay/{order.pay_order_id}"

        logger.warning(f"[开发模式] 模拟下单：{order.pay_order_id}（未接入真实支付渠道）")

        return PaymentResponse(
            pay_order_id=order.pay_order_id,
            channel_code=self._channel_code,
            way_code=order.way_code,
            qr_code=qr_text,
            pay_url=qr_text,
            prepay_id=channel_order_no,
            status=PaymentStatus.INIT,
        )

    async def query_order(self, order: PaymentOrder) -> ChannelResult:
        """查询订单状态（模拟）

        默认恒返回支付成功，这样轮询链路（routers/payment.py）会把订单推进到 SUCCESS。
        配置 pay_delay_seconds > 0 时，模拟真实渠道时序：订单创建后该秒数内
        查单返回 PAYING / NOTPAY（订单保持支付中），超过后才返回 SUCCESS。
        """
        channel_order_no = f"MOCK{order.pay_order_id}"

        if self._pay_delay_seconds > 0:
            create_time = getattr(order, "create_time", None)
            if create_time is not None:
                now = datetime.now(create_time.tzinfo) if getattr(create_time, "tzinfo", None) else datetime.now()
                elapsed = (now - create_time).total_seconds()
                if elapsed < self._pay_delay_seconds:
                    logger.info(
                        f"[开发模式] 模拟查单：{order.pay_order_id} → PAYING"
                        f"（延迟生效，已过 {elapsed:.1f}s / {self._pay_delay_seconds}s）"
                    )
                    return ChannelResult(
                        success=True,
                        channel_order_no=channel_order_no,
                        extra={"status": "PAYING", "trade_state": "NOTPAY"},
                    )
            # create_time 缺失或为 None：按已超时处理

        logger.info(f"[开发模式] 模拟查单：{order.pay_order_id} → SUCCESS")

        return ChannelResult(
            success=True,
            channel_order_no=channel_order_no,
            extra={"status": "SUCCESS", "trade_state": "SUCCESS"},
        )

    async def close_order(self, order: PaymentOrder) -> ChannelResult:
        """关闭订单（模拟）"""
        return ChannelResult(
            success=True,
            channel_order_no=f"MOCK{order.pay_order_id}",
            extra={"status": "CLOSED"},
        )

    # ============================================================
    # 退款
    # ============================================================

    async def refund(self, refund: RefundRecord, order: PaymentOrder) -> RefundResponse:
        """发起退款（模拟）"""
        logger.warning(f"[开发模式] 模拟退款：{refund.refund_order_id}")

        return RefundResponse(
            refund_order_id=refund.refund_order_id,
            pay_order_id=order.pay_order_id,
            channel_order_no=f"MOCK{refund.refund_order_id}",
            status=RefundStatus.SUCCESS,
        )

    async def query_refund(self, refund: RefundRecord) -> ChannelResult:
        """查询退款状态（模拟）"""
        return ChannelResult(
            success=True,
            channel_order_no=f"MOCK{refund.refund_order_id}",
            extra={"status": "SUCCESS"},
        )

    # ============================================================
    # 回调
    # ============================================================

    async def verify_notify(self, headers: Dict[str, str], body: str) -> Dict[str, Any]:
        """验证回调通知（模拟：不校验签名）"""
        try:
            data = json.loads(body) if body else {}
        except (json.JSONDecodeError, TypeError):
            data = {}

        if not isinstance(data, dict):
            data = {}

        pay_order_id = data.get("pay_order_id") or data.get("out_trade_no")
        return {
            "pay_order_id": pay_order_id,
            "status": data.get("status", "SUCCESS"),
            "channel_order_no": data.get("channel_order_no")
            or (f"MOCK{pay_order_id}" if pay_order_id else None),
        }
