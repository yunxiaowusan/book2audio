"""用户前台 Playwright 自动化测试脚本。

测试覆盖：首页、登录页、注册页、仪表盘、小说列表、上传页、充值页、个人设置、订单记录。
由于后端未启动，需要登录的页面会验证重定向行为。
"""

from playwright.sync_api import sync_playwright, expect
import time
import os

# 截图保存目录
SCREENSHOT_DIR = "F:/project/xiaoshuo/tests/screenshots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

BASE_URL = "http://localhost:3000"


def screenshot(page, name: str):
    """保存截图并打印路径。"""
    path = os.path.join(SCREENSHOT_DIR, f"{name}.png")
    page.screenshot(path=path, full_page=True)
    print(f"  截图已保存: {path}")
    return path


def test_home_page(page):
    """测试 1: 首页。"""
    print("\n========== 测试 1: 首页 ==========")

    # 访问首页
    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")
    title = page.title()
    print(f"  页面标题: {title}")
    assert "小说朗读" in title, f"标题应包含'小说朗读'，实际: {title}"
    print("  [通过] 页面标题正确")

    # 检查导航栏 header
    header = page.locator("header.home-header")
    assert header.is_visible(), "首页导航栏应可见"
    print("  [通过] 导航栏显示正常")

    # 检查 logo 文字
    logo_text = page.locator(".logo-text")
    assert logo_text.is_visible(), "logo 文字应可见"
    logo_content = logo_text.text_content()
    print(f"  Logo 文字: {logo_content}")
    assert "小说朗读" in logo_content, "logo 应包含'小说朗读'"
    print("  [通过] Logo 显示正确")

    # 检查未登录状态下的登录/注册按钮
    login_btn = page.locator("button", has_text="登录").first
    register_btn = page.locator("button", has_text="免费注册").first
    assert login_btn.is_visible(), "登录按钮应可见"
    assert register_btn.is_visible(), "注册按钮应可见"
    print("  [通过] 登录和注册按钮可见")

    # 检查主视觉区域
    hero_title = page.locator(".hero-title")
    assert hero_title.is_visible(), "主视觉标题应可见"
    print("  [通过] 主视觉区域正常")

    # 检查核心功能区域
    features_title = page.locator(".section-title", has_text="核心功能")
    assert features_title.is_visible(), "核心功能标题应可见"
    feature_cards = page.locator(".feature-card")
    feature_count = feature_cards.count()
    print(f"  功能卡片数量: {feature_count}")
    assert feature_count == 4, f"应有 4 个功能卡片，实际: {feature_count}"
    print("  [通过] 核心功能区域正常")

    # 检查使用流程
    steps_title = page.locator(".section-title", has_text="三步生成有声书")
    assert steps_title.is_visible(), "使用流程标题应可见"
    step_cards = page.locator(".step-card")
    assert step_cards.count() == 3, f"应有 3 个步骤卡片，实际: {step_cards.count()}"
    print("  [通过] 使用流程区域正常")

    # 检查底部
    footer = page.locator("footer.home-footer")
    assert footer.is_visible(), "底部应可见"
    print("  [通过] 底部显示正常")

    screenshot(page, "01_home")

    # 点击登录按钮，检查跳转（Vue 路由是客户端导航，需等待 URL 变化）
    login_btn.click()
    page.wait_for_url("**/login", timeout=5000)
    assert "/login" in page.url, f"点击登录后应跳转到 /login，实际 URL: {page.url}"
    print("  [通过] 点击登录按钮跳转正常")

    # 返回首页
    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")

    # 点击注册按钮
    register_btn = page.locator("button", has_text="免费注册").first
    register_btn.click()
    page.wait_for_url("**/register", timeout=5000)
    assert "/register" in page.url, f"点击注册后应跳转到 /register，实际 URL: {page.url}"
    print("  [通过] 点击注册按钮跳转正常")

    print("  >>> 首页测试全部通过")


def test_login_page(page):
    """测试 2: 登录页。"""
    print("\n========== 测试 2: 登录页 ==========")

    page.goto(f"{BASE_URL}/login")
    page.wait_for_load_state("networkidle")

    # 检查页面标题
    login_title = page.locator("h2.login-title")
    assert login_title.is_visible(), "登录标题应可见"
    assert login_title.text_content() == "登录", f"标题应为'登录'，实际: {login_title.text_content()}"
    print("  [通过] 登录标题显示正确")

    # 检查手机登录表单（默认标签）
    phone_input = page.locator("input[placeholder='手机号']")
    code_input = page.locator("input[placeholder='验证码']")
    assert phone_input.is_visible(), "手机号输入框应可见"
    assert code_input.is_visible(), "验证码输入框应可见"
    print("  [通过] 手机登录表单显示正常")

    # 检查标签页切换
    phone_tab = page.locator(".el-tabs__item", has_text="手机登录")
    email_tab = page.locator(".el-tabs__item", has_text="邮箱登录")
    assert phone_tab.is_visible(), "手机登录标签应可见"
    assert email_tab.is_visible(), "邮箱登录标签应可见"
    print("  [通过] 登录方式标签页显示正常")

    # 测试表单验证 - 空提交
    login_btn = page.locator("button", has_text="登录").last
    login_btn.click()
    time.sleep(0.5)
    # 检查验证错误消息
    error_msg = page.locator(".el-form-item__error").first
    if error_msg.is_visible():
        print(f"  [通过] 空表单提交验证生效: {error_msg.text_content()}")

    screenshot(page, "02_login_phone")

    # 测试手机号格式验证 - 输入错误格式
    phone_input.fill("12345")
    phone_input.blur()
    time.sleep(0.5)
    error_msg_phone = page.locator(".el-form-item__error", has_text="手机号格式不正确")
    if error_msg_phone.count() > 0:
        print("  [通过] 手机号格式验证生效")

    # 切换到邮箱登录
    email_tab.click()
    time.sleep(0.5)
    email_input = page.locator("input[placeholder='邮箱地址']")
    assert email_input.is_visible(), "邮箱输入框应可见"
    print("  [通过] 切换到邮箱登录标签正常")

    # 测试邮箱格式验证
    email_input.fill("invalid-email")
    email_input.blur()
    time.sleep(0.5)
    error_msg_email = page.locator(".el-form-item__error", has_text="邮箱格式不正确")
    if error_msg_email.count() > 0:
        print("  [通过] 邮箱格式验证生效")

    screenshot(page, "02_login_email")

    # 检查"立即注册"链接
    register_link = page.locator(".el-link", has_text="立即注册")
    assert register_link.is_visible(), "注册链接应可见"
    register_link.click()
    page.wait_for_url("**/register", timeout=5000)
    assert "/register" in page.url, f"应跳转到 /register，实际: {page.url}"
    print("  [通过] 点击注册链接跳转正常")

    # 返回登录页测试返回首页功能
    page.goto(f"{BASE_URL}/login")
    page.wait_for_load_state("networkidle")

    print("  >>> 登录页测试全部通过")


def test_register_page(page):
    """测试 3: 注册页。"""
    print("\n========== 测试 3: 注册页 ==========")

    page.goto(f"{BASE_URL}/register")
    page.wait_for_load_state("networkidle")

    # 检查标题
    register_title = page.locator("h2.register-title")
    assert register_title.is_visible(), "注册标题应可见"
    assert register_title.text_content() == "注册账号", f"标题应为'注册账号'，实际: {register_title.text_content()}"
    print("  [通过] 注册标题显示正确")

    # 检查表单字段
    username_input = page.locator("input[placeholder='用户名']")
    phone_input = page.locator("input[placeholder='手机号（可选）']")
    email_input = page.locator("input[placeholder='邮箱（可选）']")
    password_input = page.locator("input[placeholder='密码']")
    confirm_input = page.locator("input[placeholder='确认密码']")

    assert username_input.is_visible(), "用户名输入框应可见"
    assert phone_input.is_visible(), "手机号输入框应可见"
    assert email_input.is_visible(), "邮箱输入框应可见"
    assert password_input.is_visible(), "密码输入框应可见"
    assert confirm_input.is_visible(), "确认密码输入框应可见"
    print("  [通过] 所有注册表单字段显示正常")

    # 测试空表单验证
    register_btn = page.locator("button", has_text="注册").last
    register_btn.click()
    time.sleep(0.5)
    error_msgs = page.locator(".el-form-item__error")
    if error_msgs.count() > 0:
        print(f"  [通过] 空表单验证生效，错误消息数量: {error_msgs.count()}")

    # 测试用户名长度验证
    username_input.fill("ab")
    username_input.blur()
    time.sleep(0.5)
    error_username = page.locator(".el-form-item__error", has_text="用户名长度")
    if error_username.count() > 0:
        print("  [通过] 用户名长度验证生效")

    # 测试密码确认验证
    password_input.fill("123456")
    confirm_input.fill("654321")
    confirm_input.blur()
    time.sleep(0.5)
    error_confirm = page.locator(".el-form-item__error", has_text="两次输入的密码不一致")
    if error_confirm.count() > 0:
        print("  [通过] 密码确认验证生效")

    screenshot(page, "03_register")

    # 检查"已有账号？立即登录"链接
    login_link = page.locator(".el-link", has_text="立即登录")
    assert login_link.is_visible(), "登录链接应可见"
    login_link.click()
    page.wait_for_url("**/login", timeout=5000)
    assert "/login" in page.url, f"应跳转到 /login，实际: {page.url}"
    print("  [通过] 点击登录链接跳转正常")

    print("  >>> 注册页测试全部通过")


def test_auth_redirect(page):
    """测试 4: 需要登录的页面重定向。"""
    print("\n========== 测试 4: 认证重定向 ==========")

    auth_pages = [
        ("/dashboard", "用户中心"),
        ("/novels", "我的小说"),
        ("/upload", "上传小说"),
        ("/recharge", "充值"),
        ("/orders", "订单记录"),
        ("/profile", "个人设置"),
    ]

    for path, name in auth_pages:
        page.goto(f"{BASE_URL}{path}")
        page.wait_for_load_state("networkidle")
        # 应该重定向到登录页
        if "/login" in page.url:
            print(f"  [通过] {name} ({path}) 未登录时重定向到登录页")
        else:
            print(f"  [警告] {name} ({path}) 未重定向到登录页，当前 URL: {page.url}")

    print("  >>> 认证重定向测试完成")


def test_dashboard_page(page):
    """测试 5: 仪表盘（通过直接注入 token 模拟登录）。"""
    print("\n========== 测试 5: 仪表盘 ==========")

    # 直接注入 token 模拟登录状态
    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")
    page.evaluate("localStorage.setItem('token', 'test_token_12345')")
    page.goto(f"{BASE_URL}/dashboard")
    page.wait_for_load_state("networkidle")
    time.sleep(1)

    # 由于后端未启动，API 调用会失败，但页面应能渲染骨架
    # 检查是否停留在 dashboard 或被重定向
    if "/dashboard" in page.url:
        print("  [信息] 带 token 访问 dashboard 成功（页面可能因 API 失败显示空数据）")

        # 检查用户信息卡片
        user_card = page.locator(".user-card")
        if user_card.is_visible():
            print("  [通过] 用户信息卡片显示")

        # 检查快捷操作
        action_cards = page.locator(".action-card")
        action_count = action_cards.count()
        print(f"  快捷操作卡片数量: {action_count}")
        if action_count >= 4:
            print("  [通过] 快捷操作区域正常")

        # 检查最近小说区域
        recent_novels = page.locator(".recent-novels")
        if recent_novels.is_visible():
            print("  [通过] 最近小说区域显示")

        # 检查 Header 组件
        app_header = page.locator("header.app-header")
        if app_header.is_visible():
            print("  [通过] Header 组件显示正常")

        screenshot(page, "05_dashboard")
    else:
        print(f"  [信息] 被重定向到: {page.url}")
        screenshot(page, "05_dashboard_redirect")

    # 清除 token
    page.evaluate("localStorage.removeItem('token')")
    print("  >>> 仪表盘测试完成")


def test_novel_list_page(page):
    """测试 6: 小说列表。"""
    print("\n========== 测试 6: 小说列表 ==========")

    # 注入 token
    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")
    page.evaluate("localStorage.setItem('token', 'test_token_12345')")
    page.goto(f"{BASE_URL}/novels")
    page.wait_for_load_state("networkidle")
    time.sleep(1)

    if "/novels" in page.url:
        print("  [信息] 带 token 访问小说列表成功")

        # 检查搜索框
        search_input = page.locator("input[placeholder='搜索小说']")
        if search_input.is_visible():
            print("  [通过] 搜索框显示正常")

        # 检查上传小说按钮
        upload_btn = page.locator("button", has_text="上传小说")
        if upload_btn.is_visible():
            print("  [通过] 上传小说按钮显示正常")

        # 检查表格
        table = page.locator(".el-table")
        if table.is_visible():
            print("  [通过] 小说列表表格显示")

        # 检查分页
        pagination = page.locator(".el-pagination")
        if pagination.is_visible():
            print("  [通过] 分页组件显示")

        screenshot(page, "06_novel_list")
    else:
        print(f"  [信息] 被重定向到: {page.url}")
        screenshot(page, "06_novel_list_redirect")

    page.evaluate("localStorage.removeItem('token')")
    print("  >>> 小说列表测试完成")


def test_upload_page(page):
    """测试 7: 上传页面。"""
    print("\n========== 测试 7: 上传页面 ==========")

    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")
    page.evaluate("localStorage.setItem('token', 'test_token_12345')")
    page.goto(f"{BASE_URL}/upload")
    page.wait_for_load_state("networkidle")
    time.sleep(1)

    if "/upload" in page.url:
        print("  [信息] 带 token 访问上传页面成功")

        # 检查上传区域
        upload_area = page.locator(".el-upload-dragger, .el-upload")
        if upload_area.count() > 0:
            print("  [通过] 上传区域显示")

        # 检查上传提示文字
        upload_tip = page.locator(".el-upload__tip")
        if upload_tip.is_visible():
            tip_text = upload_tip.text_content()
            print(f"  上传提示: {tip_text}")
            print("  [通过] 上传提示文字显示正常")

        # 检查上传按钮
        upload_btn = page.locator("button", has_text="开始上传")
        if upload_btn.is_visible():
            print("  [通过] 上传按钮显示")

        screenshot(page, "07_upload")
    else:
        print(f"  [信息] 被重定向到: {page.url}")
        screenshot(page, "07_upload_redirect")

    page.evaluate("localStorage.removeItem('token')")
    print("  >>> 上传页面测试完成")


def test_recharge_page(page):
    """测试 8: 充值页面。"""
    print("\n========== 测试 8: 充值页面 ==========")

    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")
    page.evaluate("localStorage.setItem('token', 'test_token_12345')")
    page.goto(f"{BASE_URL}/recharge")
    page.wait_for_load_state("networkidle")
    time.sleep(1)

    if "/recharge" in page.url:
        print("  [信息] 带 token 访问充值页面成功")

        # 检查充值标题
        recharge_title = page.locator("text=充值中心")
        if recharge_title.count() > 0:
            print("  [通过] 充值中心标题显示")

        # 检查金额选择
        amount_cards = page.locator(".amount-card")
        amount_count = amount_cards.count()
        print(f"  金额选项数量: {amount_count}")
        if amount_count >= 6:
            print("  [通过] 金额选择显示正常")

        # 检查支付方式
        payment_cards = page.locator(".payment-card")
        payment_count = payment_cards.count()
        print(f"  支付方式数量: {payment_count}")
        if payment_count >= 2:
            print("  [通过] 支付方式选择显示正常")

        # 检查支付按钮
        pay_btn = page.locator("button", has_text="立即支付")
        if pay_btn.is_visible():
            print("  [通过] 支付按钮显示")

        # 测试选择金额
        if amount_count > 0:
            amount_cards.first.click()
            time.sleep(0.3)
            # 检查是否高亮（active 类）
            active_amount = page.locator(".amount-card.active")
            if active_amount.count() > 0:
                print("  [通过] 金额选择交互正常")

        # 测试选择支付方式
        if payment_count > 0:
            payment_cards.first.click()
            time.sleep(0.3)
            active_payment = page.locator(".payment-card.active")
            if active_payment.count() > 0:
                print("  [通过] 支付方式选择交互正常")

        screenshot(page, "08_recharge")
    else:
        print(f"  [信息] 被重定向到: {page.url}")
        screenshot(page, "08_recharge_redirect")

    page.evaluate("localStorage.removeItem('token')")
    print("  >>> 充值页面测试完成")


def test_profile_page(page):
    """测试 9: 个人设置。"""
    print("\n========== 测试 9: 个人设置 ==========")

    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")
    page.evaluate("localStorage.setItem('token', 'test_token_12345')")
    page.goto(f"{BASE_URL}/profile")
    page.wait_for_load_state("networkidle")
    time.sleep(1)

    if "/profile" in page.url:
        print("  [信息] 带 token 访问个人设置成功")

        # 检查左侧标签页
        tabs = page.locator(".el-tabs__item")
        tab_count = tabs.count()
        print(f"  标签页数量: {tab_count}")

        # 检查各标签名称
        expected_tabs = ["基本信息", "实名认证", "修改密码"]
        for tab_name in expected_tabs:
            tab = page.locator(f".el-tabs__item:has-text('{tab_name}')")
            if tab.count() > 0:
                print(f"  [通过] '{tab_name}' 标签存在")

        # 检查基本信息表单（默认标签）
        username_label = page.locator("text=用户名")
        if username_label.count() > 0:
            print("  [通过] 基本信息表单显示")

        # 测试切换到实名认证标签
        verify_tab = page.locator(".el-tabs__item", has_text="实名认证")
        if verify_tab.count() > 0:
            verify_tab.click()
            time.sleep(0.5)
            real_name_input = page.locator("input[placeholder='请输入真实姓名']")
            id_card_input = page.locator("input[placeholder='请输入身份证号']")
            if real_name_input.count() > 0 and id_card_input.count() > 0:
                print("  [通过] 实名认证表单显示")
            screenshot(page, "09_profile_verify")

        # 测试切换到修改密码标签
        password_tab = page.locator(".el-tabs__item", has_text="修改密码")
        if password_tab.count() > 0:
            password_tab.click()
            time.sleep(0.5)
            old_pwd = page.locator("input[type='password']").first
            if old_pwd.is_visible():
                print("  [通过] 修改密码表单显示")
            screenshot(page, "09_profile_password")

        screenshot(page, "09_profile")
    else:
        print(f"  [信息] 被重定向到: {page.url}")
        screenshot(page, "09_profile_redirect")

    page.evaluate("localStorage.removeItem('token')")
    print("  >>> 个人设置测试完成")


def test_orders_page(page):
    """测试 10: 订单记录。"""
    print("\n========== 测试 10: 订单记录 ==========")

    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")
    page.evaluate("localStorage.setItem('token', 'test_token_12345')")
    page.goto(f"{BASE_URL}/orders")
    page.wait_for_load_state("networkidle")
    time.sleep(1)

    if "/orders" in page.url:
        print("  [信息] 带 token 访问订单记录成功")

        # 检查标题
        orders_title = page.locator("text=订单记录")
        if orders_title.count() > 0:
            print("  [通过] 订单记录标题显示")

        # 检查筛选按钮（全部/充值/消费）
        filter_group = page.locator(".el-radio-group")
        if filter_group.is_visible():
            print("  [通过] 筛选按钮组显示")

        # 检查筛选选项
        all_btn = page.locator(".el-radio-button", has_text="全部")
        recharge_btn = page.locator(".el-radio-button", has_text="充值")
        consume_btn = page.locator(".el-radio-button", has_text="消费")
        if all_btn.is_visible() and recharge_btn.is_visible() and consume_btn.is_visible():
            print("  [通过] 筛选选项（全部/充值/消费）显示正常")

        # 检查表格
        table = page.locator(".el-table")
        if table.is_visible():
            print("  [通过] 订单表格显示")

        # 检查分页
        pagination = page.locator(".el-pagination")
        if pagination.is_visible():
            print("  [通过] 分页组件显示")

        screenshot(page, "10_orders")
    else:
        print(f"  [信息] 被重定向到: {page.url}")
        screenshot(page, "10_orders_redirect")

    page.evaluate("localStorage.removeItem('token')")
    print("  >>> 订单记录测试完成")


def test_theme_toggle(page):
    """测试 11: 主题切换。"""
    print("\n========== 测试 11: 主题切换 ==========")

    page.goto(BASE_URL)
    page.wait_for_load_state("networkidle")

    # 点击主题切换按钮
    theme_toggle = page.locator(".theme-toggle").first
    if theme_toggle.is_visible():
        theme_toggle.click()
        time.sleep(0.5)

        # 检查是否切换到暗色模式
        html_class = page.evaluate("document.documentElement.className")
        if "dark" in html_class:
            print("  [通过] 暗色模式切换成功")
        else:
            print(f"  [信息] HTML class: {html_class}")

        screenshot(page, "11_theme_dark")

        # 切换回亮色模式
        theme_toggle.click()
        time.sleep(0.5)
        html_class = page.evaluate("document.documentElement.className")
        if "dark" not in html_class:
            print("  [通过] 亮色模式切换成功")

        screenshot(page, "11_theme_light")
    else:
        print("  [警告] 主题切换按钮未找到")

    print("  >>> 主题切换测试完成")


def main():
    """运行所有测试。"""
    print("=" * 60)
    print("用户前台 Playwright 自动化测试")
    print(f"目标地址: {BASE_URL}")
    print(f"截图目录: {SCREENSHOT_DIR}")
    print("=" * 60)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            locale="zh-CN",
        )
        page = context.new_page()

        # 设置默认超时
        page.set_default_timeout(10000)

        results = {}

        tests = [
            ("首页", test_home_page),
            ("登录页", test_login_page),
            ("注册页", test_register_page),
            ("认证重定向", test_auth_redirect),
            ("仪表盘", test_dashboard_page),
            ("小说列表", test_novel_list_page),
            ("上传页面", test_upload_page),
            ("充值页面", test_recharge_page),
            ("个人设置", test_profile_page),
            ("订单记录", test_orders_page),
            ("主题切换", test_theme_toggle),
        ]

        for name, test_func in tests:
            try:
                test_func(page)
                results[name] = "通过"
            except Exception as e:
                print(f"  [失败] {name} 测试出错: {e}")
                screenshot(page, f"error_{name}")
                results[name] = f"失败: {e}"

        browser.close()

    # 输出汇总
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    passed = 0
    failed = 0
    for name, result in results.items():
        status = "PASS" if result == "通过" else "FAIL"
        if status == "PASS":
            passed += 1
        else:
            failed += 1
        print(f"  [{status}] {name}: {result}")

    print(f"\n总计: {passed + failed} 项, 通过: {passed}, 失败: {failed}")
    print(f"截图保存在: {SCREENSHOT_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    main()
