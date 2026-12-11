"""认证相关数据模型

使用 MySQL + SQLAlchemy 存储用户、第三方绑定、验证码、实名认证等数据。
数据库配置从 config.json 读取，与 Django 后台共享同一数据库。
"""
import datetime
import json
import os
import uuid

from sqlalchemy import (
    Column, String, Boolean, DateTime, Float, Numeric, Text, Integer,
    ForeignKey, create_engine, Index
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()

# 从 config 实例读取数据库配置（统一入口，避免重复解析 config.json）
from ..config import config as _app_config

_db_host = _app_config.db_host
_db_port = _app_config.db_port
_db_user = _app_config.db_user or 'root'
_db_password = _app_config.db_password
_db_name = _app_config.db_name

# 数据库连接：优先 MySQL，回退到 Django 共享的 SQLite
_project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
_django_sqlite_path = os.path.join(_project_root, 'data', 'admin.db')
DATABASE_URL = f"sqlite:///{_django_sqlite_path}"

try:
    import pymysql
    # 构建 MySQL 连接 URL
    if _db_password:
        _mysql_url = f"mysql+pymysql://{_db_user}:{_db_password}@{_db_host}:{_db_port}/{_db_name}?charset=utf8mb4"
    else:
        _mysql_url = f"mysql+pymysql://{_db_user}@{_db_host}:{_db_port}/{_db_name}?charset=utf8mb4"
    # 测试连接
    _test_engine = create_engine(_mysql_url, echo=False)
    with _test_engine.connect() as _conn:
        pass
    DATABASE_URL = _mysql_url
    print(f"[AUTH] 使用 MySQL 数据库: {_db_host}:{_db_port}/{_db_name}")
except Exception as _e:
    # 回退到 Django 后台的 SQLite（共享数据库）
    os.makedirs(os.path.dirname(_django_sqlite_path), exist_ok=True)
    print(f"[AUTH] MySQL 连接失败，使用 Django 共享 SQLite: {_django_sqlite_path}")

_engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def _generate_uuid() -> str:
    """生成不带横线的短 UUID"""
    return uuid.uuid4().hex


def _utcnow() -> datetime.datetime:
    """返回当前 UTC 时间"""
    return datetime.datetime.now(datetime.timezone.utc)


class User(Base):
    """用户表

    与 Django users_user 表结构保持完全一致。
    """
    __tablename__ = "users_user"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    # 基本信息
    username = Column(String(50), unique=True, nullable=True, index=True)
    nickname = Column(String(100), nullable=False, default="")
    avatar = Column(String(200), nullable=True)
    mobile = Column(String(30), unique=True, nullable=True, index=True)
    email = Column(String(254), unique=True, nullable=True, index=True)
    password = Column(String(128), nullable=True)

    # 余额系统（单位：元，与 Django DecimalField 保持一致）
    balance = Column(Numeric(10, 2), nullable=False, default=0)

    # 性别: 0=女, 1=男, 2=未知
    gender = Column(Integer, nullable=True, default=2)
    # 身份标识: 0=超级管理员, 1=系统管理员, 2=普通用户
    identity = Column(Integer, nullable=True, default=2)
    # 逻辑删除
    is_delete = Column(Boolean, nullable=False, default=False)

    # 时间戳（与 Django 字段名保持一致）
    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)
    last_login = Column(DateTime, nullable=True)

    # Django AbstractUser 必需字段
    first_name = Column(String(150), nullable=False, default="")
    last_name = Column(String(150), nullable=False, default="")
    is_staff = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    is_superuser = Column(Boolean, nullable=False, default=False)
    date_joined = Column(DateTime, nullable=False, default=_utcnow)

    # CoreModel 字段
    creator_id = Column(String(32), nullable=True)

    # 关系
    social_auths = relationship("SocialAuth", back_populates="user", cascade="all, delete-orphan")
    real_name = relationship("RealNameVerification", uselist=False, back_populates="user",
                             cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        """转换为可序列化的字典"""
        return {
            "id": self.id,
            "username": self.username,
            "nickname": self.nickname,
            "avatar": self.avatar,
            "mobile": self.mobile,
            "email": self.email,
            "balance": self.balance,
            "gender": self.gender,
            "identity": self.identity,
            "is_delete": self.is_delete,
            "is_active": self.is_active,
            "create_datetime": self.create_datetime.isoformat() if self.create_datetime else None,
            "last_login": self.last_login.isoformat() if self.last_login else None,
        }


class SocialAuth(Base):
    """第三方登录绑定表

    与 Django users_social_auth 表结构保持一致。
    """
    __tablename__ = "users_social_auth"
    __table_args__ = (
        Index("ix_social_provider_open_id", "provider", "open_id", unique=True),
    )

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    user_id = Column(String(32), ForeignKey("users_user.id", ondelete="CASCADE"), nullable=False)
    provider = Column(String(32), nullable=False)  # wechat_gzh / wechat_xcx / qq
    open_id = Column(String(128), nullable=False)  # 第三方平台的唯一标识
    union_id = Column(String(128), nullable=True)  # UnionID

    # 额外数据（JSON 格式）
    extra_data = Column(Text, nullable=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="social_auths")


class VerifyCode(Base):
    """短信/邮箱验证码表

    与 Django users_verify_code 表结构保持一致。
    """
    __tablename__ = "users_verify_code"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    target = Column(String(64), nullable=False, index=True)  # 手机号或邮箱
    code = Column(String(16), nullable=False)
    code_type = Column(String(8), nullable=False, default="sms")  # sms / email
    is_used = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime, nullable=False)
    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)


class RealNameVerification(Base):
    """实名认证表

    与 Django users_real_name_verification 表结构保持一致。
    """
    __tablename__ = "users_real_name_verification"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    user_id = Column(String(32), ForeignKey("users_user.id", ondelete="CASCADE"), nullable=False)

    real_name = Column(String(32), nullable=False)
    id_card = Column(String(18), nullable=False)
    id_card_front = Column(String(255), nullable=True)  # 身份证正面照
    id_card_back = Column(String(255), nullable=True)   # 身份证反面照

    # 认证状态: 0=待审核, 1=已通过, 2=已拒绝
    status = Column(Integer, nullable=False, default=0)
    reject_reason = Column(String(255), nullable=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="real_name")


class Order(Base):
    """订单表

    与 Django orders_order 表结构保持一致。
    """
    __tablename__ = "orders_order"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    order_no = Column(String(64), unique=True, nullable=False, index=True)
    user_id = Column(String(32), ForeignKey("users_user.id", ondelete="CASCADE"), nullable=False, index=True)

    # 订单类型: tts_synthesis / voice_clone / subscription
    order_type = Column(String(32), nullable=True)
    title = Column(String(200), nullable=True)
    description = Column(Text, nullable=True)

    # 金额（单位：元，与 Django DecimalField 保持一致）
    amount = Column(Numeric(10, 2), nullable=False)
    actual_amount = Column(Numeric(10, 2), nullable=True)

    # 状态: 0=待支付, 1=已支付, 2=已取消, 3=已退款, 4=已完成
    status = Column(Integer, nullable=False, default=0)

    # 支付方式: balance / wechat / alipay
    payment_method = Column(String(16), nullable=True)
    paid_at = Column(DateTime, nullable=True)

    # 关联小说（可选）
    novel_id = Column(String(32), nullable=True)
    chapter_range = Column(String(100), nullable=True)

    # 扩展数据
    extra_data = Column(Text, nullable=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="orders")


class ConsumptionRecord(Base):
    """消费记录表

    与 Django orders_consumption_record 表结构保持一致。
    """
    __tablename__ = "orders_consumption_record"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    user_id = Column(String(32), ForeignKey("users_user.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(String(32), ForeignKey("orders_order.id", ondelete="SET NULL"), nullable=True)

    # 消费金额（单位：元）
    amount = Column(Numeric(10, 2), nullable=False)
    balance_before = Column(Numeric(10, 2), nullable=True)  # 消费前余额
    balance_after = Column(Numeric(10, 2), nullable=True)   # 消费后余额

    description = Column(String(255), nullable=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)


def init_db():
    """初始化数据库，创建所有表"""
    Base.metadata.create_all(_engine)


def get_db():
    """获取数据库会话（FastAPI 依赖注入用）"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
