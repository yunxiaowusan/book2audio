"""认证相关 Pydantic 请求/响应模型

所有接口的输入验证和输出格式定义。
字段名与 Django 模型保持一致。
"""
import re
from datetime import datetime
from typing import Optional, List, Union

from pydantic import BaseModel, Field, field_validator


# ============================================================
# 通用
# ============================================================

class TokenResponse(BaseModel):
    """Token 响应"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # 秒


class MessageResponse(BaseModel):
    """通用消息响应"""
    message: str


class UserResponse(BaseModel):
    """用户信息响应"""
    id: str
    username: Optional[str] = None
    nickname: str
    avatar: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None
    balance: float = 0
    gender: Optional[int] = 2
    identity: Optional[int] = 2
    is_delete: bool = False
    create_datetime: Optional[str] = None
    last_login: Optional[str] = None


# ============================================================
# 手机号登录
# ============================================================

class PhoneSendCodeRequest(BaseModel):
    """发送短信验证码"""
    phone: str = Field(..., description="手机号", min_length=11, max_length=11)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not re.match(r"^1[3-9]\d{9}$", value):
            raise ValueError("手机号格式不正确")
        return value


class PhoneLoginRequest(BaseModel):
    """手机号验证码登录"""
    phone: str = Field(..., min_length=11, max_length=11)
    code: str = Field(..., min_length=4, max_length=6, description="验证码")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not re.match(r"^1[3-9]\d{9}$", value):
            raise ValueError("手机号格式不正确")
        return value

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("验证码必须为纯数字")
        return value


# ============================================================
# 微信登录
# ============================================================

class WechatLoginRequest(BaseModel):
    """微信登录（小程序 / 公众号 code 换取 openid）"""
    code: str = Field(..., description="微信授权 code")


class WechatCallbackRequest(BaseModel):
    """微信 OAuth 回调"""
    code: str = Field(..., description="微信授权 code")
    state: Optional[str] = Field(None, description="OAuth state 参数")


# ============================================================
# 邮箱登录
# ============================================================

class EmailSendVerifyRequest(BaseModel):
    """发送邮箱验证"""
    email: str = Field(..., description="邮箱地址")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", value):
            raise ValueError("邮箱格式不正确")
        return value.lower()


class EmailLoginRequest(BaseModel):
    """邮箱验证码登录"""
    email: str = Field(...)
    code: str = Field(..., min_length=4, max_length=6, description="验证码")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", value):
            raise ValueError("邮箱格式不正确")
        return value.lower()

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("验证码必须为纯数字")
        return value


# ============================================================
# Token 刷新
# ============================================================

class RefreshTokenRequest(BaseModel):
    """刷新 Token"""
    refresh_token: str


# ============================================================
# 用户注册
# ============================================================

class RegisterRequest(BaseModel):
    """用户注册"""
    username: str = Field(..., min_length=3, max_length=20, description="用户名")
    password: str = Field(..., min_length=6, max_length=20, description="密码")
    phone: Optional[str] = Field(None, description="手机号（可选）")
    email: Optional[str] = Field(None, description="邮箱（可选）")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        if value and not re.match(r"^1[3-9]\d{9}$", value):
            raise ValueError("手机号格式不正确")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: Optional[str]) -> Optional[str]:
        if value and not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", value):
            raise ValueError("邮箱格式不正确")
        return value.lower() if value else value


# ============================================================
# 用户信息更新
# ============================================================

class UpdateUserRequest(BaseModel):
    """更新用户信息"""
    nickname: Optional[str] = Field(None, min_length=1, max_length=100)
    avatar: Optional[str] = Field(None, max_length=200)


class ProfileUpdateRequest(BaseModel):
    """更新用户详细资料"""
    nickname: Optional[str] = Field(None, min_length=1, max_length=100, description="昵称")
    avatar: Optional[str] = Field(None, max_length=200, description="头像 URL")
    mobile: Optional[str] = Field(None, description="手机号")
    email: Optional[str] = Field(None, description="邮箱")

    @field_validator("mobile")
    @classmethod
    def validate_mobile(cls, value: Optional[str]) -> Optional[str]:
        if value and not re.match(r"^1[3-9]\d{9}$", value):
            raise ValueError("手机号格式不正确")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: Optional[str]) -> Optional[str]:
        if value and not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", value):
            raise ValueError("邮箱格式不正确")
        return value.lower() if value else value


class ChangePasswordRequest(BaseModel):
    """修改密码"""
    old_password: str = Field(..., min_length=6, max_length=20, description="原密码")
    new_password: str = Field(..., min_length=6, max_length=20, description="新密码")


# ============================================================
# 实名认证
# ============================================================

class RealNameSubmitRequest(BaseModel):
    """提交实名认证"""
    real_name: str = Field(..., min_length=2, max_length=32, description="真实姓名")
    id_card: str = Field(..., min_length=15, max_length=18, description="身份证号码")

    @field_validator("id_card")
    @classmethod
    def validate_id_card(cls, value: str) -> str:
        """校验身份证号格式（18 位或 15 位）"""
        value = value.strip()
        if not re.match(r"^\d{15}$|^\d{17}[\dXx]$", value):
            raise ValueError("身份证号码格式不正确")
        return value.upper()


class RealNameStatusResponse(BaseModel):
    """实名认证状态

    exists: 是否已提交过实名认证（未提交时为 False）
    status: 0=待审核, 1=已通过, 2=已拒绝（未提交时为 None）
    """
    exists: bool = False
    status: Optional[int] = None
    real_name: Optional[str] = None
    reject_reason: Optional[str] = None
    update_datetime: Optional[str] = None


# ============================================================
# 充值支付
# ============================================================

class RechargeCreateRequest(BaseModel):
    """创建充值订单请求

    金额单位为元；范围与支付方式在路由层校验（返回 400）。
    """
    amount: float = Field(..., description="充值金额（元）")
    pay_method: str = Field(..., description="支付方式：wechat/alipay")


class RechargeCreateResponse(BaseModel):
    """创建充值订单响应"""
    order_no: str
    amount: float
    pay_method: str
    status: str = "CREATED"


class RechargePayRequest(BaseModel):
    """发起支付请求

    支付方式在路由层校验（返回 400）。
    """
    order_no: str = Field(..., min_length=1, description="充值订单号")
    pay_method: str = Field(..., description="支付方式：wechat/alipay")


class RechargePayResponse(BaseModel):
    """发起支付响应（字段与支付中台 PaymentResponse 对齐）"""
    order_no: str
    status: str
    qr_code: Optional[str] = None
    pay_url: Optional[str] = None
    err_code: Optional[str] = None
    err_msg: Optional[str] = None


class RechargeStatusResponse(BaseModel):
    """充值订单状态响应

    paid: 本次查询是否新完成入账（重复查询为 False）
    balance: 入账后的最新余额（元）
    """
    order_no: str
    status: str
    amount: float = 0
    paid: bool = False
    balance: float = 0


class RechargeNotifyRequest(BaseModel):
    """支付中台商户回调通知体"""
    pay_order_id: Optional[str] = None
    mch_order_no: Optional[str] = None
    mch_no: Optional[str] = None
    app_id: Optional[str] = None
    amount: Optional[Union[int, float, str]] = None
    channel_code: Optional[str] = None
    status: str = ""
    channel_order_no: Optional[str] = None


# ============================================================
# 余额与订单
# ============================================================

class BalanceResponse(BaseModel):
    """余额查询"""
    balance: float  # 单位：元


class OrderResponse(BaseModel):
    """订单信息"""
    id: str
    order_no: str
    order_type: Optional[str] = None
    title: Optional[str] = None
    amount: float
    actual_amount: Optional[float] = None
    status: int
    payment_method: Optional[str] = None
    paid_at: Optional[str] = None
    description: Optional[str] = None
    create_datetime: Optional[str] = None


class OrdersPageResponse(BaseModel):
    """订单列表分页响应"""
    items: List[OrderResponse] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20


class ConsumptionResponse(BaseModel):
    """消费记录"""
    id: str
    amount: float
    balance_before: Optional[float] = None
    balance_after: Optional[float] = None
    description: Optional[str] = None
    create_datetime: Optional[str] = None
