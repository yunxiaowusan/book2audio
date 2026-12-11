"""订单模型模块

定义支付订单的数据结构、状态枚举和请求/响应模型。
"""

import time
import random
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class OrderStatus(str, Enum):
    """订单状态枚举"""
    CREATED = "CREATED"          # 已创建
    PAYING = "PAYING"            # 支付中
    SUCCESS = "SUCCESS"          # 支付成功
    FAILED = "FAILED"            # 支付失败
    CLOSED = "CLOSED"            # 已关闭
    REFUNDING = "REFUNDING"      # 退款中
    PARTIAL_REFUND = "PARTIAL_REFUND"  # 部分退款
    REFUNDED = "REFUNDED"        # 已退款


class PaymentOrder(BaseModel):
    """支付订单模型

    属性:
        pay_order_id: 支付订单号（系统生成，格式：yyyyMMddHHmmss + 4位随机数）
        mch_no: 商户号
        mch_name: 商户名称
        app_id: 应用ID
        mch_order_no: 商户订单号（商户系统内部订单号）
        channel_code: 支付渠道编码（wxpay/alipay）
        way_code: 支付方式编码（WX_NATIVE/WX_JSAPI/WX_H5/ALI_QR_CODE/ALI_WAP/ALI_PC）
        amount: 支付金额（单位：分）
        currency: 货币类型（默认 CNY）
        subject: 商品标题
        body: 商品描述
        notify_url: 异步通知地址
        return_url: 同步跳转地址（仅网页支付）
        client_ip: 客户端 IP
        status: 订单状态
        channel_order_no: 渠道订单号
        channel_extra: 渠道扩展参数（JSON 格式）
        expire_time: 订单过期时间
        create_time: 创建时间
        update_time: 更新时间
    """
    pay_order_id: str = Field(..., description="支付订单号")
    mch_no: str = Field(..., description="商户号")
    mch_name: Optional[str] = Field(None, description="商户名称")
    app_id: str = Field(..., description="应用ID")
    mch_order_no: str = Field(..., description="商户订单号")
    channel_code: str = Field(..., description="支付渠道编码")
    way_code: str = Field(..., description="支付方式编码")
    amount: int = Field(..., gt=0, description="支付金额（分）")
    currency: str = Field(default="CNY", description="货币类型")
    subject: str = Field(..., description="商品标题")
    body: Optional[str] = Field(None, description="商品描述")
    notify_url: str = Field(..., description="异步通知地址")
    return_url: Optional[str] = Field(None, description="同步跳转地址")
    client_ip: Optional[str] = Field(None, description="客户端 IP")
    status: OrderStatus = Field(default=OrderStatus.CREATED, description="订单状态")
    channel_order_no: Optional[str] = Field(None, description="渠道订单号")
    channel_extra: Optional[str] = Field(None, description="渠道扩展参数")
    expire_time: Optional[datetime] = Field(None, description="过期时间")
    create_time: datetime = Field(default_factory=datetime.now, description="创建时间")
    update_time: datetime = Field(default_factory=datetime.now, description="更新时间")


class OrderCreateRequest(BaseModel):
    """创建订单请求模型"""
    mch_no: str = Field(..., description="商户号")
    app_id: str = Field(..., description="应用ID")
    mch_order_no: str = Field(..., description="商户订单号")
    channel_code: str = Field(..., description="支付渠道编码（wxpay/alipay）")
    way_code: str = Field(..., description="支付方式编码")
    amount: int = Field(..., gt=0, description="支付金额（分）")
    currency: str = Field(default="CNY", description="货币类型")
    subject: str = Field(..., description="商品标题")
    body: Optional[str] = Field(None, description="商品描述")
    notify_url: str = Field(..., description="异步通知地址")
    return_url: Optional[str] = Field(None, description="同步跳转地址")
    client_ip: Optional[str] = Field(None, description="客户端 IP")
    channel_extra: Optional[str] = Field(None, description="渠道扩展参数（JSON）")
    expire_time: Optional[datetime] = Field(None, description="过期时间")


class OrderQueryRequest(BaseModel):
    """查询订单请求模型"""
    pay_order_id: Optional[str] = Field(None, description="支付订单号")
    mch_order_no: Optional[str] = Field(None, description="商户订单号")
    mch_no: Optional[str] = Field(None, description="商户号")


def generate_pay_order_id() -> str:
    """生成支付订单号

    格式：PAY + yyyyMMddHHmmss + 4位随机数
    示例：PAY202605271430251234

    Returns:
        订单号字符串
    """
    now = datetime.now()
    timestamp = now.strftime("%Y%m%d%H%M%S")
    random_suffix = f"{random.randint(0, 9999):04d}"
    return f"PAY{timestamp}{random_suffix}"
