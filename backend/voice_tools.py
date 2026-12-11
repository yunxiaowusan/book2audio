"""Agent 音色搜索工具 - 供 LLM function calling 调用"""
import json
from typing import List, Dict, Optional
from pathlib import Path

# 加载 voice_map
_VOICE_MAP = None
_VOICE_DIR = Path(__file__).parent.parent / "zhongzi" / "clone"


def _load_voice_map() -> Dict:
    global _VOICE_MAP
    if _VOICE_MAP is None:
        path = _VOICE_DIR / "voice_map.json"
        with open(path, "r", encoding="utf-8") as f:
            _VOICE_MAP = json.load(f)
    return _VOICE_MAP


def search_voices(
    keywords: str = "",
    gender: str = "",
    age: str = "",
    limit: int = 15
) -> List[Dict]:
    """按关键词、性别、年龄搜索匹配的音色

    Args:
        keywords: 音色特征描述，如"沉稳、低沉、反派、中年男声"
        gender: 性别过滤 "male" / "female" (会自动映射为中文 "男"/"女")
        age: 年龄过滤 "young" / "middle" / "elderly" / "child" (会自动映射为中文)
        limit: 返回上限

    Returns:
        匹配的音色列表 [{id, name, description, tags}]

    Note:
        语言标签不影响音色质量，所有音色都能朗读中文，因此不提供语言过滤。
    """
    vm = _load_voice_map()
    candidates = []

    # 性别映射：英文 → 中文
    gender_map = {"male": "男", "female": "女"}
    mapped_gender = gender_map.get(gender, gender)

    # 年龄映射：英文 → 中文
    age_map = {"young": "青年", "middle": "中年", "elderly": "老年", "child": "儿童"}
    mapped_age = age_map.get(age, age)

    for vid, info in vm.items():
        tags = info.get("tags", [])
        name = info.get("name", "")
        description = info.get("description", "")

        # 性别过滤
        if mapped_gender and mapped_gender not in tags:
            continue
        # 年龄过滤
        if mapped_age and mapped_age not in tags:
            continue

        # 关键词匹配：description 权重 3，name 权重 2，tags 权重 1
        score = 0
        if keywords:
            desc_lower = description.lower()
            name_lower = name.lower()
            tags_text = ' '.join(tags).lower()
            for kw in keywords.lower().replace("，", " ").replace("、", " ").split():
                kw = kw.strip()
                if not kw:
                    continue
                if kw in desc_lower:
                    score += 3
                elif kw in name_lower:
                    score += 2
                elif kw in tags_text:
                    score += 1
            if score == 0:
                continue
        else:
            score = 1

        candidates.append({
            "id": vid,
            "name": name,
            "description": description,
            "tags": tags,
            "_score": score,
            "_has_keyword": bool(keywords)
        })

    if keywords:
        candidates.sort(key=lambda x: (-x["_score"], x["id"]))
    else:
        candidates.sort(key=lambda x: x["id"])

    result = candidates[:limit]
    # 清理内部字段
    for r in result:
        del r["_score"]
        del r["_has_keyword"]

    return result


# function calling schema（供 LLM 使用）
TOOL_SCHEMA = {
    "name": "search_voices",
    "description": "搜索匹配角色性格、年龄、性别的音色。根据角色的特征描述返回最匹配的音色列表。重要：音色的语言标签（英语、日语、韩语等）不影响其朗读中文的能力，所有音色都能流利朗读中文，请忽略语言标签，专注根据音质、语气、情绪特征来搜索。每次可以传入不同的关键词组合来寻找最合适的音色。",
    "input_schema": {
        "type": "object",
        "properties": {
            "keywords": {
                "type": "string",
                "description": "音色特征描述关键词，用空格或逗号分隔，如'沉稳 低沉 反派 磁性 旁白 男声'。专注描述音质和情绪特征，不要考虑语言。"
            },
            "gender": {
                "type": "string",
                "enum": ["", "male", "female"],
                "description": "性别过滤：male 或 female"
            },
            "age": {
                "type": "string",
                "enum": ["", "young", "middle", "elderly", "child"],
                "description": "年龄过滤"
            },
            "limit": {
                "type": "integer",
                "description": "返回上限"
            }
        },
        "required": ["keywords"]
    }
}
