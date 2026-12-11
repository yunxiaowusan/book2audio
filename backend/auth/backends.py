"""认证后端模块

参考 social-core 的 Backend 模式，实现微信、手机号、邮箱三种认证后端。
每个后端负责与对应平台交互、获取用户标识、查找或创建本地用户。
"""
import json
import random
import string
import time
from abc import ABC, abstractmethod
from typing import Optional

import requests as http_requests
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from ..config import config
from .models import User, SocialAuth, _utcnow

# 密码加密上下文（bcrypt）
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ============================================================
# 验证码存储（Redis 优先，内存字典回退）
# ============================================================
#
# 背景：原实现只用模块级内存字典，多进程 / 多实例部署下，
#      「发码」与「登录」若落到不同实例，就会误报「请先获取验证码」。
#      现在改为：Redis 可用 -> 写 Redis；Redis 不可用 -> 回退进程内字典。
#
# 设计要点：
#   * Redis 用已安装的 redis 包（同步客户端），连接参数取自
#     backend/config.py 的 config.redis_host / redis_port /
#     config.redis_password / config.redis_db（password 为空串时传 None）。
#   * key 形如 auth:verify_code:{target}，value 为
#     {"code": ..., "expires_at": ..., "attempts": ...} 的 JSON，TTL = expire_seconds。
#   * 同步 Redis 调用发生在 async 路由里，会带来亚毫秒级阻塞
#     （本机回环 <1ms），换来的是不用改函数签名、也不引入异步客户端依赖；
#     验证码校验本身是低频操作，这个取舍可以接受。
#   * Redis 不可用时绝不抛异常，一律回退内存字典，保证登录流程不中断。

# 内存回退存储: { target: {"code": "123456", "expires_at": 1234567890, "attempts": 0} }
_verify_code_store: dict = {}

# Redis key 前缀
_VERIFY_CODE_KEY_PREFIX = "auth:verify_code:"

# 模块级惰性单例客户端（第一次真正使用时才建立连接）
_redis_client = None
_redis_unavailable = False

try:  # pragma: no cover - 依赖缺失时退化为纯内存模式
    import redis as redis_lib
except Exception:  # pragma: no cover
    redis_lib = None


def _get_redis_client():
    """获取 Redis 客户端（模块级惰性单例）。

    首次调用时建立连接并 ping；失败则标记为不可用并返回 None，
    之后所有验证码读写都回退到内存字典。
    """
    global _redis_client, _redis_unavailable

    if _redis_client is not None:
        return _redis_client
    if _redis_unavailable or redis_lib is None:
        return None

    try:
        client = redis_lib.Redis(
            host=config.redis_host,
            port=config.redis_port,
            # password 为空串时必须传 None，否则 redis-py 会带着空密码去认证
            password=(config.redis_password or None),
            db=config.redis_db,
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        client.ping()
    except Exception as e:
        _redis_unavailable = True
        print(f"[AUTH] Redis 不可用，验证码回退到内存存储: {e}")
        return None

    _redis_client = client
    return _redis_client


def _disable_redis(reason: str) -> None:
    """标记 Redis 不可用（连接失败或运行期异常），之后回退内存字典"""
    global _redis_client, _redis_unavailable
    if _redis_unavailable:
        return
    _redis_unavailable = True
    _redis_client = None
    print(f"[AUTH] Redis 异常，验证码回退到内存存储: {reason}")


def _handle_redis_error(exc: Exception) -> None:
    """处理 Redis 运行期异常。

    任何异常都永久标记 Redis 不可用并回退内存字典：这样「已读出记录、但写回失败」
    之类的中间态不会让尝试次数在 Redis 与内存之间分叉。绝不向上抛异常，
    保证登录流程不中断。
    """
    _disable_redis(str(exc))


def _redis_key(target: str) -> str:
    """验证码在 Redis 中的 key"""
    return f"{_VERIFY_CODE_KEY_PREFIX}{target}"


def _record_get(target: str) -> Optional[dict]:
    """读取验证码记录（Redis 优先，失败回退内存）"""
    client = _get_redis_client()
    if client is not None:
        try:
            raw = client.get(_redis_key(target))
        except Exception as e:
            _handle_redis_error(e)
            return _verify_code_store.get(target)
        if raw is None:
            return None
        try:
            record = json.loads(raw)
        except (TypeError, ValueError):
            return None
        if not isinstance(record, dict):
            return None
        record.setdefault("attempts", 0)
        record.setdefault("expires_at", 0)
        return record
    return _verify_code_store.get(target)


def _record_save(target: str, record: dict, expire_seconds: int) -> None:
    """写入验证码记录（Redis 优先，失败回退内存）"""
    client = _get_redis_client()
    if client is not None:
        try:
            # TTL 至少 1 秒：expire_seconds 非正时记录仍会被 expires_at 判定为已过期
            ttl = max(1, int(expire_seconds))
            client.set(
                _redis_key(target),
                json.dumps(record, ensure_ascii=False),
                ex=ttl,
            )
            return
        except Exception as e:
            _handle_redis_error(e)
    _verify_code_store[target] = record


def _record_update(target: str, record: dict) -> None:
    """更新已存在的验证码记录（保留原有过期时间）"""
    client = _get_redis_client()
    if client is not None:
        try:
            key = _redis_key(target)
            ttl = client.ttl(key)
            if ttl == -2:  # key 已过期消失，无需回写
                return
            # 用「剩余 TTL」重写而不是 SET ... KEEPTTL：
            # KEEPTTL 需要 Redis >= 6.0，本机 redis-server 5.0 不支持
            ttl = ttl if ttl > 0 else 1
            client.set(key, json.dumps(record, ensure_ascii=False), ex=ttl)
            return
        except Exception as e:
            _handle_redis_error(e)
    _verify_code_store[target] = record


def _record_delete(target: str) -> None:
    """删除验证码记录（Redis 与内存都清）"""
    client = _get_redis_client()
    if client is not None:
        try:
            client.delete(_redis_key(target))
        except Exception as e:
            _handle_redis_error(e)
    _verify_code_store.pop(target, None)


def generate_code(length: int = 6) -> str:
    """生成随机数字验证码"""
    return "".join(random.choices(string.digits, k=length))


def save_verify_code(target: str, code: str, expire_seconds: int = 300) -> None:
    """保存验证码（Redis 优先，Redis 不可用时回退内存字典）

    Args:
        target: 手机号或邮箱
        code: 验证码
        expire_seconds: 过期时间（秒），默认 5 分钟
    """
    _record_save(
        target,
        {
            "code": code,
            "expires_at": time.time() + expire_seconds,
            "attempts": 0,
        },
        expire_seconds,
    )


def check_verify_code(target: str, code: str, max_attempts: int = 5) -> bool:
    """校验验证码（Redis 优先，Redis 不可用时回退内存字典）

    Args:
        target: 手机号或邮箱
        code: 用户提交的验证码
        max_attempts: 最大尝试次数

    Returns:
        校验是否通过

    Raises:
        ValueError: 验证码错误、过期或尝试次数超限
    """
    # 开发模式下允许使用固定验证码 '123456'
    # 开关来自 config.json 的 auth.dev_mode（环境变量 DEV_MODE 优先级最高）
    if config.auth_dev_mode and code == '123456':
        # 清除验证码记录
        _record_delete(target)
        return True

    record = _record_get(target)
    if record is None:
        raise ValueError("请先获取验证码")

    if time.time() > record["expires_at"]:
        _record_delete(target)
        raise ValueError("验证码已过期，请重新获取")

    if record["attempts"] >= max_attempts:
        _record_delete(target)
        raise ValueError("验证码尝试次数过多，请重新获取")

    record["attempts"] += 1

    if record["code"] != code:
        # 回写尝试次数（保留原有过期时间）
        _record_update(target, record)
        raise ValueError("验证码错误")

    # 验证通过，删除验证码
    _record_delete(target)
    return True


# ============================================================
# 认证后端基类
# ============================================================

class BaseBackend(ABC):
    """认证后端基类

    参考 social-core 的 BaseAuth，每个后端实现 authenticate 方法。
    """

    name: str = ""

    @abstractmethod
    def authenticate(self, db: Session, **kwargs) -> User:
        """执行认证，返回用户对象

        Args:
            db: 数据库会话
            **kwargs: 认证参数

        Returns:
            认证成功后的 User 对象
        """
        raise NotImplementedError

    @staticmethod
    def _get_or_create_social_user(
        db: Session,
        provider: str,
        open_id: str,
        nickname: Optional[str] = None,
        avatar: Optional[str] = None,
        extra_data: Optional[dict] = None,
    ) -> User:
        """通过第三方平台标识查找或创建用户

        参考 social-core 的 authenticate + pipeline 模式：
        1. 查找已绑定的 SocialAuth 记录
        2. 若不存在则创建新用户并绑定
        3. 更新用户头像等信息

        Args:
            db: 数据库会话
            provider: 平台标识（wechat_gzh / wechat_xcx）
            open_id: 第三方平台用户唯一标识（openid）
            nickname: 昵称（可选）
            avatar: 头像（可选）
            extra_data: 额外数据（可选）

        Returns:
            User 对象
        """
        social = db.query(SocialAuth).filter(
            SocialAuth.provider == provider,
            SocialAuth.open_id == open_id,
        ).first()

        if social:
            # 已绑定，更新信息并返回
            user = social.user
            user.last_login = _utcnow()
            if nickname and user.nickname.startswith("用户"):
                user.nickname = nickname
            if avatar:
                user.avatar = avatar
            if extra_data:
                social.extra_data = json.dumps(extra_data, ensure_ascii=False)
            db.commit()
            db.refresh(user)
            return user

        # 创建新用户
        user = User(
            nickname=nickname or "用户",
            avatar=avatar,
            last_login=_utcnow(),
        )
        db.add(user)
        db.flush()  # 获取 user.id

        social = SocialAuth(
            user_id=user.id,
            provider=provider,
            open_id=open_id,
            extra_data=json.dumps(extra_data or {}, ensure_ascii=False),
        )
        db.add(social)
        db.commit()
        db.refresh(user)
        return user


# ============================================================
# 微信认证后端
# ============================================================

class WechatBackend(BaseBackend):
    """微信 OAuth 认证后端

    支持微信开放平台（网页扫码）和微信小程序两种场景。
    参考 social-core 的 WeixinOAuth2 实现。
    """

    name = "wechat"

    # 微信开放平台配置（网页扫码登录）
    WEB_AUTH_URL = "https://open.weixin.qq.com/connect/qrconnect"
    WEB_TOKEN_URL = "https://api.weixin.qq.com/sns/oauth2/access_token"
    WEB_USERINFO_URL = "https://api.weixin.qq.com/sns/userinfo"

    # 微信小程序配置
    MINIAPP_CODE_URL = "https://api.weixin.qq.com/sns/jscode2session"

    def authenticate(
        self,
        db: Session,
        code: str,
        is_miniapp: bool = False,
        appid: Optional[str] = None,
        secret: Optional[str] = None,
        **kwargs,
    ) -> User:
        """微信认证

        Args:
            db: 数据库会话
            code: 微信授权 code
            is_miniapp: 是否为小程序登录
            appid: 微信 AppID（可选，默认从环境变量读取）
            secret: 微信 AppSecret（可选，默认从环境变量读取）

        Returns:
            认证成功后的 User 对象

        Raises:
            ValueError: 认证失败
        """
        import os

        if is_miniapp:
            return self._authenticate_miniapp(db, code, appid, secret)
        return self._authenticate_web(db, code, appid, secret)

    def _authenticate_web(
        self, db: Session, code: str,
        appid: Optional[str], secret: Optional[str],
    ) -> User:
        """微信网页 OAuth 认证流程

        1. 用 code 换取 access_token + openid
        2. 用 access_token 拉取用户信息
        3. 查找或创建本地用户
        """
        import os
        appid = appid or os.environ.get("WECHAT_WEB_APPID", "")
        secret = secret or os.environ.get("WECHAT_WEB_SECRET", "")

        if not appid or not secret:
            raise ValueError("微信网页登录未配置 AppID/AppSecret，请设置环境变量 WECHAT_WEB_APPID / WECHAT_WEB_SECRET")

        # Step 1: code 换 token
        token_resp = http_requests.get(
            self.WEB_TOKEN_URL,
            params={
                "appid": appid,
                "secret": secret,
                "code": code,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        token_data = token_resp.json()

        if "errcode" in token_data and token_data["errcode"] != 0:
            raise ValueError(f"微信授权失败: {token_data.get('errmsg', '未知错误')}")

        access_token = token_data.get("access_token")
        openid = token_data.get("openid")

        if not access_token or not openid:
            raise ValueError("微信授权失败: 无法获取 access_token 或 openid")

        # Step 2: 获取用户信息
        nickname = None
        avatar = None
        try:
            userinfo_resp = http_requests.get(
                self.WEB_USERINFO_URL,
                params={
                    "access_token": access_token,
                    "openid": openid,
                    "lang": "zh_CN",
                },
                timeout=10,
            )
            userinfo = userinfo_resp.json()
            if "errcode" not in userinfo or userinfo.get("errcode") == 0:
                nickname = userinfo.get("nickname")
                avatar = userinfo.get("headimgurl")
                # 处理微信的编码问题
                if nickname:
                    try:
                        nickname = nickname.encode("raw_unicode_escape").decode("utf-8")
                    except (UnicodeDecodeError, UnicodeEncodeError):
                        pass
        except Exception:
            # 拉取用户信息失败不影响登录
            pass

        extra = {
            "access_token": access_token,
            "refresh_token": token_data.get("refresh_token"),
            "scope": token_data.get("scope"),
            "unionid": token_data.get("unionid"),
        }

        return self._get_or_create_social_user(
            db,
            provider="wechat_gzh",
            open_id=openid,
            nickname=nickname,
            avatar=avatar,
            extra_data=extra,
        )

    def _authenticate_miniapp(
        self, db: Session, code: str,
        appid: Optional[str], secret: Optional[str],
    ) -> User:
        """微信小程序登录

        1. 用 code 换取 openid / unionid
        2. 查找或创建本地用户
        """
        import os
        appid = appid or os.environ.get("WECHAT_MINIAPP_APPID", "")
        secret = secret or os.environ.get("WECHAT_MINIAPP_SECRET", "")

        if not appid or not secret:
            raise ValueError("微信小程序登录未配置 AppID/AppSecret，请设置环境变量 WECHAT_MINIAPP_APPID / WECHAT_MINIAPP_SECRET")

        resp = http_requests.get(
            self.MINIAPP_CODE_URL,
            params={
                "appid": appid,
                "secret": secret,
                "js_code": code,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        data = resp.json()

        if "errcode" in data and data["errcode"] != 0:
            raise ValueError(f"微信小程序登录失败: {data.get('errmsg', '未知错误')}")

        openid = data.get("openid")
        if not openid:
            raise ValueError("微信小程序登录失败: 无法获取 openid")

        extra = {
            "session_key": data.get("session_key"),
            "unionid": data.get("unionid"),
        }

        return self._get_or_create_social_user(
            db,
            provider="wechat_xcx",
            open_id=openid,
            extra_data=extra,
        )


# ============================================================
# 手机号认证后端
# ============================================================

class PhoneBackend(BaseBackend):
    """手机号 + 验证码认证后端"""

    name = "phone"

    def authenticate(self, db: Session, phone: str, code: str, **kwargs) -> User:
        """手机号验证码认证

        Args:
            db: 数据库会话
            phone: 手机号
            code: 验证码

        Returns:
            认证成功后的 User 对象

        Raises:
            ValueError: 验证码错误或过期
        """
        # 校验验证码
        check_verify_code(phone, code)

        # 查找已有用户
        user = db.query(User).filter(User.mobile == phone).first()

        if user:
            user.last_login = _utcnow()
            db.commit()
            db.refresh(user)
            return user

        # 创建新用户（手机号登录不需要密码，设置一个随机密码）
        import secrets
        random_password = secrets.token_urlsafe(32)
        hashed_password = pwd_context.hash(random_password)

        user = User(
            username=f"user_{phone}",  # 使用手机号作为用户名
            nickname=f"用户{phone[-4:]}",
            mobile=phone,
            email=f"{phone}@temp.com",  # 临时邮箱
            password=hashed_password,
            last_login=_utcnow(),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


# ============================================================
# 邮箱认证后端
# ============================================================

class EmailBackend(BaseBackend):
    """邮箱 + 验证码认证后端"""

    name = "email"

    def authenticate(self, db: Session, email: str, code: str, **kwargs) -> User:
        """邮箱验证码认证

        Args:
            db: 数据库会话
            email: 邮箱
            code: 验证码

        Returns:
            认证成功后的 User 对象

        Raises:
            ValueError: 验证码错误或过期
        """
        # 校验验证码
        check_verify_code(email, code)

        # 查找已有用户
        user = db.query(User).filter(User.email == email).first()

        if user:
            user.last_login = _utcnow()
            db.commit()
            db.refresh(user)
            return user

        # 创建新用户
        user = User(
            nickname=email.split("@")[0],
            email=email,
            last_login=_utcnow(),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


# ============================================================
# 工具函数
# ============================================================

def hash_password(password: str) -> str:
    """对密码进行 bcrypt 哈希"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """校验密码"""
    return pwd_context.verify(plain_password, hashed_password)
