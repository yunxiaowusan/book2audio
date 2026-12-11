# -*- coding: utf-8 -*-
"""管理后台浏览器实测（Playwright + Edge）

覆盖：登录 → 14 个业务页面逐页加载 → 收集控制台错误 / 页面异常 / 4xx-5xx 请求
截图输出：tests/e2e/shots/admin_*.png
用法：venv312\\Scripts\\python.exe tests\\e2e\\admin_browser.py
"""
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

BASE = "http://localhost:15201"
HERE = os.path.dirname(os.path.abspath(__file__))
SHOT_DIR = os.path.join(HERE, "shots")
os.makedirs(SHOT_DIR, exist_ok=True)

PAGES = [
    ("dashboard", "/dashboard"),
    ("system_user", "/system/user"),
    ("system_role", "/system/role"),
    ("system_menu", "/system/menu"),
    ("system_log", "/system/log"),
    ("business_novel", "/business/novel"),
    ("business_voice", "/business/voice"),
    ("business_order", "/business/order"),
    ("business_verification", "/business/verification"),
    ("finance_statistics", "/finance/statistics"),
    ("finance_recharge", "/finance/recharge"),
    ("finance_consumption", "/finance/consumption"),
    ("monitor_system", "/monitor/system"),
    ("monitor_service", "/monitor/service"),
]

FAILED = []


def check(name, cond, detail=""):
    ok = bool(cond)
    if not ok:
        FAILED.append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ((" | " + str(detail)) if detail else ""), flush=True)
    return ok


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()

        console_errors = []
        page_errors = []
        bad_responses = []
        failed_requests = []

        page.on("console", lambda m: console_errors.append((m.type, m.text)) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.on("response", lambda r: bad_responses.append((r.status, r.url)) if r.status >= 400 else None)
        page.on("requestfailed", lambda r: failed_requests.append((r.url, r.failure)))

        print("=" * 72)
        print("1. 登录")
        page.goto(BASE + "/login", wait_until="networkidle")
        check("登录页可访问", "login" in page.url.lower(), page.url)
        page.fill('input[placeholder="管理员账号"]', "admin")
        page.fill('input[placeholder="密码"]', "123456")
        page.click("button:has-text('登录')")
        try:
            page.wait_for_url(lambda u: "/login" not in u, timeout=15000)
        except Exception as e:
            check("登录后跳转", False, str(e)[:200])
        page.wait_for_load_state("networkidle")
        check("登录成功并离开登录页", "/login" not in page.url, page.url)
        token = page.evaluate("() => localStorage.getItem('admin_token')")
        check("localStorage 写入 admin_token", bool(token), (token or "")[:24])
        page.screenshot(path=os.path.join(SHOT_DIR, "admin_00_after_login.png"))

        print("=" * 72)
        print("2. 逐页加载")
        per_page = {}
        for name, path in PAGES:
            before_err = len(console_errors)
            before_bad = len(bad_responses)
            before_pe = len(page_errors)
            page.goto(BASE + path, wait_until="networkidle")
            page.wait_for_timeout(1200)
            body_text = (page.inner_text("body") or "").strip()
            is_404 = "/404" in page.url or "404" == (page.title() or "").strip()[:3]
            has_content = len(body_text) > 40
            new_err = console_errors[before_err:]
            new_bad = bad_responses[before_bad:]
            new_pe = page_errors[before_pe:]
            page.screenshot(path=os.path.join(SHOT_DIR, "admin_%s.png" % name))
            per_page[name] = {
                "url": page.url,
                "text_len": len(body_text),
                "console_errors": new_err,
                "bad_responses": new_bad,
                "page_errors": new_pe,
            }
            ok = (not is_404) and has_content and (not new_err) and (not new_bad) and (not new_pe)
            check("页面 %s 正常渲染" % path,
                  ok,
                  "url=%s len=%d err=%s bad=%s pe=%s" % (
                      page.url, len(body_text),
                      new_err[:2], new_bad[:2], new_pe[:2]))

        print("=" * 72)
        print("3. 汇总")
        print("控制台 error 总数：%d" % len(console_errors))
        for t in console_errors[:10]:
            print("   ", t)
        print("页面异常总数：%d" % len(page_errors))
        for t in page_errors[:10]:
            print("   ", t)
        print("4xx/5xx 响应总数：%d" % len(bad_responses))
        for t in bad_responses[:15]:
            print("   ", t)
        print("请求失败总数：%d" % len(failed_requests))
        for t in failed_requests[:10]:
            print("   ", t)
        print("失败项：%d" % len(FAILED))
        for n in FAILED:
            print("  - " + n)

        with open(os.path.join(SHOT_DIR, "admin_report.json"), "w", encoding="utf-8") as f:
            json.dump({
                "console_errors": console_errors,
                "page_errors": page_errors,
                "bad_responses": bad_responses,
                "failed_requests": failed_requests,
                "per_page": per_page,
                "failed_checks": FAILED,
            }, f, ensure_ascii=False, indent=2)

        browser.close()
        return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
