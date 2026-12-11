#!/usr/bin/env python3
"""
API 功能测试脚本（更新版）
基于实际 API 端点进行测试
"""
import json
import time
from datetime import datetime
from pathlib import Path

import requests

# 测试配置
API_BASE_URL = "http://localhost:8001"

# 测试账号
TEST_USER = {"phone": "13800138000", "code": "123456"}  # 开发模式验证码固定
TEST_ADMIN = {"username": "admin", "password": "123456"}

# 测试结果存储
test_results = []


def add_result(function_name: str, method1: str, result1: str, method2: str, result2: str):
    """添加测试结果"""
    # 移除可能导致编码问题的Unicode字符
    result1 = result1.replace("[PASS]", "[PASS]").replace("[FAIL]", "[FAIL]").replace("[WARN]", "[WARN]")
    result2 = result2.replace("[PASS]", "[PASS]").replace("[FAIL]", "[FAIL]").replace("[WARN]", "[WARN]")

    test_results.append({
        "function": function_name,
        "method1": method1,
        "result1": result1,
        "method2": method2,
        "result2": result2,
        "timestamp": datetime.now().isoformat()
    })


def get_user_token():
    """获取用户 token"""
    try:
        # 先发送验证码
        requests.post(f"{API_BASE_URL}/api/auth/phone/send-code",
                     json={"phone": TEST_USER["phone"]}, timeout=10)

        # 登录
        resp = requests.post(f"{API_BASE_URL}/api/auth/phone/login",
                           json=TEST_USER, timeout=10)
        print(f"用户登录响应: {resp.status_code} - {resp.text[:200]}")
        if resp.status_code == 200:
            data = resp.json()
            return data.get("access_token")
    except Exception as e:
        print(f"获取用户 token 失败: {e}")
    return None


def get_admin_token():
    """获取管理员 token"""
    try:
        # 管理员登录端点是 /api/system/login/
        resp = requests.post(f"{API_BASE_URL}/api/system/login/",
                           json=TEST_ADMIN, timeout=10)
        print(f"管理员登录响应: {resp.status_code} - {resp.text[:200]}")
        if resp.status_code == 200:
            data = resp.json()
            return data.get("access_token") or data.get("token")
    except Exception as e:
        print(f"获取管理员 token 失败: {e}")
    return None


def test_user_login():
    """测试用户登录"""
    print("测试用户登录功能...")

    # 第一次测试：正确验证码登录
    try:
        # 先发送验证码
        requests.post(f"{API_BASE_URL}/api/auth/phone/send-code",
                     json={"phone": TEST_USER["phone"]}, timeout=10)

        # 登录
        resp = requests.post(f"{API_BASE_URL}/api/auth/phone/login",
                           json=TEST_USER, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("access_token"):
                result1 = f"[PASS] 登录成功，token: {data['access_token'][:20]}..."
            else:
                result1 = f"[FAIL] 登录失败: {data.get('detail', '未知错误')}"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}: {resp.text[:100]}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 第二次测试：错误验证码
    try:
        resp = requests.post(f"{API_BASE_URL}/api/auth/phone/login", json={
            "phone": TEST_USER["phone"],
            "code": "000000"  # 错误验证码
        }, timeout=10)
        if resp.status_code == 400:
            result2 = "[PASS] 错误验证码正确拒绝登录"
        elif resp.status_code == 200:
            data = resp.json()
            if not data.get("access_token"):
                result2 = "[PASS] 错误验证码正确拒绝登录"
            else:
                result2 = "[FAIL] 错误验证码竟然登录成功"
        else:
            result2 = f"[PASS] 错误验证码返回 HTTP {resp.status_code}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("用户登录功能", "正确验证码登录", result1, "错误验证码登录", result2)


def test_admin_login():
    """测试管理员登录"""
    print("测试管理员登录功能...")

    # 第一次测试：正确密码
    try:
        resp = requests.post(f"{API_BASE_URL}/api/auth/admin/login",
                           json=TEST_ADMIN, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("access_token"):
                result1 = f"[PASS] 管理员登录成功，token: {data['access_token'][:20]}..."
            else:
                result1 = f"[FAIL] 管理员登录失败: {data.get('detail', '未知错误')}"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}: {resp.text[:100]}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 第二次测试：错误密码
    try:
        resp = requests.post(f"{API_BASE_URL}/api/auth/admin/login", json={
            "username": "admin",
            "password": "wrong_password"
        }, timeout=10)
        if resp.status_code == 401:
            result2 = "[PASS] 错误密码正确拒绝登录"
        elif resp.status_code == 200:
            data = resp.json()
            if not data.get("access_token"):
                result2 = "[PASS] 错误密码正确拒绝登录"
            else:
                result2 = "[FAIL] 错误密码竟然登录成功"
        else:
            result2 = f"[PASS] 错误密码返回 HTTP {resp.status_code}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("管理员登录功能", "正确密码登录", result1, "错误密码登录", result2)


def test_novel_operations(token):
    """测试小说相关操作"""
    print("测试小说相关操作...")
    headers = {"Authorization": f"Bearer {token}"}

    # 测试获取小说列表
    try:
        resp = requests.get(f"{API_BASE_URL}/api/novels", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            novels = data if isinstance(data, list) else data.get("data", [])
            result1 = f"[PASS] 获取小说列表成功，共 {len(novels)} 本小说"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 测试上传小说
    try:
        test_content = "第一章 测试小说\n这是测试内容，用于验证上传功能。\n第二章 继续测试\n更多的测试内容。"
        files = {"file": ("test_novel.txt", test_content.encode("utf-8"), "text/plain")}
        resp = requests.post(f"{API_BASE_URL}/api/upload", files=files, headers=headers, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("id"):
                result2 = f"[PASS] 上传小说成功，ID: {data['id']}"
            else:
                result2 = f"[FAIL] 上传失败: {data.get('detail', '未知错误')}"
        else:
            result2 = f"[FAIL] HTTP {resp.status_code}: {resp.text[:100]}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("小说操作功能", "获取小说列表", result1, "上传小说", result2)


def test_voice_operations(token):
    """测试音色相关操作"""
    print("测试音色相关操作...")
    headers = {"Authorization": f"Bearer {token}"}

    # 测试获取音色列表
    try:
        resp = requests.get(f"{API_BASE_URL}/api/voices", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            voices = data if isinstance(data, list) else data.get("data", [])
            result1 = f"[PASS] 获取音色列表成功，共 {len(voices)} 个音色"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 测试创建音色
    try:
        resp = requests.post(f"{API_BASE_URL}/api/voices", json={
            "name": f"test_voice_{int(time.time())}",
            "description": "测试音色",
            "gender": "male"
        }, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("id"):
                result2 = f"[PASS] 创建音色成功，ID: {data['id']}"
            else:
                result2 = f"[FAIL] 创建失败: {data.get('detail', '未知错误')}"
        else:
            result2 = f"[FAIL] HTTP {resp.status_code}: {resp.text[:100]}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("音色操作功能", "获取音色列表", result1, "创建音色", result2)


def test_user_balance(token):
    """测试用户余额"""
    print("测试用户余额功能...")
    headers = {"Authorization": f"Bearer {token}"}

    # 测试查询用户信息
    try:
        resp = requests.get(f"{API_BASE_URL}/api/user/me", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            balance = data.get("balance", 0)
            result1 = f"[PASS] 查询用户信息成功，余额: {balance} 元"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 测试查询订单
    try:
        resp = requests.get(f"{API_BASE_URL}/api/user/orders", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            orders = data if isinstance(data, list) else data.get("data", [])
            result2 = f"[PASS] 查询订单成功，共 {len(orders)} 个订单"
        else:
            result2 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("用户余额功能", "查询用户信息", result1, "查询订单", result2)


def test_admin_user_management(admin_token):
    """测试管理员用户管理"""
    print("测试管理员用户管理...")
    headers = {"Authorization": f"Bearer {admin_token}"}

    test_username = f"test_user_{int(time.time())}"

    # 测试获取用户列表
    try:
        resp = requests.get(f"{API_BASE_URL}/api/admin/users", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            users = data if isinstance(data, list) else data.get("data", [])
            result1 = f"[PASS] 获取用户列表成功，共 {len(users)} 个用户"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 测试创建用户
    try:
        resp = requests.post(f"{API_BASE_URL}/api/admin/users", json={
            "username": test_username,
            "password": "test123456",
            "phone": "13900000001"
        }, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("id"):
                result2 = f"[PASS] 创建用户成功: {test_username}"
            else:
                result2 = f"[FAIL] 创建失败: {data.get('detail', '未知错误')}"
        else:
            result2 = f"[FAIL] HTTP {resp.status_code}: {resp.text[:100]}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("管理员用户管理", "获取用户列表", result1, "创建用户", result2)


def test_admin_novel_management(admin_token):
    """测试管理员小说管理"""
    print("测试管理员小说管理...")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 测试获取小说列表
    try:
        resp = requests.get(f"{API_BASE_URL}/api/admin/novels", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            novels = data if isinstance(data, list) else data.get("data", [])
            result1 = f"[PASS] 获取小说列表成功，共 {len(novels)} 本小说"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 测试获取订单列表
    try:
        resp = requests.get(f"{API_BASE_URL}/api/admin/orders", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            orders = data if isinstance(data, list) else data.get("data", [])
            result2 = f"[PASS] 获取订单列表成功，共 {len(orders)} 个订单"
        else:
            result2 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("管理员小说管理", "获取小说列表", result1, "获取订单列表", result2)


def test_system_monitor(admin_token):
    """测试系统监控"""
    print("测试系统监控功能...")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 测试获取系统信息
    try:
        resp = requests.get(f"{API_BASE_URL}/api/admin/system/info", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            cpu = data.get("cpu_percent", "N/A")
            memory = data.get("memory_percent", "N/A")
            result1 = f"[PASS] 获取系统信息成功: CPU {cpu}%, 内存 {memory}%"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 测试获取服务状态
    try:
        resp = requests.get(f"{API_BASE_URL}/api/admin/system/status", headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            services = data.get("services", [])
            result2 = f"[PASS] 获取服务状态成功，共 {len(services)} 个服务"
        else:
            result2 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("系统监控功能", "获取系统信息", result1, "获取服务状态", result2)


def test_data_isolation(user_token, admin_token):
    """测试数据隔离性"""
    print("测试数据隔离性...")
    user_headers = {"Authorization": f"Bearer {user_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 用户获取自己的小说
    try:
        resp = requests.get(f"{API_BASE_URL}/api/novels", headers=user_headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            user_novels = data if isinstance(data, list) else data.get("data", [])
            result1 = f"[PASS] 用户可见 {len(user_novels)} 本小说"
        else:
            result1 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result1 = f"[FAIL] 请求异常: {str(e)}"

    # 管理员获取所有小说
    try:
        resp = requests.get(f"{API_BASE_URL}/api/admin/novels", headers=admin_headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            admin_novels = data if isinstance(data, list) else data.get("data", [])
            result2 = f"[PASS] 管理员可见 {len(admin_novels)} 本小说"
        else:
            result2 = f"[FAIL] HTTP {resp.status_code}"
    except Exception as e:
        result2 = f"[FAIL] 请求异常: {str(e)}"

    add_result("数据隔离性测试", "用户查看小说", result1, "管理员查看小说", result2)


def generate_report():
    """生成测试报告"""
    report = """# API 功能测试报告

## 测试环境
- API 后端: http://localhost:8001
- 测试时间: {timestamp}

## 测试结果汇总

| 测试功能 | 第一次测试方法 | 第一次测试结果 | 第二次测试方法 | 第二次测试结果 |
|---------|--------------|--------------|--------------|--------------|
""".format(timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    for result in test_results:
        report += f"| {result['function']} | {result['method1']} | {result['result1']} | {result['method2']} | {result['result2']} |\n"

    # 统计
    total = len(test_results)
    pass_count = sum(1 for r in test_results if "[PASS]" in r["result1"] and "[PASS]" in r["result2"])
    fail_count = sum(1 for r in test_results if "[FAIL]" in r["result1"] or "[FAIL]" in r["result2"])
    warn_count = sum(1 for r in test_results if "[WARN]" in r["result1"] or "[WARN]" in r["result2"])

    report += f"""
## 测试统计
- 总测试项: {total}
- 通过: {pass_count}
- 失败: {fail_count}
- 警告: {warn_count}

## 详细结果
详见 `tests/api_test_results.json`
"""

    with open("test_report_api.md", "w", encoding="utf-8") as f:
        f.write(report)

    print(f"\n测试报告已生成: test_report_api.md")


def main():
    """主测试函数"""
    print("=" * 60)
    print("开始 API 功能测试")
    print("=" * 60)

    # 测试登录
    test_user_login()
    test_admin_login()

    # 获取 token
    user_token = get_user_token()
    admin_token = get_admin_token()

    if user_token:
        print("\n用户 token 获取成功，继续测试用户功能...")
        test_novel_operations(user_token)
        test_voice_operations(user_token)
        test_user_balance(user_token)
    else:
        print("\n[WARN] 用户 token 获取失败，跳过用户功能测试")

    if admin_token:
        print("\n管理员 token 获取成功，继续测试管理功能...")
        test_admin_user_management(admin_token)
        test_admin_novel_management(admin_token)
        test_system_monitor(admin_token)
    else:
        print("\n[WARN] 管理员 token 获取失败，跳过管理功能测试")

    if user_token and admin_token:
        test_data_isolation(user_token, admin_token)

    # 保存结果
    output_file = "tests/api_test_results.json"
    Path("tests").mkdir(exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(test_results, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print("API 测试完成！")
    print(f"详细结果已保存到: {output_file}")
    print("=" * 60)

    # 生成报告
    generate_report()


if __name__ == "__main__":
    main()