#!/usr/bin/env python3
"""
浏览器自动化测试脚本
使用 Playwright 进行 UI 测试
"""
import asyncio
from playwright.async_api import async_playwright

# 测试配置
USER_FRONTEND_URL = "http://localhost:15200"
ADMIN_FRONTEND_URL = "http://localhost:15201"


async def test_user_frontend():
    """测试用户前台"""
    print("测试用户前台...")

    async with async_playwright() as p:
        # 启动浏览器
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()

        try:
            # 1. 测试登录页面加载
            print("1. 测试登录页面加载...")
            await page.goto(f"{USER_FRONTEND_URL}/login")
            await page.wait_for_load_state("networkidle")

            # 检查页面标题
            title = await page.title()
            print(f"   页面标题: {title}")

            # 检查是否有登录表单
            login_form = await page.query_selector("form, .login-form, .el-form")
            if login_form:
                print("   登录表单加载正常")
            else:
                print("   未找到登录表单")

            # 2. 测试登录功能
            print("2. 测试登录功能...")
            phone_input = await page.query_selector("input[type='tel'], input[placeholder*='手机'], input[name='phone']")
            if phone_input:
                await phone_input.fill("13800138000")
                print("   已输入手机号")

            # 查找验证码输入框
            code_input = await page.query_selector("input[placeholder*='验证码'], input[name='code']")
            if code_input:
                await code_input.fill("123456")
                print("   已输入验证码")

            # 查找登录按钮
            login_btn = await page.query_selector("button[type='submit'], button:has-text('登录')")
            if login_btn:
                await login_btn.click()
                await page.wait_for_timeout(2000)
                print("   已点击登录按钮")

                # 检查是否跳转到首页
                current_url = page.url
                if "/login" not in current_url:
                    print(f"   登录成功，跳转到: {current_url}")
                else:
                    print("   登录失败，仍在登录页面")

            # 3. 测试小说列表页面
            print("3. 测试小说列表页面...")
            await page.goto(f"{USER_FRONTEND_URL}/novels")
            await page.wait_for_load_state("networkidle")

            # 检查是否有小说列表
            novel_list = await page.query_selector(".novel-list, .el-table, .el-card")
            if novel_list:
                print("   小说列表加载正常")
            else:
                print("   未找到小说列表")

            # 4. 测试音色列表页面
            print("4. 测试音色列表页面...")
            await page.goto(f"{USER_FRONTEND_URL}/voices")
            await page.wait_for_load_state("networkidle")

            # 检查是否有音色列表
            voice_list = await page.query_selector(".voice-list, .el-table, .el-card")
            if voice_list:
                print("   音色列表加载正常")
            else:
                print("   未找到音色列表")

            # 5. 测试余额页面
            print("5. 测试余额页面...")
            await page.goto(f"{USER_FRONTEND_URL}/wallet")
            await page.wait_for_load_state("networkidle")

            # 检查是否有余额显示
            balance = await page.query_selector(".balance, .amount, [class*='balance']")
            if balance:
                balance_text = await balance.text_content()
                print(f"   余额显示: {balance_text}")
            else:
                print("   未找到余额显示")

            print("用户前台测试完成")

        except Exception as e:
            print(f"测试异常: {e}")
        finally:
            await browser.close()


async def test_admin_frontend():
    """测试管理后台"""
    print("\n测试管理后台...")

    async with async_playwright() as p:
        # 启动浏览器
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()

        try:
            # 1. 测试登录页面加载
            print("1. 测试登录页面加载...")
            await page.goto(f"{ADMIN_FRONTEND_URL}/login")
            await page.wait_for_load_state("networkidle")

            # 检查页面标题
            title = await page.title()
            print(f"   页面标题: {title}")

            # 检查是否有登录表单
            login_form = await page.query_selector("form, .login-form, .el-form")
            if login_form:
                print("   登录表单加载正常")
            else:
                print("   未找到登录表单")

            # 2. 测试登录功能
            print("2. 测试登录功能...")
            username_input = await page.query_selector("input[name='username'], input[placeholder*='用户名']")
            if username_input:
                await username_input.fill("admin")
                print("   已输入用户名")

            password_input = await page.query_selector("input[type='password']")
            if password_input:
                await password_input.fill("123456")
                print("   已输入密码")

            # 查找登录按钮
            login_btn = await page.query_selector("button[type='submit'], button:has-text('登录')")
            if login_btn:
                await login_btn.click()
                await page.wait_for_timeout(2000)
                print("   已点击登录按钮")

                # 检查是否跳转到首页
                current_url = page.url
                if "/login" not in current_url:
                    print(f"   登录成功，跳转到: {current_url}")
                else:
                    print("   登录失败，仍在登录页面")

            # 3. 测试用户管理页面
            print("3. 测试用户管理页面...")
            await page.goto(f"{ADMIN_FRONTEND_URL}/users")
            await page.wait_for_load_state("networkidle")

            # 检查是否有用户列表
            user_table = await page.query_selector(".el-table, table")
            if user_table:
                print("   用户列表加载正常")
            else:
                print("   未找到用户列表")

            # 4. 测试小说管理页面
            print("4. 测试小说管理页面...")
            await page.goto(f"{ADMIN_FRONTEND_URL}/novels")
            await page.wait_for_load_state("networkidle")

            # 检查是否有小说列表
            novel_table = await page.query_selector(".el-table, table")
            if novel_table:
                print("   小说列表加载正常")
            else:
                print("   未找到小说列表")

            # 5. 测试系统监控页面
            print("5. 测试系统监控页面...")
            await page.goto(f"{ADMIN_FRONTEND_URL}/monitor")
            await page.wait_for_load_state("networkidle")

            # 检查是否有监控信息
            monitor_info = await page.query_selector(".monitor, .system-info, .el-card")
            if monitor_info:
                print("   系统监控加载正常")
            else:
                print("   未找到系统监控")

            print("管理后台测试完成")

        except Exception as e:
            print(f"测试异常: {e}")
        finally:
            await browser.close()


async def main():
    """主测试函数"""
    print("=" * 60)
    print("开始浏览器自动化测试")
    print("=" * 60)

    await test_user_frontend()
    await test_admin_frontend()

    print("\n" + "=" * 60)
    print("浏览器测试完成")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())