# E2E 验证脚本（tests/e2e）

本目录是 2026-12-05 这一轮改动的端到端验证脚本，已纳入版本控制。
脚本本身会**写业务数据**（注册账号、充值订单、实名记录、头像文件），跑完必须清理。

> 原始副本仍在 `.agent_tmp/e2e/`（未纳入版本控制的历史产物），以本目录为准。

## 脚本清单

| 脚本 | 用途 | 依赖服务 |
|------|------|----------|
| `api_e2e.py` | 业务主链路：健康检查 → 手机号登录 → 注册 → 余额 → 微信充值（下单/支付/二维码/轮询入账/幂等复查）→ 支付宝充值 → 渠道回调入账 + 重复回调幂等 → 订单列表 → 实名认证（提交/重复/查询）→ Token 刷新 → 未鉴权/越权 → 已支付订单复付 | 8001 + 8002 |
| `api_e2e2.py` | 增量接口：资料更新（昵称/邮箱）、订单类型服务端过滤（recharge/consumption/all/非法值）、修改密码（有密码 / 无密码两类账号）、头像上传（正常/伪装/超限/未鉴权）、头像读取鉴权、头像路径安全 | 8001 |
| `admin_browser.py` | 管理后台浏览器实测（Playwright + Edge）：登录 → 14 个业务页面逐页加载 → 收集控制台错误 / 页面异常 / 4xx-5xx 请求 → 逐页截图 | 15201（+8000） |
| `user_browser.py` | 用户前台浏览器实测（Playwright + Edge）：登录 → 充值（二维码 → 轮询成功 → 余额刷新）→ 订单三档筛选 → 个人设置（昵称保存 / 头像上传 / 实名提交）→ 逐页截图 | 15200（+8001 + 8002） |
| `cleanup_test_data.py` | **清理**上面脚本产生的测试数据（订单/充值记录/实名记录/临时账号/头像文件），必须在跑完其它脚本后执行 | Django（用 `manage.py shell` 执行） |
| `probe_jwt_secret.py` | JWT / Django / 内部 API 密钥的生效值自检 + 伪造 token 能否通过 `GET /api/auth/me`（只读，不写业务数据） | 8001 |

截图与报告输出：`tests/e2e/shots/`（`admin_*.png`、`user_*.png`、`admin_report.json`、`user_report.json`）。
该目录已写入 `.gitignore`，不入库。

## 前置条件

三个后端 + 两个前端都要先起来（`start_all.bat` 可一键启动，它只读 `config.json` 的端口）：

| 服务 | 默认端口 | 启动命令 |
|------|----------|----------|
| API 后端（FastAPI） | 8001 | `venv312\Scripts\python.exe -m uvicorn backend.main:app --port 8001` |
| Django 管理后台 | 8000 | `cd admin_backend; ..\venv312\Scripts\python.exe manage.py runserver 8000` |
| 支付中台 | 8002 | `cd payment_service; ..\venv312\Scripts\python.exe main.py` |
| 用户前台 dev server | 15200 | `cd user-frontend; npm run dev` |
| 管理后台 dev server | 15201 | `cd admin-frontend; npm run dev` |

其它前置条件：

1. **验证码**：脚本登录用固定验证码 `123456`，要求 `config.json` 的 `auth.dev_mode` 为 `true`（默认）。
   环境变量 `DEV_MODE=true` 优先级更高；两者都没开时登录会返回 400「验证码错误」。
2. **支付 mock 渠道**：只有 `config.json` 的 `payment.dev_mode=true` 且微信/支付宝 `app_id` 为空时，
   支付中台才会注册 MOCK 渠道（`/api/health` 的 `channels` 里能看到「模拟支付-…」），
   否则 `api_e2e.py` 的充值链路跑不通。
3. **支付延迟**：`config.json` 的 `payment.mock_pay_delay_seconds`（默认 8 秒）会让 mock 渠道在延迟窗口内
   查单返回 PAYING，之后才 SUCCESS。所以脚本**轮询**状态（间隔 1 秒 / 最多 30 秒），只查一次必然误判。
4. **浏览器脚本**需要 Playwright + Edge：`pip install playwright`（或 `tests\requirements.txt`），
   且本机已安装 Edge（脚本用 `channel="msedge"`）。
5. **数据库**：MySQL 不可用时会回退 SQLite（`data/admin.db`），脚本对两种情况都适用。

## 运行命令

在仓库根目录执行：

```powershell
# API 端到端
venv312\Scripts\python.exe tests\e2e\api_e2e.py
venv312\Scripts\python.exe tests\e2e\api_e2e2.py

# 浏览器端到端（需要 Playwright）
venv312\Scripts\python.exe tests\e2e\admin_browser.py
venv312\Scripts\python.exe tests\e2e\user_browser.py

# JWT 密钥自检（只读）
venv312\Scripts\python.exe tests\e2e\probe_jwt_secret.py
```

清理脚本**不是**普通 python 脚本，要在 Django 环境里执行（在 `admin_backend` 目录下）：

```powershell
cd admin_backend
..\venv312\Scripts\python.exe manage.py shell -c "exec(open(r'E:\project\xiaoshuo\tests\e2e\cleanup_test_data.py', encoding='utf-8').read())"
```

⚠️ 不要用管道把多行代码喂给 `manage.py shell`（会被逐行执行导致 NameError），
必须用上面这种 `shell -c "exec(open(...).read())"` 的写法；脚本内部用 `settings.BASE_DIR` 推算项目根目录
（`manage.py shell -c exec(...)` 下 `__file__` 指向 manage.py，不能用来推算路径）。

## 跑完必须执行 cleanup_test_data.py

这几个脚本会往**共享数据库**里写真实数据，落点是 `data/admin.db`（MySQL 不可用时的 SQLite 回退）
或 MySQL 的 `novel_tts` 库：

- `api_e2e.py` / `api_e2e2.py` 注册的 `e2e_*`、`e2e2_*` 账号
- 演示账号 `13800138000` 的充值订单、充值记录、实名记录、余额、昵称、头像
- 手机号验证码登录自动建号的临时账号（`user_<手机号>`）
- `data/avatars/` 下的头像文件

不清理的后果：

1. 管理后台「用户管理」页会多出一堆测试账号，订单/充值/实名列表被污染；
2. 演示账号余额、昵称、头像被改掉，后续手工验证对不上；
3. 实名记录里留着假的身份证号（`110101199001011234`），审核列表没法看；
4. 再跑一次脚本时，`api_e2e2.py` 的「全部订单 total == 2」这类断言会因为残留数据而失败。

清理脚本要做的事：删掉临时账号及其订单/充值/实名记录 → 把演示账号的订单、充值记录、实名记录删掉、
余额归零、昵称与头像还原 → 清空 `data/avatars/`。

脚本里两处**按需修改**的清单（跑之前确认一下）：

- `TEMP_USERNAMES`：历史遗留的临时账号用户名，本次跑出来的新账号补进去；
- `DEMO_MOBILE` / `DEMO_NICKNAME`：演示账号及其还原后的昵称。
