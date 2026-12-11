"""AI 模块共享工具函数"""
import json
import re


def truncate_to_chinese_chars(text: str, max_chinese_chars: int) -> str:
    """截取文本到指定中文字符数

    Args:
        text: 原文文本
        max_chinese_chars: 最大中文字符数

    Returns:
        截取后的文本
    """
    chinese_count = 0
    for i, char in enumerate(text):
        if '一' <= char <= '鿿':
            chinese_count += 1
        if chinese_count >= max_chinese_chars:
            return text[:i + 1]
    return text


def _fix_unescaped_quotes(json_str: str) -> str:
    """修复 JSON 字符串中未转义的引号

    Args:
        json_str: JSON 字符串

    Returns:
        修复后的 JSON 字符串
    """
    # 使用状态机解析 JSON 字符串，找到字符串值中的未转义引号
    result = []
    in_string = False
    in_value = False
    escape_next = False
    i = 0

    while i < len(json_str):
        char = json_str[i]

        if escape_next:
            result.append(char)
            escape_next = False
            i += 1
            continue

        if char == '\\':
            result.append(char)
            escape_next = True
            i += 1
            continue

        if char == '"':
            if not in_string:
                # 进入字符串
                in_string = True
                result.append(char)
            else:
                # 检查下一个字符是否是有效的 JSON 分隔符
                next_char = json_str[i + 1] if i + 1 < len(json_str) else ''
                if next_char in [':', ',', '}', ']', ' ', '\n', '\r', '\t', '']:
                    # 这是字符串结束
                    in_string = False
                    result.append(char)
                else:
                    # 这是字符串中的未转义引号，转义它
                    result.append('\\"')
            i += 1
            continue

        result.append(char)
        i += 1

    return ''.join(result)


def extract_json(text: str) -> dict:
    """从文本中提取 JSON 对象

    Args:
        text: 可能包含 JSON 的文本

    Returns:
        解析后的字典，如果提取失败返回空字典
    """
    if not text:
        return {}

    # 尝试直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取 ```json ... ``` 代码块
    json_match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
    if json_match:
        json_str = json_match.group(1)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            # 尝试修复未转义的引号
            try:
                fixed_json = _fix_unescaped_quotes(json_str)
                return json.loads(fixed_json)
            except json.JSONDecodeError:
                pass

    # 尝试提取 { ... } 或 [ ... ]
    for pattern in [r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', r'\[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]']:
        matches = re.findall(pattern, text, re.DOTALL)
        for match in matches:
            try:
                result = json.loads(match)
                if isinstance(result, (dict, list)):
                    return result
            except json.JSONDecodeError:
                # 尝试修复未转义的引号
                try:
                    fixed_json = _fix_unescaped_quotes(match)
                    result = json.loads(fixed_json)
                    if isinstance(result, (dict, list)):
                        return result
                except json.JSONDecodeError:
                    continue

    # 尝试使用 raw_decode
    try:
        decoder = json.JSONDecoder()
        obj, _ = decoder.raw_decode(text)
        return obj
    except (json.JSONDecodeError, ValueError):
        pass

    # 最后尝试修复整个文本
    try:
        fixed_text = _fix_unescaped_quotes(text)
        return json.loads(fixed_text)
    except json.JSONDecodeError:
        pass

    return {}
