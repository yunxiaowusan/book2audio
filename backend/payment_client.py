"""支付中台 HTTP 客户端

FastAPI 后端通过此模块调用支付中台（payment_service）的订单与支付接口。

金额约定：
- 对外（用户接口）一律用「元」（float）
- 对支付中台一律用「分」（int）
"""
from typing import Any, Dict, Optional

import httpx

from .config import config

# 支付方式 → 支付中台渠道编码 / 支付方式编码
CHANNEL_MAP: Dict[str, Dict[str, str]] = {
    "wechat": {"channel_code": "wxpay", "way_code": "WX_NATIVE"},
    "alipay": {"channel_code": "alipay", "way_code": "ALI_QR_CODE"},
}


class PaymentServiceError(Exception):
    """支付中台调用异常

    Attributes:
        message: 错误说明
        status_code: 映射到 HTTP 的状态码
    """

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _base_url() -> str:
    """支付中台基础地址"""
    return (config.payment_base_url or "http://127.0.0.1:8002").rstrip("/")


def _headers() -> dict:
    """请求头（配置了 api_keys 时附带 X-Api-Key）"""
    headers = {"Content-Type": "application/json"}
    payment_cfg = config.get("payment", {}) or {}
    api_keys = payment_cfg.get("api_keys") or []
    if api_keys:
        headers["X-Api-Key"] = api_keys[0]
    return headers


def _parse(resp: httpx.Response) -> Dict[str, Any]:
    """解析支付中台响应"""
    try:
        data = resp.json()
    except Exception:
        raise PaymentServiceError(
            f"支付中台返回非 JSON 响应（HTTP {resp.status_code}）",
            status_code=502,
        )

    if resp.status_code >= 400:
        detail = data.get("detail") if isinstance(data, dict) else None
        raise PaymentServiceError(
            detail or f"支付中台返回 HTTP {resp.status_code}",
            status_code=502,
        )
    return data if isinstance(data, dict) else {"data": data}


def _post(path: str, payload: dict, timeout: float = 15.0) -> Dict[str, Any]:
    """POST 请求"""
    url = f"{_base_url()}{path}"
    try:
        resp = httpx.post(url, json=payload, headers=_headers(), timeout=timeout)
    except Exception as e:
        raise PaymentServiceError(f"支付中台不可达：{e}", status_code=503)
    return _parse(resp)


def _get(path: str, timeout: float = 15.0) -> Dict[str, Any]:
    """GET 请求"""
    url = f"{_base_url()}{path}"
    try:
        resp = httpx.get(url, headers=_headers(), timeout=timeout)
    except Exception as e:
        raise PaymentServiceError(f"支付中台不可达：{e}", status_code=503)
    return _parse(resp)


# ============================================================
# 支付中台接口封装
# ============================================================

def create_order(payload: dict) -> Dict[str, Any]:
    """创建支付订单（POST /api/orders）

    Args:
        payload: 订单字段（mch_no/app_id/mch_order_no/channel_code/way_code/
            amount(分)/subject/notify_url 等，均为必填）

    Returns:
        支付中台返回的订单对象（含 pay_order_id）
    """
    return _post("/api/orders", payload)


def create_channel_payment(pay_method: str, pay_order_id: str,
                            way_code: Optional[str] = None) -> Dict[str, Any]:
    """发起支付（POST /api/payment/{wechat|alipay}/create）

    Args:
        pay_method: wechat / alipay
        pay_order_id: 支付订单号
        way_code: 支付方式编码，默认取 CHANNEL_MAP

    Returns:
        支付中台 PaymentResponse（含 qr_code / pay_url / status / err_code）
    """
    channel = CHANNEL_MAP.get(pay_method)
    if not channel:
        raise PaymentServiceError(f"不支持的支付方式：{pay_method}", status_code=400)

    payload = {
        "pay_order_id": pay_order_id,
        "channel_code": channel["channel_code"],
        "way_code": way_code or channel["way_code"],
        "channel_extra": "{}",
    }
    return _post(f"/api/payment/{pay_method}/create", payload)


def query_payment_status(pay_order_id: str) -> Dict[str, Any]:
    """查询支付状态（GET /api/payment/{order_no}/status）

    Returns:
        {"pay_order_id", "status", "amount", "channel_code",
         "channel_order_no", "qr_code"?}
    """
    return _get(f"/api/payment/{pay_order_id}/status")
