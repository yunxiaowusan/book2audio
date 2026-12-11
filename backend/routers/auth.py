"""认证路由

提供登录、注册、Token 刷新、用户信息管理等接口。
用户数据通过 Django 内部 API 操作，不再直接操作数据库。
"""
from fastapi import APIRouter, Depends, HTTPException, status
from starlette.concurrency import run_in_threadpool

from ..auth.schemas import (
    TokenResponse, MessageResponse, UserResponse,
    PhoneSendCodeRequest, PhoneLoginRequest,
    WechatLoginRequest, WechatCallbackRequest,
    EmailSendVerifyRequest, EmailLoginRequest,
    RefreshTokenRequest, UpdateUserRequest, RegisterRequest,
)
from ..auth.jwt import create_token_pair, verify_refresh_token
from ..auth.backends import generate_code, save_verify_code, check_verify_code
from ..auth.dependencies import get_current_user, UserInfo
from ..auth import django_client

router = APIRouter(tags=["认证"])


# ============================================================
# 手机号登录
# ============================================================

@router.post("/auth/phone/send-code", response_model=MessageResponse)
async def send_phone_code(body: PhoneSendCodeRequest):
    """发送短信验证码"""
    code = generate_code(6)
    save_verify_code(body.phone, code)
    print(f"[DEV] 向 {body.phone} 发送验证码: {code}")
    return MessageResponse(message="验证码已发送")


@router.post("/auth/phone/login", response_model=TokenResponse)
async def phone_login(body: PhoneLoginRequest):
    """手机号验证码登录"""
    # 校验验证码
    try:
        check_verify_code(body.phone, body.code)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # 通过 Django API 查找或创建用户（同步 HTTP，放线程池避免阻塞事件循环）
    result = await run_in_threadpool(django_client.find_or_create_by_mobile, body.phone)
    if not result:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="用户创建失败")

    user_id = result.get("user_id")
    return create_token_pair(user_id)


# ============================================================
# 微信登录
# ============================================================

@router.post("/auth/wechat/login", response_model=TokenResponse)
async def wechat_login(body: WechatLoginRequest):
    """微信小程序登录"""
    # TODO: 调用微信 API 获取 openid，然后通过 Django API 查找/创建用户
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="微信登录暂未实现")


@router.post("/auth/wechat/callback", response_model=TokenResponse)
async def wechat_callback(body: WechatCallbackRequest):
    """微信网页 OAuth 回调"""
    # TODO: 调用微信 API 获取用户信息，然后通过 Django API 查找/创建用户
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="微信登录暂未实现")


# ============================================================
# 邮箱登录
# ============================================================

@router.post("/auth/email/send-verify", response_model=MessageResponse)
async def send_email_verify(body: EmailSendVerifyRequest):
    """发送邮箱验证码"""
    code = generate_code(6)
    save_verify_code(body.email, code)
    print(f"[DEV] 向 {body.email} 发送验证码: {code}")
    return MessageResponse(message="验证码已发送")


@router.post("/auth/email/login", response_model=TokenResponse)
async def email_login(body: EmailLoginRequest):
    """邮箱验证码登录"""
    try:
        check_verify_code(body.email, body.code)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    result = await run_in_threadpool(django_client.find_or_create_by_email, body.email)
    if not result:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="用户创建失败")

    user_id = result.get("user_id")
    return create_token_pair(user_id)


# ============================================================
# Token 刷新
# ============================================================

@router.post("/auth/refresh", response_model=TokenResponse)
async def refresh_token(body: RefreshTokenRequest):
    """刷新 Token"""
    user_id = verify_refresh_token(body.refresh_token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh Token 无效或已过期",
        )

    # 通过 Django API 确认用户仍存在且活跃（实时回源，不缓存）
    # profile 接口不过滤 is_active，需显式校验
    user_data = await run_in_threadpool(django_client.get_user_profile, user_id)
    if user_data is None or not user_data.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用",
        )

    return create_token_pair(user_id)


# ============================================================
# 当前用户信息
# ============================================================

@router.get("/auth/me", response_model=UserResponse)
async def get_me(user: UserInfo = Depends(get_current_user)):
    """获取当前用户信息"""
    return UserResponse(**user.to_dict())


@router.put("/auth/me", response_model=UserResponse)
async def update_me(
    body: UpdateUserRequest,
    user: UserInfo = Depends(get_current_user),
):
    """更新当前用户信息"""
    update_data = {}
    if body.nickname is not None:
        update_data["nickname"] = body.nickname
    if body.avatar is not None:
        update_data["avatar"] = body.avatar

    if update_data:
        await run_in_threadpool(
            django_client.update_user_profile, user.id, update_data
        )

    profile = await run_in_threadpool(django_client.get_user_profile, user.id)
    if profile:
        return UserResponse(**profile)
    return UserResponse(**user.to_dict())


# ============================================================
# 用户注册
# ============================================================

@router.post("/auth/register", response_model=TokenResponse)
async def register(body: RegisterRequest):
    """用户注册"""
    result = await run_in_threadpool(
        django_client.register_user,
        username=body.username,
        password=body.password,
        mobile=body.phone,
        email=body.email,
        nickname=body.username,
    )
    if not result:
        raise HTTPException(status_code=400, detail="注册失败，用户名、手机号或邮箱可能已被占用")

    user_id = result.get("user_id")
    token_pair = create_token_pair(user_id)
    return TokenResponse(**token_pair)


# ============================================================
# 退出登录
# ============================================================

@router.post("/auth/logout", response_model=MessageResponse)
async def logout(user: UserInfo = Depends(get_current_user)):
    """退出登录"""
    return MessageResponse(message="已退出登录")
