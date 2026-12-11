"""配置管理模块

从 config.json 读取所有配置，将嵌套结构展平为扁平键供各模块使用。
环境变量优先级最高，可覆盖 config.json 中的值。
"""
import os
import sys
import json
from pathlib import Path

# 项目根目录（兼容 PyInstaller 打包）
# ROOT_DIR: 可读写的运行目录（exe所在目录或项目根目录）
# BUNDLE_DIR: PyInstaller 打包资源目录（仅 frozen 模式，只读）
if getattr(sys, 'frozen', False):
    ROOT_DIR = Path(sys.executable).parent
    BUNDLE_DIR = Path(sys._MEIPASS)
else:
    ROOT_DIR = Path(__file__).parent.parent
    BUNDLE_DIR = ROOT_DIR

# 默认配置（扁平结构，作为 fallback）
DEFAULT_CONFIG = {
    # 服务端口
    "api_port": 8001,
    "admin_port": 8000,
    "payment_port": 8002,
    "user_frontend_port": 15200,
    "admin_frontend_port": 15201,
    "host": "0.0.0.0",
    # LLM 模型参数
    "api_key": "",
    "base_url": "https://api.minimaxi.com/anthropic",
    "llm_model": "MiniMax-M2.7-highspeed",
    "max_tokens": 100000,
    "thinking_budget_tokens": 60000,
    "reasoning_effort": "high",
    "llm_context_window": 1000000,
    "llm_timeout": 300,
    "temperature": 1.0,
    # TTS 参数
    "tts_engine": "voxcpm",
    "tts_model": "voxcpm2",
    "tts_enabled": True,
    "audio_format": "mp3",
    "sample_rate": 48000,
    "bitrate": 128000,
    "cuda_device": "cuda",
    "tts_concurrency": 3,
    # 业务参数
    "chapter_pattern": r"^第[零一二三四五六七八九十百千万\d]+章",
    "test_chapters": 20,
    "max_text_per_tts": 9000,
    "batch_size": 5,
    # 认证参数
    "jwt_secret": "",
    "jwt_algorithm": "HS256",
    "access_token_expire_days": 7,
    "auth_dev_mode": False,
    # 数据库
    "db_host": "127.0.0.1",
    "db_port": 3306,
    "db_user": "root",
    "db_password": "",
    "db_name": "novel_tts",
    "db_charset": "utf8mb4",
    # Redis
    "redis_host": "127.0.0.1",
    "redis_port": 6379,
    "redis_password": "",
    "redis_db": 0,
    # 支付中台
    "payment_base_url": "",
    "payment_notify_base_url": "http://127.0.0.1:8001",
    "payment_notify_key": "",
    "payment_dev_mode": False,
    "payment_mch_id": "",
    "payment_wechat_app_id": "",
    "payment_alipay_app_id": "",
    # CORS
    "cors_origins": [
        "http://localhost:15200", "http://localhost:15201",
        "http://127.0.0.1:15200", "http://127.0.0.1:15201",
    ],
}


class Config:
    """配置管理类

    从 config.json 读取嵌套结构，展平到内部扁平字典。
    环境变量优先级最高，可覆盖 config.json 的值。
    """

    def __init__(self):
        self._config = DEFAULT_CONFIG.copy()
        self._load_config()
        self._load_env_vars()

    def _load_config(self):
        """从 config.json 加载配置，展平嵌套结构"""
        config_path = ROOT_DIR / "config.json"
        if not config_path.exists():
            config_path = BUNDLE_DIR / "config.json"
        if not config_path.exists():
            return

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except json.JSONDecodeError as e:
            print(f"[ERROR] 配置文件 JSON 解析错误: {e}，使用默认配置")
            return
        except Exception as e:
            print(f"[ERROR] 加载配置文件失败: {e}，使用默认配置")
            return

        # ── 展平 server 段 ──
        server = raw.get("server", {})
        if isinstance(server, dict):
            self._set_if("api_port", server.get("api_port"))
            self._set_if("admin_port", server.get("admin_port"))
            self._set_if("payment_port", server.get("payment_port"))
            self._set_if("user_frontend_port", server.get("user_frontend_port"))
            self._set_if("admin_frontend_port", server.get("admin_frontend_port"))
            self._set_if("host", server.get("host"))

        # ── 展平 llm 段 ──
        llm = raw.get("llm", {})
        if isinstance(llm, dict):
            self._set_if("api_key", llm.get("api_key"))
            self._set_if("base_url", llm.get("base_url"))
            self._set_if("llm_model", llm.get("model"))
            self._set_if("max_tokens", llm.get("max_tokens"))
            self._set_if("thinking_budget_tokens", llm.get("thinking_budget_tokens"))
            self._set_if("reasoning_effort", llm.get("reasoning_effort"))
            self._set_if("llm_context_window", llm.get("context_window"))
            self._set_if("llm_timeout", llm.get("timeout"))
            self._set_if("temperature", llm.get("temperature"))

        # ── 展平 tts 段 ──
        tts = raw.get("tts", {})
        if isinstance(tts, dict):
            self._set_if("tts_engine", tts.get("engine"))
            self._set_if("tts_model", tts.get("model"))
            self._set_if("tts_enabled", tts.get("enabled"))
            self._set_if("audio_format", tts.get("audio_format"))
            self._set_if("sample_rate", tts.get("sample_rate"))
            self._set_if("bitrate", tts.get("bitrate"))
            self._set_if("cuda_device", tts.get("cuda_device"))
            self._set_if("tts_concurrency", tts.get("concurrency"))

        # ── 展平 auth 段 ──
        auth = raw.get("auth", {})
        if isinstance(auth, dict):
            self._set_if("jwt_secret", auth.get("jwt_secret"))
            self._set_if("jwt_algorithm", auth.get("jwt_algorithm"))
            self._set_if("access_token_expire_days", auth.get("access_token_expire_days"))
            # 验证码开发模式（bool，需显式判空后转换，不能走 _set_if）
            if auth.get("dev_mode") is not None:
                self._config["auth_dev_mode"] = bool(auth.get("dev_mode"))

        # ── 展平 database 段 ──
        db = raw.get("database", {})
        if isinstance(db, dict):
            self._set_if("db_host", db.get("host"))
            self._set_if("db_port", db.get("port"))
            self._set_if("db_user", db.get("user"))
            self._set_if("db_password", db.get("password"))
            self._set_if("db_name", db.get("database"))
            self._set_if("db_charset", db.get("charset"))

        # ── 展平 redis 段 ──
        redis_cfg = raw.get("redis", {})
        if isinstance(redis_cfg, dict):
            self._set_if("redis_host", redis_cfg.get("host"))
            self._set_if("redis_port", redis_cfg.get("port"))
            self._set_if("redis_password", redis_cfg.get("password"))
            self._set_if("redis_db", redis_cfg.get("db"))

        # ── 展平 payment 段 ──
        payment = raw.get("payment", {})
        if isinstance(payment, dict):
            self._config["payment"] = payment
            self._set_if("payment_notify_key", payment.get("notify_key"))
            self._set_if("payment_notify_base_url", payment.get("notify_base_url"))
            if payment.get("dev_mode") is not None:
                self._config["payment_dev_mode"] = bool(payment.get("dev_mode"))
            # 渠道商户参数
            wechat_pay = payment.get("wechat") or {}
            alipay_pay = payment.get("alipay") or {}
            self._set_if("payment_mch_id", wechat_pay.get("mch_id"))
            self._set_if("payment_wechat_app_id", wechat_pay.get("app_id"))
            self._set_if("payment_alipay_app_id", alipay_pay.get("app_id"))
            # 支付中台基础地址：payment.base_url 优先，否则按 server.payment_port 推导
            self._config["payment_base_url"] = payment.get("base_url") or \
                f"http://127.0.0.1:{self._config.get('payment_port', 8002)}"

        # ── 展平 storage 段 ──
        storage = raw.get("storage", {})
        if isinstance(storage, dict):
            self._set_if("storage_local_path", storage.get("local_path"))

        # ── 根级键直接合并 ──
        for key in ("chapter_pattern", "test_chapters", "cors_origins"):
            if key in raw:
                self._config[key] = raw[key]

    @staticmethod
    def _not_empty(value) -> bool:
        """判断值是否非空（空字符串、None 视为空）"""
        if value is None:
            return False
        if isinstance(value, str) and value.strip() == "":
            return False
        return True

    def _set_if(self, key: str, value):
        """仅当值非空时才覆盖"""
        if self._not_empty(value):
            self._config[key] = value

    def _load_env_vars(self):
        """从环境变量加载配置（优先级最高，覆盖 config.json）"""
        # API 密钥：环境变量 > config.json
        env_key = os.environ.get("MINIMAX_API_KEY", "")
        if env_key:
            self._config["api_key"] = env_key

        # JWT 密钥：环境变量 > config.json
        env_jwt = os.environ.get("AUTH_SECRET_KEY", "")
        if env_jwt:
            self._config["jwt_secret"] = env_jwt

        # 验证码开发模式：环境变量 DEV_MODE > config.json
        env_dev_mode = os.environ.get("DEV_MODE", "")
        if env_dev_mode:
            self._config["auth_dev_mode"] = env_dev_mode.lower() in ("true", "1", "yes")

        # 支付中台配置：环境变量 > config.json
        env_payment_base = os.environ.get("PAYMENT_BASE_URL", "")
        if env_payment_base:
            self._config["payment_base_url"] = env_payment_base

        env_notify_base = os.environ.get("PAYMENT_NOTIFY_BASE_URL", "")
        if env_notify_base:
            self._config["payment_notify_base_url"] = env_notify_base

        env_notify_key = os.environ.get("PAYMENT_NOTIFY_KEY", "")
        if env_notify_key:
            self._config["payment_notify_key"] = env_notify_key

        # 开发环境警告
        if not self._config.get("api_key"):
            print("[WARNING] 未设置 MINIMAX_API_KEY 环境变量或 config.json 中的 llm.api_key，LLM 功能将不可用")

    # ══════════════════════════════════════════════
    #  属性访问器
    # ══════════════════════════════════════════════

    # ── 服务端口 ──

    @property
    def api_port(self) -> int:
        return self._config["api_port"]

    @property
    def admin_port(self) -> int:
        return self._config["admin_port"]

    @property
    def payment_port(self) -> int:
        return self._config["payment_port"]

    @property
    def user_frontend_port(self) -> int:
        return self._config["user_frontend_port"]

    @property
    def admin_frontend_port(self) -> int:
        return self._config["admin_frontend_port"]

    # ── LLM 参数 ──

    @property
    def api_key(self) -> str:
        return self._config["api_key"]

    @property
    def base_url(self) -> str:
        return self._config["base_url"]

    @property
    def llm_model(self) -> str:
        return self._config["llm_model"]

    @property
    def minimax_model(self) -> str:
        """别名，向后兼容"""
        return self._config["llm_model"]

    @property
    def max_tokens(self) -> int:
        return self._config["max_tokens"]

    @property
    def thinking_budget_tokens(self) -> int:
        return self._config["thinking_budget_tokens"]

    @property
    def reasoning_effort(self) -> str:
        return self._config["reasoning_effort"]

    @property
    def context_window(self) -> int:
        """别名，向后兼容"""
        return self._config["llm_context_window"]

    @property
    def llm_context_window(self) -> int:
        return self._config["llm_context_window"]

    @property
    def llm_timeout(self) -> int:
        return self._config["llm_timeout"]

    @property
    def temperature(self) -> float:
        return self._config["temperature"]

    # ── TTS 参数 ──

    @property
    def tts_engine(self) -> str:
        return self._config["tts_engine"]

    @property
    def tts_model(self) -> str:
        return self._config["tts_model"]

    @property
    def tts_enabled(self) -> bool:
        return self._config["tts_enabled"]

    @property
    def voxcpm_enabled(self) -> bool:
        """别名，向后兼容"""
        return self._config["tts_enabled"]

    @property
    def audio_format(self) -> str:
        return self._config["audio_format"]

    @property
    def sample_rate(self) -> int:
        return self._config["sample_rate"]

    @property
    def bitrate(self) -> int:
        return self._config["bitrate"]

    @property
    def cuda_device(self) -> str:
        return self._config["cuda_device"]

    @property
    def tts_concurrency(self) -> int:
        return self._config["tts_concurrency"]

    # ── 业务参数 ──

    @property
    def chapter_pattern(self) -> str:
        return self._config["chapter_pattern"]

    @property
    def test_chapters(self) -> int:
        return self._config["test_chapters"]

    @property
    def max_text_per_tts(self) -> int:
        return self._config["max_text_per_tts"]

    @property
    def batch_size(self) -> int:
        return self._config["batch_size"]

    # ── 认证参数 ──

    @property
    def jwt_secret(self) -> str:
        return self._config["jwt_secret"]

    @property
    def jwt_algorithm(self) -> str:
        return self._config["jwt_algorithm"]

    @property
    def access_token_expire_days(self) -> int:
        return self._config["access_token_expire_days"]

    @property
    def auth_dev_mode(self) -> bool:
        """验证码开发模式（开启后固定验证码 123456 可直接通过）"""
        return bool(self._config.get("auth_dev_mode", False))

    # ── 数据库 ──

    @property
    def db_host(self) -> str:
        return self._config["db_host"]

    @property
    def db_port(self) -> int:
        return self._config["db_port"]

    @property
    def db_user(self) -> str:
        return self._config["db_user"]

    @property
    def db_password(self) -> str:
        return self._config["db_password"]

    @property
    def db_name(self) -> str:
        return self._config["db_name"]

    @property
    def db_charset(self) -> str:
        return self._config["db_charset"]

    # ── Redis ──

    @property
    def redis_host(self) -> str:
        return self._config["redis_host"]

    @property
    def redis_port(self) -> int:
        return self._config["redis_port"]

    @property
    def redis_password(self) -> str:
        return self._config["redis_password"]

    @property
    def redis_db(self) -> int:
        return self._config["redis_db"]

    # ── CORS ──

    @property
    def cors_origins(self) -> list:
        return self._config["cors_origins"]

    # ── 支付中台 ──

    @property
    def payment_base_url(self) -> str:
        """支付中台基础地址"""
        return self._config.get("payment_base_url") or "http://127.0.0.1:8002"

    @property
    def payment_notify_base_url(self) -> str:
        """支付回调通知地址前缀（本服务自身）"""
        return self._config.get("payment_notify_base_url") or "http://127.0.0.1:8001"

    @property
    def payment_notify_key(self) -> str:
        """支付回调校验密钥（为空时开发模式放行）"""
        return self._config.get("payment_notify_key", "")

    @property
    def payment_dev_mode(self) -> bool:
        """支付开发模式（允许使用占位商户号）"""
        return bool(self._config.get("payment_dev_mode", False))

    @property
    def storage_local_path(self) -> str:
        """文件存储根目录（config.json 的 storage.local_path，默认 data）"""
        return self._config.get("storage_local_path") or "data"

    @property
    def payment_mch_id(self) -> str:
        """微信支付商户号"""
        return self._config.get("payment_mch_id", "")

    @property
    def payment_wechat_app_id(self) -> str:
        """微信支付 AppID"""
        return self._config.get("payment_wechat_app_id", "")

    @property
    def payment_alipay_app_id(self) -> str:
        """支付宝应用 ID"""
        return self._config.get("payment_alipay_app_id", "")

    # ── 通用访问 ──

    def get(self, key: str, default=None):
        """获取配置项"""
        return self._config.get(key, default)


# 全局配置实例
config = Config()
