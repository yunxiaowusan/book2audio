# -*- coding: utf-8 -*-
"""新增/改动接口的端到端验证

覆盖：资料更新 → 订单类型服务端过滤 → 修改密码（有密码/无密码两类账号）
      → 头像上传（正常/伪装/超限/越权路径）→ 头像读取鉴权
⚠️ 支付状态必须轮询：mock 渠道在 payment.mock_pay_delay_seconds 窗口内返回 PAYING。
⚠️ 头像 GET /api/avatars/{filename} 需要登录鉴权，读取时必须带 Authorization 头。

用法：venv312\\Scripts\\python.exe tests\\e2e\\api_e2e2.py
"""
import base64
import json
import random
import sys
import time
import uuid
from pathlib import Path

import requests

API = "http://127.0.0.1:8001/api"
BASE = "http://127.0.0.1:8001"
DEMO_PHONE = "13800138000"
CODE = "123456"

# 充值状态轮询参数：间隔 1 秒，最多 30 秒（要覆盖 mock 渠道的支付延迟）
POLL_INTERVAL = 1.0
POLL_TIMEOUT = 30.0

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)

FAILED = []


def check(name, cond, detail=""):
    ok = bool(cond)
    if not ok:
        FAILED.append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ((" | " + str(detail)) if detail else ""), flush=True)
    return ok


# 手机号验证码登录会自动建号，用户名是纯手机号或 user_<手机号>，不在 e2e* 前缀里，
# 清理脚本按前缀抓不到。原先靠手工往 cleanup_test_data.py 的 TEMP_USERNAMES 里补，
# 每跑一次回归就会在库里留一个孤儿账号。这里改成自己记账，由清理脚本读走并清空。
CREATED_ACCOUNTS_FILE = Path(__file__).resolve().parent / ".created_accounts.json"


def record_created_account(phone):
    """把本次自动建号的手机号追加到记账文件（清理脚本消费后会清空）"""
    phones = []
    if CREATED_ACCOUNTS_FILE.exists():
        try:
            phones = json.loads(CREATED_ACCOUNTS_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            phones = []
    if not isinstance(phones, list):
        phones = []
    if phone not in phones:
        phones.append(phone)
    CREATED_ACCOUNTS_FILE.write_text(json.dumps(phones, ensure_ascii=False), encoding="utf-8")


def call(method, url, token=None, body=None, headers=None, timeout=30):
    h = dict(headers or {})
    if token:
        h["Authorization"] = "Bearer " + token
    return requests.request(method, url, json=body, headers=h, timeout=timeout)


def jcall(method, url, **kw):
    r = call(method, url, **kw)
    try:
        return r, r.json()
    except Exception:
        return r, {"__text__": r.text[:300]}


def poll_recharge_status(token, order_no, timeout=POLL_TIMEOUT, interval=POLL_INTERVAL):
    """轮询充值订单状态直到 SUCCESS（mock 渠道有支付延迟，不能只查一次）

    Returns: (response, json, attempts)
    """
    url = API + "/user/recharge/status/" + order_no
    deadline = time.time() + timeout
    r, d = jcall("GET", url, token=token)
    attempts = 1
    while str(d.get("status") or "").upper() != "SUCCESS" and time.time() < deadline:
        time.sleep(interval)
        r, d = jcall("GET", url, token=token)
        attempts += 1
    return r, d, attempts


def section(t):
    print("=" * 72)
    print(t, flush=True)


def main():
    section("0. 健康检查")
    r, d = jcall("GET", API + "/health")
    check("FastAPI 健康", r.status_code == 200 and d.get("status") == "ok", d)

    section("1. 注册带密码的新用户")
    suffix = uuid.uuid4().hex[:8]
    phone = "137" + str(random.randint(10000000, 99999999))
    password = "Pw!" + suffix + "9a"
    r, d = jcall("POST", API + "/auth/register", body={
        "username": "e2e2_" + suffix,
        "password": password,
        "phone": phone,
        "email": "e2e2_" + suffix + "@test.local",
    })
    check("注册 200", r.status_code == 200, d)
    tok = d.get("access_token")
    if not tok:
        print("注册失败，终止")
        return 1
    print("INFO  用户：e2e2_%s / %s" % (suffix, phone))

    section("2. 资料更新（昵称 + 邮箱）")
    r, d = jcall("GET", API + "/user/profile", token=tok)
    check("GET /user/profile 200", r.status_code == 200, d)
    check("返回 nickname", bool(d.get("nickname")), d.get("nickname"))
    new_nick = "昵称" + suffix[:4]
    r, d = jcall("PUT", API + "/user/profile", token=tok,
                 body={"nickname": new_nick, "email": "u_" + suffix + "@test.local"})
    check("PUT /user/profile 200", r.status_code == 200, d)
    r, d = jcall("GET", API + "/auth/me", token=tok)
    check("昵称已生效", d.get("nickname") == new_nick, d.get("nickname"))
    check("邮箱已生效", d.get("email") == "u_" + suffix + "@test.local", d.get("email"))
    r, d = jcall("PUT", API + "/user/profile", token=tok, body={"nickname": ""})
    check("空昵称被拒 422", r.status_code == 422, r.status_code)

    section("3. 订单类型服务端过滤")
    order_nos = []
    for amount in (6.0, 4.0):
        r, d = jcall("POST", API + "/user/recharge/create", token=tok,
                     body={"amount": amount, "pay_method": "wechat"})
        ono = d.get("order_no")
        order_nos.append(ono)
        r, d = jcall("POST", API + "/user/recharge/pay", token=tok,
                     body={"order_no": ono, "pay_method": "wechat"})
        r, d, attempts = poll_recharge_status(tok, ono)
        check("订单 %s 轮询到 SUCCESS" % amount, str(d.get("status")).upper() == "SUCCESS",
              "attempts=%d status=%s" % (attempts, d.get("status")))
        check("订单 %s 入账" % amount, d.get("paid") is True, d)
    r, d = jcall("GET", API + "/user/orders?page=1&page_size=10", token=tok)
    total_all = int(d.get("total") or 0)
    check("全部订单 total == 2", total_all == 2, d.get("total"))
    r, d = jcall("GET", API + "/user/orders?page=1&page_size=10&order_type=recharge", token=tok)
    check("recharge 过滤 total == 2", int(d.get("total") or 0) == 2, d.get("total"))
    check("recharge 过滤全部为充值单",
          all(i.get("order_type") == "recharge" for i in (d.get("items") or [])),
          [i.get("order_type") for i in (d.get("items") or [])])
    r, d = jcall("GET", API + "/user/orders?page=1&page_size=10&order_type=consumption", token=tok)
    check("consumption 过滤 total == 0", int(d.get("total") or 0) == 0, d.get("total"))
    check("consumption 过滤 items 为空", (d.get("items") or []) == [], d.get("items"))
    r, d = jcall("GET", API + "/user/orders?page=1&page_size=10&order_type=all", token=tok)
    check("order_type=all 等价不过滤", int(d.get("total") or 0) == total_all, d.get("total"))
    r, d = jcall("GET", API + "/user/orders?page=1&page_size=10&order_type=bogus", token=tok)
    check("非法 order_type → 400", r.status_code == 400, d)
    r, d = jcall("GET", API + "/user/orders?page=1&page_size=1", token=tok)
    check("分页 page_size=1 返回 1 条", len(d.get("items") or []) == 1 and int(d.get("total") or 0) == 2, d)

    section("4. 修改密码（有密码账号）")
    r, d = jcall("POST", API + "/user/change-password", token=tok,
                 body={"old_password": "WrongOld123", "new_password": "NewPass123"})
    check("原密码错误 → 400", r.status_code == 400, d)
    check("错误原因可读", "原密码" in str(d.get("detail", "")), d.get("detail"))
    r, d = jcall("POST", API + "/user/change-password", token=tok,
                 body={"old_password": password, "new_password": password})
    check("新旧相同 → 400", r.status_code == 400, d)
    r, d = jcall("POST", API + "/user/change-password", token=tok,
                 body={"old_password": password, "new_password": "NewPass123"})
    check("正确原密码 → 200", r.status_code == 200, d)
    r, d = jcall("POST", API + "/user/change-password", token=tok,
                 body={"old_password": password, "new_password": "Another123"})
    check("旧密码已失效 → 400", r.status_code == 400, d)
    r, d = jcall("POST", API + "/user/change-password", token=tok,
                 body={"old_password": "NewPass123", "new_password": "short"})
    check("新密码过短 → 422", r.status_code == 422, r.status_code)

    section("5. 修改密码（验证码登录账号，无密码）")
    # 手机号验证码登录会自动建号，且密码被置为不可用（set_unusable_password）
    fresh_phone = "136" + str(random.randint(10000000, 99999999))
    r, d = jcall("POST", API + "/auth/phone/send-code", body={"phone": fresh_phone})
    r, d = jcall("POST", API + "/auth/phone/login", body={"phone": fresh_phone, "code": CODE})
    fresh_tok = d.get("access_token")
    check("新手机号登录 200（自动建号）", r.status_code == 200 and bool(fresh_tok),
          d if not fresh_tok else fresh_phone)
    if fresh_tok:
        record_created_account(fresh_phone)
        r, d = jcall("POST", API + "/user/change-password", token=fresh_tok,
                     body={"old_password": "whatever123", "new_password": "NewPass123"})
        check("无密码账号 → 400", r.status_code == 400, d)
        check("提示未设置密码", "未设置密码" in str(d.get("detail", "")), d.get("detail"))
    # 演示账号本身带密码：应走「原密码校验」分支
    r, d = jcall("POST", API + "/auth/phone/login", body={"phone": DEMO_PHONE, "code": CODE})
    demo_tok = d.get("access_token")
    check("演示账号登录 200", r.status_code == 200 and bool(demo_tok), d if not demo_tok else "ok")
    if demo_tok:
        r, d = jcall("POST", API + "/user/change-password", token=demo_tok,
                     body={"old_password": "whatever123", "new_password": "NewPass123"})
        check("带密码账号错误原密码 → 400", r.status_code == 400, d)

    section("6. 头像上传")
    r = requests.post(API + "/user/avatar", headers={"Authorization": "Bearer " + tok},
                      files={"file": ("a.png", PNG_1PX, "image/png")}, timeout=30)
    try:
        d = r.json()
    except Exception:
        d = {"__text__": r.text[:200]}
    check("上传 PNG 200", r.status_code == 200, d)
    avatar_url = d.get("avatar") or ""
    check("返回头像 URL", avatar_url.startswith("/api/avatars/"), avatar_url)
    check("昵称未被覆盖", d.get("nickname") == new_nick, d.get("nickname"))
    if avatar_url:
        path = avatar_url.split("?")[0]
        # 头像读取需要鉴权：必须带 Authorization 头
        r2 = requests.get(BASE + path, headers={"Authorization": "Bearer " + tok}, timeout=30)
        check("头像带 token 读取 200", r2.status_code == 200, r2.status_code)
        check("Content-Type 为 image/png", "image/png" in (r2.headers.get("content-type") or ""),
              r2.headers.get("content-type"))
        check("内容与上传一致", r2.content == PNG_1PX, len(r2.content))
        # 不带 token → 401
        r3 = requests.get(BASE + path, timeout=30)
        check("头像不带 token → 401", r3.status_code == 401, r3.status_code)

    r = requests.post(API + "/user/avatar", headers={"Authorization": "Bearer " + tok},
                      files={"file": ("fake.png", b"this is not an image", "image/png")}, timeout=30)
    check("伪装 PNG → 400", r.status_code == 400, r.text[:160])
    r = requests.post(API + "/user/avatar", headers={"Authorization": "Bearer " + tok},
                      files={"file": ("a.txt", b"hello", "text/plain")}, timeout=30)
    check("非图片类型 → 400", r.status_code == 400, r.text[:160])
    big = PNG_1PX + b"\x00" * (2 * 1024 * 1024 + 1024)
    r = requests.post(API + "/user/avatar", headers={"Authorization": "Bearer " + tok},
                      files={"file": ("big.png", big, "image/png")}, timeout=60)
    check("超过 2MB → 400", r.status_code == 400, r.text[:160])
    r = requests.post(API + "/user/avatar",
                      files={"file": ("a.png", PNG_1PX, "image/png")}, timeout=30)
    check("未鉴权上传 → 401", r.status_code == 401, r.status_code)

    section("7. 头像路径安全（读取需要鉴权）")
    for bad in ("config.json", "..%2f..%2fconfig.json", "abcdef0123456789.png", "a.png"):
        rr = requests.get(BASE + "/api/avatars/" + bad,
                          headers={"Authorization": "Bearer " + tok}, timeout=30)
        check("非法/不存在文件名 %s → 404" % bad, rr.status_code == 404, rr.status_code)
    rr = requests.get(BASE + "/api/avatars/abcdef0123456789.png", timeout=30)
    check("不带 token 读取头像 → 401", rr.status_code == 401, rr.status_code)

    section("结果")
    print("失败项：%d" % len(FAILED))
    for n in FAILED:
        print("  - " + n)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
