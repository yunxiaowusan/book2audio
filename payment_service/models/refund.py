"""退款记录模型模块

定义退款记录的数据结构、状态枚举和请求/响应模型。
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class RefundStatus(str, Enum):
    """退款状态枚举"""
    INIT = "INIT"                # 初始化
    REFUNDING = "REFUNDING"      # 退款中
    SUCCESS = "SUCCESS"          # 退款成功
    FAILED = "FAILED"            # 退款失败
    CLOSED = "CLOSED"            # 已关闭


class RefundRecord(BaseModel):
    """退款记录模型

    属性:
        refund_order_id: 退款订单号
        pay_order_id: 原支付订单号
        mch_no: 商户号
        app_id: 应用ID
        mch_refund_no: 商户退款单号
        channel_code: 支付渠道编码
        amount: 原订单金额（分）
        refund_amount: 退款金额（分）
        currency: 货币类型
        refund_reason: 退款原因
        status: 退款状态
        channel_order_no: 渠道退款单号
        channel_err_code: 渠道错误码
        channel_err_msg: 渠道错误信息
        notify_url: 异步通知地址
        create_time: 创建时间
        update_time: 更新时间
    """
    refund_order_id: str = Field(..., description="退款订单号")
    pay_order_id: str = Field(..., description="原支付订单号")
    mch_no: str = Field(..., description="商户号")
    app_id: str = Field(..., description="应用ID")
    mch_refund_no: str = Field(..., description="商户退款单号")
    channel_code: str = Field(..., description="支付渠道编码")
    amount: int = Field(..., description="原订单金额（分）")
    refund_amount: int = Field(..., gt=0, description="退款金额（分）")
    currency: str = Field(default="CNY", description="货币类型")
    refund_reason: Optional[str] = Field(None, description="退款原因")
    status: RefundStatus = Field(default=RefundStatus.INIT, description="退款状态")
    channel_order_no: Optional[str] = Field(None, description="渠道退款单号")
    channel_err_code: Optional[str] = Field(None, description="渠道错误码")
    channel_err_msg: Optional[str] = Field(None, description="渠道错误信息")
    notify_url: Optional[str] = Field(None, description="异步通知地址")
    create_time: datetime = Field(default_factory=datetime.now, description="创建时间")
    update_time: datetime = Field(default_factory=datetime.now, description="更新时间")


class RefundRequest(BaseModel):
    """退款请求模型

    属性:
        pay_order_id: 原支付订单号
        mch_refund_no: 商户退款单号
        refund_amount: 退款金额（分）
        refund_reason: 退款原因
        notify_url: 异步通知地址
    """
    pay_order_id: str = Field(..., description="原支付订单号")
    mch_refund_no: str = Field(..., description="商户退款单号")
    refund_amount: int = Field(..., gt=0, description="退款金额（分）")
    refund_reason: Optional[str] = Field(None, description="退款原因")
    notify_url: Optional[str] = Field(None, description="异步通知地址")


class RefundResponse(BaseModel):
    """退款响应模型

    属性:
        refund_order_id: 退款订单号
        pay_order_id: 原支付订单号
        channel_order_no: 渠道退款单号
        status: 退款状态
        err_code: 错误码
        err_msg: 错误信息
    """
    refund_order_id: str = Field(..., description="退款订单号")
    pay_order_id: str = Field(..., description="原支付订单号")
    channel_order_no: Optional[str] = Field(None, description="渠道退款单号")
    status: RefundStatus = Field(default=RefundStatus.INIT, description="退款状态")
    err_code: Optional[str] = Field(None, description="错误码")
    err_msg: Optional[str] = Field(None, description="错误信息")


def generate_refund_order_id() -> str:
    """生成退款订单号

    格式：R + yyyyMMddHHmmss + 4位随机数
    示例：R202605271430251234

    Returns:
        退款订单号字符串
    """
    from datetime import datetime
    import random
    now = datetime.now()
    timestamp = now.strftime("%Y%m%d%H%M%S")
    random_suffix = f"{random.randint(0, 9999):04d}"
    return f"R{timestamp}{random_suffix}"
