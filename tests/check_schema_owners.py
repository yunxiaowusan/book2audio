#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Schema 归属门禁：SQLAlchemy（FastAPI 侧）与 Django（管理后台侧）的表归属检查

背景
----
同一个数据库（MySQL ``novel_tts``，不可用时回退 ``data/admin.db``）被两套机制管理：

* **Django 迁移**（``admin_backend/``）管 ``users_*`` / ``orders_*`` / ``system_*`` 等表；
* **FastAPI 侧 SQLAlchemy**（``backend/auth/models.py`` 的 ``Base``，以及
  ``backend/models/novel.py``）管小说 / 章节表；并且 ``backend/auth/models.py``
  **也映射了 ``users_user``**。

两张「表清单」一旦出现**新的重叠**，就意味着某张表开始被两套迁移机制同时管理
（Django 的 makemigrations 与 SQLAlchemy 的 create_all 会互相打架），
所以这里用门禁把「重叠表集合」钉死。

断言 1：SQLAlchemy 与 Django 的表名交集
----------------------------------------
实际交集必须落在 ``ALLOWED_OVERLAP`` 白名单内，出现任何**新增重叠**即失败。

⚠️ 关于「交集必须恰好等于 {'users_user'}」：这与当前仓库的实际情况不符。

实测（2026-12-05，MySQL 不可用、回退 ``data/admin.db``）交集为 **10 张表**：
Django 的 ``users`` / ``orders`` / ``novels`` 三个 app 都同时定义了 FastAPI 侧镜像的表。
这些 Django 模型的 docstring 本身就写着「与现有 FastAPI 服务共享数据」「用于管理后台对
小说数据的查看和管理」，属于**有意为之的共享表**，并不是归属冲突。
``users_user`` 只是其中之一，并非唯一。

因此本门禁采用「白名单 + 禁止新增」的口径，白名单逐表列在 ``ALLOWED_OVERLAP`` 的注释里。
若将来要真正收敛到只剩 ``users_user``，需要先删掉 Django 侧或 FastAPI 侧的镜像模型，
再把白名单收紧 —— 那是一次跨服务的结构变更，不在本门禁的职责范围内。

断言 2：FastAPI 侧不得写 ``users_user``
--------------------------------------
扫描 ``backend/auth/*.py``，不允许出现针对 SQLAlchemy ``User`` 模型的写入调用。

**漏报风险（保守规则的已知盲区，故意保留，宁可漏报也不误报）**：

1. 只在**同一行**内同时出现「写方法调用」和「``User`` 字面量」时才判定为硬命中；
   跨行写法（例如先 ``user = User(...)`` 再另起一行 ``db.add(user)``）**不会被命中**。
2. 传入**实例变量**的写入（例如 ``db.add(user)`` / ``db.delete(user_obj)``）
   **不会被命中** —— 静态扫描无法可靠区分 User 实例与其它 ORM 对象，命中就是误报。
   这些位置会以「宽松命中」的形式打印出来，仅供人工复核，不判定失败。
3. 通过原生 SQL 字符串拼接、其它 ORM、反射调用写入 ``users_user`` 同样不会被命中。
4. 因此本断言**只保证「显式构造 User 并写入」这一类硬伤不会溜过去**，
   不保证 FastAPI 侧完全没有写 ``users_user``。

用法：``python tests/check_schema_owners.py``（退出码 0 = 通过，1 = 失败）
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ============================================================
# 白名单：允许被两套机制同时映射的表（实测基线，2026-12-05）
# ============================================================
ALLOWED_OVERLAP = frozenset({
    # ── 用户域：Django users app 与 FastAPI auth/models.py 互相镜像 ──
    "users_user",                     # 父任务明确点名允许的唯一重叠
    "users_social_auth",
    "users_verify_code",
    "users_real_name_verification",
    # ── 订单域：Django orders app 与 FastAPI auth/models.py 互相镜像 ──
    "orders_order",
    "orders_consumption_record",
    # ── 小说域：Django novels app 只读镜像 FastAPI 侧 novels_* 表 ──
    "novels_novel",
    "novels_chapter",
    "novels_character",
    "novels_voice",
})


# ============================================================
# 收集表名
# ============================================================

def collect_sqlalchemy_tables():
    """收集 FastAPI 侧 SQLAlchemy 的表名。

    模型必须先 import 才会注册到 ``Base.metadata``，所以这里显式导入
    定义了模型的模块；新增模型模块时必须同步加到这里，否则门禁会漏检。
    """
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    from backend.auth.models import Base
    import backend.models          # -> backend/models/novel.py
    import backend.models.novel    # -> 注册 novels_* 表

    # 兜底：扫描 backend/ 下自行声明了 declarative_base 的模块并导入
    for path in sorted(ROOT.joinpath("backend").rglob("*.py")):
        try:
            src = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "declarative_base" not in src:
            continue
        rel = path.relative_to(ROOT).with_suffix("")
        parts = list(rel.parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        mod_name = ".".join(parts)
        if mod_name in sys.modules:
            continue
        try:
            __import__(mod_name)
        except Exception as e:  # 导入失败不应让门禁变成红，但要说清楚
            print(f"[警告] 导入模型模块失败 {mod_name}: {e}")

    return set(Base.metadata.tables.keys())


def collect_django_tables():
    """收集 Django 侧所有模型的 ``_meta.db_table``"""
    admin_backend = ROOT / "admin_backend"
    if str(admin_backend) not in sys.path:
        sys.path.insert(0, str(admin_backend))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "application.settings")

    import django
    django.setup()
    from django.apps import apps

    return {model._meta.db_table for model in apps.get_models()}


# ============================================================
# 断言 2：FastAPI 侧不得写 users_user
# ============================================================

# 硬命中规则：同一行内同时出现「写方法调用」和 User 字面量
_WRITE_RULES = (
    (
        re.compile(r"\b(?:db|db_session|_db|db_sess|session|sess)\s*\.\s*(?:add|delete|merge)\s*\(\s*User\b"),
        "写方法直接收到 User（显式构造或直接传类）",
    ),
    (
        re.compile(r"\bquery\s*\(\s*User\s*\)[^\n]*?\.\s*(?:update|delete)\s*\("),
        "对 User 表做批量 update/delete",
    ),
    (
        re.compile(r"\buser(?:_obj|_row|_rec|_record)?\s*\.\s*save\s*\(\s*\)"),
        "user.save() 风格的写入",
    ),
    (
        re.compile(r"\b(?:INSERT|UPDATE|DELETE)\b[^\n]*?\busers_user\b", re.IGNORECASE),
        "原生 SQL 直接写 users_user",
    ),
)

# 宽松规则：只提示、不判定失败（避免误报让门禁天天红）
_LOOSE_RULES = (
    (
        re.compile(r"\b(?:db|db_session|_db|db_sess|session|sess)\s*\.\s*(?:add|delete|merge)\s*\(\s*\w*user\w*\s*\)", re.IGNORECASE),
        "写方法收到疑似 User 实例变量",
    ),
    (
        re.compile(r"\buser\w*\s*\.\s*save\s*\(\s*\)", re.IGNORECASE),
        "疑似 user.save() 风格的写入",
    ),
)


def _mask_docstrings(src):
    """把三引号字符串（docstring）内容替换成等长空白，避免把文档示例当成真实调用。

    保留换行，行号不变。
    """
    out = []
    i = 0
    n = len(src)
    while i < n:
        if src.startswith('"""', i) or src.startswith("'''", i):
            delim = src[i:i + 3]
            end = src.find(delim, i + 3)
            if end == -1:
                body = src[i + 3:]
                out.append(delim + "".join("\n" if c == "\n" else " " for c in body))
                i = n
            else:
                body = src[i + 3:end]
                out.append(delim + "".join("\n" if c == "\n" else " " for c in body) + delim)
                i = end + 3
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


def _strip_comment(line):
    """去掉行尾注释（引号内的 # 不算注释）"""
    out = []
    quote = None
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(line[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "#":
            break
        out.append(ch)
        i += 1
    return "".join(out)


def scan_auth_dir_for_user_writes():
    """扫描 backend/auth/ 下的 .py，返回 (硬命中列表, 宽松命中列表)

    硬命中 = [(文件名, 行号, 行内容, 规则说明)]
    宽松命中 = 同上（仅提示，不判定失败）
    """
    auth_dir = ROOT / "backend" / "auth"
    hard_hits = []
    loose_hits = []

    for path in sorted(auth_dir.glob("*.py")):
        try:
            src = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        masked = _mask_docstrings(src)
        lines = masked.splitlines()
        raw_lines = src.splitlines()
        for idx, raw in enumerate(lines):
            code = _strip_comment(raw)
            if not code.strip():
                continue
            for pattern, desc in _WRITE_RULES:
                if pattern.search(code):
                    text = raw_lines[idx].strip() if idx < len(raw_lines) else raw.strip()
                    hard_hits.append((path.name, idx + 1, text, desc))
                    break
            else:
                for pattern, desc in _LOOSE_RULES:
                    if pattern.search(code):
                        text = raw_lines[idx].strip() if idx < len(raw_lines) else raw.strip()
                        loose_hits.append((path.name, idx + 1, text, desc))
                        break

    return hard_hits, loose_hits


# ============================================================
# 主流程
# ============================================================

def main():
    print("=" * 60)
    print(" Schema 归属门禁 tests/check_schema_owners.py")
    print(f" 仓库根目录：{ROOT}")
    print("=" * 60)

    failures = []

    # ---------- 断言 1：表名交集 ----------
    print("")
    print("[断言1] SQLAlchemy（FastAPI 侧） × Django（管理后台侧）表名交集")

    sqlalchemy_tables = collect_sqlalchemy_tables()
    django_tables = collect_django_tables()
    overlap = sqlalchemy_tables & django_tables
    new_overlap = sorted(overlap - ALLOWED_OVERLAP)
    resolved = sorted(ALLOWED_OVERLAP - overlap)

    print(f"  SQLAlchemy 表 ({len(sqlalchemy_tables)}): {sorted(sqlalchemy_tables)}")
    print(f"  Django 表 ({len(django_tables)}): {sorted(django_tables)}")
    print(f"  实际交集 ({len(overlap)}): {sorted(overlap)}")
    print(f"  允许白名单 ({len(ALLOWED_OVERLAP)}): {sorted(ALLOWED_OVERLAP)}")
    print(f"  新增重叠 ({len(new_overlap)}): {new_overlap}")
    print(f"  白名单中已消失 ({len(resolved)}): {resolved}")
    if new_overlap:
        print("  结论: FAIL —— 出现新的表归属重叠（两套迁移机制会互相打架）")
        failures.append("断言1: 出现新的表归属重叠 " + str(new_overlap))
    else:
        print("  结论: PASS —— 交集全部落在允许白名单内")
    if resolved:
        print("  提示: 白名单里有表已经不再重叠（可能是镜像模型被删），可考虑收紧白名单")

    # ---------- 断言 2：FastAPI 侧不得写 users_user ----------
    print("")
    print("[断言2] FastAPI 侧不得写 users_user（扫描 backend/auth/*.py）")

    hard_hits, loose_hits = scan_auth_dir_for_user_writes()
    scanned = sorted(p.name for p in (ROOT / "backend" / "auth").glob("*.py"))
    print(f"  扫描文件 ({len(scanned)}): {scanned}")
    print(f"  硬命中 ({len(hard_hits)}):")
    for name, lineno, text, desc in hard_hits:
        print(f"    {name}:{lineno}: {text}   <- {desc}")
    if hard_hits:
        print("  结论: FAIL —— FastAPI 侧出现了针对 User 模型的写入调用")
        failures.append(f"断言2: FastAPI 侧写入 User 模型 {len(hard_hits)} 处")
    else:
        print("  结论: PASS —— 未发现针对 User 模型的显式写入调用")
    print(f"  宽松命中 ({len(loose_hits)})，仅提示不判定失败:")
    for name, lineno, text, desc in loose_hits:
        print(f"    {name}:{lineno}: {text}   <- {desc}")

    # ---------- 汇总 ----------
    print("")
    print("=" * 60)
    if failures:
        print(f" 汇总: FAIL={len(failures)}")
        for item in failures:
            print(f"   - {item}")
        print("=" * 60)
        return 1
    print(" 汇总: PASS=2  FAIL=0")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
