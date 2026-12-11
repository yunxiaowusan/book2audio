"""用户路由

提供实名认证、余额查询、订单查询、消费记录、余额充值等接口。
用户数据通过 Django 内部 API 获取，不再直接操作数据库。
"""
import io
import random
import re
import string
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import qrcode
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from starlette.concurrency import run_in_threadpool

from ..auth.dependencies import get_current_user, UserInfo
from ..auth import django_client
from ..auth.schemas import (
    BalanceResponse, OrderResponse, OrdersPageResponse, ConsumptionResponse,
    MessageResponse, UserResponse, ProfileUpdateRequest,
    ChangePasswordRequest, RealNameSubmitRequest, RealNameStatusResponse,
    RechargeCreateRequest, RechargeCreateResponse,
    RechargePayRequest, RechargePayResponse,
    RechargeStatusResponse, RechargeNotifyRequest,
)
from ..config import ROOT_DIR, config
from .. import payment_client

router = APIRouter(tags=["用户"])

# 支付码缓存（内存）：发起支付阶段拿到的二维码内容
_qr_cache: Dict[str, str] = {}


# ============================================================
# 头像上传
# ============================================================

_AVATAR_MAX_BYTES = 2 * 1024 * 1024  # 2MB
_AVATAR_EXT_BY_TYPE = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
}
_AVATAR_MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
_AVATAR_FILENAME_RE = re.compile(r"^[0-9a-fA-F-]{8,64}\.(png|jpg|webp)$")


def _avatar_dir() -> Path:
    """头像存储目录：跟随 config.json 的 storage.local_path（默认 data/avatars）"""
    base = Path(config.storage_local_path or "data")
    if not base.is_absolute():
        base = ROOT_DIR / base
    return base / "avatars"


def _looks_like_image(data: bytes, ext: str) -> bool:
    """按文件头校验，避免把其它文件伪装成图片"""
    if ext == "png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == "jpg":
        return data[:3] == b"\xff\xd8\xff"
    if ext == "webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


# ============================================================
# 余额
# ============================================================

@router.get("/user/balance", response_model=BalanceResponse)
async def get_balance(
    user: UserInfo = Depends(get_current_user),
):
    """查询账户余额（单位：元）"""
    return BalanceResponse(balance=user.balance)


# ============================================================
# 订单
# ============================================================

def _to_order_response(o: dict) -> OrderResponse:
    """Django 订单数据 → 响应模型（做类型兜底，避免 ID/金额类型不一致报错）"""
    def _float(value, default=0.0):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _int(value, default=0):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    actual_amount = o.get("actual_amount")
    return OrderResponse(
        id=str(o.get("id", "")),
        order_no=str(o.get("order_no", "")),
        order_type=o.get("order_type"),
        title=o.get("title"),
        amount=_float(o.get("amount")),
        actual_amount=_float(actual_amount) if actual_amount is not None else None,
        status=_int(o.get("status")),
        payment_method=o.get("payment_method"),
        paid_at=o.get("paid_at"),
        description=o.get("description"),
        create_datetime=o.get("create_datetime"),
    )


@router.get("/user/orders", response_model=OrdersPageResponse)
async def get_orders(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    order_type: Optional[str] = Query(
        None, description="订单类型过滤：recharge=充值订单，consumption=消费类订单"
    ),
    user: UserInfo = Depends(get_current_user),
):
    """查询订单列表（分页，服务端按订单类型过滤）"""
    normalized_type = (order_type or "").strip().lower()
    if normalized_type in ("", "all"):
        normalized_type = None
    elif normalized_type not in ("recharge", "consumption"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="order_type 只能是 recharge 或 consumption",
        )

    try:
        data = await run_in_threadpool(
            django_client.get_user_orders_page, user.id, page, page_size, normalized_type
        )
    except django_client.DjangoClientError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"订单查询失败：{e.message}",
        )

    items = [_to_order_response(o) for o in data.get("items", [])]
    return OrdersPageResponse(
        items=items,
        total=int(data.get("total", len(items)) or 0),
        page=int(data.get("page", page) or page),
        page_size=int(data.get("page_size", page_size) or page_size),
    )


# ============================================================
# 消费记录
# ============================================================

@router.get("/user/consumption", response_model=List[ConsumptionResponse])
async def get_consumption(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    user: UserInfo = Depends(get_current_user),
):
    """查询消费记录"""
    records = await run_in_threadpool(django_client.get_user_consumption, user.id)
    start = (page - 1) * page_size
    end = start + page_size
    return [
        ConsumptionResponse(
            id=r.get("id", ""),
            amount=r.get("amount", 0),
            balance_before=r.get("balance_before"),
            balance_after=r.get("balance_after"),
            description=r.get("description"),
            create_datetime=r.get("create_datetime"),
        )
        for r in records[start:end]
    ]


# ============================================================
# 用户资料
# ============================================================

@router.get("/user/profile", response_model=UserResponse)
async def get_profile(
    user: UserInfo = Depends(get_current_user),
):
    """获取用户详细信息"""
    return UserResponse(**user.to_dict())


@router.put("/user/profile", response_model=UserResponse)
async def update_profile(
    body: ProfileUpdateRequest,
    user: UserInfo = Depends(get_current_user),
):
    """更新用户资料"""
    update_data = {}
    if body.nickname is not None:
        update_data["nickname"] = body.nickname
    if body.avatar is not None:
        update_data["avatar"] = body.avatar
    if body.mobile is not None:
        update_data["mobile"] = body.mobile
    if body.email is not None:
        update_data["email"] = body.email

    if update_data:
        success = await run_in_threadpool(
            django_client.update_user_profile, user.id, update_data
        )
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="更新失败，手机号或邮箱可能已被占用",
            )

    # 返回更新后的用户信息
    profile = await run_in_threadpool(django_client.get_user_profile, user.id)
    if profile:
        return UserResponse(**profile)
    return UserResponse(**user.to_dict())


@router.post("/user/avatar", response_model=UserResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    user: UserInfo = Depends(get_current_user),
):
    """上传头像（PNG / JPG / WEBP，≤2MB），返回更新后的用户信息"""
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    ext = _AVATAR_EXT_BY_TYPE.get(content_type)
    if not ext:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="仅支持 PNG / JPG / WEBP 格式的头像",
        )

    data = await file.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="上传的文件为空",
        )
    if len(data) > _AVATAR_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="头像大小不能超过 2MB",
        )
    if not _looks_like_image(data, ext):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件内容不是有效的图片",
        )

    avatar_dir = _avatar_dir()
    avatar_dir.mkdir(parents=True, exist_ok=True)
    try:
        (avatar_dir / f"{user.id}.{ext}").write_bytes(data)
    except OSError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"头像保存失败：{e}",
        )

    # 清理同一用户旧扩展名的头像
    for other_ext in set(_AVATAR_EXT_BY_TYPE.values()):
        if other_ext == ext:
            continue
        stale = avatar_dir / f"{user.id}.{other_ext}"
        if stale.exists():
            try:
                stale.unlink()
            except OSError:
                pass

    # 加时间戳避免浏览器缓存旧头像
    avatar_url = f"/api/avatars/{user.id}.{ext}?v={int(time.time())}"
    updated = await run_in_threadpool(
        django_client.update_user_profile, user.id, {"avatar": avatar_url}
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="头像地址保存失败",
        )
    profile = await run_in_threadpool(django_client.get_user_profile, user.id)
    if profile:
        return UserResponse(**profile)
    return UserResponse(**user.to_dict())


@router.get("/avatars/{filename}")
async def get_avatar(filename: str, user: UserInfo = Depends(get_current_user)):
    """读取头像文件（需要登录；前端用 blob 方式取回后以 objectURL 显示）"""
    if not _AVATAR_FILENAME_RE.fullmatch(filename):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="头像不存在")

    path = _avatar_dir() / filename
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="头像不存在")

    ext = filename.rsplit(".", 1)[-1].lower()
    return FileResponse(str(path), media_type=_AVATAR_MEDIA_TYPES.get(ext, "application/octet-stream"))


@router.post("/user/change-password", response_model=MessageResponse)
async def change_password(
    body: ChangePasswordRequest,
    user: UserInfo = Depends(get_current_user),
):
    """修改密码（原密码由 Django 校验；验证码登录的账号没有密码，会返回 400）"""
    if body.old_password == body.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能与原密码相同",
        )

    try:
        await run_in_threadpool(
            django_client.change_password, user.id, body.old_password, body.new_password
        )
    except django_client.DjangoClientError as e:
        if e.code in (400, 404):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=e.message,
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"密码修改失败：{e.message}",
        )

    return MessageResponse(message="密码修改成功")


@router.post("/user/bind-phone", response_model=MessageResponse)
async def bind_phone(
    body: dict,
    user: UserInfo = Depends(get_current_user),
):
    """绑定手机号"""
    phone = body.get("phone")
    if not phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="手机号不能为空",
        )

    success = await run_in_threadpool(
        django_client.update_user_profile, user.id, {"mobile": phone}
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该手机号已被其他用户绑定",
        )

    return MessageResponse(message="手机号绑定成功")


@router.post("/user/bind-email", response_model=MessageResponse)
async def bind_email(
    body: dict,
    user: UserInfo = Depends(get_current_user),
):
    """绑定邮箱"""
    email = body.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邮箱不能为空",
        )

    success = await run_in_threadpool(
        django_client.update_user_profile, user.id, {"email": email}
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="该邮箱已被其他用户绑定",
        )

    return MessageResponse(message="邮箱绑定成功")


# ============================================================
# 实名认证
# ============================================================

@router.post("/user/real-name/submit", response_model=RealNameStatusResponse)
async def submit_real_name(
    body: RealNameSubmitRequest,
    user: UserInfo = Depends(get_current_user),
):
    """提交实名认证"""
    try:
        await run_in_threadpool(
            django_client.submit_real_name, user.id, body.real_name, body.id_card
        )
    except django_client.DjangoClientError as e:
        if e.code == 409:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="已提交实名认证或审核已通过，请勿重复提交",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"实名认证提交失败：{e.message}",
        )

    # 重新查询，返回完整状态
    try:
        info = await run_in_threadpool(django_client.get_real_name, user.id)
    except django_client.DjangoClientError:
        info = {"exists": True, "status": 0, "real_name": body.real_name}

    return RealNameStatusResponse(
        exists=bool(info.get("exists", True)),
        status=info.get("status"),
        real_name=info.get("real_name") or body.real_name,
        reject_reason=info.get("reject_reason"),
        update_datetime=info.get("update_datetime"),
    )


@router.get("/user/real-name/status", response_model=RealNameStatusResponse)
async def get_real_name_status(
    user: UserInfo = Depends(get_current_user),
):
    """查询实名认证状态"""
    try:
        info = await run_in_threadpool(django_client.get_real_name, user.id)
    except django_client.DjangoClientError as e:
        if e.code == 404:
            return RealNameStatusResponse(exists=False, status=None)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"实名认证状态查询失败：{e.message}",
        )

    return RealNameStatusResponse(
        exists=bool(info.get("exists", info.get("status") is not None)),
        status=info.get("status"),
        real_name=info.get("real_name"),
        reject_reason=info.get("reject_reason"),
        update_datetime=info.get("update_datetime"),
    )


# ============================================================
# 余额充值
# ============================================================

def _generate_mch_order_no(user_id: str) -> str:
    """生成商户订单号

    格式：RC{用户ID前8位}{yyyyMMddHHmmss}{4位随机数}
    """
    uid = (user_id or "")[:8].upper()
    rand = "".join(random.choices(string.digits, k=4))
    return f"RC{uid}{datetime.now().strftime('%Y%m%d%H%M%S')}{rand}"


def _resolve_mch(pay_method: str) -> tuple:
    """解析商户号与应用 ID

    优先取 config.json 的渠道配置；为空且开发模式时使用占位值；
    为空且非开发模式时返回 503。
    """
    if pay_method == "wechat":
        mch_no = config.payment_mch_id
        app_id = config.payment_wechat_app_id
    else:
        mch_no = config.payment_alipay_app_id
        app_id = config.payment_alipay_app_id

    if mch_no and app_id:
        return mch_no, app_id

    if config.payment_dev_mode:
        # 开发模式占位值（仅本地调试，不可用于生产）
        return mch_no or "DEV_MCH", app_id or "DEV_APP"

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="支付渠道未配置",
    )


def _notify_url() -> str:
    """支付中台回调本服务商户通知的地址"""
    base = (config.payment_notify_base_url or "").rstrip("/")
    return f"{base}/api/user/recharge/notify"


async def _ensure_order_owner(user_id: str, order_no: str) -> dict:
    """校验充值订单归属当前用户，返回订单信息

    改为 async：调用方均为 async 路由，同步 HTTP 放线程池执行，
    避免在事件循环里同步等待 Django。
    """
    try:
        order = await run_in_threadpool(django_client.get_recharge_by_order, order_no)
    except django_client.DjangoClientError as e:
        if e.code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="订单不存在",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"订单查询失败：{e.message}",
        )

    owner_id = order.get("user_id")
    if owner_id is None or str(owner_id) != str(user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问该订单",
        )
    return order


def _to_float(value, default: float = 0.0) -> float:
    """金额/余额转 float（兼容字符串）"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@router.post("/user/recharge/create", response_model=RechargeCreateResponse)
async def create_recharge(
    body: RechargeCreateRequest,
    user: UserInfo = Depends(get_current_user),
):
    """创建余额充值订单

    金额单位：元。返回的 order_no 为支付中台的支付订单号，
    后续发起支付、查询状态、二维码均使用该订单号。
    """
    amount = _to_float(body.amount, -1)
    if not (0 < amount <= 10000):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="充值金额必须大于 0 且不超过 10000 元",
        )

    pay_method = (body.pay_method or "").strip().lower()
    if pay_method not in payment_client.CHANNEL_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="支付方式必须是 wechat 或 alipay",
        )

    mch_no, app_id = _resolve_mch(pay_method)
    channel = payment_client.CHANNEL_MAP[pay_method]
    amount_fen = int(round(amount * 100))
    if amount_fen <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="充值金额必须大于 0",
        )

    try:
        order = payment_client.create_order({
            "mch_no": mch_no,
            "app_id": app_id,
            "mch_order_no": _generate_mch_order_no(user.id),
            "channel_code": channel["channel_code"],
            "way_code": channel["way_code"],
            "amount": amount_fen,
            "subject": "余额充值",
            "body": f"余额充值 {amount:.2f} 元",
            "notify_url": _notify_url(),
        })
    except payment_client.PaymentServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    pay_order_id = order.get("pay_order_id")
    if not pay_order_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="支付中台未返回订单号",
        )

    # 建业务单（余额入账由支付成功后回写）
    try:
        await run_in_threadpool(
            django_client.create_recharge_order,
            user.id, pay_order_id, amount_fen, pay_method,
            title="余额充值", description=f"余额充值 {amount:.2f} 元",
        )
    except django_client.DjangoClientError as e:
        if e.code == 409:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="订单已存在，请勿重复提交",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"创建充值订单失败：{e.message}",
        )

    return RechargeCreateResponse(
        order_no=pay_order_id,
        amount=amount,
        pay_method=pay_method,
        status="CREATED",
    )


@router.post("/user/recharge/pay", response_model=RechargePayResponse)
async def pay_recharge(
    body: RechargePayRequest,
    user: UserInfo = Depends(get_current_user),
):
    """发起充值支付（返回二维码内容）"""
    pay_method = (body.pay_method or "").strip().lower()
    if pay_method not in payment_client.CHANNEL_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="支付方式必须是 wechat 或 alipay",
        )

    await _ensure_order_owner(user.id, body.order_no)
    channel = payment_client.CHANNEL_MAP[pay_method]

    try:
        resp = payment_client.create_channel_payment(
            pay_method, body.order_no, channel["way_code"]
        )
    except payment_client.PaymentServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    qr_code = resp.get("qr_code")
    if qr_code:
        _qr_cache[body.order_no] = qr_code

    return RechargePayResponse(
        order_no=body.order_no,
        status=str(resp.get("status") or "INIT").upper(),
        qr_code=qr_code,
        pay_url=resp.get("pay_url"),
        err_code=resp.get("err_code"),
        err_msg=resp.get("err_msg"),
    )


@router.get("/user/recharge/status/{order_no}", response_model=RechargeStatusResponse)
async def get_recharge_status(
    order_no: str,
    user: UserInfo = Depends(get_current_user),
):
    """查询充值订单状态（支付成功后幂等入账）"""
    order = await _ensure_order_owner(user.id, order_no)
    amount = _to_float(order.get("amount"))

    try:
        resp = payment_client.query_payment_status(order_no)
    except payment_client.PaymentServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    status_str = str(resp.get("status") or "CREATED").upper()
    paid = False
    balance = _to_float(user.balance)

    if status_str == "SUCCESS":
        transaction_id = resp.get("channel_order_no") or order_no
        channel_code = resp.get("channel_code") or order.get("pay_method") or ""
        try:
            result = await run_in_threadpool(
                django_client.mark_recharge_paid,
                user.id, order_no, str(transaction_id), str(channel_code)
            )
        except django_client.DjangoClientError as e:
            if e.code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="充值订单不存在",
                )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"充值入账失败：{e.message}",
            )
        # paid 表示本次是否新入账（重复查询为 False）
        paid = bool(result.get("paid"))
        balance = _to_float(result.get("balance"), balance)

    return RechargeStatusResponse(
        order_no=order_no,
        status=status_str,
        amount=amount,
        paid=paid,
        balance=balance,
    )


@router.get("/user/recharge/qr/{order_no}")
async def get_recharge_qr(
    order_no: str,
    user: UserInfo = Depends(get_current_user),
):
    """获取充值支付二维码（PNG 图片）

    前端需用 fetch + Authorization 头取 blob 后再显示，
    <img> 标签无法携带鉴权头。
    """
    await _ensure_order_owner(user.id, order_no)

    qr_text = _qr_cache.get(order_no)
    if not qr_text:
        # 缓存缺失时向支付中台查询一次
        try:
            resp = payment_client.query_payment_status(order_no)
        except payment_client.PaymentServiceError as e:
            raise HTTPException(status_code=e.status_code, detail=e.message)
        qr_text = resp.get("qr_code")
        if qr_text:
            _qr_cache[order_no] = qr_text

    if not qr_text:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="支付码不可用，请重新发起支付",
        )

    img = qrcode.make(qr_text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


@router.post("/user/recharge/notify")
async def recharge_notify(
    body: RechargeNotifyRequest,
    x_notify_key: Optional[str] = Header(None, alias="X-Notify-Key"),
):
    """支付中台商户回调（无 JWT 鉴权）

    ⚠️ 安全提示：config.json 的 payment.notify_key 为空时本接口直接放行，
    仅允许用于本地开发；生产环境必须配置非空密钥并通过反向代理限制来源。
    """
    expected_key = config.payment_notify_key
    if expected_key:
        if not x_notify_key or x_notify_key != expected_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="回调密钥校验失败",
            )
    else:
        print("[WARNING] payment.notify_key 未配置，已放行支付回调（开发模式），"
              "生产环境必须在 config.json 配置非空密钥")

    if (body.status or "").upper() != "SUCCESS":
        return {"code": 0, "message": "ok"}

    pay_order_id = body.pay_order_id
    if not pay_order_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="回调缺少支付订单号",
        )

    try:
        order = await run_in_threadpool(django_client.get_recharge_by_order, pay_order_id)
    except django_client.DjangoClientError as e:
        if e.code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="充值订单不存在",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"订单查询失败：{e.message}",
        )

    user_id = order.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="充值订单缺少用户信息",
        )

    try:
        await run_in_threadpool(
            django_client.mark_recharge_paid,
            str(user_id),
            pay_order_id,
            str(body.channel_order_no or pay_order_id),
            str(body.channel_code or order.get("pay_method") or ""),
        )
    except django_client.DjangoClientError as e:
        if e.code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="充值订单不存在",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"充值入账失败：{e.message}",
        )

    return {"code": 0, "message": "ok"}
