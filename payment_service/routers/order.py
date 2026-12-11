"""订单接口模块

提供订单创建、查询、关闭等接口。
API 路径遵循 RESTful 风格。
"""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from models.order import (
    PaymentOrder, OrderStatus, OrderCreateRequest,
    OrderQueryRequest,
)
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/orders", tags=["订单管理"])


async def verify_api_key(x_api_key: str = Header(None)):
    """验证 API Key

    从 config.json 的 payment.api_keys 读取有效密钥列表。
    若列表为空（开发模式），则跳过验证。
    """
    import json
    from pathlib import Path
    config_path = Path(__file__).parent.parent.parent / "config.json"
    valid_keys = []
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                full_config = json.load(f)
                valid_keys = full_config.get("payment", {}).get("api_keys", [])
        except (json.JSONDecodeError, IOError):
            pass
    if not valid_keys:
        return  # 开发模式下允许无 key
    if not x_api_key:
        raise HTTPException(status_code=401, detail="缺少 API Key")
    if x_api_key not in valid_keys:
        raise HTTPException(status_code=401, detail="Invalid API Key")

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


@router.post("", summary="创建订单", response_model=PaymentOrder)
async def create_order(request: OrderCreateRequest, _: str = Depends(verify_api_key)):
    """创建支付订单

    订单号格式：PAY + 时间戳 + 随机数，由系统自动生成。
    金额单位为分。

    Args:
        request: 创建订单请求，包含商户号、订单号、金额、支付渠道等信息

    Returns:
        创建的支付订单对象

    Raises:
        400: 参数校验失败
        500: 系统内部错误
    """
    manager = get_payment_manager()

    try:
        order = await manager.create_order(request)
        logger.info(f"订单创建成功: {order.pay_order_id}")
        return order
    except ValueError as e:
        logger.warning(f"创建订单参数错误: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"创建订单异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="创建订单失败")


@router.get("/{order_no}", summary="查询订单")
async def get_order(order_no: str):
    """根据订单号查询订单详情

    Args:
        order_no: 支付订单号（PAY 开头）

    Returns:
        订单对象

    Raises:
        404: 订单不存在
    """
    manager = get_payment_manager()

    order = await manager.query_order(OrderQueryRequest(pay_order_id=order_no))
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    return order


@router.get("", summary="订单列表")
async def list_orders(
    mch_no: Optional[str] = Query(None, description="商户号"),
    status: Optional[OrderStatus] = Query(None, description="订单状态"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """查询订单列表（分页）

    Args:
        mch_no: 商户号（可选）
        status: 订单状态（可选）
        page: 页码
        page_size: 每页数量

    Returns:
        分页订单列表
    """
    manager = get_payment_manager()

    # 过滤订单
    orders = list(manager._orders.values())

    if mch_no:
        orders = [o for o in orders if o.mch_no == mch_no]
    if status:
        orders = [o for o in orders if o.status == status]

    # 按创建时间倒序
    orders.sort(key=lambda x: x.create_time, reverse=True)

    # 分页
    start = (page - 1) * page_size
    end = start + page_size
    page_orders = orders[start:end]

    return {
        "total": len(orders),
        "page": page,
        "page_size": page_size,
        "list": page_orders,
    }


@router.post("/{order_no}/close", summary="关闭订单")
async def close_order(order_no: str):
    """关闭订单

    只有 CREATED 或 PAYING 状态的订单可以关闭。
    关闭后会同步调用支付渠道的关单接口。

    Args:
        order_no: 支付订单号

    Returns:
        操作结果

    Raises:
        400: 订单状态不允许关闭
        404: 订单不存在
    """
    manager = get_payment_manager()

    # 先查询订单是否存在
    order = await manager.query_order(OrderQueryRequest(pay_order_id=order_no))
    if not order:
        raise HTTPException(status_code=404, detail="订单不存在")

    # 检查订单状态
    if order.status not in (OrderStatus.CREATED, OrderStatus.PAYING):
        raise HTTPException(
            status_code=400,
            detail=f"订单状态不允许关闭: {order.status}",
        )

    success = await manager.close_order(order_no)
    if success:
        return {"code": "SUCCESS", "message": "订单已关闭"}
    else:
        raise HTTPException(status_code=500, detail="关闭订单失败")
