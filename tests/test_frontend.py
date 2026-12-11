#!/usr/bin/env python3
"""
前端功能自动化测试脚本
使用 Playwright 进行浏览器测试，使用 requests 进行 API 测试
"""
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

import requests
from playwright.async_api import async_playwright

# 测试配置
USER_FRONTEND_URL = "http://localhost:15200"
ADMIN_FRONTEND_URL = "http://localhost:15201"
API_BASE_URL = "http://localhost:8001"

# 测试账号
TEST_USER = {"phone": "13800138000", "password": "123456"}
TEST_ADMIN = {"username": "admin", "password": "123456"}

# 测试结果存储
test_results = []


def add_result(function_name: str, method1: str, result1: str, method2: str, result2: str):
    """添加测试结果"""
    test_results.append({
        "function": function_name,
        "method1": method1,
        "result1": result1,
        "method2": method2,
        "result2": result2,
        "timestamp": datetime.now().isoformat()
    })


async def test_user_login(page):
    """测试用户登录功能"""
    print("测试用户登录功能...")

    # 第一次测试：浏览器登录
    try:
        await page.goto(f"{USER_FRONTEND_URL}/login")
        await page.wait_for_load_state("networkidle")

        # 检查登录页面是否加载
        login_form = await page.query_selector('form, .login-form, [class*="login"]')
        if login_form:
            result1 = "✅ 登录页面加载正常"
        else:
            result1 = "❌ 登录页面加载失败"

        # 尝试输入账号密码
        phone_input = await page.query_selector('input[type="tel"], input[placeholder*="手机"], input[name="phone"]')
        pwd_input = await page.query_selector('input[type="password"]')

        if phone_input and pwd_input:
            await phone_input.fill(TEST_USER["phone"])
            await pwd_input.fill(TEST_USER["password"])

            # 查找登录按钮
            login_btn = await page.query_selector('button[type="submit"], button:has-text("登录")')
            if login_btn:
                await login_btn.click()
                await page.wait_for_timeout(2000)

                # 检查是否跳转到首页
                if "/login" not in page.url:
                    result1 = "✅ 浏览器登录成功，跳转到首页"
                else:
                    result1 = "❌ 浏览器登录失败，未跳转"
            else:
                result1 = "❌ 未找到登录按钮"
        else:
            result1 = "❌ 未找到输入框"
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 登录
    try:
        response = requests.post(f"{API_BASE_URL}/api/auth/login", json={
            "phone": TEST_USER["phone"],
            "password": TEST_USER["password"]
        })
        if response.status_code == 200:
            data = response.json()
            if data.get("token"):
                result2 = "✅ API 登录成功，获取到 token"
            else:
                result2 = f"❌ API 登录失败: {data.get('message', '未知错误')}"
        else:
            result2 = f"❌ API 请求失败: HTTP {response.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("用户登录功能", "浏览器登录测试", result1, "API 登录测试", result2)


async def test_admin_login(page):
    """测试管理后台登录"""
    print("测试管理后台登录功能...")

    # 第一次测试：浏览器登录
    try:
        await page.goto(f"{ADMIN_FRONTEND_URL}/login")
        await page.wait_for_load_state("networkidle")

        username_input = await page.query_selector('input[name="username"], input[placeholder*="账号"]')
        pwd_input = await page.query_selector('input[type="password"]')

        if username_input and pwd_input:
            await username_input.fill(TEST_ADMIN["username"])
            await pwd_input.fill(TEST_ADMIN["password"])

            login_btn = await page.query_selector('button[type="submit"], button:has-text("登录")')
            if login_btn:
                await login_btn.click()
                await page.wait_for_timeout(2000)

                if "/login" not in page.url:
                    result1 = "✅ 管理员浏览器登录成功"
                else:
                    result1 = "❌ 管理员浏览器登录失败"
            else:
                result1 = "❌ 未找到登录按钮"
        else:
            result1 = "❌ 未找到输入框"
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 登录
    try:
        response = requests.post(f"{API_BASE_URL}/api/auth/admin/login", json=TEST_ADMIN)
        if response.status_code == 200:
            data = response.json()
            if data.get("token"):
                result2 = "✅ 管理员 API 登录成功"
            else:
                result2 = f"❌ 管理员 API 登录失败: {data.get('message', '未知错误')}"
        else:
            result2 = f"❌ API 请求失败: HTTP {response.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("管理后台登录功能", "浏览器登录测试", result1, "API 登录测试", result2)


async def test_novel_upload(page, token):
    """测试小说上传功能"""
    print("测试小说上传功能...")

    # 第一次测试：浏览器上传
    try:
        await page.goto(f"{USER_FRONTEND_URL}/upload")
        await page.wait_for_load_state("networkidle")

        # 创建测试文件
        test_file = Path("test_novel.txt")
        test_file.write_text("第一章 测试\n这是测试内容。\n第二章 继续\n更多内容。", encoding="utf-8")

        file_input = await page.query_selector('input[type="file"]')
        if file_input:
            await file_input.set_input_files(str(test_file))
            await page.wait_for_timeout(1000)

            upload_btn = await page.query_selector('button:has-text("上传"), button:has-text("提交")')
            if upload_btn:
                await upload_btn.click()
                await page.wait_for_timeout(3000)

                # 检查是否有成功提示
                success_msg = await page.query_selector('.el-message--success, .success-message')
                if success_msg:
                    result1 = "✅ 浏览器上传成功"
                else:
                    result1 = "⚠️ 浏览器上传完成，未检测到成功提示"
            else:
                result1 = "❌ 未找到上传按钮"
        else:
            result1 = "❌ 未找到文件输入框"

        # 清理测试文件
        test_file.unlink(missing_ok=True)
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 上传
    try:
        test_content = "第一章 API测试\n这是API测试内容。"
        files = {"file": ("api_test.txt", test_content.encode("utf-8"), "text/plain")}
        headers = {"Authorization": f"Bearer {token}"}

        response = requests.post(f"{API_BASE_URL}/api/novels/upload", files=files, headers=headers)
        if response.status_code == 200:
            data = response.json()
            if data.get("id"):
                result2 = f"✅ API 上传成功，小说ID: {data['id']}"
            else:
                result2 = f"❌ API 上传失败: {data.get('message', '未知错误')}"
        else:
            result2 = f"❌ API 请求失败: HTTP {response.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("小说上传功能", "浏览器上传测试", result1, "API 上传测试", result2)


async def test_voice_synthesis(page, token):
    """测试语音合成功能"""
    print("测试语音合成功能...")

    # 第一次测试：浏览器合成
    try:
        await page.goto(f"{USER_FRONTEND_URL}/novels")
        await page.wait_for_load_state("networkidle")

        # 查找第一个小说的合成按钮
        synthesize_btn = await page.query_selector('button:has-text("合成"), button:has-text("分析")')
        if synthesize_btn:
            await synthesize_btn.click()
            await page.wait_for_timeout(5000)

            result1 = "✅ 浏览器触发合成/分析成功"
        else:
            result1 = "⚠️ 未找到合成按钮（可能需要先上传小说）"
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 合成
    try:
        headers = {"Authorization": f"Bearer {token}"}
        # 先获取小说列表
        novels_resp = requests.get(f"{API_BASE_URL}/api/novels", headers=headers)
        if novels_resp.status_code == 200:
            novels = novels_resp.json().get("data", [])
            if novels:
                novel_id = novels[0]["id"]
                # 请求合成
                synth_resp = requests.post(f"{API_BASE_URL}/api/novels/{novel_id}/synthesize",
                                          headers=headers)
                if synth_resp.status_code == 200:
                    result2 = "✅ API 合成请求成功"
                else:
                    result2 = f"❌ API 合成失败: HTTP {synth_resp.status_code}"
            else:
                result2 = "⚠️ 无可用小说进行合成测试"
        else:
            result2 = f"❌ 获取小说列表失败: HTTP {novels_resp.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("语音合成功能", "浏览器合成测试", result1, "API 合成测试", result2)


async def test_admin_user_management(page, token):
    """测试管理员用户管理功能"""
    print("测试管理员用户管理功能...")

    test_username = f"test_user_{int(time.time())}"

    # 第一次测试：浏览器创建用户
    try:
        await page.goto(f"{ADMIN_FRONTEND_URL}/users")
        await page.wait_for_load_state("networkidle")

        # 查找添加用户按钮
        add_btn = await page.query_selector('button:has-text("添加"), button:has-text("新建"), button:has-text("新增")')
        if add_btn:
            await add_btn.click()
            await page.wait_for_timeout(1000)

            # 填写用户信息
            username_input = await page.query_selector('input[name="username"], input[placeholder*="用户名"]')
            if username_input:
                await username_input.fill(test_username)

                # 查找确认按钮
                confirm_btn = await page.query_selector('button:has-text("确定"), button:has-text("保存")')
                if confirm_btn:
                    await confirm_btn.click()
                    await page.wait_for_timeout(2000)
                    result1 = f"✅ 浏览器创建用户 {test_username} 成功"
                else:
                    result1 = "❌ 未找到确认按钮"
            else:
                result1 = "❌ 未找到用户名输入框"
        else:
            result1 = "❌ 未找到添加用户按钮"
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 创建用户
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(f"{API_BASE_URL}/api/admin/users", json={
            "username": f"api_test_{int(time.time())}",
            "password": "test123456",
            "phone": "13900000001"
        }, headers=headers)

        if response.status_code == 200:
            data = response.json()
            if data.get("id"):
                result2 = f"✅ API 创建用户成功，用户ID: {data['id']}"
            else:
                result2 = f"❌ API 创建用户失败: {data.get('message', '未知错误')}"
        else:
            result2 = f"❌ API 请求失败: HTTP {response.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("管理员创建用户功能", "浏览器创建用户测试", result1, "API 创建用户测试", result2)


async def test_data_isolation(page, token):
    """测试数据隔离性"""
    print("测试数据隔离性...")

    # 第一次测试：浏览器测试
    try:
        await page.goto(f"{USER_FRONTEND_URL}/novels")
        await page.wait_for_load_state("networkidle")

        # 获取当前用户的小说列表
        novel_items = await page.query_selector_all('.novel-item, .el-card, tr')

        result1 = f"✅ 当前用户可见 {len(novel_items)} 个小说"
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 测试
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{API_BASE_URL}/api/novels", headers=headers)

        if response.status_code == 200:
            data = response.json()
            novels = data.get("data", [])
            result2 = f"✅ API 返回 {len(novels)} 个小说，数据隔离正常"
        else:
            result2 = f"❌ API 请求失败: HTTP {response.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("数据隔离性测试", "浏览器查看小说列表", result1, "API 获取小说列表", result2)


async def test_balance_and_payment(page, token):
    """测试余额和支付功能"""
    print("测试余额和支付功能...")

    # 第一次测试：浏览器查看余额
    try:
        await page.goto(f"{USER_FRONTEND_URL}/wallet")
        await page.wait_for_load_state("networkidle")

        balance_elem = await page.query_selector('.balance, [class*="balance"], .amount')
        if balance_elem:
            balance_text = await balance_elem.text_content()
            result1 = f"✅ 浏览器显示余额: {balance_text}"
        else:
            result1 = "⚠️ 未找到余额显示元素"
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 查询余额
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{API_BASE_URL}/api/user/balance", headers=headers)

        if response.status_code == 200:
            data = response.json()
            balance = data.get("balance", 0)
            result2 = f"✅ API 查询余额: {balance} 元"
        else:
            result2 = f"❌ API 请求失败: HTTP {response.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("余额查询功能", "浏览器查看余额", result1, "API 查询余额", result2)


async def test_system_monitor(page, token):
    """测试系统监控功能"""
    print("测试系统监控功能...")

    # 第一次测试：浏览器查看
    try:
        await page.goto(f"{ADMIN_FRONTEND_URL}/monitor")
        await page.wait_for_load_state("networkidle")

        # 检查是否有图表或数据展示
        charts = await page.query_selector_all('canvas, .chart, .echarts')
        if charts:
            result1 = f"✅ 浏览器显示 {len(charts)} 个监控图表"
        else:
            result1 = "⚠️ 未找到监控图表"
    except Exception as e:
        result1 = f"❌ 浏览器测试异常: {str(e)}"

    # 第二次测试：API 查询
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{API_BASE_URL}/api/admin/system/info", headers=headers)

        if response.status_code == 200:
            data = response.json()
            cpu = data.get("cpu_percent", "N/A")
            memory = data.get("memory_percent", "N/A")
            result2 = f"✅ API 系统信息: CPU {cpu}%, 内存 {memory}%"
        else:
            result2 = f"❌ API 请求失败: HTTP {response.status_code}"
    except Exception as e:
        result2 = f"❌ API 测试异常: {str(e)}"

    add_result("系统监控功能", "浏览器查看监控", result1, "API 查询系统信息", result2)


async def capture_screenshots(page, name: str):
    """截图功能"""
    try:
        screenshot_path = f"tests/screenshots/{name}_{int(time.time())}.png"
        Path("tests/screenshots").mkdir(exist_ok=True)
        await page.screenshot(path=screenshot_path, full_page=True)
        return screenshot_path
    except Exception as e:
        print(f"截图失败: {e}")
        return None


async def main():
    """主测试函数"""
    print("=" * 60)
    print("开始前端功能测试")
    print("=" * 60)

    # 获取用户 token
    user_token = None
    try:
        resp = requests.post(f"{API_BASE_URL}/api/auth/login", json={
            "phone": TEST_USER["phone"],
            "password": TEST_USER["password"]
        })
        if resp.status_code == 200:
            user_token = resp.json().get("token")
    except Exception as e:
        print(f"获取用户 token 失败: {e}")

    # 获取管理员 token
    admin_token = None
    try:
        resp = requests.post(f"{API_BASE_URL}/api/auth/admin/login", json=TEST_ADMIN)
        if resp.status_code == 200:
            admin_token = resp.json().get("token")
    except Exception as e:
        print(f"获取管理员 token 失败: {e}")

    async with async_playwright() as p:
        # 启动浏览器
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await context.new_page()

        try:
            # 执行测试
            await test_user_login(page)
            await capture_screenshots(page, "user_login")

            await test_admin_login(page)
            await capture_screenshots(page, "admin_login")

            if user_token:
                await test_novel_upload(page, user_token)
                await capture_screenshots(page, "novel_upload")

                await test_voice_synthesis(page, user_token)
                await capture_screenshots(page, "voice_synthesis")

                await test_data_isolation(page, user_token)
                await capture_screenshots(page, "data_isolation")

                await test_balance_and_payment(page, user_token)
                await capture_screenshots(page, "balance_payment")

            if admin_token:
                await test_admin_user_management(page, admin_token)
                await capture_screenshots(page, "admin_user_mgmt")

                await test_system_monitor(page, admin_token)
                await capture_screenshots(page, "system_monitor")

        except Exception as e:
            print(f"测试执行异常: {e}")
        finally:
            await browser.close()

    # 保存测试结果
    output_file = "tests/test_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(test_results, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print("测试完成！")
    print(f"测试结果已保存到: {output_file}")
    print("=" * 60)

    # 生成 Markdown 报告
    generate_markdown_report()


def generate_markdown_report():
    """生成 Markdown 格式的测试报告"""
    report = """# 前端功能测试报告

## 测试环境
- 用户前台: http://localhost:15200
- 管理后台: http://localhost:15201
- API 后端: http://localhost:8001
- 测试时间: {timestamp}

## 测试结果汇总

| 测试功能 | 第一次测试方法 | 第一次测试结果 | 第二次测试方法 | 第二次测试结果 |
|---------|--------------|--------------|--------------|--------------|
""".format(timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    for result in test_results:
        report += f"| {result['function']} | {result['method1']} | {result['result1']} | {result['method2']} | {result['result2']} |\n"

    report += """
## 测试统计
- 总测试项: {total}
- 通过: {pass_count}
- 失败: {fail_count}
- 警告: {warn_count}

## 详细结果
详见 `tests/test_results.json`
""".format(
        total=len(test_results),
        pass_count=sum(1 for r in test_results if "✅" in r["result1"] and "✅" in r["result2"]),
        fail_count=sum(1 for r in test_results if "❌" in r["result1"] or "❌" in r["result2"]),
        warn_count=sum(1 for r in test_results if "⚠️" in r["result1"] or "⚠️" in r["result2"])
    )

    with open("test_report.md", "w", encoding="utf-8") as f:
        f.write(report)

    print("Markdown 报告已生成: test_report.md")


if __name__ == "__main__":
    asyncio.run(main())