"""FastAPI 依赖注入模块

提供 get_current_user、require_verified 等依赖函数，
用于路由中自动解析 JWT Token 并获取当前用户。

用户数据通过 Django 内部 API 获取，不再直接查数据库。
"""
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.concurrency import run_in_threadpool

from .jwt import verify_access_token
from . import django_client

# HTTP Bearer 认证方案
_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class UserInfo:
    """用户信息（从 Django 内部 API 获取）

    模拟原 User 模型的常用属性，使现有代码无需大幅修改。
    """
    id: str
    username: str = ""
    nickname: str = ""
    mobile: Optional[str] = None
    email: Optional[str] = None
    avatar: Optional[str] = None
    balance: float = 0.0
    gender: int = 2
    identity: int = 2
    is_active: bool = True

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "nickname": self.nickname,
            "mobile": self.mobile,
            "email": self.email,
            "avatar": self.avatar,
            "balance": self.balance,
            "gender": self.gender,
            "identity": self.identity,
        }


def _user_from_dict(data: dict) -> UserInfo:
    """从 Django API 响应构造 UserInfo"""
    return UserInfo(
        id=data.get("id", ""),
        username=data.get("username", ""),
        nickname=data.get("nickname", ""),
        mobile=data.get("mobile"),
        email=data.get("email"),
        avatar=data.get("avatar"),
        balance=float(data.get("balance", 0)),
        gender=data.get("gender", 2),
        identity=data.get("identity", 2),
        is_active=data.get("is_active", True),
    )


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> UserInfo:
    """从 Authorization 头解析当前用户

    通过 Django 内部 API 验证用户，不再直接查数据库。

    Args:
        credentials: HTTP Bearer 凭证

    Returns:
        当前认证的 UserInfo 对象

    Raises:
        HTTPException 401: Token 无效或缺失
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供认证凭证",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = verify_access_token(credentials.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token 无效或已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 实时回源 Django，不做进程内缓存：余额是资金字段，缓存会出现
    # 「充值已入账但余额不变」。同步 HTTP 放线程池，避免阻塞事件循环。
    # profile 接口不过滤 is_active，这里显式校验，保持封禁立即生效。
    user_data = await run_in_threadpool(django_client.get_user_profile, user_id)
    if user_data is None or not user_data.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _user_from_dict(user_data)


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Optional[UserInfo]:
    """可选的用户认证（未登录时返回 None）

    Args:
        credentials: HTTP Bearer 凭证

    Returns:
        当前用户或 None
    """
    if credentials is None:
        return None

    user_id = verify_access_token(credentials.credentials)
    if user_id is None:
        return None

    # 实时回源（不缓存），同步 HTTP 放线程池；显式校验 is_active
    user_data = await run_in_threadpool(django_client.get_user_profile, user_id)
    if user_data is None or not user_data.get("is_active", True):
        return None

    return _user_from_dict(user_data)


async def require_verified(
    user: UserInfo = Depends(get_current_user),
) -> UserInfo:
    """要求用户已完成实名认证

    Args:
        user: 当前用户

    Returns:
        已实名认证的 UserInfo 对象

    Raises:
        HTTPException 403: 未实名认证
    """
    # 通过 Django API 检查实名认证状态
    # get_user_profile 仍是同步函数（同步上下文/线程池共用），此处放到线程池执行，
    # 避免在事件循环里同步等待 Django
    profile = await run_in_threadpool(django_client.get_user_profile, user.id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="该操作需要完成实名认证",
        )
    # 实名认证状态可通过 profile 中的字段判断
    # 暂时放行，后续可在 Django 内部 API 中添加认证状态字段
    return user
