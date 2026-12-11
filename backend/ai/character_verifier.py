"""人物验证器 - 验证音色分配是否合理"""
import json
from typing import List, Dict
from pathlib import Path

from ..minimax_client import client
from ..config import config
from .utils import truncate_to_chinese_chars, extract_json


def _extract_json(content: str):
    """从LLM响应中稳健提取JSON对象（委托给 utils.extract_json）"""
    result = extract_json(content)
    return result if result else None


# 音色描述文件路径
VOICE_MAP_FILE = Path(__file__).parent.parent.parent / "zhongzi" / "clone" / "voice_map.json"


def _load_voice_map() -> Dict:
    """加载音色对照表"""
    try:
        with open(VOICE_MAP_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"加载音色对照表失败: {e}")
        return {}


def verify_characters(
    novel_text: str,
    characters: List[Dict]
) -> Dict:
    """验证人物和音色分配（双候选版）

    Args:
        novel_text: 原小说文本（15万字符）
        characters: 人物列表，每个角色含 primary + alternative voice_id 及 description

    Returns:
        验证结果
    """
    # 加载 voice_map，只为了查 description
    voice_map = _load_voice_map()

    def _voice_desc(vid: str) -> str:
        if vid == "need_create":
            return "需自定义音色"
        info = voice_map.get(vid, {})
        name = info.get("name", vid)
        desc = info.get("description", "")
        return f"{name}（{desc}）"

    char_info = ""
    for char in characters:
        names = [char.get("main_name", "")] + char.get("other_names", [])
        names_str = "、".join([n for n in names if n])
        alias_part = f"（别名：{names_str}）" if names_str else ""
        primary = char.get("voice_id", "")
        alt = char.get("alternative_voice_id", "")
        primary_desc = _voice_desc(primary)
        alt_desc = _voice_desc(alt) if alt else "无备选"
        char_info += (
            f"- {char.get('main_name', '')}{alias_part} "
            f"性别：{char.get('gender', 'unknown')}，年龄：{char.get('age_group', 'unknown')}\n"
            f"  推荐音色：{primary} → {primary_desc}\n"
            f"  备选音色：{alt or '无'} → {alt_desc}\n"
        )

    system_prompt = """你是一个专业的中文小说分析验证助手。验证人物分析结果是否准确合理。

## 验证要求

1. **角色完整性**：文本中是否有角色被遗漏或重复
2. **音色匹配**：每个角色有两个候选音色（推荐/备选），判断：
   - 推荐音色是否合适？ → 合适则通过
   - 备选音色是否更合适？ → 若备选更好则换备选
   - 两者都不合适？ → 标记 need_create 并说明原因
3. **信息准确性**：验证人物性别、年龄段是否正确

## ⚠️ 重要：忽略语言标签
候选音色的语言标签（英语、日语、韩语等）不决定它能否读中文。
请只看音色描述中的音质、语气、情绪是否与角色匹配，不要因为语言标签而拒绝一个合适的音色。

## 输出格式

```json
{
  "review_status": "pass/optimize",
  "issues": [
    {
      "type": "missing_character/incorrect_voice/incorrect_info",
      "description": "问题描述",
      "character_name": "相关人物名",
      "suggestion": "建议修改"
    }
  ],
  "corrected_characters": [
    {"main_name": "...", "gender": "...", "age_group": "...", "voice_id": "音色ID或need_create", "voice_prompt": "..."}
  ]
}
```"""

    user_content = f"""请验证以下人物分析结果：

## 已分析的人物
{char_info}

## 小说文本（前7.5万中文字符）
{truncate_to_chinese_chars(novel_text, 75000)}

请检查角色完整性、音色分配是否合理。每个角色有推荐和备选两个音色：
- 推荐音色合适 → 保留推荐
- 备选更合适 → 换备选
- 都不合适 → 设为 need_create"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]

    try:
        response = client.chat_completion(
            messages=messages,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            thinking_budget_tokens=config.thinking_budget_tokens,
            reasoning_effort=config.reasoning_effort
        )
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        result = _parse_response(content)
        return result
    except Exception as e:
        print(f"验证失败: {str(e)}")
        return {"review_status": "retry", "issues": [{"type": "api_error", "description": f"API调用失败: {str(e)}"}], "corrected_characters": []}


def _parse_response(content: str) -> Dict:
    """解析LLM响应"""
    data = _extract_json(content)
    if data is None:
        print(f"JSON提取失败，原始响应前200字符: {content[:200]}")
        return {"review_status": "retry", "issues": [{"type": "parse_error", "description": "JSON解析失败，响应格式异常，需要重新生成"}], "corrected_characters": []}

    result = {
        "review_status": data.get("review_status", "optimize"),
        "issues": data.get("issues", []),
        "corrected_characters": data.get("corrected_characters", [])
    }
    if result["review_status"] == "optimize" and not result["corrected_characters"]:
        result["review_status"] = "retry"
        result["issues"] = [{"type": "parse_error", "description": "验证标记为optimize但未提供corrected_characters，需要重新生成"}]
    return result
