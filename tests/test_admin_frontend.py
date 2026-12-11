from playwright.sync_api import sync_playwright
import time

def test_admin_frontend():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        # 测试登录
        print("测试登录页...")
        page.goto("http://localhost:3001")
        page.wait_for_load_state("networkidle")
        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_login.png")

        # 检查登录表单
        username_input = page.query_selector('input[placeholder*="用户名"], input[placeholder*="账号"]')
        password_input = page.query_selector('input[type="password"]')

        if username_input and password_input:
            print("登录表单显示正常")

            # 输入账号密码
            username_input.fill("admin")
            password_input.fill("123456")

            # 点击登录按钮
            login_btn = page.query_selector('button:has-text("登录"), button:has-text("Login")')
            if login_btn:
                login_btn.click()
                page.wait_for_timeout(3000)

                # 检查是否登录成功
                current_url = page.url
                print(f"登录后 URL: {current_url}")
                page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_dashboard.png")

                # 测试侧边栏菜单
                print("\n测试侧边栏菜单...")

                # 测试系统管理菜单
                system_menu = page.query_selector('text=系统管理')
                if system_menu:
                    system_menu.click()
                    page.wait_for_timeout(500)
                    print("系统管理菜单展开")

                    # 测试用户管理
                    user_menu = page.query_selector('text=用户管理')
                    if user_menu:
                        user_menu.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_user.png")
                        print("用户管理页面加载")

                    # 测试角色管理
                    role_menu = page.query_selector('text=角色管理')
                    if role_menu:
                        role_menu.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_role.png")
                        print("角色管理页面加载")

                    # 测试菜单管理
                    menu_menu = page.query_selector('text=菜单管理')
                    if menu_menu:
                        menu_menu.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_menu.png")
                        print("菜单管理页面加载")

                    # 测试操作日志
                    log_menu = page.query_selector('text=操作日志')
                    if log_menu:
                        log_menu.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_log.png")
                        print("操作日志页面加载")

                # 测试业务管理菜单
                business_menu = page.query_selector('text=业务管理')
                if business_menu:
                    business_menu.click()
                    page.wait_for_timeout(500)
                    print("\n业务管理菜单展开")

                    # 测试小说管理
                    novel_menu = page.query_selector('text=小说管理')
                    if novel_menu:
                        novel_menu.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_novel.png")
                        print("小说管理页面加载")

                    # 测试音色管理
                    voice_menu = page.query_selector('text=音色管理')
                    if voice_menu:
                        voice_menu.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_voice.png")
                        print("音色管理页面加载")

                    # 测试订单管理
                    order_menu = page.query_selector('text=订单管理')
                    if order_menu:
                        order_menu.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_order.png")
                        print("订单管理页面加载")

                # 测试监控管理菜单
                monitor_menu = page.query_selector('text=监控管理')
                if monitor_menu:
                    monitor_menu.click()
                    page.wait_for_timeout(500)
                    print("\n监控管理菜单展开")

                    # 测试系统监控
                    system_monitor = page.query_selector('text=系统监控')
                    if system_monitor:
                        system_monitor.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_system_monitor.png")
                        print("系统监控页面加载")

                    # 测试服务监控
                    service_monitor = page.query_selector('text=服务监控')
                    if service_monitor:
                        service_monitor.click()
                        page.wait_for_load_state("networkidle")
                        page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_service_monitor.png")
                        print("服务监控页面加载")

                # 测试标签页
                print("\n测试标签页...")
                tags = page.query_selector_all('.tags-view-item, .el-tag')
                print(f"标签页数量: {len(tags)}")

                # 测试用户头像下拉菜单
                print("\n测试用户头像下拉菜单...")
                avatar = page.query_selector('.avatar-container, .user-avatar')
                if avatar:
                    avatar.click()
                    page.wait_for_timeout(500)
                    page.screenshot(path="F:/project/xiaoshuo/tests/screenshots/admin_dropdown.png")
                    print("用户下拉菜单显示")
            else:
                print("未找到登录按钮")
        else:
            print("未找到登录表单")

        browser.close()
        print("\n所有页面测试完成！")

if __name__ == "__main__":
    test_admin_frontend()
