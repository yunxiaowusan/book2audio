"""支付记录模型模块

定义支付记录的数据结构、状态枚举和请求/响应模型。
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class PaymentStatus(str, Enum):
    """支付状态枚举"""
    INIT = "INIT"                # 初始化
    SUCCESS = "SUCCESS"          # 支付成功
    FAILED = "FAILED"            # 支付失败
    CLOSED = "CLOSED"            # 已关闭


class PaymentRecord(BaseModel):
    """支付记录模型

    记录每次支付请求的详细信息，用于对账和问题排查。

    属性:
        record_id: 记录ID
        pay_order_id: 支付订单号
        channel_code: 支付渠道编码
        way_code: 支付方式编码
        amount: 支付金额（分）
        status: 支付状态
        channel_order_no: 渠道订单号
        channel_err_code: 渠道错误码
        channel_err_msg: 渠道错误信息
        channel_extra: 渠道扩展数据
        notify_url: 通知地址
        create_time: 创建时间
        update_time: 更新时间
    """
    record_id: str = Field(..., description="记录ID")
    pay_order_id: str = Field(..., description="支付订单号")
    channel_code: str = Field(..., description="支付渠道编码")
    way_code: str = Field(..., description="支付方式编码")
    amount: int = Field(..., description="支付金额（分）")
    status: PaymentStatus = Field(default=PaymentStatus.INIT, description="支付状态")
    channel_order_no: Optional[str] = Field(None, description="渠道订单号")
    channel_err_code: Optional[str] = Field(None, description="渠道错误码")
    channel_err_msg: Optional[str] = Field(None, description="渠道错误信息")
    channel_extra: Optional[str] = Field(None, description="渠道扩展数据")
    notify_url: Optional[str] = Field(None, description="通知地址")
    create_time: datetime = Field(default_factory=datetime.now, description="创建时间")
    update_time: datetime = Field(default_factory=datetime.now, description="更新时间")


class PaymentRequest(BaseModel):
    """发起支付请求模型

    属性:
        pay_order_id: 支付订单号
        channel_code: 支付渠道编码
        way_code: 支付方式编码
        channel_extra: 渠道扩展参数
    """
    pay_order_id: str = Field(..., description="支付订单号")
    channel_code: Optional[str] = Field(default=None, description="支付渠道编码（由接口按渠道覆盖）")
    way_code: str = Field(..., description="支付方式编码")
    channel_extra: Optional[str] = Field(None, description="渠道扩展参数（JSON）")


class PaymentResponse(BaseModel):
    """支付响应模型

    属性:
        pay_order_id: 支付订单号
        channel_code: 支付渠道编码
        way_code: 支付方式编码
        pay_url: 支付链接（Native/网站支付）
        pay_params: 支付参数（JSAPI/小程序）
        qr_code: 二维码链接（当面付）
        prepay_id: 预支付ID（微信JSAPI）
        status: 支付状态
        err_code: 错误码
        err_msg: 错误信息
    """
    pay_order_id: str = Field(..., description="支付订单号")
    channel_code: str = Field(..., description="支付渠道编码")
    way_code: str = Field(..., description="支付方式编码")
    pay_url: Optional[str] = Field(None, description="支付链接")
    pay_params: Optional[str] = Field(None, description="支付参数（JSON）")
    qr_code: Optional[str] = Field(None, description="二维码链接")
    prepay_id: Optional[str] = Field(None, description="预支付ID")
    status: PaymentStatus = Field(default=PaymentStatus.INIT, description="支付状态")
    err_code: Optional[str] = Field(None, description="错误码")
    err_msg: Optional[str] = Field(None, description="错误信息")
