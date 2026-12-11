"""支付接口模块

提供微信支付、支付宝的下单接口和支付状态查询。
按渠道分离下单入口，统一状态查询接口。
"""

import json

from fastapi import APIRouter, HTTPException
from typing import Optional

from models.order import OrderQueryRequest
from models.payment import PaymentRequest, PaymentResponse, PaymentStatus
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/payment", tags=["支付管理"])

# 引用全局 PaymentManager（在 main.py 中注入）
_payment_manager = None


def set_payment_manager(manager):
    """设置支付管理器实例"""
    global _payment_manager
    _payment_manager = manager


def get_payment_manager():
    """获取支付管理器实例"""
    if _payment_manager is None:
        raise HTTPException(status_code=500, detail="支付管理器未初始化")
    return _payment_manager


def _extract_qr_code(order) -> Optional[str]:
    """从订单渠道扩展参数中取出支付码（二维码内容）

    支付码在 core/payment.py 的 pay() 中缓存到 order.channel_extra。
    """
    raw = getattr(order, "channel_extra", None)
    if not raw:
        return None
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (json.JSONDecodeError, TypeError):
        return None
    if isinstance(data, dict):
        return data.get("qr_code")
    return None


@router.post("/wechat/create", summary="微信支付下单", response_model=PaymentResponse)
async def create_wechat_payment(request: PaymentRequest):
    """微信支付下单

    支持 Native（扫码）、JSAPI（公众号/小程序）、H5 三种支付方式。

    Args:
        request: 支付请求，需包含 pay_order_id、way_code
            - way_code: WX_NATIVE / WX_JSAPI / WX_H5
            - channel_extra: JSAPI 需传 openid，H5 可传 scene_info

    Returns:
        支付响应，包含二维码链接、支付参数或 H5 跳转链接

    Raises:
        400: 参数错误
        500: 支付失败
    """
    manager = get_payment_manager()
    request.channel_code = "wxpay"

    try:
        response = await manager.pay(request)

        if response.status == PaymentStatus.FAILED:
            logger.warning(f"微信支付失败: {response.err_code} - {response.err_msg}")
            return response

        logger.info(f"微信支付发起成功: {request.pay_order_id}")
        return response

    except Exception as e:
        logger.error(f"微信支付异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"支付失败: {str(e)}")


@router.post("/alipay/create", summary="支付宝下单", response_model=PaymentResponse)
async def create_alipay_payment(request: PaymentRequest):
    """支付宝下单

    支持当面付（二维码）、手机网站支付、电脑网站支付。

    Args:
        request: 支付请求，需包含 pay_order_id、way_code
            - way_code: ALI_QR_CODE / ALI_WAP / ALI_PC

    Returns:
        支付响应，包含二维码链接或支付页面 URL

    Raises:
        400: 参数错误
        500: 支付失败
    """
    manager = get_payment_manager()
    request.channel_code = "alipay"

    try:
        response = await manager.pay(request)

        if response.status == PaymentStatus.FAILED:
            logger.warning(f"支付宝支付失败: {response.err_code} - {response.err_msg}")
            return response

        logger.info(f"支付宝支付发起成功: {request.pay_order_id}")
        return response

    except Exception as e:
        logger.error(f"支付宝支付异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"支付失败: {str(e)}")


@router.get("/{order_no}/status", summary="查询支付状态")
async def get_payment_status(order_no: str):
    """查询支付状态

    优先返回本地订单状态，非终态时会调用渠道接口查询最新状态并同步更新。

    Args:
        order_no: 支付订单号（PAY 开头）

    Returns:
        支付状态信息

    Raises:
        404: 订单不存在
    """
    manager = get_payment_manager()

    order = await manager.query_order(OrderQueryRequest(pay_order_id=order_no))
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    # 如果订单已是终态，直接返回本地状态
    if order.status.value in ("SUCCESS", "FAILED", "CLOSED", "REFUNDED"):
        return {
            "pay_order_id": order.pay_order_id,
            "status": order.status.value,
            "amount": order.amount,
            "channel_code": order.channel_code,
            "channel_order_no": order.channel_order_no,
            "qr_code": _extract_qr_code(order),
        }

    # 调用渠道接口查询最新状态
    channel = manager.get_channel(order.channel_code)
    if not channel:
        return {
            "pay_order_id": order.pay_order_id,
            "status": order.status.value,
            "amount": order.amount,
            "channel_code": order.channel_code,
            "qr_code": _extract_qr_code(order),
        }

    try:
        result = await channel.query_order(order)

        if result.success and result.extra.get("status") == "SUCCESS":
            from datetime import datetime
            from models.order import OrderStatus
            order.status = OrderStatus.SUCCESS
            order.channel_order_no = result.channel_order_no
            order.update_time = datetime.now()

        return {
            "pay_order_id": order.pay_order_id,
            "status": order.status.value,
            "amount": order.amount,
            "channel_code": order.channel_code,
            "channel_order_no": order.channel_order_no,
            "channel_status": result.extra.get("trade_state") or result.extra.get("status"),
            "qr_code": _extract_qr_code(order),
        }

    except Exception as e:
        logger.error(f"查询支付状态异常: {e}", exc_info=True)
        return {
            "pay_order_id": order.pay_order_id,
            "status": order.status.value,
            "amount": order.amount,
            "channel_code": order.channel_code,
            "qr_code": _extract_qr_code(order),
            "error": str(e),
        }
