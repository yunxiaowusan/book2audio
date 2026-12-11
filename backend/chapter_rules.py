"""章节匹配规则"""
import json
from typing import List, Dict
from pathlib import Path

# 规则文件路径
RULES_FILE = Path(__file__).parent.parent / "chapter_rules.json"

# 缓存
_rules_cache: List[Dict] = None


def _load_rules() -> List[Dict]:
    """从JSON文件加载规则（带缓存）"""
    global _rules_cache
    if _rules_cache is not None:
        return _rules_cache
    try:
        with open(RULES_FILE, "r", encoding="utf-8") as f:
            _rules_cache = json.load(f)
            return _rules_cache
    except Exception as e:
        print(f"加载章节规则失败: {e}")
        return []


def get_rules() -> List[Dict]:
    """获取所有规则"""
    return _load_rules()


def get_rule_by_id(rule_id: str) -> Dict:
    """根据ID获取规则"""
    rules = _load_rules()
    for rule in rules:
        if rule["id"] == rule_id:
            return rule
    return None


def invalidate_cache():
    """使缓存失效（下次调用将重新加载）"""
    global _rules_cache
    _rules_cache = None
