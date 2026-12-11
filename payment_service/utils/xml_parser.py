"""XML 解析工具模块

微信支付 V2 接口使用 XML 格式进行数据交换，本模块提供 XML 与字典的相互转换。
"""

import xml.etree.ElementTree as ET
from typing import Dict, Optional, Union
from xml.dom import minidom

from .logger import get_logger

logger = get_logger(__name__)


class XmlParser:
    """XML 解析工具类"""

    @staticmethod
    def dict_to_xml(data: Dict[str, str], root_tag: str = "xml") -> str:
        """将字典转换为 XML 字符串

        Args:
            data: 待转换的字典
            root_tag: 根元素标签名

        Returns:
            XML 字符串
        """
        root = ET.Element(root_tag)
        for key, value in data.items():
            if value is not None and value != "":
                child = ET.SubElement(root, key)
                child.text = str(value)

        # 转换为字符串并格式化
        rough_string = ET.tostring(root, encoding="unicode")
        return rough_string

    @staticmethod
    def xml_to_dict(xml_str: str) -> Dict[str, str]:
        """将 XML 字符串转换为字典

        Args:
            xml_str: XML 字符串

        Returns:
            解析后的字典
        """
        result = {}
        try:
            root = ET.fromstring(xml_str)
            for child in root:
                # 处理 CDATA 和普通文本
                text = child.text or ""
                result[child.tag] = text.strip()
        except ET.ParseError as e:
            logger.error(f"XML 解析失败: {e}")
            raise ValueError(f"XML 解析失败: {e}") from e

        return result

    @staticmethod
    def parse_wechat_notify(xml_str: str) -> Dict[str, str]:
        """解析微信支付回调 XML

        Args:
            xml_str: 微信回调的 XML 数据

        Returns:
            解析后的参数字典

        Raises:
            ValueError: XML 解析失败时抛出
        """
        try:
            result = XmlParser.xml_to_dict(xml_str)
            logger.debug(f"微信回调参数: {result}")
            return result
        except Exception as e:
            logger.error(f"解析微信回调失败: {e}")
            raise

    @staticmethod
    def build_wechat_response(return_code: str, return_msg: str,
                               result_code: Optional[str] = None,
                               err_code: Optional[str] = None,
                               err_msg: Optional[str] = None) -> str:
        """构建微信支付响应 XML

        Args:
            return_code: 返回状态码（SUCCESS/FAIL）
            return_msg: 返回信息
            result_code: 业务结果（SUCCESS/FAIL）
            err_code: 错误代码
            err_msg: 错误信息

        Returns:
            XML 响应字符串
        """
        data = {
            "return_code": return_code,
            "return_msg": return_msg,
        }
        if result_code:
            data["result_code"] = result_code
        if err_code:
            data["err_code"] = err_code
        if err_msg:
            data["err_msg"] = err_msg

        return XmlParser.dict_to_xml(data)

    @staticmethod
    def build_success_response() -> str:
        """构建微信支付成功响应

        Returns:
            成功响应 XML 字符串
        """
        return XmlParser.build_wechat_response("SUCCESS", "OK")

    @staticmethod
    def build_fail_response(msg: str = "FAIL") -> str:
        """构建微信支付失败响应

        Args:
            msg: 失败信息

        Returns:
            失败响应 XML 字符串
        """
        return XmlParser.build_wechat_response("FAIL", msg)
