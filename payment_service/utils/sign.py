"""签名工具模块

提供 MD5、RSA、HMAC-SHA256 等签名算法，用于微信支付和支付宝的签名验证。
"""

import hashlib
import hmac
import base64
from typing import Dict, Optional

from Crypto.PublicKey import RSA
from Crypto.Signature import pkcs1_15
from Crypto.Hash import SHA256, MD5

from .logger import get_logger

logger = get_logger(__name__)


class SignUtil:
    """签名工具类"""

    @staticmethod
    def md5_sign(params: Dict[str, str], api_key: str) -> str:
        """MD5 签名（微信支付 V2）

        签名规则：
        1. 按参数名 ASCII 码从小到大排序
        2. 拼接成 key=value&key=value 格式
        3. 末尾拼接 &key=api_key
        4. 对拼接字符串做 MD5 运算

        Args:
            params: 待签名参数字典
            api_key: API 密钥

        Returns:
            32位小写 MD5 签名字符串
        """
        # 过滤空值参数并排序
        filtered_params = {k: v for k, v in params.items() if v is not None and v != ""}
        sorted_params = sorted(filtered_params.items())

        # 拼接字符串
        sign_str = "&".join(f"{k}={v}" for k, v in sorted_params)
        sign_str += f"&key={api_key}"

        # MD5 签名
        md5_hash = hashlib.md5(sign_str.encode("utf-8")).hexdigest()
        return md5_hash.upper()

    @staticmethod
    def md5_verify(params: Dict[str, str], api_key: str, sign: str) -> bool:
        """MD5 签名验证

        Args:
            params: 待验证参数字典
            api_key: API 密钥
            sign: 待验证的签名

        Returns:
            签名是否有效
        """
        expected_sign = SignUtil.md5_sign(params, api_key)
        return expected_sign == sign.upper()

    @staticmethod
    def hmac_sha256_sign(params: Dict[str, str], api_key: str) -> str:
        """HMAC-SHA256 签名（微信支付 V3）

        签名规则：
        1. 按参数名 ASCII 码从小到大排序
        2. 拼接成 key=value&key=value 格式
        3. 使用 HMAC-SHA256 算法，密钥为 api_key

        Args:
            params: 待签名参数字典
            api_key: API 密钥

        Returns:
            Base64 编码的签名字符串
        """
        # 过滤空值参数并排序
        filtered_params = {k: v for k, v in params.items() if v is not None and v != ""}
        sorted_params = sorted(filtered_params.items())

        # 拼接字符串
        sign_str = "&".join(f"{k}={v}" for k, v in sorted_params)

        # HMAC-SHA256 签名
        hmac_obj = hmac.new(
            api_key.encode("utf-8"),
            sign_str.encode("utf-8"),
            hashlib.sha256,
        )
        return base64.b64encode(hmac_obj.digest()).decode("utf-8")

    @staticmethod
    def hmac_sha256_verify(params: Dict[str, str], api_key: str, sign: str) -> bool:
        """HMAC-SHA256 签名验证

        Args:
            params: 待验证参数字典
            api_key: API 密钥
            sign: 待验证的签名

        Returns:
            签名是否有效
        """
        expected_sign = SignUtil.hmac_sha256_sign(params, api_key)
        return hmac.compare_digest(expected_sign, sign)

    @staticmethod
    def rsa_sign(content: str, private_key: str) -> str:
        """RSA 签名（支付宝）

        使用 SHA256WithRSA 算法进行签名。

        Args:
            content: 待签名内容
            private_key: PEM 格式私钥

        Returns:
            Base64 编码的签名字符串
        """
        try:
            # 处理私钥格式
            if not private_key.startswith("-----BEGIN"):
                private_key = f"-----BEGIN RSA PRIVATE KEY-----\n{private_key}\n-----END RSA PRIVATE KEY-----"

            key = RSA.import_key(private_key)
            hash_obj = SHA256.new(content.encode("utf-8"))
            signature = pkcs1_15.new(key).sign(hash_obj)
            return base64.b64encode(signature).decode("utf-8")
        except Exception as e:
            logger.error(f"RSA 签名失败: {e}")
            raise ValueError(f"RSA 签名失败: {e}") from e

    @staticmethod
    def rsa_verify(content: str, sign: str, public_key: str) -> bool:
        """RSA 签名验证（支付宝）

        Args:
            content: 原始内容
            sign: Base64 编码的签名
            public_key: PEM 格式公钥

        Returns:
            签名是否有效
        """
        try:
            # 处理公钥格式
            if not public_key.startswith("-----BEGIN"):
                public_key = f"-----BEGIN PUBLIC KEY-----\n{public_key}\n-----END PUBLIC KEY-----"

            key = RSA.import_key(public_key)
            hash_obj = SHA256.new(content.encode("utf-8"))
            signature = base64.b64decode(sign)
            pkcs1_15.new(key).verify(hash_obj, signature)
            return True
        except (ValueError, TypeError) as e:
            logger.warning(f"RSA 签名验证失败: {e}")
            return False

    @staticmethod
    def wechat_v3_sign(method: str, url: str, timestamp: str, nonce: str,
                       body: str, private_key: str) -> str:
        """微信支付 V3 签名

        签名格式：HTTP请求方法\nURL\n请求时间戳\n请求随机串\n请求报文主体\n

        Args:
            method: HTTP 请求方法（GET/POST）
            url: 请求 URL（不含域名）
            timestamp: 时间戳
            nonce: 随机串
            body: 请求报文主体
            private_key: 商户私钥

        Returns:
            Base64 编码的签名字符串
        """
        sign_str = f"{method}\n{url}\n{timestamp}\n{nonce}\n{body}\n"
        return SignUtil.rsa_sign(sign_str, private_key)

    @staticmethod
    def wechat_v3_verify(timestamp: str, nonce: str, body: str,
                         sign: str, public_key: str) -> bool:
        """微信支付 V3 签名验证

        Args:
            timestamp: 时间戳
            nonce: 随机串
            body: 响应报文主体
            sign: 待验证的签名
            public_key: 微信平台公钥

        Returns:
            签名是否有效
        """
        sign_str = f"{timestamp}\n{nonce}\n{body}\n"
        return SignUtil.rsa_verify(sign_str, sign, public_key)
