"""人物分析器 - 使用LLM分析小说章节识别人物并分配音色"""
import json
from typing import List, Dict, Optional, Set
from pathlib import Path

from ..minimax_client import client
from ..config import config
from ..locks import voice_map_lock
from .utils import truncate_to_chinese_chars, extract_json


def _extract_json(content: str):
    """从LLM响应中稳健提取JSON对象（委托给 utils.extract_json）"""
    result = extract_json(content)
    return result if result else None

# 音色描述文件路径（统一使用voice_map.json）
VOICE_MAP_FILE = Path(__file__).parent.parent.parent / "zhongzi" / "clone" / "voice_map.json"


def _load_voice_descriptions() -> Dict:
    """加载音色描述（线程安全）"""
    try:
        with voice_map_lock:
            with open(VOICE_MAP_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"加载音色描述失败: {e}")
        return {}


def _get_valid_voice_ids(voice_desc: Dict = None) -> Set[str]:
    """获取 voice_map 中所有有效的音色ID"""
    if voice_desc is None:
        voice_desc = _load_voice_descriptions()
    return set(voice_desc.keys())


def _build_voice_list(voice_desc: Dict) -> str:
    """构建音色列表文本"""
    lines_male = []
    lines_female = []
    lines_special = []

    for vid, info in voice_desc.items():
        if not isinstance(info, dict):
            continue
        name = info.get("name", vid)
        desc = info.get("description", "")
        gender = info.get("gender", "unknown")

        line = f"- {vid}: {name}（{desc}）"

        if gender == "male":
            lines_male.append(line)
        elif gender == "female":
            lines_female.append(line)
        else:
            lines_special.append(line)

    lines = []
    if lines_male:
        lines.append("### 男声")
        lines.extend(lines_male)
    if lines_female:
        lines.append("### 女声")
        lines.extend(lines_female)
    if lines_special:
        lines.append("### 特殊音色")
        lines.extend(lines_special)

    return "\n".join(lines)


def _build_system_prompt(used_voices: Set[str] = None) -> str:
    """构建系统提示词（Agent版）"""
    used_info = ""
    if used_voices:
        used_info = f"\n\n已使用的音色（尽量避免分配给太多不同角色）：\n{', '.join(sorted(used_voices))}\n"

    return f"""你是一个专业的中文小说分析助手。你的任务是仔细阅读小说章节内容，识别所有出现的人物角色，并为每个角色分配合适的音色。

## 可用工具
你可以使用 search_voices 工具来搜索匹配角色的音色。步骤如下：
1. 先分析文本，识别所有角色的特征（性别、年龄、性格等）
2. 对每个角色，调用 search_voices 传入角色特征关键词搜索匹配的音色
3. 查看搜索结果的 name+description，选择最合适的音色
4. 如果搜索结果不理想，可调整关键词重新搜索
5. 最终在输出 JSON 中给出每个角色的 voice_id

## ⚠️ 重要：忽略语言标签
音色库中的语言标签（英语、日语、韩语等）仅用于标注音色来源，完全不影响其为中文配音的能力。
选中了一个英语标签的音色用来读中文，是完全正确的。请专注于音色描述中的**音质、语气、情绪特征**是否匹配角色人设。

{used_info}
## 分析要求

1. **识别人物**：找出所有有名字的人物角色，包括正式人名、小名/昵称、化名/伪装名、称号/代号

2. **判断真实身份**：如果同一人物有多个名字，请合并为同一人物。
   - main_name 是主要名字，other_names 包含其他名字
   - 一个人伪装成另一个人时，他并不被认为是另一个人

3. **分析人物特征**：性别（male/female/unknown）、年龄段（child/young/middle/elderly/unknown）

4. **音色分配**：
   - 使用 search_voices 搜索匹配音色，关键词应侧重描述音色特征而非语言
   - 如果没有合适的音色，设置 voice_id 为 "need_create"，并在 voice_prompt 中描述理想音色（约40字）
   - 同一音色尽量不要分配给太多人物
   - 若已有分配结果，保持一致性

5. **输出格式（最后一步）**：当所有音色都搜索完毕后，输出以下JSON：

```json
{{
  "characters": [
    {{
      "main_name": "主要人名",
      "other_names": ["其他名字1", "其他名字2"],
      "gender": "male/female/unknown",
      "age_group": "child/young/middle/elderly/unknown",
      "voice_id": "首选音色ID或need_create",
      "alternative_voice_id": "备选音色ID（如果没有备选则为空字符串）",
      "voice_prompt": "音色描述（仅voice_id为need_create时填写）"
    }}
  ]
}}
```"""


def analyze_chapters(
    chapters_text: List[Dict[int, str]],
    used_voices: Optional[Set[str]] = None,
    existing_characters: Optional[List[Dict]] = None,
    verification_issues: Optional[List[Dict]] = None
) -> List[Dict]:
    """分析多个章节内容，识别人物并分配音色（Agent版：使用 search_voices 工具）

    Args:
        chapters_text: 章节内容列表 [{chapter_id: text}, ...]
        used_voices: 已使用的音色ID集合
        existing_characters: 已有音色分配结果（用于后续批次）
        verification_issues: 验证问题列表（用于优化）

    Returns:
        人物列表
    """
    voice_desc = _load_voice_descriptions()
    valid_ids = _get_valid_voice_ids(voice_desc)

    if used_voices is None:
        used_voices = set()
    used_voices = {v for v in used_voices if v in valid_ids or v == "need_create"}

    all_characters = []

    for chapter_batch in chapters_text:
        characters = _analyze_batch(chapter_batch, used_voices, existing_characters, verification_issues)
        for char in characters:
            vid = char.get("voice_id")
            if vid and (vid in valid_ids or vid == "need_create"):
                used_voices.add(vid)
        all_characters.extend(characters)

    return all_characters


def _analyze_batch(
    chapter_batch: Dict[int, str],
    used_voices: Set[str],
    existing_characters: Optional[List[Dict]] = None,
    verification_issues: Optional[List[Dict]] = None
) -> List[Dict]:
    """分析一批章节（Agent模式：多轮工具调用）"""
    from ..voice_tools import search_voices, TOOL_SCHEMA

    user_content = "请分析以下小说章节内容，识别所有人物角色并分配音色：\n\n"

    if existing_characters:
        user_content += "## 已有人物音色分配（请保持一致性）\n"
        for char in existing_characters:
            names = [char.get("main_name", "")] + char.get("other_names", [])
            names_str = "、".join([n for n in names if n])
            voice_id = char.get("voice_id", "")
            alias_part = f"（别名：{names_str}）" if names_str else ""
            user_content += f"- {char.get('main_name', '')}{alias_part} voice_id: {voice_id}\n"
        user_content += "\n"

    if verification_issues:
        user_content += "## 验证问题（请参考修正）\n"
        for issue in verification_issues:
            user_content += f"- {issue.get('description', '')}\n"
        user_content += "\n"

    for chapter_id, text in chapter_batch.items():
        truncated_text = truncate_to_chinese_chars(text, 75000)
        user_content += f"=== 第{chapter_id}章 ===\n{truncated_text}\n\n"

    system_prompt = _build_system_prompt(used_voices)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]

    max_turns = 40  # 工具调用轮次上限
    for turn in range(max_turns):
        try:
            response = client.chat_completion(
                messages=messages,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                thinking_budget_tokens=config.thinking_budget_tokens,
                reasoning_effort=config.reasoning_effort,
                tools=[TOOL_SCHEMA]
            )

            stop_reason = response.get("stop_reason", "")
            msg = response.get("choices", [{}])[0].get("message", {})
            content = msg.get("content", "")
            tool_use = msg.get("tool_use", {})
            tool_use_id = tool_use.pop("tool_use_id", "") if tool_use else ""

            if stop_reason == "tool_use" and tool_use:
                name = tool_use.get("name", "")

                # 执行搜索
                print(f"[Agent] 搜索音色: {tool_use}")
                results = search_voices(**{k: v for k, v in tool_use.items() if k != "name"})
                result_text = json.dumps(results, ensure_ascii=False)
                if not results:
                    result_text = "未找到匹配音色，请调整关键词重试"

                # Anthropic 格式：assistant 消息带 tool_use block
                messages.append({
                    "role": "assistant",
                    "content": [{"type": "tool_use", "id": tool_use_id, "name": name, "input": {k: v for k, v in tool_use.items() if k != "name"}}]
                })
                # Anthropic 格式：user 消息带 tool_result block
                messages.append({
                    "role": "user",
                    "content": [{"type": "tool_result", "tool_use_id": tool_use_id, "content": result_text}]
                })
                continue

            # 非工具调用 → 解析最终结果
            characters = _parse_response(content)
            return characters

        except Exception as e:
            print(f"分析章节失败 (turn {turn}): {str(e)}")
            return []

    print("[Agent] 达到最大轮次，强制返回")
    return []


def _parse_response(content: str) -> List[Dict]:
    """解析LLM响应"""
    data = _extract_json(content)
    if data is None:
        print(f"JSON提取失败，原始响应前200字符: {content[:200]}")
        return []

    characters = data.get("characters", [])

    valid_ids = _get_valid_voice_ids()

    validated = []
    for char in characters:
        if not char.get("main_name"):
            continue

        voice_id = char.get("voice_id") or ""
        voice_prompt = char.get("voice_prompt", "")

        # 验证音色ID：只允许 voice_map 中存在的ID或 need_create
        if voice_id not in valid_ids and voice_id != "need_create":
            # LLM 分配了无效音色 → 转为 need_create
            desc = char.get("voice_prompt", "") or f"{char.get('gender','unknown')}声{char.get('age_group','unknown')}"
            voice_id = "need_create"
            if not voice_prompt:
                voice_prompt = desc
            print(f"  [修正] {char['main_name']}: 无效音色 {char.get('voice_id')} → need_create")

        validated.append({
            "main_name": char["main_name"],
            "other_names": char.get("other_names", []),
            "gender": char.get("gender", "unknown"),
            "age_group": char.get("age_group", "unknown"),
            "voice_id": voice_id,
            "alternative_voice_id": char.get("alternative_voice_id", ""),
            "voice_prompt": voice_prompt
        })

    return validated
