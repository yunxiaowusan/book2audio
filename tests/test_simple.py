#!/usr/bin/env python3
"""
简化测试脚本
"""
import requests
import json

API_BASE_URL = "http://localhost:8001"
ADMIN_BASE_URL = "http://localhost:8000"

print("=" * 60)
print("简化功能测试")
print("=" * 60)

# 测试1: API 健康检查
print("\n1. 测试 API 健康检查...")
try:
    resp = requests.get(f"{API_BASE_URL}/api/health", timeout=10)
    print(f"   状态码: {resp.status_code}")
    print(f"   响应: {resp.text}")
except Exception as e:
    print(f"   错误: {e}")

# 测试2: 发送验证码
print("\n2. 测试发送验证码...")
try:
    resp = requests.post(f"{API_BASE_URL}/api/auth/phone/send-code",
                        json={"phone": "13800138000"}, timeout=10)
    print(f"   状态码: {resp.status_code}")
    print(f"   响应: {resp.text}")
except Exception as e:
    print(f"   错误: {e}")

# 测试3: 用户登录
print("\n3. 测试用户登录...")
try:
    resp = requests.post(f"{API_BASE_URL}/api/auth/phone/login",
                        json={"phone": "13800138000", "code": "123456"}, timeout=10)
    print(f"   状态码: {resp.status_code}")
    print(f"   响应: {resp.text[:200]}")
except Exception as e:
    print(f"   错误: {e}")

# 测试4: 管理员登录 (Django)
print("\n4. 测试管理员登录 (Django)...")
try:
    resp = requests.post(f"{ADMIN_BASE_URL}/api/system/login/",
                        json={"username": "admin", "password": "123456"}, timeout=10)
    print(f"   状态码: {resp.status_code}")
    data = resp.json()
    if data.get("code") == 2000:
        print(f"   登录成功!")
        admin_token = data.get("data", {}).get("access")
        print(f"   Token: {admin_token[:30]}..." if admin_token else "   Token: None")
    else:
        print(f"   登录失败: {data.get('msg')}")
except Exception as e:
    print(f"   错误: {e}")

# 测试5: 获取用户列表 (需要管理员token)
print("\n5. 测试获取用户列表 (需要管理员token)...")
try:
    # 先获取管理员token
    resp = requests.post(f"{ADMIN_BASE_URL}/api/system/login/",
                        json={"username": "admin", "password": "123456"}, timeout=10)
    data = resp.json()
    if data.get("code") == 2000:
        admin_token = data.get("data", {}).get("access")
        headers = {"Authorization": f"Bearer {admin_token}"}

        # 获取用户列表
        resp = requests.get(f"{ADMIN_BASE_URL}/api/system/user/",
                           headers=headers, timeout=10)
        print(f"   状态码: {resp.status_code}")
        print(f"   响应: {resp.text[:200]}")
    else:
        print(f"   无法获取管理员token")
except Exception as e:
    print(f"   错误: {e}")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)
