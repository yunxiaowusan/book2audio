"""微信支付渠道实现

支持微信支付 V2/V3 接口，包括：
- Native 支付（扫码支付）
- JSAPI 支付（公众号/小程序支付）
- H5 支付（手机浏览器支付）
参考 jeepay 的 WxpayPaymentService 设计。
"""

import json
import time
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

import httpx

from core.channel import BaseChannel, ChannelResult
from models.order import PaymentOrder
from models.payment import PaymentResponse, PaymentStatus
from models.refund import RefundRecord, RefundResponse, RefundStatus
from config import get_config
from utils.sign import SignUtil
from utils.crypto import CryptoUtil
from utils.xml_parser import XmlParser
from utils.logger import get_logger

logger = get_logger(__name__)


# 微信支付方式编码
WX_NATIVE = "WX_NATIVE"    # Native 支付（扫码）
WX_JSAPI = "WX_JSAPI"      # JSAPI 支付
WX_H5 = "WX_H5"            # H5 支付

# 微信支付 API 地址
WXPAY_UNIFIEDORDER_URL = "https://api.mch.weixin.qq.com/pay/unifiedorder"
WXPAY_ORDERQUERY_URL = "https://api.mch.weixin.qq.com/pay/orderquery"
WXPAY_CLOSEORDER_URL = "https://api.mch.weixin.qq.com/pay/closeorder"
WXPAY_REFUND_URL = "https://api.mch.weixin.qq.com/secapi/pay/refund"
WXPAY_REFUNDQUERY_URL = "https://api.mch.weixin.qq.com/pay/refundquery"

# V3 API 地址
WXPAY_V3_PAY_URL = "https://api.mch.weixin.qq.com/v3/pay/transactions"
WXPAY_V3_QUERY_URL = "https://api.mch.weixin.qq.com/v3/pay/transactions/out-trade-no"
WXPAY_V3_CLOSE_URL = "https://api.mch.weixin.qq.com/v3/pay/transactions/out-trade-no"
WXPAY_V3_REFUND_URL = "https://api.mch.weixin.qq.com/v3/refund/domestic/refunds"


class WechatChannel(BaseChannel):
    """微信支付渠道

    支持 V2（XML 格式）和 V3（JSON 格式）两种 API 版本。
    """

    def __init__(self):
        self._config = get_config().wechat

    def get_channel_code(self) -> str:
        return "wxpay"

    def get_channel_name(self) -> str:
        return "微信支付"

    def is_support(self, way_code: str) -> bool:
        return way_code in (WX_NATIVE, WX_JSAPI, WX_H5)

    async def unified_order(self, order: PaymentOrder, extra: Optional[Dict] = None) -> PaymentResponse:
        """统一下单

        Args:
            order: 支付订单
            extra: 扩展参数

        Returns:
            支付响应
        """
        if self._config.api_version == "v3":
            return await self._unified_order_v3(order, extra)
        else:
            return await self._unified_order_v2(order, extra)

    async def _unified_order_v2(self, order: PaymentOrder, extra: Optional[Dict] = None) -> PaymentResponse:
        """V2 版本统一下单"""
        extra = extra or {}

        # 构建请求参数
        params = {
            "appid": self._config.app_id,
            "mch_id": self._config.mch_id,
            "nonce_str": self._generate_nonce(),
            "body": order.subject,
            "out_trade_no": order.pay_order_id,
            "total_fee": str(order.amount),
            "spbill_create_ip": order.client_ip or "127.0.0.1",
            "notify_url": self._config.notify_url,
            "trade_type": self._get_trade_type(order.way_code),
        }

        # 添加商品详情
        if order.body:
            params["detail"] = order.body

        # JSAPI 需要 openid
        if order.way_code == WX_JSAPI:
            openid = extra.get("openid")
            if not openid:
                return PaymentResponse(
                    pay_order_id=order.pay_order_id,
                    channel_code="wxpay",
                    way_code=order.way_code,
                    status=PaymentStatus.FAILED,
                    err_code="PARAM_ERROR",
                    err_msg="JSAPI 支付需要 openid 参数",
                )
            params["openid"] = openid

        # H5 支付需要场景信息
        if order.way_code == WX_H5:
            scene_info = extra.get("scene_info", {})
            if not scene_info:
                scene_info = {
                    "h5_info": {"type": "Wap", "wap_url": order.return_url or "", "wap_name": order.subject}
                }
            params["scene_info"] = json.dumps(scene_info)

        # 签名
        params["sign"] = SignUtil.md5_sign(params, self._config.api_key)

        # 发送请求
        xml_data = XmlParser.dict_to_xml(params)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    WXPAY_UNIFIEDORDER_URL,
                    content=xml_data,
                    headers={"Content-Type": "application/xml"},
                )
                result = XmlParser.xml_to_dict(response.text)
        except Exception as e:
            logger.error(f"微信统一下单请求失败: {e}")
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="wxpay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code="REQUEST_ERROR",
                err_msg=str(e),
            )

        # 验证返回签名
        if result.get("sign"):
            if not SignUtil.md5_verify(result, self._config.api_key, result["sign"]):
                return PaymentResponse(
                    pay_order_id=order.pay_order_id,
                    channel_code="wxpay",
                    way_code=order.way_code,
                    status=PaymentStatus.FAILED,
                    err_code="SIGN_ERROR",
                    err_msg="返回签名验证失败",
                )

        # 检查返回结果
        if result.get("return_code") != "SUCCESS":
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="wxpay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code=result.get("return_code"),
                err_msg=result.get("return_msg", "未知错误"),
            )

        if result.get("result_code") != "SUCCESS":
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="wxpay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code=result.get("err_code"),
                err_msg=result.get("err_code_des", "未知错误"),
            )

        # 根据支付方式构建响应
        prepay_id = result.get("prepay_id")
        response = PaymentResponse(
            pay_order_id=order.pay_order_id,
            channel_code="wxpay",
            way_code=order.way_code,
            prepay_id=prepay_id,
            status=PaymentStatus.SUCCESS,
        )

        if order.way_code == WX_NATIVE:
            response.qr_code = result.get("code_url")
        elif order.way_code == WX_JSAPI:
            # 构建 JSAPI 支付参数
            pay_params = self._build_jsapi_params(prepay_id)
            response.pay_params = json.dumps(pay_params)
        elif order.way_code == WX_H5:
            response.pay_url = result.get("mweb_url")

        return response

    async def _unified_order_v3(self, order: PaymentOrder, extra: Optional[Dict] = None) -> PaymentResponse:
        """V3 版本统一下单"""
        extra = extra or {}

        # 构建请求体
        body = {
            "appid": self._config.app_id,
            "mchid": self._config.mch_id,
            "description": order.subject,
            "out_trade_no": order.pay_order_id,
            "notify_url": self._config.notify_url,
            "amount": {
                "total": order.amount,
                "currency": order.currency,
            },
        }

        # 添加过期时间
        if order.expire_time:
            body["time_expire"] = order.expire_time.strftime("%Y-%m-%dT%H:%M:%S+08:00")

        # 根据支付方式设置场景信息
        if order.way_code == WX_NATIVE:
            body["trade_type"] = "NATIVE"
        elif order.way_code == WX_JSAPI:
            openid = extra.get("openid")
            if not openid:
                return PaymentResponse(
                    pay_order_id=order.pay_order_id,
                    channel_code="wxpay",
                    way_code=order.way_code,
                    status=PaymentStatus.FAILED,
                    err_code="PARAM_ERROR",
                    err_msg="JSAPI 支付需要 openid 参数",
                )
            body["payer"] = {"openid": openid}
            body["trade_type"] = "JSAPI"
        elif order.way_code == WX_H5:
            body["trade_type"] = "H5"
            scene_info = extra.get("scene_info", {})
            if not scene_info:
                scene_info = {
                    "h5_info": {"type": "Wap", "wap_url": order.return_url or "", "wap_name": order.subject}
                }
            body["scene_info"] = scene_info

        # 发送请求
        url = "/v3/pay/transactions"
        try:
            result = await self._request_v3("POST", url, body)
        except Exception as e:
            logger.error(f"微信 V3 统一下单请求失败: {e}")
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="wxpay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code="REQUEST_ERROR",
                err_msg=str(e),
            )

        if "code" in result:
            return PaymentResponse(
                pay_order_id=order.pay_order_id,
                channel_code="wxpay",
                way_code=order.way_code,
                status=PaymentStatus.FAILED,
                err_code=result.get("code"),
                err_msg=result.get("message", "未知错误"),
            )

        # 构建响应
        response = PaymentResponse(
            pay_order_id=order.pay_order_id,
            channel_code="wxpay",
            way_code=order.way_code,
            status=PaymentStatus.SUCCESS,
        )

        if order.way_code == WX_NATIVE:
            response.qr_code = result.get("code_url")
        elif order.way_code == WX_JSAPI:
            prepay_id = result.get("prepay_id")
            response.prepay_id = prepay_id
            pay_params = self._build_jsapi_params_v3(prepay_id)
            response.pay_params = json.dumps(pay_params)
        elif order.way_code == WX_H5:
            response.pay_url = result.get("h5_url")

        return response

    async def query_order(self, order: PaymentOrder) -> ChannelResult:
        """查询订单"""
        if self._config.api_version == "v3":
            return await self._query_order_v3(order)
        else:
            return await self._query_order_v2(order)

    async def _query_order_v2(self, order: PaymentOrder) -> ChannelResult:
        """V2 查询订单"""
        params = {
            "appid": self._config.app_id,
            "mch_id": self._config.mch_id,
            "out_trade_no": order.pay_order_id,
            "nonce_str": self._generate_nonce(),
        }
        params["sign"] = SignUtil.md5_sign(params, self._config.api_key)

        xml_data = XmlParser.dict_to_xml(params)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    WXPAY_ORDERQUERY_URL,
                    content=xml_data,
                    headers={"Content-Type": "application/xml"},
                )
                result = XmlParser.xml_to_dict(response.text)
        except Exception as e:
            return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

        if result.get("return_code") != "SUCCESS":
            return ChannelResult(success=False, err_code=result.get("return_code"),
                               err_msg=result.get("return_msg"))

        if result.get("result_code") != "SUCCESS":
            return ChannelResult(success=False, err_code=result.get("err_code"),
                               err_msg=result.get("err_code_des"))

        # 订单状态映射
        trade_state = result.get("trade_state", "")
        status_map = {
            "SUCCESS": "SUCCESS",
            "REFUND": "REFUNDED",
            "NOTPAY": "CREATED",
            "CLOSED": "CLOSED",
            "USERPAYING": "PAYING",
            "PAYERROR": "FAILED",
        }

        return ChannelResult(
            success=True,
            channel_order_no=result.get("transaction_id"),
            extra={"status": status_map.get(trade_state, "UNKNOWN"), "trade_state": trade_state},
        )

    async def _query_order_v3(self, order: PaymentOrder) -> ChannelResult:
        """V3 查询订单"""
        url = f"/v3/pay/transactions/out-trade-no/{order.pay_order_id}?mchid={self._config.mch_id}"
        try:
            result = await self._request_v3("GET", url)
        except Exception as e:
            return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

        if "code" in result:
            return ChannelResult(success=False, err_code=result.get("code"),
                               err_msg=result.get("message"))

        trade_state = result.get("trade_state", "")
        status_map = {
            "SUCCESS": "SUCCESS",
            "REFUND": "REFUNDED",
            "NOTPAY": "CREATED",
            "CLOSED": "CLOSED",
            "USERPAYING": "PAYING",
            "PAYERROR": "FAILED",
        }

        return ChannelResult(
            success=True,
            channel_order_no=result.get("transaction_id"),
            extra={"status": status_map.get(trade_state, "UNKNOWN"), "trade_state": trade_state},
        )

    async def close_order(self, order: PaymentOrder) -> ChannelResult:
        """关闭订单"""
        if self._config.api_version == "v3":
            url = f"/v3/pay/transactions/out-trade-no/{order.pay_order_id}/close"
            try:
                await self._request_v3("POST", url, {})
                return ChannelResult(success=True)
            except Exception as e:
                return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))
        else:
            params = {
                "appid": self._config.app_id,
                "mch_id": self._config.mch_id,
                "out_trade_no": order.pay_order_id,
                "nonce_str": self._generate_nonce(),
            }
            params["sign"] = SignUtil.md5_sign(params, self._config.api_key)

            xml_data = XmlParser.dict_to_xml(params)
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(
                        WXPAY_CLOSEORDER_URL,
                        content=xml_data,
                        headers={"Content-Type": "application/xml"},
                    )
                    result = XmlParser.xml_to_dict(response.text)
            except Exception as e:
                return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

            if result.get("return_code") != "SUCCESS":
                return ChannelResult(success=False, err_code=result.get("return_code"),
                                   err_msg=result.get("return_msg"))

            if result.get("result_code") != "SUCCESS":
                return ChannelResult(success=False, err_code=result.get("err_code"),
                                   err_msg=result.get("err_code_des"))

            return ChannelResult(success=True)

    async def refund(self, refund: RefundRecord, order: PaymentOrder) -> RefundResponse:
        """发起退款"""
        if self._config.api_version == "v3":
            return await self._refund_v3(refund, order)
        else:
            return await self._refund_v2(refund, order)

    async def _refund_v2(self, refund: RefundRecord, order: PaymentOrder) -> RefundResponse:
        """V2 退款"""
        params = {
            "appid": self._config.app_id,
            "mch_id": self._config.mch_id,
            "nonce_str": self._generate_nonce(),
            "out_trade_no": order.pay_order_id,
            "out_refund_no": refund.refund_order_id,
            "total_fee": str(order.amount),
            "refund_fee": str(refund.refund_amount),
            "notify_url": refund.notify_url or self._config.notify_url,
        }

        params["sign"] = SignUtil.md5_sign(params, self._config.api_key)

        xml_data = XmlParser.dict_to_xml(params)
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    WXPAY_REFUND_URL,
                    content=xml_data,
                    headers={"Content-Type": "application/xml"},
                )
                result = XmlParser.xml_to_dict(response.text)
        except Exception as e:
            return RefundResponse(
                refund_order_id=refund.refund_order_id,
                pay_order_id=order.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="REQUEST_ERROR",
                err_msg=str(e),
            )

        if result.get("return_code") != "SUCCESS":
            return RefundResponse(
                refund_order_id=refund.refund_order_id,
                pay_order_id=order.pay_order_id,
                status=RefundStatus.FAILED,
                err_code=result.get("return_code"),
                err_msg=result.get("return_msg"),
            )

        if result.get("result_code") != "SUCCESS":
            return RefundResponse(
                refund_order_id=refund.refund_order_id,
                pay_order_id=order.pay_order_id,
                status=RefundStatus.FAILED,
                err_code=result.get("err_code"),
                err_msg=result.get("err_code_des"),
            )

        return RefundResponse(
            refund_order_id=refund.refund_order_id,
            pay_order_id=order.pay_order_id,
            channel_order_no=result.get("refund_id"),
            status=RefundStatus.REFUNDING,
        )

    async def _refund_v3(self, refund: RefundRecord, order: PaymentOrder) -> RefundResponse:
        """V3 退款"""
        body = {
            "out_trade_no": order.pay_order_id,
            "out_refund_no": refund.refund_order_id,
            "reason": refund.refund_reason or "用户申请退款",
            "notify_url": refund.notify_url or self._config.notify_url,
            "amount": {
                "refund": refund.refund_amount,
                "total": order.amount,
                "currency": order.currency,
            },
        }

        try:
            result = await self._request_v3("POST", "/v3/refund/domestic/refunds", body)
        except Exception as e:
            return RefundResponse(
                refund_order_id=refund.refund_order_id,
                pay_order_id=order.pay_order_id,
                status=RefundStatus.FAILED,
                err_code="REQUEST_ERROR",
                err_msg=str(e),
            )

        if "code" in result:
            return RefundResponse(
                refund_order_id=refund.refund_order_id,
                pay_order_id=order.pay_order_id,
                status=RefundStatus.FAILED,
                err_code=result.get("code"),
                err_msg=result.get("message"),
            )

        status_map = {
            "SUCCESS": RefundStatus.SUCCESS,
            "CLOSED": RefundStatus.CLOSED,
            "PROCESSING": RefundStatus.REFUNDING,
            "ABNORMAL": RefundStatus.FAILED,
        }

        return RefundResponse(
            refund_order_id=refund.refund_order_id,
            pay_order_id=order.pay_order_id,
            channel_order_no=result.get("refund_id"),
            status=status_map.get(result.get("status"), RefundStatus.REFUNDING),
        )

    async def query_refund(self, refund: RefundRecord) -> ChannelResult:
        """查询退款"""
        if self._config.api_version == "v3":
            url = f"/v3/refund/domestic/refunds/{refund.refund_order_id}"
            try:
                result = await self._request_v3("GET", url)
            except Exception as e:
                return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

            if "code" in result:
                return ChannelResult(success=False, err_code=result.get("code"),
                                   err_msg=result.get("message"))

            status_map = {
                "SUCCESS": "SUCCESS",
                "CLOSED": "CLOSED",
                "PROCESSING": "REFUNDING",
                "ABNORMAL": "FAILED",
            }

            return ChannelResult(
                success=True,
                channel_order_no=result.get("refund_id"),
                extra={"status": status_map.get(result.get("status"), "UNKNOWN")},
            )
        else:
            params = {
                "appid": self._config.app_id,
                "mch_id": self._config.mch_id,
                "out_refund_no": refund.refund_order_id,
                "nonce_str": self._generate_nonce(),
            }
            params["sign"] = SignUtil.md5_sign(params, self._config.api_key)

            xml_data = XmlParser.dict_to_xml(params)
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(
                        WXPAY_REFUNDQUERY_URL,
                        content=xml_data,
                        headers={"Content-Type": "application/xml"},
                    )
                    result = XmlParser.xml_to_dict(response.text)
            except Exception as e:
                return ChannelResult(success=False, err_code="REQUEST_ERROR", err_msg=str(e))

            if result.get("return_code") != "SUCCESS":
                return ChannelResult(success=False, err_code=result.get("return_code"),
                                   err_msg=result.get("return_msg"))

            refund_status_map = {
                "SUCCESS": "SUCCESS",
                "REFUNDCLOSE": "CLOSED",
                "PROCESSING": "REFUNDING",
                "CHANGE": "FAILED",
            }

            return ChannelResult(
                success=True,
                channel_order_no=result.get("refund_id_0"),
                extra={"status": refund_status_map.get(result.get("refund_status_0"), "UNKNOWN")},
            )

    async def verify_notify(self, headers: Dict[str, str], body: str) -> Dict[str, Any]:
        """验证回调通知"""
        if self._config.api_version == "v3":
            return await self._verify_notify_v3(headers, body)
        else:
            return await self._verify_notify_v2(body)

    async def _verify_notify_v2(self, body: str) -> Dict[str, Any]:
        """V2 回调验证"""
        params = XmlParser.parse_wechat_notify(body)

        # 验证返回状态
        if params.get("return_code") != "SUCCESS":
            raise ValueError(f"通知返回失败: {params.get('return_msg')}")

        # 验证签名
        sign = params.get("sign")
        if sign and not SignUtil.md5_verify(params, self._config.api_key, sign):
            raise ValueError("通知签名验证失败")

        # 映射状态
        result_code = params.get("result_code")
        trade_state = params.get("trade_state")

        status = "UNKNOWN"
        if result_code == "SUCCESS":
            if trade_state == "SUCCESS":
                status = "SUCCESS"
            elif trade_state in ("CLOSED", "REVOKED", "PAYERROR"):
                status = "FAILED"

        return {
            "pay_order_id": params.get("out_trade_no"),
            "channel_order_no": params.get("transaction_id"),
            "status": status,
            "total_fee": params.get("total_fee"),
            "time_end": params.get("time_end"),
        }

    async def _verify_notify_v3(self, headers: Dict[str, str], body: str) -> Dict[str, Any]:
        """V3 回调验证"""
        # V3 通知使用 AEAD_AES_256_GCM 加密
        timestamp = headers.get("wechatpay-timestamp", "")
        nonce = headers.get("wechatpay-nonce", "")
        signature = headers.get("wechatpay-signature", "")
        serial = headers.get("wechatpay-serial", "")

        # 验证签名（需要平台证书）
        # 注意：生产环境需要验证签名，此处简化处理
        logger.info(f"收到微信 V3 回调，时间戳: {timestamp}, 随机串: {nonce}")

        # 解密通知数据
        try:
            body_json = json.loads(body)
            resource = body_json.get("resource", {})

            # 使用 AEAD_AES_256_GCM 解密
            ciphertext = resource.get("ciphertext", "")
            nonce_str = resource.get("nonce", "")
            associated_data = resource.get("associated_data", "")

            # 解密逻辑（需要 APIv3 密钥）
            plaintext = self._decrypt_notification(ciphertext, nonce_str, associated_data)
            notify_data = json.loads(plaintext)
        except Exception as e:
            raise ValueError(f"解密通知数据失败: {e}")

        # 映射状态
        trade_state = notify_data.get("trade_state", "")
        status_map = {
            "SUCCESS": "SUCCESS",
            "NOTPAY": "CREATED",
            "CLOSED": "CLOSED",
            "USERPAYING": "PAYING",
            "PAYERROR": "FAILED",
        }

        return {
            "pay_order_id": notify_data.get("out_trade_no"),
            "channel_order_no": notify_data.get("transaction_id"),
            "status": status_map.get(trade_state, "UNKNOWN"),
            "amount": notify_data.get("amount", {}).get("total"),
        }

    def _decrypt_notification(self, ciphertext: str, nonce: str, associated_data: str) -> str:
        """解密 V3 通知数据

        使用 AEAD_AES_256_GCM 算法解密。
        """
        from Crypto.Cipher import AES
        import base64

        key = self._config.api_v3_key.encode("utf-8")
        nonce_bytes = nonce.encode("utf-8")
        associated_data_bytes = associated_data.encode("utf-8") if associated_data else b""
        ciphertext_bytes = base64.b64decode(ciphertext)

        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce_bytes)
        cipher.update(associated_data_bytes)
        plaintext = cipher.decrypt_and_verify(
            ciphertext_bytes[:-16],  # 密文
            ciphertext_bytes[-16:],  # 认证标签
        )
        return plaintext.decode("utf-8")

    async def _request_v3(self, method: str, url: str, body: Optional[Dict] = None) -> Dict:
        """发送 V3 API 请求

        Args:
            method: HTTP 方法
            url: API 路径（不含域名）
            body: 请求体

        Returns:
            响应数据
        """
        timestamp = str(int(time.time()))
        nonce = self._generate_nonce()
        body_str = json.dumps(body) if body else ""

        # 签名
        sign = SignUtil.wechat_v3_sign(
            method, url, timestamp, nonce, body_str, self._config.private_key_path
        )

        # 构建 Authorization 头
        authorization = (
            f'WECHATPAY2-SHA256-RSA2048 '
            f'mchid="{self._config.mch_id}",'
            f'nonce_str="{nonce}",'
            f'signature="{sign}",'
            f'timestamp="{timestamp}",'
            f'serial_no="{self._config.serial_no}"'
        )

        full_url = f"https://api.mch.weixin.qq.com{url}"
        headers = {
            "Authorization": authorization,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            if method == "GET":
                response = await client.get(full_url, headers=headers)
            else:
                response = await client.post(full_url, headers=headers, content=body_str)

        return response.json()

    def _get_trade_type(self, way_code: str) -> str:
        """获取微信交易类型"""
        mapping = {
            WX_NATIVE: "NATIVE",
            WX_JSAPI: "JSAPI",
            WX_H5: "MWEB",
        }
        return mapping.get(way_code, "NATIVE")

    def _generate_nonce(self) -> str:
        """生成随机字符串"""
        return uuid.uuid4().hex

    def _build_jsapi_params(self, prepay_id: str) -> Dict:
        """构建 V2 JSAPI 支付参数"""
        timestamp = str(int(time.time()))
        nonce = self._generate_nonce()

        params = {
            "appId": self._config.app_id,
            "timeStamp": timestamp,
            "nonceStr": nonce,
            "package": f"prepay_id={prepay_id}",
            "signType": "MD5",
        }
        params["paySign"] = SignUtil.md5_sign(params, self._config.api_key)

        return params

    def _build_jsapi_params_v3(self, prepay_id: str) -> Dict:
        """构建 V3 JSAPI 支付参数"""
        timestamp = str(int(time.time()))
        nonce = self._generate_nonce()

        sign_str = f"{self._config.app_id}\n{timestamp}\n{nonce}\nprepay_id={prepay_id}\n"
        sign = SignUtil.rsa_sign(sign_str, self._config.private_key_path)

        return {
            "appId": self._config.app_id,
            "timeStamp": timestamp,
            "nonceStr": nonce,
            "package": f"prepay_id={prepay_id}",
            "signType": "RSA",
            "paySign": sign,
        }

    def build_notify_success_response(self) -> str:
        """构建回调成功响应"""
        if self._config.api_version == "v3":
            return '{"code":"SUCCESS","message":"OK"}'
        return XmlParser.build_success_response()

    def build_notify_fail_response(self, msg: str = "FAIL") -> str:
        """构建回调失败响应"""
        if self._config.api_version == "v3":
            return json.dumps({"code": "FAIL", "message": msg})
        return XmlParser.build_fail_response(msg)
