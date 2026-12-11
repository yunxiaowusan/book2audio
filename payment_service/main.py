"""支付中台服务入口

基于 FastAPI 的支付中台服务，参考 jeepay 支付网关设计。
提供统一的支付接口，支持微信支付和支付宝。

启动方式：
    python main.py
    或
    uvicorn main:app --host 0.0.0.0 --port 58001 --reload
"""

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 将当前目录加入模块搜索路径
sys.path.insert(0, str(Path(__file__).parent))

from config import get_config
from core.payment import PaymentManager
from channels.wechat import WechatChannel
from channels.alipay import AlipayChannel
from channels.mock import MockChannel
from routers.order import router as order_router
from routers.payment import router as payment_router
from routers.refund import router as refund_router
from routers.notify import router as notify_router
from routers.order import set_payment_manager as set_order_manager
from routers.payment import set_payment_manager as set_payment_router_manager
from routers.refund import set_payment_manager as set_refund_manager
from routers.notify import set_payment_manager as set_notify_manager
from utils.logger import get_logger

logger = get_logger(__name__)

# 全局支付管理器实例
payment_manager = PaymentManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理

    在应用启动时初始化支付渠道，在关闭时进行清理。
    """
    # 启动时初始化
    logger.info("支付中台服务启动中...")

    config = get_config()

    # 注册微信支付渠道
    try:
        wechat_channel = WechatChannel()
        payment_manager.register_channel(wechat_channel)
        logger.info("微信支付渠道注册成功")
    except Exception as e:
        logger.warning(f"微信支付渠道注册失败: {e}")

    # 注册支付宝渠道
    try:
        alipay_channel = AlipayChannel()
        payment_manager.register_channel(alipay_channel)
        logger.info("支付宝渠道注册成功")
    except Exception as e:
        logger.warning(f"支付宝渠道注册失败: {e}")

    # 开发模式：真实密钥为空时，用 MOCK 渠道覆盖（仅本地调试，禁止生产启用）
    if config.dev_mode:
        if not config.wechat.app_id:
            payment_manager.register_channel(
                MockChannel(channel_code="wxpay",
                            way_codes=["WX_NATIVE", "WX_JSAPI", "WX_H5"],
                            pay_delay_seconds=config.mock_pay_delay_seconds)
            )
            logger.warning("!" * 60)
            logger.warning("开发模式：已注册 MOCK 支付渠道（wxpay）——生产环境严禁启用！")
            logger.warning("!" * 60)
        if not config.alipay.app_id:
            payment_manager.register_channel(
                MockChannel(channel_code="alipay",
                            way_codes=["ALI_QR_CODE", "ALI_WAP", "ALI_PC"],
                            pay_delay_seconds=config.mock_pay_delay_seconds)
            )
            logger.warning("!" * 60)
            logger.warning("开发模式：已注册 MOCK 支付渠道（alipay）——生产环境严禁启用！")
            logger.warning("!" * 60)

    # 存储模式检查：MySQL 不可用时订单/退款仅存内存（重启即丢）
    storage = payment_manager.storage_status()
    if storage == "memory":
        if config.dev_mode:
            logger.warning("!" * 60)
            logger.warning("开发模式：MySQL 不可用，订单/退款仅保存在内存中（重启即丢失）！")
            logger.warning("!" * 60)
        else:
            raise RuntimeError(
                "非开发模式（payment.dev_mode=false）下不允许内存存储模式：MySQL 连接失败。"
                "请检查 config.json 的 database 配置后重启支付中台服务。"
            )
    else:
        logger.info(f"订单存储模式: {storage}")

    # 将支付管理器注入到路由模块
    set_order_manager(payment_manager)
    set_payment_router_manager(payment_manager)
    set_refund_manager(payment_manager)
    set_notify_manager(payment_manager)

    # 注入到 app.state 以便其他模块访问
    app.state.payment_manager = payment_manager

    logger.info(f"支付中台服务启动完成，监听地址: {config.host}:{config.port}")
    logger.info(f"已注册渠道: {[ch['name'] for ch in payment_manager.get_channels()]}")

    yield

    # 关闭时清理
    logger.info("支付中台服务关闭中...")


def create_app() -> FastAPI:
    """创建 FastAPI 应用实例

    Returns:
        配置好的 FastAPI 应用
    """
    config = get_config()

    app = FastAPI(
        title="支付中台服务",
        description=(
            "基于 FastAPI 的支付中台，参考 jeepay 支付网关设计。\n\n"
            "支持的支付渠道：\n"
            "- 微信支付（Native/JSAPI/H5）\n"
            "- 支付宝（当面付/手机网站/电脑网站）\n\n"
            "所有金额单位为分。"
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # CORS 配置（从 config.json 的 cors_origins 读取）
    from config import get_config as _get_raw_config
    import json as _json
    from pathlib import Path as _Path
    _raw_cors = []
    _config_file = _Path(__file__).parent.parent / "config.json"
    if _config_file.exists():
        try:
            with open(_config_file, "r", encoding="utf-8") as _f:
                _raw_cors = _json.load(_f).get("cors_origins", [])
        except Exception:
            pass

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_raw_cors if _raw_cors else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册路由
    app.include_router(order_router)
    app.include_router(payment_router)
    app.include_router(refund_router)
    app.include_router(notify_router)

    # 健康检查接口
    @app.get("/api/health", tags=["系统"], summary="健康检查")
    async def health_check():
        """服务健康检查

        Returns:
            服务状态信息，包括版本号、已注册渠道和存储模式（mysql/memory）
        """
        return {
            "status": "ok",
            "version": "1.0.0",
            "channels": payment_manager.get_channels(),
            "storage": payment_manager.storage_status(),
        }

    # 配置查询接口
    @app.get("/api/config", tags=["系统"], summary="查询配置")
    async def get_config_info():
        """查询当前支付配置信息（脱敏）

        Returns:
            支付渠道配置摘要
        """
        cfg = get_config()
        return {
            "base_url": cfg.base_url,
            "wechat": {
                "app_id": cfg.wechat.app_id,
                "mch_id": cfg.wechat.mch_id,
                "api_version": cfg.wechat.api_version,
                "notify_url": cfg.wechat.notify_url,
            },
            "alipay": {
                "app_id": cfg.alipay.app_id,
                "notify_url": cfg.alipay.notify_url,
                "return_url": cfg.alipay.return_url,
                "sandbox": cfg.alipay.sandbox,
            },
        }

    return app


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    import uvicorn

    config = get_config()
    uvicorn.run(
        "main:app",
        host=config.host,
        port=config.port,
        reload=config.debug,
        log_level="info",
    )
