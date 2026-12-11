# -*- coding: utf-8 -*-
"""验证 JWT / Django / 内部 API 密钥的实际生效值（只读，不写业务数据）"""
import os
import secrets
import sys
import time
from pathlib import Path

# 仓库根目录：从脚本位置推导（tests/e2e/probe_jwt_secret.py → 上两级 = 仓库根），
# 换部署目录不用改代码；也可用环境变量 NOVEL_TTS_ROOT 覆盖。
ROOT = Path(os.environ.get("NOVEL_TTS_ROOT") or Path(__file__).resolve().parent.parent).resolve()
sys.path.insert(0, str(ROOT))

import requests
from jose import jwt

from backend.config import config

print("config.jwt_secret = %r (len=%d)" % (config.jwt_secret, len(config.jwt_secret or "")))

for name in (".jwt_secret", ".django_secret", ".internal_api_key"):
    p = ROOT / "data" / name
    if p.exists():
        txt = p.read_text(encoding="utf-8", errors="ignore").strip()
        print("data/%s 存在，len=%d，前4位=%s" % (name, len(txt), txt[:4]))
    else:
        print("data/%s 不存在" % name)

# ⚠️ 按需修改：必须是 users_user 表里真实存在的用户 id，
#    否则「真实密钥签发(对照)」这一条也会 401，看不出密钥是否生效。
DEMO_UID = "e723140e8dbd4d419e5f1e3b30d7cb14"
payload = {"sub": DEMO_UID, "type": "access", "iat": int(time.time()), "exp": int(time.time()) + 600}


def _effective_secret():
    """取当前生效的 JWT 密钥：config.json 的 auth.jwt_secret，或 data/.jwt_secret"""
    secret = (getattr(config, "jwt_secret", "") or "").strip()
    if secret:
        return secret, "config.json:auth.jwt_secret"
    secret_file = ROOT / "data" / ".jwt_secret"
    if secret_file.exists():
        return secret_file.read_text(encoding="utf-8").strip(), "data/.jwt_secret"
    return "", "（未找到密钥文件）"


_effective, _source = _effective_secret()
print("生效密钥来源：%s" % _source)

cases = [
    ("空密钥伪造", jwt.encode(payload, "", algorithm="HS256")),
    ("随机密钥伪造", jwt.encode(payload, secrets.token_urlsafe(32), algorithm="HS256")),
]
if _effective:
    cases.append(("真实密钥签发(对照)", jwt.encode(payload, _effective, algorithm="HS256")))
else:
    print("跳过「真实密钥签发(对照)」：没找到生效中的密钥")
for label, token in cases:
    r = requests.get("http://127.0.0.1:8001/api/auth/me",
                     headers={"Authorization": "Bearer " + token}, timeout=15)
    print("%-18s -> /api/auth/me HTTP %s | %s" % (label, r.status_code, r.text[:120]))

r = requests.get("http://127.0.0.1:8001/api/auth/me", timeout=15)
print("%-18s -> /api/auth/me HTTP %s | %s" % ("无 token", r.status_code, r.text[:120]))

# 内部 API：FastAPI 侧读取的 key 与 Django 侧是否一致
from backend.auth import django_client
print("FastAPI 侧内部 key 长度 = %d" % len(django_client._get_internal_key() or ""))
