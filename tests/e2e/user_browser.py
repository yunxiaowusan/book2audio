# -*- coding: utf-8 -*-
"""用户前台浏览器实测（Playwright + Edge）

覆盖：登录 → 用户中心 → 充值（选金额/支付方式 → 二维码 → 轮询成功 → 余额刷新）
      → 订单列表（三档筛选）→ 个人设置（昵称保存 / 头像上传 / 实名提交）
截图输出：tests/e2e/shots/user_*.png
用法：venv312\\Scripts\\python.exe tests\\e2e\\user_browser.py
"""
import base64
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = "http://localhost:15200"
HERE = os.path.dirname(os.path.abspath(__file__))
SHOT_DIR = os.path.join(HERE, "shots")
os.makedirs(SHOT_DIR, exist_ok=True)

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)
AVATAR_PATH = os.path.join(HERE, "avatar_test.png")
with open(AVATAR_PATH, "wb") as f:
    f.write(PNG_1PX)

PHONE = "13800138000"
CODE = "123456"
NEW_NICK = "浏览器实测昵称"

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

        page.on("console", lambda m: console_errors.append((m.type, m.text)) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.on("response", lambda r: bad_responses.append((r.status, r.url)) if r.status >= 400 else None)

        print("=" * 72)
        print("1. 登录")
        page.goto(BASE + "/login", wait_until="networkidle")
        page.fill('input[placeholder="手机号"]', PHONE)
        page.click("button:has-text('发送验证码')")
        page.wait_for_timeout(800)
        page.fill('input[placeholder="验证码"]', CODE)
        page.click("button:has-text('登录')")
        try:
            page.wait_for_url(lambda u: "/login" not in u, timeout=15000)
        except Exception as e:
            check("登录跳转", False, str(e)[:200])
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)
        check("登录成功进入用户中心", "/dashboard" in page.url, page.url)
        tokens = page.evaluate("() => ({t: localStorage.getItem('token'), r: localStorage.getItem('refresh_token')})")
        check("localStorage 同时存 token 与 refresh_token", bool(tokens.get("t")) and bool(tokens.get("r")),
              {k: bool(v) for k, v in tokens.items()})
        page.screenshot(path=os.path.join(SHOT_DIR, "user_01_dashboard.png"))

        print("=" * 72)
        print("2. 充值：下单 → 二维码 → 轮询成功")
        page.goto(BASE + "/recharge", wait_until="networkidle")
        page.wait_for_timeout(600)
        before_text = page.inner_text(".current-balance")
        print("INFO  充值前余额卡片：%s" % before_text.replace("\n", " "))
        page.click(".amount-card:has-text('10 元')")
        page.wait_for_timeout(200)
        btn_text = page.inner_text(".pay-action button")
        check("按钮金额联动为 10.00", "10.00" in btn_text, btn_text)
        page.click(".pay-action button")
        # 等弹窗与二维码
        try:
            page.wait_for_selector("img[src^='blob:']", timeout=20000)
            qr_ok = True
        except Exception as e:
            qr_ok = False
            print("INFO  二维码等待失败：%s" % str(e)[:160])
        check("支付弹窗出现二维码（blob 图片）", qr_ok)
        page.screenshot(path=os.path.join(SHOT_DIR, "user_02_pay_dialog.png"))
        # 等轮询成功（轮询间隔 3s）：弹窗真正不可见即视为已关闭
        try:
            page.wait_for_function(
                "() => { const d = document.querySelector('.el-dialog'); return !d || d.offsetParent === null; }",
                timeout=30000)
            closed = True
        except Exception:
            closed = False
        page.wait_for_timeout(1200)
        after_text = page.inner_text(".current-balance")
        print("INFO  充值后余额卡片：%s" % after_text.replace("\n", " "))
        dialog_visible = page.locator(".el-dialog").is_visible()
        check("支付成功后弹窗已关闭（不可见）", closed and not dialog_visible,
              "closed=%s visible=%s" % (closed, dialog_visible))
        check("余额刷新为 ¥10.00", "10.00" in after_text, after_text.replace("\n", " "))
        page.screenshot(path=os.path.join(SHOT_DIR, "user_03_after_pay.png"))

        print("=" * 72)
        print("3. 订单列表与筛选")
        page.goto(BASE + "/orders", wait_until="networkidle")
        page.wait_for_timeout(1000)
        rows_all = page.locator(".el-table__body-wrapper tbody tr").count()
        check("全部：出现 1 条订单", rows_all == 1, rows_all)
        body = page.inner_text("body")
        check("状态显示已支付", "已支付" in body, "")
        check("支付方式显示微信支付", "微信支付" in body, "")
        page.screenshot(path=os.path.join(SHOT_DIR, "user_04_orders_all.png"))

        page.click("label:has-text('消费')")
        page.wait_for_timeout(1200)
        empty_visible = page.locator(".el-empty").count() > 0
        check("消费筛选：无消费单时显示空态", empty_visible, "")
        page.screenshot(path=os.path.join(SHOT_DIR, "user_05_orders_consume.png"))

        page.click("label:has-text('充值')")
        page.wait_for_timeout(1200)
        rows_recharge = page.locator(".el-table__body-wrapper tbody tr").count()
        check("充值筛选：1 条", rows_recharge == 1, rows_recharge)
        page.click("label:has-text('全部')")
        page.wait_for_timeout(1000)
        rows_back = page.locator(".el-table__body-wrapper tbody tr").count()
        check("切回全部：1 条", rows_back == 1, rows_back)

        print("=" * 72)
        print("4. 个人设置：昵称保存")
        page.goto(BASE + "/profile", wait_until="networkidle")
        page.wait_for_timeout(1000)
        disabled_inputs = page.locator("input[disabled]").count()
        check("用户名/手机号/注册时间为只读", disabled_inputs >= 3, disabled_inputs)
        nick_input = page.locator("input[placeholder='请输入昵称']")
        check("存在可编辑昵称输入框", nick_input.count() == 1, nick_input.count())
        nick_input.fill(NEW_NICK)
        page.click("button:has-text('保存修改')")
        page.wait_for_timeout(1500)
        page.reload(wait_until="networkidle")
        page.wait_for_timeout(1200)
        persisted = page.locator("input[placeholder='请输入昵称']").input_value()
        check("昵称保存后刷新仍生效", persisted == NEW_NICK, persisted)
        page.screenshot(path=os.path.join(SHOT_DIR, "user_06_profile_basic.png"))

        print("=" * 72)
        print("5. 个人设置：头像上传")
        file_input = page.locator("input[type='file']").first
        file_input.set_input_files(AVATAR_PATH)
        page.wait_for_timeout(2500)
        # 头像改为鉴权读取（GET /api/avatars/{filename} 需要 Bearer token），
        # 前端用 fetch blob + URL.createObjectURL 显示，所以 src 是 blob: 而非 /api/avatars/
        avatar_imgs = page.locator("img[src^='blob:']").count()
        check("头像上传后显示新头像（blob URL）", avatar_imgs >= 1, avatar_imgs)
        page.screenshot(path=os.path.join(SHOT_DIR, "user_07_profile_avatar.png"))

        print("=" * 72)
        print("6. 个人设置：实名认证提交")
        page.click(".el-tabs__item:has-text('实名认证')")
        page.wait_for_timeout(800)
        page.fill("input[placeholder='请输入真实姓名']", "浏览器实测")
        page.fill("input[placeholder='请输入身份证号']", "110101199001011234")
        page.click("button:has-text('提交认证')")
        page.wait_for_timeout(2000)
        body = page.inner_text("body")
        check("提交后显示审核中", "审核中" in body, "")
        page.screenshot(path=os.path.join(SHOT_DIR, "user_08_profile_verify.png"))

        print("=" * 72)
        print("7. 汇总")
        print("控制台 error：%d" % len(console_errors))
        for t in console_errors[:12]:
            print("   ", t)
        print("页面异常：%d" % len(page_errors))
        for t in page_errors[:12]:
            print("   ", t)
        print("4xx/5xx：%d" % len(bad_responses))
        for t in bad_responses[:15]:
            print("   ", t)
        print("失败项：%d" % len(FAILED))
        for n in FAILED:
            print("  - " + n)

        with open(os.path.join(SHOT_DIR, "user_report.json"), "w", encoding="utf-8") as f:
            json.dump({
                "console_errors": console_errors,
                "page_errors": page_errors,
                "bad_responses": bad_responses,
                "failed_checks": FAILED,
            }, f, ensure_ascii=False, indent=2)

        browser.close()
        return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
