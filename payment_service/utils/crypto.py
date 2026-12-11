"""加密工具模块

提供 AES、RSA 等加密算法，用于支付敏感数据的加密传输。
"""

import base64
import hashlib
from typing import Optional

from Crypto.Cipher import AES, PKCS1_OAEP
from Crypto.PublicKey import RSA
from Crypto.Random import get_random_bytes
from Crypto.Util.Padding import pad, unpad

from .logger import get_logger

logger = get_logger(__name__)


class CryptoUtil:
    """加密工具类"""

    @staticmethod
    def aes_ecb_encrypt(data: str, key: str) -> str:
        """AES-ECB 模式加密

        Args:
            data: 待加密的明文
            key: 密钥（16/24/32 字节）

        Returns:
            Base64 编码的密文
        """
        try:
            key_bytes = key.encode("utf-8")
            cipher = AES.new(key_bytes, AES.MODE_ECB)
            padded_data = pad(data.encode("utf-8"), AES.block_size)
            encrypted = cipher.encrypt(padded_data)
            return base64.b64encode(encrypted).decode("utf-8")
        except Exception as e:
            logger.error(f"AES-ECB 加密失败: {e}")
            raise ValueError(f"AES-ECB 加密失败: {e}") from e

    @staticmethod
    def aes_ecb_decrypt(ciphertext: str, key: str) -> str:
        """AES-ECB 模式解密

        Args:
            ciphertext: Base64 编码的密文
            key: 密钥（16/24/32 字节）

        Returns:
            解密后的明文
        """
        try:
            key_bytes = key.encode("utf-8")
            cipher = AES.new(key_bytes, AES.MODE_ECB)
            encrypted = base64.b64decode(ciphertext)
            decrypted = unpad(cipher.decrypt(encrypted), AES.block_size)
            return decrypted.decode("utf-8")
        except Exception as e:
            logger.error(f"AES-ECB 解密失败: {e}")
            raise ValueError(f"AES-ECB 解密失败: {e}") from e

    @staticmethod
    def aes_cbc_encrypt(data: str, key: str, iv: Optional[str] = None) -> str:
        """AES-CBC 模式加密

        Args:
            data: 待加密的明文
            key: 密钥（16/24/32 字节）
            iv: 初始化向量（16 字节），默认使用密钥前 16 字节

        Returns:
            Base64 编码的密文（IV + 密文）
        """
        try:
            key_bytes = key.encode("utf-8")
            iv_bytes = (iv or key[:16]).encode("utf-8")
            cipher = AES.new(key_bytes, AES.MODE_CBC, iv_bytes)
            padded_data = pad(data.encode("utf-8"), AES.block_size)
            encrypted = cipher.encrypt(padded_data)
            return base64.b64encode(encrypted).decode("utf-8")
        except Exception as e:
            logger.error(f"AES-CBC 加密失败: {e}")
            raise ValueError(f"AES-CBC 加密失败: {e}") from e

    @staticmethod
    def aes_cbc_decrypt(ciphertext: str, key: str, iv: Optional[str] = None) -> str:
        """AES-CBC 模式解密

        Args:
            ciphertext: Base64 编码的密文
            key: 密钥（16/24/32 字节）
            iv: 初始化向量（16 字节），默认使用密钥前 16 字节

        Returns:
            解密后的明文
        """
        try:
            key_bytes = key.encode("utf-8")
            iv_bytes = (iv or key[:16]).encode("utf-8")
            cipher = AES.new(key_bytes, AES.MODE_CBC, iv_bytes)
            encrypted = base64.b64decode(ciphertext)
            decrypted = unpad(cipher.decrypt(encrypted), AES.block_size)
            return decrypted.decode("utf-8")
        except Exception as e:
            logger.error(f"AES-CBC 解密失败: {e}")
            raise ValueError(f"AES-CBC 解密失败: {e}") from e

    @staticmethod
    def rsa_encrypt(data: str, public_key: str) -> str:
        """RSA 公钥加密

        Args:
            data: 待加密的明文
            public_key: PEM 格式公钥

        Returns:
            Base64 编码的密文
        """
        try:
            if not public_key.startswith("-----BEGIN"):
                public_key = f"-----BEGIN PUBLIC KEY-----\n{public_key}\n-----END PUBLIC KEY-----"

            key = RSA.import_key(public_key)
            cipher = PKCS1_OAEP.new(key)
            encrypted = cipher.encrypt(data.encode("utf-8"))
            return base64.b64encode(encrypted).decode("utf-8")
        except Exception as e:
            logger.error(f"RSA 加密失败: {e}")
            raise ValueError(f"RSA 加密失败: {e}") from e

    @staticmethod
    def rsa_decrypt(ciphertext: str, private_key: str) -> str:
        """RSA 私钥解密

        Args:
            ciphertext: Base64 编码的密文
            private_key: PEM 格式私钥

        Returns:
            解密后的明文
        """
        try:
            if not private_key.startswith("-----BEGIN"):
                private_key = f"-----BEGIN RSA PRIVATE KEY-----\n{private_key}\n-----END RSA PRIVATE KEY-----"

            key = RSA.import_key(private_key)
            cipher = PKCS1_OAEP.new(key)
            encrypted = base64.b64decode(ciphertext)
            decrypted = cipher.decrypt(encrypted)
            return decrypted.decode("utf-8")
        except Exception as e:
            logger.error(f"RSA 解密失败: {e}")
            raise ValueError(f"RSA 解密失败: {e}") from e

    @staticmethod
    def generate_aes_key(length: int = 32) -> str:
        """生成随机 AES 密钥

        Args:
            length: 密钥长度（16/24/32）

        Returns:
            Base64 编码的随机密钥
        """
        return base64.b64encode(get_random_bytes(length)).decode("utf-8")

    @staticmethod
    def sha256(data: str) -> str:
        """SHA256 哈希

        Args:
            data: 待哈希的字符串

        Returns:
            小写十六进制哈希值
        """
        return hashlib.sha256(data.encode("utf-8")).hexdigest()
