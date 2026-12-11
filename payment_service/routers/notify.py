"""回调通知接口模块

提供微信支付、支付宝的异步回调通知和同步跳转处理接口。
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse

from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/notify", tags=["回调通知"])

# 引用全局 PaymentManager（在 main.py 中注入）
_payment_manager = None

# 支付成功后前端跳转页面（可通过配置覆盖）
_success_redirect_url = "/"


def set_payment_manager(manager):
    """设置支付管理器实例"""
    global _payment_manager
    _payment_manager = manager


def get_payment_manager():
    """获取支付管理器实例"""
    if _payment_manager is None:
        raise HTTPException(status_code=500, detail="支付管理器未初始化")
    return _payment_manager


@router.post("/wechat", summary="微信支付回调")
async def wechat_notify(request: Request):
    """微信支付异步回调通知

    微信支付在订单支付成功后会向该地址发送通知。
    V2 使用 XML 格式，V3 使用 JSON + AEAD_AES_256_GCM 加密。

    Returns:
        V2: <xml><return_code>SUCCESS</return_code>...</xml>
        V3: {"code":"SUCCESS","message":"OK"}
    """
    manager = get_payment_manager()

    try:
        body = await request.body()
        body_str = body.decode("utf-8")
        headers = dict(request.headers)

        logger.info("收到微信支付回调")

        result = await manager.handle_notify("wxpay", headers, body_str)

        if result.get("success"):
            logger.info("微信支付回调处理成功")
            return PlainTextResponse(
                content=result.get("response", "SUCCESS"),
                status_code=200,
            )
        else:
            logger.warning(f"微信支付回调处理失败: {result.get('response')}")
            return PlainTextResponse(
                content=result.get("response", "FAIL"),
                status_code=200,
            )

    except Exception as e:
        logger.error(f"处理微信回调异常: {e}", exc_info=True)
        return PlainTextResponse(content="FAIL", status_code=200)


@router.post("/wechat/refund", summary="微信退款回调")
async def wechat_refund_notify(request: Request):
    """微信退款异步回调通知

    退款成功后微信会向该地址发送加密的退款结果通知。

    Returns:
        SUCCESS 表示接收成功
    """
    manager = get_payment_manager()

    try:
        body = await request.body()
        body_str = body.decode("utf-8")
        headers = dict(request.headers)

        logger.info("收到微信退款回调")

        channel = manager.get_channel("wxpay")
        if not channel:
            return PlainTextResponse(content="FAIL", status_code=200)

        result = await manager._notify_handler.handle_refund_notify(channel, headers, body_str)

        if result.get("success"):
            return PlainTextResponse(content=result.get("response", "SUCCESS"), status_code=200)
        else:
            return PlainTextResponse(content=result.get("response", "FAIL"), status_code=200)

    except Exception as e:
        logger.error(f"处理微信退款回调异常: {e}", exc_info=True)
        return PlainTextResponse(content="FAIL", status_code=200)


@router.post("/alipay", summary="支付宝异步回调")
async def alipay_notify(request: Request):
    """支付宝异步回调通知

    支付宝在订单支付成功后会向该地址发送通知。
    数据为 URL 编码的表单格式，需要验证 RSA 签名。

    Returns:
        success 表示接收成功，其他表示需要重试
    """
    manager = get_payment_manager()

    try:
        body = await request.body()
        body_str = body.decode("utf-8")
        headers = dict(request.headers)

        logger.info("收到支付宝回调")

        result = await manager.handle_notify("alipay", headers, body_str)

        if result.get("success"):
            logger.info("支付宝回调处理成功")
            return PlainTextResponse(
                content=result.get("response", "success"),
                status_code=200,
            )
        else:
            logger.warning(f"支付宝回调处理失败: {result.get('response')}")
            return PlainTextResponse(
                content=result.get("response", "fail"),
                status_code=200,
            )

    except Exception as e:
        logger.error(f"处理支付宝回调异常: {e}", exc_info=True)
        return PlainTextResponse(content="fail", status_code=200)


@router.get("/alipay/return", summary="支付宝同步回调")
async def alipay_return(request: Request):
    """支付宝同步回调（页面跳转）

    用户在支付宝完成支付后，浏览器会自动跳转到此地址。
    仅用于页面展示，不作为支付成功的依据（以异步通知为准）。

    Args:
        request: 包含 out_trade_no 等查询参数

    Returns:
        重定向到前端支付结果页面
    """
    params = dict(request.query_params)
    order_no = params.get("out_trade_no", "")

    logger.info(f"收到支付宝同步回调: order_no={order_no}")

    # 同步回调仅用于页面跳转，实际支付状态以异步通知为准
    # 跳转到前端结果页面
    redirect_url = f"{_success_redirect_url}?order_no={order_no}&channel=alipay"
    return RedirectResponse(url=redirect_url, status_code=302)


@router.post("/alipay/refund", summary="支付宝退款回调")
async def alipay_refund_notify(request: Request):
    """支付宝退款异步回调通知

    Returns:
        success 表示接收成功
    """
    manager = get_payment_manager()

    try:
        body = await request.body()
        body_str = body.decode("utf-8")
        headers = dict(request.headers)

        logger.info("收到支付宝退款回调")

        channel = manager.get_channel("alipay")
        if not channel:
            return PlainTextResponse(content="fail", status_code=200)

        result = await manager._notify_handler.handle_refund_notify(channel, headers, body_str)

        if result.get("success"):
            return PlainTextResponse(content=result.get("response", "success"), status_code=200)
        else:
            return PlainTextResponse(content=result.get("response", "fail"), status_code=200)

    except Exception as e:
        logger.error(f"处理支付宝退款回调异常: {e}", exc_info=True)
        return PlainTextResponse(content="fail", status_code=200)
