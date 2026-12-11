"""Django 内部 API 客户端

FastAPI 后端通过此模块调用 Django 内部 API，获取用户/订单数据。
实现数据所有权分离：用户数据归 Django 管理，FastAPI 只读。
"""
import json
from pathlib import Path
from typing import Optional

import httpx

# Django 内部 API 基础 URL
_DJANGO_INTERNAL_URL = "http://localhost:8000/internal/user"

# 内部 API 密钥
_internal_api_key: Optional[str] = None


class DjangoClientError(Exception):
    """Django 内部 API 业务错误

    内部 API 统一使用信封格式 {"code": 200, "data": {...}}；
    业务失败时 code 为 4xx（如 404 订单不存在、409 重复提交），
    data 中携带 error 说明。路由层据此映射 HTTP 状态码。
    """

    def __init__(self, code: int, message: str):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message


def _get_internal_key() -> str:
    """获取内部 API 密钥"""
    global _internal_api_key
    if _internal_api_key is not None:
        return _internal_api_key

    # 从 config.json 读取
    config_path = Path(__file__).parent.parent.parent / "config.json"
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                keys = config.get("internal_api_keys", [])
                if keys:
                    _internal_api_key = keys[0]
                    return _internal_api_key
        except (json.JSONDecodeError, IOError):
            pass

    # 从文件读取
    key_file = Path(__file__).parent.parent.parent / "data" / ".internal_api_key"
    if key_file.exists():
        _internal_api_key = key_file.read_text().strip()
        return _internal_api_key

    _internal_api_key = ""
    return _internal_api_key


def _headers() -> dict:
    key = _get_internal_key()
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-Internal-Key"] = key
    return headers


def _request(method: str, url: str, payload: Optional[dict] = None,
              params: Optional[dict] = None) -> dict:
    """调用 Django 内部 API 并解析信封

    Args:
        method: HTTP 方法
        url: 完整 URL
        payload: JSON 请求体
        params: 查询参数

    Returns:
        信封中的 data 字段

    Raises:
        DjangoClientError: 业务失败（code != 200）或响应格式异常
    """
    kwargs = {"headers": _headers(), "timeout": 5.0}
    if payload is not None:
        kwargs["json"] = payload
    if params is not None:
        kwargs["params"] = params

    resp = httpx.request(method, url, **kwargs)

    try:
        envelope = resp.json()
    except Exception:
        raise DjangoClientError(resp.status_code, f"内部 API 返回非 JSON 响应（HTTP {resp.status_code}）")

    if not isinstance(envelope, dict):
        raise DjangoClientError(resp.status_code, "内部 API 返回格式异常")

    code = envelope.get("code")
    if code == 200:
        return envelope.get("data") or {}

    data = envelope.get("data") or {}
    message = data.get("error") if isinstance(data, dict) else str(data)
    raise DjangoClientError(
        code if isinstance(code, int) else resp.status_code,
        message or "内部 API 调用失败",
    )


def get_user_profile(user_id: str) -> Optional[dict]:
    """获取用户完整资料（实时回源，不缓存）

    注意：Django 侧此接口只过滤 is_delete=False，**不过滤 is_active**；
    鉴权场景的调用方必须显式校验返回的 is_active 字段，
    否则被封禁用户仍能通过鉴权。

    Returns:
        用户信息 dict；用户不存在或调用失败时返回 None
    """
    try:
        resp = httpx.get(
            f"{_DJANGO_INTERNAL_URL}/{user_id}/profile/",
            headers=_headers(),
            timeout=5.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("code") == 200:
                return data.get("data")
        return None
    except Exception:
        return None


def update_user_profile(user_id: str, update_data: dict) -> bool:
    """更新用户资料"""
    try:
        resp = httpx.put(
            f"{_DJANGO_INTERNAL_URL}/{user_id}/profile/",
            json=update_data,
            headers=_headers(),
            timeout=5.0,
        )
        return resp.status_code == 200
    except Exception:
        return False


def find_or_create_by_mobile(mobile: str, username: str = None, nickname: str = None) -> Optional[dict]:
    """按手机号查找或创建用户"""
    try:
        payload = {"mobile": mobile}
        if username:
            payload["username"] = username
        if nickname:
            payload["nickname"] = nickname
        resp = httpx.post(
            f"{_DJANGO_INTERNAL_URL}/by-mobile/",
            json=payload,
            headers=_headers(),
            timeout=5.0,
        )
        if resp.status_code == 200:
            return resp.json().get("data")
        return None
    except Exception:
        return None


def find_or_create_by_email(email: str, username: str = None, nickname: str = None) -> Optional[dict]:
    """按邮箱查找或创建用户"""
    try:
        payload = {"email": email}
        if username:
            payload["username"] = username
        if nickname:
            payload["nickname"] = nickname
        resp = httpx.post(
            f"{_DJANGO_INTERNAL_URL}/by-email/",
            json=payload,
            headers=_headers(),
            timeout=5.0,
        )
        if resp.status_code == 200:
            return resp.json().get("data")
        return None
    except Exception:
        return None


def find_or_create_by_social(provider: str, uid: str, **kwargs) -> Optional[dict]:
    """按社交账号查找或创建用户"""
    try:
        payload = {"provider": provider, "uid": uid, **kwargs}
        resp = httpx.post(
            f"{_DJANGO_INTERNAL_URL}/by-social/",
            json=payload,
            headers=_headers(),
            timeout=5.0,
        )
        if resp.status_code == 200:
            return resp.json().get("data")
        return None
    except Exception:
        return None


def register_user(username: str, password: str, **kwargs) -> Optional[dict]:
    """注册新用户"""
    try:
        payload = {"username": username, "password": password, **kwargs}
        resp = httpx.post(
            f"{_DJANGO_INTERNAL_URL}/register/",
            json=payload,
            headers=_headers(),
            timeout=5.0,
        )
        if resp.status_code == 200:
            return resp.json().get("data")
        return None
    except Exception:
        return None


def get_user_orders(user_id: str) -> list:
    """获取用户订单列表

    兼容两种内部返回：分页信封 data.items 与旧版裸数组 data。
    """
    try:
        resp = httpx.get(
            f"{_DJANGO_INTERNAL_URL}/{user_id}/orders/",
            headers=_headers(),
            timeout=5.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("code") == 200:
                payload = data.get("data", [])
                if isinstance(payload, dict):
                    return payload.get("items", [])
                return payload or []
        return []
    except Exception:
        return []


def get_user_orders_page(user_id: str, page: int = 1, page_size: int = 20,
                         order_type: Optional[str] = None) -> dict:
    """分页获取用户订单

    Args:
        order_type: 订单类型过滤（recharge=充值 / consumption=消费），None 表示不过滤

    Returns:
        {"items": [...], "total": n, "page": p, "page_size": s}
    """
    params = {"page": page, "page_size": page_size}
    if order_type:
        params["order_type"] = order_type
    data = _request(
        "GET",
        f"{_DJANGO_INTERNAL_URL}/{user_id}/orders/",
        params=params,
    )

    if isinstance(data, list):
        # 兼容旧版返回裸数组的内部接口
        start = (page - 1) * page_size
        return {
            "items": data[start:start + page_size],
            "total": len(data),
            "page": page,
            "page_size": page_size,
        }

    data.setdefault("items", [])
    data.setdefault("total", len(data["items"]))
    data.setdefault("page", page)
    data.setdefault("page_size", page_size)
    return data


# ============================================================
# 充值（余额充值）
# ============================================================

def create_recharge_order(user_id: str, order_no: str, amount_fen: int, pay_method: str,
                         title: str = "余额充值", description: str = "") -> dict:
    """创建充值业务单

    Args:
        user_id: 用户 ID
        order_no: 支付订单号（支付中台生成）
        amount_fen: 充值金额（分）
        pay_method: 支付方式（wechat/alipay）
        title: 订单标题
        description: 订单描述

    Returns:
        {"order_id", "order_no", "amount", "status"}
    """
    payload = {
        "order_no": order_no,
        "amount_fen": amount_fen,
        "pay_method": pay_method,
        "title": title,
        "description": description,
    }
    return _request("POST", f"{_DJANGO_INTERNAL_URL}/{user_id}/recharge/create/", payload)


def mark_recharge_paid(user_id: str, order_no: str, transaction_id: str,
                       channel_code: str) -> dict:
    """标记充值订单已支付（幂等入账）

    重复调用不会重复加钱，返回 paid=False、already=True。

    Returns:
        {"paid": bool, "already": bool, "balance": "110.00", "order_status": 1}
    """
    payload = {
        "order_no": order_no,
        "transaction_id": transaction_id,
        "channel_code": channel_code,
    }
    return _request("POST", f"{_DJANGO_INTERNAL_URL}/{user_id}/recharge/paid/", payload)


def get_recharge_by_order(order_no: str) -> dict:
    """按订单号查询充值单

    Returns:
        {"order_no", "user_id", "amount", "status", "pay_method"}

    Raises:
        DjangoClientError: 订单不存在（code 404）
    """
    return _request("GET", f"{_DJANGO_INTERNAL_URL}/recharge/by-order/{order_no}/")


# ============================================================
# 实名认证
# ============================================================

def get_real_name(user_id: str) -> dict:
    """查询实名认证状态

    Returns:
        {"exists": bool, "status", "real_name", "reject_reason", "update_datetime"}
    """
    return _request("GET", f"{_DJANGO_INTERNAL_URL}/{user_id}/real-name/")


def submit_real_name(user_id: str, real_name: str, id_card: str) -> dict:
    """提交实名认证

    Raises:
        DjangoClientError: 已有待审核/已通过记录（code 409）
    """
    payload = {"real_name": real_name, "id_card": id_card}
    return _request("POST", f"{_DJANGO_INTERNAL_URL}/{user_id}/real-name/", payload)


def change_password(user_id: str, old_password: str, new_password: str) -> dict:
    """修改密码（原密码由 Django 校验）

    Raises:
        DjangoClientError: 原密码错误 / 账号未设置密码（code 400）、用户不存在（404）
    """
    payload = {"old_password": old_password, "new_password": new_password}
    return _request("POST", f"{_DJANGO_INTERNAL_URL}/{user_id}/change-password/", payload)


def get_user_consumption(user_id: str) -> list:
    """获取用户消费记录"""
    try:
        resp = httpx.get(
            f"{_DJANGO_INTERNAL_URL}/{user_id}/consumption/",
            headers=_headers(),
            timeout=5.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("code") == 200:
                return data.get("data", [])
        return []
    except Exception:
        return []
