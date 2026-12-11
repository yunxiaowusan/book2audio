"""给 voice_map.json 批量加 category 字段

严格规则（只标最像旁白的，避免误标）：
- voice_id 含 "audiobook" → narration（这是官方旁白池，最高置信）
- name 含 "旁白" / "narrator" / "storyteller" / "说书" → narration
- name 含 "主播"（如"电台主播"）→ narration

放弃 tags/description 匹配——这些字段描述的是"适用场景"而非"音色本职"，
匹配后会把"适合旁白场景的角色音"也错标为旁白，污染前端筛选。

idempotent：重复跑不破坏已有 category
"""
import json
import re
from pathlib import Path

VOICE_MAP = Path(__file__).parent.parent / "zhongzi" / "clone" / "voice_map.json"

# 严格模式：name 关键词
NARRATION_NAME_PATTERNS = [
    r"旁白",
    r"narrator",
    r"storyteller",
    r"说书",
    r"主播",
    r"广播主持",
]


def is_narration(voice_id: str, info: dict) -> bool:
    voice_id_l = (voice_id or "").lower()
    if "audiobook" in voice_id_l:
        return True

    name = info.get("name", "") or ""
    for pat in NARRATION_NAME_PATTERNS:
        if re.search(pat, name, re.IGNORECASE):
            return True

    return False


def main():
    with open(VOICE_MAP, "r", encoding="utf-8") as f:
        voice_map = json.load(f)

    total = len(voice_map)
    changed = 0
    narration_count = 0
    for vid, info in voice_map.items():
        if not isinstance(info, dict):
            continue
        existing = info.get("category")
        if existing:
            if existing == "narration":
                narration_count += 1
            continue  # 不覆盖

        if is_narration(vid, info):
            info["category"] = "narration"
            narration_count += 1
            changed += 1

    # 备份原文件
    backup = VOICE_MAP.with_suffix(".json.bak")
    if not backup.exists():
        import shutil
        shutil.copy2(str(VOICE_MAP), str(backup))
        print(f"[BACKUP] {backup}")

    # 写回
    with open(VOICE_MAP, "w", encoding="utf-8") as f:
        json.dump(voice_map, f, ensure_ascii=False, indent=2)

    print(f"[OK] voice_map.json 已更新")
    print(f"  总音色数: {total}")
    print(f"  旁白音色数: {narration_count}")
    print(f"  本次新增标 category: {changed}")


if __name__ == "__main__":
    main()
