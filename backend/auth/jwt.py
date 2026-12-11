"""JWT 工具模块

负责创建、验证、刷新 JWT Token。
使用 python-jose 库实现，支持 HS256 算法。
密钥和过期时间从 config.json 的 auth 段读取。
"""
import time
from typing import Optional

from jose import JWTError, jwt

from ..config import config

# ============================================================
# 配置：从 config.json 的 auth 段读取
# ============================================================

# 密钥：config.json auth.jwt_secret > 环境变量 AUTH_SECRET_KEY > 持久化文件 > 随机生成
import os as _os
from pathlib import Path as _Path

# 持久化密钥文件路径（项目根目录/data/.jwt_secret）
_JWT_SECRET_FILE = _Path(__file__).parent.parent.parent / "data" / ".jwt_secret"

SECRET_KEY: str = config.jwt_secret
if not SECRET_KEY:
    SECRET_KEY = _os.environ.get("AUTH_SECRET_KEY", "")
if not SECRET_KEY:
    # 尝试从持久化文件读取
    if _JWT_SECRET_FILE.exists():
        try:
            SECRET_KEY = _JWT_SECRET_FILE.read_text(encoding="utf-8").strip()
        except Exception:
            pass
if not SECRET_KEY:
    # 生成随机密钥并持久化，避免重启后 Token 全部失效
    SECRET_KEY = _os.urandom(32).hex()
    try:
        _JWT_SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        _JWT_SECRET_FILE.write_text(SECRET_KEY, encoding="utf-8")
    except Exception:
        pass
    print("[WARNING] auth.jwt_secret 未配置，已生成持久化密钥到 data/.jwt_secret")

ALGORITHM = config.jwt_algorithm

# Access Token 有效期：从 config.json auth.access_token_expire_days 读取
ACCESS_TOKEN_EXPIRE_SECONDS = config.access_token_expire_days * 24 * 60 * 60
# Refresh Token 有效期：Access Token 的 2 倍
REFRESH_TOKEN_EXPIRE_SECONDS = ACCESS_TOKEN_EXPIRE_SECONDS * 2


def create_access_token(user_id: str, extra: Optional[dict] = None) -> str:
    """创建 Access Token

    Args:
        user_id: 用户 ID
        extra: 额外声明（可选）

    Returns:
        编码后的 JWT 字符串
    """
    now = int(time.time())
    payload = {
        "sub": user_id,
        "type": "access",
        "iat": now,
        "exp": now + ACCESS_TOKEN_EXPIRE_SECONDS,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    """创建 Refresh Token

    Args:
        user_id: 用户 ID

    Returns:
        编码后的 JWT 字符串
    """
    now = int(time.time())
    payload = {
        "sub": user_id,
        "type": "refresh",
        "iat": now,
        "exp": now + REFRESH_TOKEN_EXPIRE_SECONDS,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_token_pair(user_id: str) -> dict:
    """同时创建 Access + Refresh Token 对

    Args:
        user_id: 用户 ID

    Returns:
        包含 access_token、refresh_token、expires_in 的字典
    """
    return {
        "access_token": create_access_token(user_id),
        "refresh_token": create_refresh_token(user_id),
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_SECONDS,
    }


def decode_token(token: str, expected_type: str = "access") -> dict:
    """解码并验证 Token

    Args:
        token: JWT 字符串
        expected_type: 期望的 token 类型（access / refresh）

    Returns:
        解码后的 payload 字典

    Raises:
        JWTError: Token 无效或过期
    """
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

    token_type = payload.get("type")
    if token_type != expected_type:
        raise JWTError(f"Token 类型不匹配：期望 {expected_type}，实际 {token_type}")

    return payload


def verify_access_token(token: str) -> Optional[str]:
    """验证 Access Token 并返回用户 ID

    Args:
        token: JWT 字符串

    Returns:
        用户 ID，无效时返回 None
    """
    try:
        payload = decode_token(token, expected_type="access")
        return payload.get("sub")
    except JWTError:
        return None


def verify_refresh_token(token: str) -> Optional[str]:
    """验证 Refresh Token 并返回用户 ID

    Args:
        token: JWT 字符串

    Returns:
        用户 ID，无效时返回 None
    """
    try:
        payload = decode_token(token, expected_type="refresh")
        return payload.get("sub")
    except JWTError:
        return None
