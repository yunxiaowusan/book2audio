"""支付渠道抽象基类

定义支付渠道的统一接口，所有渠道实现必须继承此基类。
参考 jeepay 的 IPaymentService 和 IRefundService 设计。
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional, Any

from models.order import PaymentOrder
from models.payment import PaymentResponse
from models.refund import RefundRecord, RefundResponse
from utils.logger import get_logger

logger = get_logger(__name__)


class ChannelResult:
    """渠道调用结果

    统一封装渠道接口的返回数据。

    属性:
        success: 是否成功
        channel_order_no: 渠道订单号
        err_code: 错误码
        err_msg: 错误信息
        extra: 扩展数据（不同渠道的特有返回数据）
    """
    def __init__(self, success: bool = True, channel_order_no: Optional[str] = None,
                 err_code: Optional[str] = None, err_msg: Optional[str] = None,
                 extra: Optional[Dict[str, Any]] = None):
        self.success = success
        self.channel_order_no = channel_order_no
        self.err_code = err_code
        self.err_msg = err_msg
        self.extra = extra or {}


class BaseChannel(ABC):
    """支付渠道抽象基类

    所有支付渠道（微信、支付宝等）必须实现此接口。
    参考 jeepay 的 IPaymentService 和 IRefundService 设计模式。
    """

    @abstractmethod
    def get_channel_code(self) -> str:
        """获取渠道编码

        Returns:
            渠道编码字符串（如 "wxpay", "alipay"）
        """
        pass

    @abstractmethod
    def get_channel_name(self) -> str:
        """获取渠道名称

        Returns:
            渠道中文名称
        """
        pass

    @abstractmethod
    def is_support(self, way_code: str) -> bool:
        """是否支持指定支付方式

        Args:
            way_code: 支付方式编码

        Returns:
            是否支持
        """
        pass

    @abstractmethod
    async def unified_order(self, order: PaymentOrder, extra: Optional[Dict] = None) -> PaymentResponse:
        """统一下单接口

        调用上游渠道的统一下单接口，获取支付参数。

        Args:
            order: 支付订单对象
            extra: 渠道扩展参数

        Returns:
            支付响应对象，包含支付链接、二维码等
        """
        pass

    @abstractmethod
    async def query_order(self, order: PaymentOrder) -> ChannelResult:
        """查询订单状态

        Args:
            order: 支付订单对象

        Returns:
            渠道调用结果，extra 中包含订单状态信息
        """
        pass

    @abstractmethod
    async def close_order(self, order: PaymentOrder) -> ChannelResult:
        """关闭订单

        Args:
            order: 支付订单对象

        Returns:
            渠道调用结果
        """
        pass

    @abstractmethod
    async def refund(self, refund: RefundRecord, order: PaymentOrder) -> RefundResponse:
        """发起退款

        Args:
            refund: 退款记录对象
            order: 原支付订单对象

        Returns:
            退款响应对象
        """
        pass

    @abstractmethod
    async def query_refund(self, refund: RefundRecord) -> ChannelResult:
        """查询退款状态

        Args:
            refund: 退款记录对象

        Returns:
            渠道调用结果，extra 中包含退款状态信息
        """
        pass

    @abstractmethod
    async def verify_notify(self, headers: Dict[str, str], body: str) -> Dict[str, Any]:
        """验证回调通知

        验证渠道回调的签名和数据完整性。

        Args:
            headers: HTTP 请求头
            body: 请求体

        Returns:
            解析后的通知数据，包含订单号、状态等
        """
        pass

    def build_notify_success_response(self) -> str:
        """构建回调成功响应

        Returns:
            渠道要求的成功响应格式
        """
        return "SUCCESS"

    def build_notify_fail_response(self, msg: str = "FAIL") -> str:
        """构建回调失败响应

        Args:
            msg: 失败信息

        Returns:
            渠道要求的失败响应格式
        """
        return msg
