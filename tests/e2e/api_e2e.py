# -*- coding: utf-8 -*-
"""API 端到端验证（开发模式：auth.dev_mode=true 固定验证码 123456；支付走 mock 渠道）

链路：健康 → 手机号登录 → 注册新用户 → 余额 → 充值下单(微信) → 发起支付 → 二维码
      → 轮询入账 → 幂等复查 → 支付宝下单入账 → 渠道回调入账 → 重复回调幂等
      → 订单列表 → 实名(提交/重复/查询) → Token 刷新 → 未鉴权 → 越权访问 → 复付幂等

⚠️ 支付状态必须轮询：config.json 的 payment.mock_pay_delay_seconds（默认 8 秒）会让
   mock 渠道在延迟窗口内查单返回 PAYING，之后才返回 SUCCESS，只查一次必然误判。

用法：venv312\\Scripts\\python.exe tests\\e2e\\api_e2e.py
"""
import random
import sys
import time
import uuid

import requests

API = "http://127.0.0.1:8001/api"
PAY = "http://127.0.0.1:8002"
DEMO_PHONE = "13800138000"
CODE = "123456"

# 充值状态轮询参数：间隔 1 秒，最多 30 秒（要覆盖 mock 渠道的支付延迟）
POLL_INTERVAL = 1.0
POLL_TIMEOUT = 30.0

FAILED = []
SUMMARY = {}


def check(name, cond, detail=""):
    ok = bool(cond)
    if not ok:
        FAILED.append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ((" | " + str(detail)) if detail else ""), flush=True)
    return ok


def call(method, url, token=None, body=None, headers=None, timeout=30):
    h = dict(headers or {})
    if token:
        h["Authorization"] = "Bearer " + token
    return requests.request(method, url, json=body, headers=h, timeout=timeout)


def jcall(method, url, **kw):
    r = call(method, url, **kw)
    try:
        data = r.json()
    except Exception:
        data = {"__text__": r.text[:300]}
    return r, data


def poll_recharge_status(token, order_no, timeout=POLL_TIMEOUT, interval=POLL_INTERVAL):
    """轮询充值订单状态直到 SUCCESS

    mock 渠道在 payment.mock_pay_delay_seconds 窗口内返回 PAYING，
    必须轮询到 SUCCESS 才能判定已支付。

    Returns: (response, json, attempts)
    """
    url = API + "/user/recharge/status/" + order_no
    deadline = time.time() + timeout
    attempts = 0
    r, d = jcall("GET", url, token=token)
    attempts += 1
    while str(d.get("status") or "").upper() != "SUCCESS" and time.time() < deadline:
        time.sleep(interval)
        r, d = jcall("GET", url, token=token)
        attempts += 1
    return r, d, attempts


def section(title):
    print("=" * 72)
    print(title, flush=True)


def main():
    section("0. 健康检查")
    r, d = jcall("GET", API + "/health")
    check("FastAPI /api/health 200", r.status_code == 200 and d.get("status") == "ok", d)
    r, d = jcall("GET", PAY + "/api/health")
    chans = [c.get("name") for c in (d.get("channels") or [])]
    check("支付中台 /api/health 200 且含 mock 渠道", r.status_code == 200 and any("模拟" in str(c) for c in chans), chans)
    check("支付中台 /api/health 含 storage 字段", bool(d.get("storage")), d.get("storage"))

    section("1. 手机号登录（固定验证码 123456）")
    r, d = jcall("POST", API + "/auth/phone/send-code", body={"phone": DEMO_PHONE})
    check("发送验证码 200", r.status_code == 200, d)
    r, d = jcall("POST", API + "/auth/phone/login", body={"phone": DEMO_PHONE, "code": CODE})
    check("登录 200", r.status_code == 200, d)
    demo_tok = d.get("access_token")
    demo_rtok = d.get("refresh_token")
    check("返回 access_token", bool(demo_tok))
    check("返回 refresh_token", bool(demo_rtok))
    if not demo_tok:
        print("登录失败，终止")
        return 1
    r, d = jcall("GET", API + "/auth/me", token=demo_tok)
    check("GET /auth/me 200 且含 id", r.status_code == 200 and d.get("id"), d)
    demo_uid = d.get("id")

    section("2. 注册全新 E2E 用户（资金流全部走这个账号）")
    suffix = uuid.uuid4().hex[:8]
    e2e_phone = "139" + str(random.randint(10000000, 99999999))
    r, d = jcall("POST", API + "/auth/register", body={
        "username": "e2e_" + suffix,
        "password": "Pw!" + suffix + "9a",
        "phone": e2e_phone,
        "email": "e2e_" + suffix + "@test.local",
    })
    check("注册 200", r.status_code == 200, d)
    tok = d.get("access_token")
    rtok = d.get("refresh_token")
    check("注册返回 access_token + refresh_token", bool(tok) and bool(rtok))
    if not tok:
        print("注册失败，终止")
        return 1
    SUMMARY["e2e_phone"] = e2e_phone
    SUMMARY["e2e_username"] = "e2e_" + suffix

    section("3. 余额")
    r, d = jcall("GET", API + "/user/balance", token=tok)
    check("GET /user/balance 200", r.status_code == 200, d)
    b0 = float(d.get("balance") or 0)
    check("新用户余额为 0", abs(b0) < 1e-6, b0)

    section("4. 微信充值下单 → 发起支付 → 二维码")
    r, d = jcall("POST", API + "/user/recharge/create", token=tok,
                 body={"amount": 10.0, "pay_method": "wechat"})
    check("创建充值订单 200", r.status_code == 200, d)
    order1 = d.get("order_no")
    check("返回 order_no(PAY 前缀)", bool(order1) and str(order1).startswith("PAY"), order1)
    check("金额回显 10.0", abs(float(d.get("amount") or 0) - 10.0) < 1e-6, d.get("amount"))

    r, d = jcall("POST", API + "/user/recharge/pay", token=tok,
                 body={"order_no": order1, "pay_method": "wechat"})
    check("发起支付 200", r.status_code == 200, d)
    check("返回 qr_code", bool(d.get("qr_code")), d.get("qr_code"))
    SUMMARY["pay_status_1"] = d.get("status")

    r = call("GET", API + "/user/recharge/qr/" + order1, token=tok)
    png = r.content or b""
    check("二维码 200 且为 PNG", r.status_code == 200 and png[:4] == b"\x89PNG",
          "%s %dB" % (r.headers.get("content-type"), len(png)))

    section("5. 轮询入账 + 幂等")
    r, d, attempts = poll_recharge_status(tok, order1)
    check("状态查询 200", r.status_code == 200, d)
    check("轮询到 status == SUCCESS", str(d.get("status")).upper() == "SUCCESS",
          "attempts=%d status=%s" % (attempts, d.get("status")))
    check("首次入账 paid == true", d.get("paid") is True, d.get("paid"))
    b1 = float(d.get("balance") or 0)
    check("余额 0 → 10.00", abs(b1 - (b0 + 10.0)) < 1e-6, b1)

    r, d = jcall("GET", API + "/user/recharge/status/" + order1, token=tok)
    check("重复查询 paid == false", d.get("paid") is False, d.get("paid"))
    check("余额不变（幂等）", abs(float(d.get("balance") or 0) - b1) < 1e-6, d.get("balance"))

    section("6. 支付宝下单 → 轮询入账")
    r, d = jcall("POST", API + "/user/recharge/create", token=tok,
                 body={"amount": 3.0, "pay_method": "alipay"})
    order3 = d.get("order_no")
    check("支付宝创建订单 200", r.status_code == 200 and bool(order3), d)
    r, d = jcall("POST", API + "/user/recharge/pay", token=tok,
                 body={"order_no": order3, "pay_method": "alipay"})
    check("支付宝发起支付返回 qr_code", r.status_code == 200 and bool(d.get("qr_code")), d)
    r, d, attempts = poll_recharge_status(tok, order3)
    b2 = float(d.get("balance") or 0)
    check("轮询到 status == SUCCESS", str(d.get("status")).upper() == "SUCCESS",
          "attempts=%d status=%s" % (attempts, d.get("status")))
    check("支付宝入账 paid == true 且余额 +3", d.get("paid") is True and abs(b2 - (b1 + 3.0)) < 1e-6, d)

    section("7. 渠道回调入账（支付中台 → FastAPI 回调 → Django 入账）")
    r, d = jcall("POST", API + "/user/recharge/create", token=tok,
                 body={"amount": 5.0, "pay_method": "wechat"})
    order2 = d.get("order_no")
    check("创建第二笔微信订单 200", r.status_code == 200 and bool(order2), d)
    r, d = jcall("POST", API + "/user/recharge/pay", token=tok,
                 body={"order_no": order2, "pay_method": "wechat"})
    check("第二笔发起支付 200", r.status_code == 200, d)

    r = call("POST", PAY + "/api/notify/wechat",
             body={"pay_order_id": order2, "status": "SUCCESS",
                   "channel_order_no": "MOCK" + str(order2)})
    check("渠道回调 200", r.status_code == 200, r.text[:120])
    check("渠道回调返回 SUCCESS", "SUCCESS" in (r.text or "").upper(), r.text[:120])

    r, d = jcall("GET", API + "/user/balance", token=tok)
    b3 = float(d.get("balance") or 0)
    check("回调后余额 +5", abs(b3 - (b2 + 5.0)) < 1e-6, b3)

    r = call("POST", PAY + "/api/notify/wechat",
             body={"pay_order_id": order2, "status": "SUCCESS",
                   "channel_order_no": "MOCK" + str(order2)})
    check("重复渠道回调 200（幂等）", r.status_code == 200, r.text[:120])
    r, d = jcall("GET", API + "/user/balance", token=tok)
    check("重复回调后余额不变", abs(float(d.get("balance") or 0) - b3) < 1e-6, d.get("balance"))

    r, d, attempts = poll_recharge_status(tok, order2)
    check("回调后 status == SUCCESS", str(d.get("status")).upper() == "SUCCESS",
          "attempts=%d status=%s" % (attempts, d.get("status")))
    check("回调已入账 → 再查 paid == false", d.get("paid") is False, d.get("paid"))

    section("8. 订单列表（分页信封）")
    r, d = jcall("GET", API + "/user/orders?page=1&page_size=10", token=tok)
    check("订单列表 200", r.status_code == 200, d)
    for key in ("items", "total", "page", "page_size"):
        check("信封含 %s" % key, key in d, list(d.keys()))
    items = d.get("items") or []
    nos = [str(i.get("order_no")) for i in items]
    check("含 order1", str(order1) in nos, nos)
    check("含 order2", str(order2) in nos, nos)
    check("含 order3", str(order3) in nos, nos)
    check("total >= 3", int(d.get("total") or 0) >= 3, d.get("total"))
    paid_items = [i for i in items if str(i.get("order_no")) in (str(order1), str(order2), str(order3))]
    check("三笔订单均有 paid_at", all(i.get("paid_at") for i in paid_items),
          [(i.get("order_no"), i.get("status"), i.get("paid_at")) for i in paid_items])
    SUMMARY["order_status_values"] = sorted({str(i.get("status")) for i in paid_items})

    section("9. 实名认证")
    r, d = jcall("GET", API + "/user/real-name/status", token=tok)
    check("实名状态查询 200", r.status_code == 200, d)
    existed = bool(d.get("exists"))
    check("新用户未实名", existed is False, d)
    r, d = jcall("POST", API + "/user/real-name/submit", token=tok,
                 body={"real_name": "测试用户", "id_card": "110101199001011234"})
    check("首次提交实名 200", r.status_code == 200, d)
    check("返回待审核状态", d.get("status") in (0, "0", None) or d.get("exists") is True, d)
    r, d = jcall("POST", API + "/user/real-name/submit", token=tok,
                 body={"real_name": "测试用户", "id_card": "110101199001011234"})
    check("重复提交实名 409", r.status_code == 409, d)
    r, d = jcall("GET", API + "/user/real-name/status", token=tok)
    check("实名状态 exists == true", d.get("exists") is True, d)
    check("实名姓名回显", d.get("real_name") == "测试用户", d.get("real_name"))

    section("10. Token 刷新")
    r, d = jcall("POST", API + "/auth/refresh", body={"refresh_token": rtok})
    check("刷新 200", r.status_code == 200, d)
    new_tok = d.get("access_token")
    check("返回新 access_token", bool(new_tok))
    if new_tok:
        r, d = jcall("GET", API + "/auth/me", token=new_tok)
        check("新 token 可访问 /auth/me", r.status_code == 200, d)
    r, d = jcall("POST", API + "/auth/refresh", body={"refresh_token": "not-a-real-token"})
    check("非法 refresh_token → 401", r.status_code == 401, d)

    section("11. 鉴权与越权")
    r, d = jcall("GET", API + "/user/balance")
    check("无 token 访问余额 → 401", r.status_code == 401, d)
    r, d = jcall("GET", API + "/user/recharge/status/" + order1, token=demo_tok)
    check("他人订单状态 → 403", r.status_code == 403, d)
    r = call("GET", API + "/user/recharge/qr/" + order1, token=demo_tok)
    check("他人订单二维码 → 403", r.status_code == 403, r.status_code)
    r, d = jcall("GET", API + "/user/recharge/status/PAY_NOT_EXIST_000", token=tok)
    check("不存在的订单 → 404", r.status_code == 404, d)

    section("12. 已支付订单复付（不得重复入账）")
    r, d = jcall("POST", API + "/user/recharge/pay", token=tok,
                 body={"order_no": order1, "pay_method": "wechat"})
    SUMMARY["repay_http"] = r.status_code
    SUMMARY["repay_body"] = d
    print("INFO  复付响应：%s %s" % (r.status_code, d), flush=True)
    r, d = jcall("GET", API + "/user/recharge/status/" + order1, token=tok)
    r2, d2 = jcall("GET", API + "/user/balance", token=tok)
    check("复付后余额不变", abs(float(d2.get("balance") or 0) - b3) < 1e-6, d2.get("balance"))

    section("结果")
    print("E2E 用户：%s / %s" % (SUMMARY.get("e2e_username"), SUMMARY.get("e2e_phone")))
    print("订单：%s %s %s" % (order1, order2, order3))
    print("订单状态值集合：%s" % SUMMARY.get("order_status_values"))
    print("最终余额：%s（期望 %s）" % (d2.get("balance"), b3))
    print("失败项：%d" % len(FAILED))
    for name in FAILED:
        print("  - " + name)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
