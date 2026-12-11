"""退款接口模块

提供退款申请、退款查询等接口。
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from models.refund import RefundRequest, RefundResponse, RefundStatus
from utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/api/refunds", tags=["退款管理"])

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


@router.post("/create", summary="发起退款", response_model=RefundResponse)
async def create_refund(request: RefundRequest):
    """发起退款

    Args:
        request: 退款请求，包含原订单号、退款单号、退款金额等

    Returns:
        退款响应

    Raises:
        400: 参数错误
        500: 退款失败
    """
    manager = get_payment_manager()

    try:
        response = await manager.create_refund(request)

        if response.status == RefundStatus.FAILED:
            logger.warning(f"退款失败: {response.err_code} - {response.err_msg}")
            return response

        logger.info(f"退款申请成功: {response.refund_order_id}, 原订单: {request.pay_order_id}")
        return response

    except Exception as e:
        logger.error(f"退款异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"退款失败: {str(e)}")


@router.get("/query/{refund_order_id}", summary="查询退款")
async def query_refund(refund_order_id: str):
    """查询退款记录

    Args:
        refund_order_id: 退款订单号

    Returns:
        退款记录信息

    Raises:
        404: 退款记录不存在
    """
    manager = get_payment_manager()

    refund = await manager.query_refund(refund_order_id)
    if not refund:
        raise HTTPException(status_code=404, detail="退款记录不存在")

    return refund


@router.get("/list", summary="退款列表")
async def list_refunds(
    pay_order_id: Optional[str] = Query(None, description="原支付订单号"),
    mch_no: Optional[str] = Query(None, description="商户号"),
    status: Optional[RefundStatus] = Query(None, description="退款状态"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """查询退款列表

    Args:
        pay_order_id: 原支付订单号（可选）
        mch_no: 商户号（可选）
        status: 退款状态（可选）
        page: 页码
        page_size: 每页数量

    Returns:
        退款列表
    """
    manager = get_payment_manager()

    # 过滤退款记录
    refunds = list(manager._refunds.values())

    if pay_order_id:
        refunds = [r for r in refunds if r.pay_order_id == pay_order_id]
    if mch_no:
        refunds = [r for r in refunds if r.mch_no == mch_no]
    if status:
        refunds = [r for r in refunds if r.status == status]

    # 按创建时间倒序
    refunds.sort(key=lambda x: x.create_time, reverse=True)

    # 分页
    start = (page - 1) * page_size
    end = start + page_size
    page_refunds = refunds[start:end]

    return {
        "total": len(refunds),
        "page": page,
        "page_size": page_size,
        "list": page_refunds,
    }
