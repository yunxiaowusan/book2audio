"""配置管理模块

从上层 config.json 读取支付相关配置，支持环境变量覆盖。
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class WechatPayConfig(BaseModel):
    """微信支付配置"""
    app_id: str = Field(default="", description="公众号/小程序 AppID")
    mch_id: str = Field(default="", description="商户号")
    api_key: str = Field(default="", description="APIv2 密钥")
    api_v3_key: str = Field(default="", description="APIv3 密钥")
    serial_no: str = Field(default="", description="证书序列号")
    private_key_path: str = Field(default="", description="商户私钥文件路径")
    cert_path: str = Field(default="", description="商户证书文件路径")
    platform_cert_path: str = Field(default="", description="平台证书文件路径")
    notify_url: str = Field(default="", description="回调通知地址")
    api_version: str = Field(default="v3", description="API 版本（v2/v3）")


class AlipayConfig(BaseModel):
    """支付宝配置"""
    app_id: str = Field(default="", description="应用 ID")
    private_key: str = Field(default="", description="应用私钥")
    alipay_public_key: str = Field(default="", description="支付宝公钥")
    notify_url: str = Field(default="", description="异步通知地址")
    return_url: str = Field(default="", description="同步跳转地址")
    sign_type: str = Field(default="RSA2", description="签名类型")
    gateway_url: str = Field(
        default="https://openapi.alipay.com/gateway.do",
        description="网关地址"
    )
    sandbox: bool = Field(default=False, description="是否沙箱环境")


class PaymentConfig(BaseModel):
    """支付中台配置"""
    host: str = Field(default="0.0.0.0", description="服务监听地址")
    port: int = Field(default=8002, description="服务端口")
    debug: bool = Field(default=False, description="调试模式")
    base_url: str = Field(default="http://localhost:8002", description="服务基础 URL")
    dev_mode: bool = Field(default=False, description="开发模式（真实密钥为空时注册 MOCK 渠道，禁止生产启用）")
    notify_key: str = Field(default="", description="商户回调通知密钥（为空时开发模式放行）")
    api_keys: List[str] = Field(default_factory=list, description="调用方 API Key 白名单（为空放行）")
    notify_base_url: str = Field(default="", description="商户通知地址前缀")
    mock_pay_delay_seconds: float = Field(default=0, description="Mock 渠道支付延迟秒数（0 表示不延迟，查单立即成功）")
    wechat: WechatPayConfig = Field(default_factory=WechatPayConfig, description="微信支付配置")
    alipay: AlipayConfig = Field(default_factory=AlipayConfig, description="支付宝配置")


def load_config(config_path: Optional[str] = None) -> PaymentConfig:
    """加载配置文件

    优先级：环境变量 > config_path > 上层 config.json > 默认值

    读取上层 config.json 中的 payment 配置段，并转换为 PaymentConfig 所需格式。
    支持微信支付和支付宝的完整配置字段。

    Args:
        config_path: 配置文件路径，默认从上层目录查找

    Returns:
        支付配置对象
    """
    config_data: Dict = {}

    # 确定配置文件路径
    if config_path is None:
        parent_dir = Path(__file__).parent.parent
        config_path = parent_dir / "config.json"

    # 读取配置文件
    config_file = Path(config_path)
    if config_file.exists():
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                full_config = json.load(f)
                # 读取 payment 配置段（config.json 中的键名）
                raw_payment = full_config.get("payment", {})

                # 转换微信支付配置字段名
                raw_wechat = raw_payment.get("wechat", {})
                wechat_config = {
                    "app_id": raw_wechat.get("app_id", ""),
                    "mch_id": raw_wechat.get("mch_id", ""),
                    "api_key": raw_wechat.get("api_key", ""),
                    "api_v3_key": raw_wechat.get("api_v3_key", ""),
                    "serial_no": raw_wechat.get("serial_no", ""),
                    "private_key_path": raw_wechat.get("key_path", ""),
                    "cert_path": raw_wechat.get("cert_path", ""),
                    "platform_cert_path": raw_wechat.get("platform_cert_path", ""),
                    "notify_url": raw_wechat.get("notify_url", ""),
                    "api_version": raw_wechat.get("api_version", "v3"),
                }

                # 转换支付宝配置字段名
                raw_alipay = raw_payment.get("alipay", {})
                alipay_config = {
                    "app_id": raw_alipay.get("app_id", ""),
                    "private_key": raw_alipay.get("private_key", ""),
                    "alipay_public_key": raw_alipay.get("public_key", ""),
                    "notify_url": raw_alipay.get("notify_url", ""),
                    "return_url": raw_alipay.get("return_url", ""),
                    "sign_type": raw_alipay.get("sign_type", "RSA2"),
                    "gateway_url": raw_alipay.get(
                        "gateway_url", "https://openapi.alipay.com/gateway.do"
                    ),
                    "sandbox": raw_alipay.get("sandbox", False),
                }

                # 使用 server 配置段填充服务端口
                server_config = full_config.get("server", {})
                payment_port = server_config.get("payment_port", 8002)

                config_data = {
                    "port": payment_port,
                    "host": raw_payment.get("host", "0.0.0.0"),
                    "debug": raw_payment.get("debug", False),
                    "base_url": raw_payment.get("base_url", f"http://localhost:{payment_port}"),
                    "dev_mode": raw_payment.get("dev_mode", False),
                    "notify_key": raw_payment.get("notify_key", ""),
                    "api_keys": raw_payment.get("api_keys", []),
                    "notify_base_url": raw_payment.get("notify_base_url", ""),
                    "mock_pay_delay_seconds": raw_payment.get("mock_pay_delay_seconds", 0),
                    "wechat": wechat_config,
                    "alipay": alipay_config,
                }
        except (json.JSONDecodeError, IOError) as e:
            print(f"警告：读取配置文件失败: {e}")

    # 环境变量覆盖（优先级最高）
    env_mapping = {
        "PAYMENT_HOST": ("host", str),
        "PAYMENT_PORT": ("port", int),
        "PAYMENT_DEBUG": ("debug", bool),
        "PAYMENT_BASE_URL": ("base_url", str),
        "PAYMENT_DEV_MODE": ("dev_mode", bool),
        "PAYMENT_NOTIFY_KEY": ("notify_key", str),
        "PAYMENT_NOTIFY_BASE_URL": ("notify_base_url", str),
        "PAYMENT_MOCK_PAY_DELAY_SECONDS": ("mock_pay_delay_seconds", float),
        # 微信支付
        "WECHAT_APP_ID": ("wechat.app_id", str),
        "WECHAT_MCH_ID": ("wechat.mch_id", str),
        "WECHAT_API_KEY": ("wechat.api_key", str),
        "WECHAT_API_V3_KEY": ("wechat.api_v3_key", str),
        "WECHAT_SERIAL_NO": ("wechat.serial_no", str),
        "WECHAT_PRIVATE_KEY_PATH": ("wechat.private_key_path", str),
        "WECHAT_CERT_PATH": ("wechat.cert_path", str),
        "WECHAT_PLATFORM_CERT_PATH": ("wechat.platform_cert_path", str),
        "WECHAT_NOTIFY_URL": ("wechat.notify_url", str),
        # 支付宝
        "ALIPAY_APP_ID": ("alipay.app_id", str),
        "ALIPAY_PRIVATE_KEY": ("alipay.private_key", str),
        "ALIPAY_PUBLIC_KEY": ("alipay.alipay_public_key", str),
        "ALIPAY_NOTIFY_URL": ("alipay.notify_url", str),
        "ALIPAY_RETURN_URL": ("alipay.return_url", str),
        "ALIPAY_SANDBOX": ("alipay.sandbox", bool),
    }

    for env_key, (config_key, config_type) in env_mapping.items():
        env_value = os.environ.get(env_key)
        if env_value is not None:
            # 处理嵌套键
            keys = config_key.split(".")
            target = config_data
            for key in keys[:-1]:
                target = target.setdefault(key, {})

            # 类型转换
            if config_type == bool:
                target[keys[-1]] = env_value.lower() in ("true", "1", "yes")
            elif config_type == int:
                try:
                    target[keys[-1]] = int(env_value)
                except ValueError:
                    pass
            elif config_type == float:
                try:
                    target[keys[-1]] = float(env_value)
                except ValueError:
                    pass
            else:
                target[keys[-1]] = env_value

    return PaymentConfig(**config_data)


# 全局配置实例
_config: Optional[PaymentConfig] = None


def get_config() -> PaymentConfig:
    """获取全局配置实例

    Returns:
        支付配置对象
    """
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reload_config(config_path: Optional[str] = None) -> PaymentConfig:
    """重新加载配置

    Args:
        config_path: 配置文件路径

    Returns:
        支付配置对象
    """
    global _config
    _config = load_config(config_path)
    return _config
