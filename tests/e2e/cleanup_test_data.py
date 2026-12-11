# -*- coding: utf-8 -*-
"""清理本次验证产生的测试数据（Django 侧）

- 演示账号 13800138000：删除本次产生的订单/充值记录/实名记录，余额归零，昵称与头像还原
- E2E 临时账号（用户名 e2e* 与手机号自动建号）：连同订单/记录一并删除
- 自动建号账号由 tests/e2e/.created_accounts.json（api_e2e2.py 自己记账）自动覆盖，
  不再依赖手工维护 TEMP_USERNAMES；消费后记账文件会被清空
- 清理 data/avatars 下这些账号的头像文件
用法：manage.py shell -c "exec(open(r'...cleanup_test_data.py', encoding='utf-8').read())"
"""
import json
from pathlib import Path

from django.conf import settings

from apps.users.models import User, RealNameVerification
from apps.orders.models import Order, RechargeRecord

# 注意：manage.py shell -c "exec(...)" 下 __file__ 指向 manage.py，不能用来推算项目根目录
ROOT = Path(settings.BASE_DIR).resolve().parent
AVATAR_DIR = ROOT / "data" / "avatars"

# ⚠️ 按需修改：演示账号（手机号）。改成你要清理的演示账号即可。
DEMO_MOBILE = "13800138000"
# ⚠️ 按需修改：演示账号清理后要还原的昵称。
DEMO_NICKNAME = "测试用户13800"

# ⚠️ 按需修改：历史验证遗留的临时账号用户名清单。
#   手机号验证码登录会自动建号，username 形如 user_<手机号>（也可能是纯手机号），
#   把本次跑出来的账号补进来，或把不需要的删掉；留空列表则只清理 e2e* 前缀账号。
TEMP_USERNAMES = [
    "user_13666185636",
    # "13666185636",
    # 2026-12-05 第二轮：api_e2e2.py 第 5 节手机号验证码登录自动建号
    "user_13643892100",
    "13643892100",
]

report = {}

# ── 演示账号：只清本次验证痕迹，账号本身保留 ──
demo = User.objects.filter(mobile=DEMO_MOBILE).first()
if demo:
    report["demo_orders"] = Order.objects.filter(user=demo).count()
    Order.objects.filter(user=demo).delete()
    report["demo_recharge_records"] = RechargeRecord.objects.filter(user=demo).count()
    RechargeRecord.objects.filter(user=demo).delete()
    report["demo_real_name"] = RealNameVerification.objects.filter(user=demo).count()
    RealNameVerification.objects.filter(user=demo).delete()
    demo.balance = 0
    demo.nickname = DEMO_NICKNAME
    demo.avatar = None
    demo.save()
    report["demo_reset"] = True

# ── E2E 临时账号：整体删除 ──
temp_users = list(User.objects.filter(username__startswith="e2e"))
# 手机号验证码自动建号的账号（见上方 TEMP_USERNAMES，按需修改）
temp_users += list(User.objects.filter(username__in=TEMP_USERNAMES))

# api_e2e2.py 自动建号时把手机号记到 .created_accounts.json（username 可能是纯手机号，
# 也可能是 user_<手机号>），这里按手机号一并删掉。
# ⚠️ 注意：本脚本用 exec(open(...).read()) 执行，__file__ 指向 manage.py，必须用 ROOT。
CREATED_ACCOUNTS_FILE = ROOT / "tests" / "e2e" / ".created_accounts.json"
created_phones = []
if CREATED_ACCOUNTS_FILE.exists():
    try:
        created_phones = json.loads(CREATED_ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        created_phones = []
if not isinstance(created_phones, list):
    created_phones = []
if created_phones:
    report["ledger_phones"] = created_phones
    temp_users += list(User.objects.filter(mobile__in=created_phones))
    temp_users += list(User.objects.filter(username__in=created_phones))

seen = set()
removed = []
for u in temp_users:
    if u.id in seen:
        continue
    seen.add(u.id)
    Order.objects.filter(user=u).delete()
    RechargeRecord.objects.filter(user=u).delete()
    RealNameVerification.objects.filter(user=u).delete()
    removed.append("%s/%s" % (u.username, u.mobile))
    u.delete()
report["removed_users"] = removed

# 记账文件消费完就清空（写空列表，不删文件）
if CREATED_ACCOUNTS_FILE.exists():
    CREATED_ACCOUNTS_FILE.write_text("[]", encoding="utf-8")

# ── 头像文件 ──
# ⚠️ 注意：这里会清空整个 data/avatars 目录（不只是测试账号的头像）。
removed_files = []
if AVATAR_DIR.exists():
    for p in AVATAR_DIR.glob("*"):
        if p.is_file():
            p.unlink()
            removed_files.append(p.name)
report["removed_avatars"] = removed_files

print("CLEANUP_REPORT", report)
