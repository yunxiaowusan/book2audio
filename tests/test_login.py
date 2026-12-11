"""
用户登录测试脚本

测试用户前台的登录功能，包括：
1. 发送验证码
2. 使用验证码登录
3. 获取用户信息
"""
import requests
import json
import time

BASE_URL = 'http://localhost:8001'
TEST_PHONE = '13800138000'

def test_login_flow():
    """测试完整登录流程"""
    print('=== 测试用户登录流程 ===\n')

    # 1. 发送验证码
    print('1. 发送验证码...')
    response = requests.post(
        f'{BASE_URL}/api/auth/phone/send-code',
        json={'phone': TEST_PHONE},
        timeout=5
    )
    print(f'   状态码: {response.status_code}')
    print(f'   响应: {response.json()}')

    if response.status_code != 200:
        print('   ❌ 发送验证码失败')
        return

    # 2. 提示用户输入验证码
    print('\n2. 请查看后端控制台获取验证码')
    print('   验证码会打印到后端控制台，格式: [DEV] 向 13800138000 发送验证码: XXXXXX')

    # 3. 等待用户输入验证码
    code = input('\n请输入验证码: ').strip()

    if not code:
        print('   ❌ 验证码不能为空')
        return

    # 4. 使用验证码登录
    print('\n3. 使用验证码登录...')
    response = requests.post(
        f'{BASE_URL}/api/auth/phone/login',
        json={'phone': TEST_PHONE, 'code': code},
        timeout=5
    )
    print(f'   状态码: {response.status_code}')

    if response.status_code != 200:
        print(f'   ❌ 登录失败: {response.json()}')
        return

    data = response.json()
    print(f'   ✅ 登录成功!')
    print(f'   Access Token: {data["access_token"][:50]}...')

    # 5. 使用 Token 获取用户信息
    print('\n4. 获取用户信息...')
    headers = {'Authorization': f'Bearer {data["access_token"]}'}
    response = requests.get(
        f'{BASE_URL}/api/auth/me',
        headers=headers,
        timeout=5
    )
    print(f'   状态码: {response.status_code}')

    if response.status_code == 200:
        user_info = response.json()
        print(f'   ✅ 获取用户信息成功!')
        print(f'   用户ID: {user_info["id"]}')
        print(f'   昵称: {user_info["nickname"]}')
        print(f'   手机号: {user_info["phone"]}')
        print(f'   余额: {user_info["balance"] / 100} 元')
        print(f'   实名状态: {user_info["real_name_status"]}')
    else:
        print(f'   ❌ 获取用户信息失败: {response.json()}')

    print('\n=== 测试完成 ===')


if __name__ == '__main__':
    test_login_flow()
