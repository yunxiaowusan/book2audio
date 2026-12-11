# AGENTS.md

基于 MiniMax LLM + VoxCPM2 的小说转有声书平台：FastAPI 业务后端 + Django 管理后台 + FastAPI 支付中台 + 两套 Vue 3 前端（用户前台 / 管理后台）。多服务同仓，无 workspace 编排。

## Setup commands

Python 服务共用根目录 `venv312`（Python 3.12.14）；前端用 npm（`package-lock.json` 已提交）。本机已验证 Node v22.23.2 / npm 10.9.8。

- 装 Python 依赖：`venv312\Scripts\python.exe -m pip install -r backend\requirements.txt`，另需 `admin_backend\requirements.txt`、`payment_service\requirements.txt`；测试脚本用 `tests\requirements.txt`
- 装前端依赖：`cd user-frontend && npm install`、`cd admin-frontend && npm install`
- 一键启动：`start_all.bat`（端口从 `config.json` 的 `server` 段读取；首次先跑 `init_admin.bat` 建库并创建 admin 账号）。现在是 **6 步**：Redis → 用户前台+API → Django → 支付中台 → arq worker → 管理后台；`stop_all.bat` 已同步杀 `Redis` / `arq-Worker` 两个窗口
- 手动启动（端口以 `config.json` 为准，下面是默认值）：
  - API 后端：`venv312\Scripts\python.exe -m uvicorn backend.main:app --port 8001`
  - Django 后台：`cd admin_backend && ..\venv312\Scripts\python.exe manage.py runserver 8000`
  - 支付中台：`cd payment_service && ..\venv312\Scripts\python.exe main.py`
  - Redis（arq 队列 / 合成进度 / 验证码）：`cd .tools\redis && .\redis-server.exe`（免安装 5.0.14.1；缺它时 TTS 合成没有消费者、验证码回退进程内内存）
  - arq worker（TTS 合成消费者）：**必须在仓库根目录** `venv312\Scripts\python.exe -m arq backend.tasks.WorkerSettings`
  - 前端：`npm run dev`（user-frontend → 15200，admin-frontend → 15201）
- 构建：`npm run build`（= `vue-tsc && vite build`，类型检查含在内）；Windows 部署包 `python build_exe.py` → `dist/novel-tts/`
- 停止：`stop_all.bat`
- `venv312` 已修复（2026-12-05）：`pyvenv.cfg` 原指向已删除的 uv Python 3.12.11，已改指向本机 `C:\Users\30841\AppData\Local\uv-python\cpython-3.12.14-windows-x86_64-none\python.exe`，原文件备份为 `pyvenv.cfg.bak`；已补装 `qrcode`、`xmltodict`（`backend/requirements.txt` 含 `qrcode>=8.0`）
- 做登录相关验证时**不用再设环境变量**了：开发态开关已进 `config.json` 的 `auth.dev_mode`（默认 `true`），API 后端正常启动就能用固定验证码 `123456` 登录（原因见 Security 的验证码说明；环境变量 `DEV_MODE=true` 仍可临时覆盖）

## Project layout

- `backend/` — FastAPI 业务后端：`main.py` 入口、`routers/`、`ai/`（LLM 人物分析 / 文本结构化）、`tts/`（VoxCPM2 合成、合并、注入）、`auth/`、`storage/`、`parsers/`、`tasks/`（arq 队列）
- `admin_backend/` — Django + DRF 管理后台：`apps/{system,users,orders,novels,voices,monitor}`、`application/settings.py`
- `payment_service/` — FastAPI 支付中台：`channels/{wechat,alipay}.py`、`routers/`、`core/`
- `user-frontend/` — 用户前台（Vue 3 + Vite + TS + Element Plus + WaveSurfer）
- `admin-frontend/` — 管理后台前端（Vue 3 + Vite + TS + Element Plus + ECharts）
- `frontend/` — 旧版静态页，已整合进 user-frontend；`backend/main.py` 仍会挂载它
- `zhongzi/` — 音色库（参考音频 + `voice_map.json` 等映射表）
- `scripts/` — 音色导入 / 克隆 / 打标签等一次性脚本
- `.tools/redis/` — 免安装 Redis 5.0.14.1（tporadowski Windows build，已进 `.gitignore`）；本机 winget 只有 2016 年的 `Redis.Redis` 3.0.504，不要用
- `sql/init.sql`、`docker/`、`nginx/`、`docker-compose.yml` — 建库脚本与容器化部署
- `tests/` — 脚本化测试（不是测试框架）
- `config.json` — 唯一配置源；`CLAUDE.md` — 更完整的说明（配置生效范围、API 清单）
- `data/`、`build/`、`dist/`、`venv312/`、`reference_projects/`、`test_screenshots/` — 运行时产物 / 依赖 / 参考项目，不要改
- 仓库根目录有历史误建的垃圾文件（如 `{user.balance}`、`Optional[str]`、`{,`），`.gitignore` 已忽略，不要当成项目文件

## Code style

- 前端：Vue 3 SFC + `<script setup lang="ts">`；`tsconfig.json` 已开 `strict: true`；别名 `@/` → `src/`；请求集中在 `src/api/*.ts`，状态用 Pinia（`src/store`）；仓库内无 ESLint / Prettier 配置
- Python：4 空格缩进、中文 docstring、包内相对导入（`from ..config import ...`）、模块级单例（`config`、`store`）；仓库内无 ruff / flake8 / mypy 配置
- 硬约束，改动时不要破坏：
  - JSON 落盘一律走 `atomic_json_write()`（`backend/storage/file_store.py`），不要直接 `open(..., "w")` 写 JSON
  - VoxCPM2 非线程安全：所有 `model.generate()` 必须包在 `_generate_lock`（`backend/tts/voxcpm_synthesizer.py`）里串行执行
  - `config.json` 是唯一配置源：新增参数先加进 `config.json`，再由 `backend/config.py`、Django `settings.py`、`payment_service/config.py`、两个 `vite.config.ts` 读取，不要在代码里写死端口或模型名
  - `user-frontend/vite.config.ts` 里 `/api/payment`、`/api/orders`、`/api/refunds`、`/api/notify` 四条代理必须排在 `/api` 之前，否则会被后端规则截走

## Testing instructions

- 没有测试框架、没有 CI（无 pytest / vitest 配置，无 `.github/workflows`）。`tests/` 下是独立脚本，运行时需要相关服务已启动：
  - 冒烟：`venv312\Scripts\python.exe tests\test_simple.py`
  - API / 全量：`tests\test_api_updated.py`、`tests\test_full.py`
  - 浏览器（Playwright，需前后端都在跑）：`tests\test_browser.py`
  - 结果写入 `tests\*.json` 与根目录 `test_report*.md`
- Django 各 app 没有 `tests.py`，`manage.py test` 目前无用例
- 改前端至少跑 `npm run build`（vue-tsc 会拦类型错）；改后端至少跑冒烟脚本并确认 `GET /api/health` 返回 ok
- 本轮（2026-12-05）的验证脚本**已入库** `tests\e2e\`（`.agent_tmp\e2e\` 只是历史副本，以 `tests\e2e\` 为准）：`api_e2e.py`（登录/注册/充值/回调入账/订单/实名/越权）、`api_e2e2.py`（资料/订单类型过滤/改密/头像）、`admin_browser.py` 与 `user_browser.py`（Playwright + Edge）、`cleanup_test_data.py`（用 `manage.py shell -c "exec(open(..., encoding='utf-8').read())"` 执行，不要用管道喂多行代码）、`probe_jwt_secret.py`（JWT 密钥自检）、`tts_e2e.py`（绕过 LLM 直接 PUT 结构化 JSON，验证入队 → arq worker 消费 → 音频落盘；**当前因 VoxCPM2 模型文件缺失只能验证到「入队 + worker 消费」**）；每个脚本的用途/前置条件/运行命令见 `tests\e2e\README.md`
- 跑完 e2e **必须**执行 `tests\e2e\cleanup_test_data.py`：这些脚本会往共享库（`data/admin.db`，MySQL 不可用时的 SQLite 回退）写账号、订单、充值记录、实名与头像文件，不清理会污染「用户管理」页和演示账号余额，再跑一次还会因残留数据导致断言失败
- `api_e2e2.py` 第 5 节用**随机**手机号验证「验证码登录自动建号」，这类账号不在 `e2e*` 前缀里、清理脚本抓不到；现在脚本自己把手机号记到 `tests\e2e\.created_accounts.json`（已进 `.gitignore`），`cleanup_test_data.py` 读走、删账号、再把文件写回 `[]` —— 不再需要手工往 `TEMP_USERNAMES` 里补。不补就会每跑一次回归多一个孤儿账号（实测漏过一次：`users_user` 12 → 13）
- 一键门禁：`pwsh -File scripts\gate.ps1` → 依次跑两个前端的 `npm run build`（含 vue-tsc 类型检查）、`manage.py check`、**`tests\check_schema_owners.py`（schema 归属门禁）**、`manage.py makemigrations --check --dry-run`、两个后端的 `/api/health` 健康检查，健康检查通过时再跑 `tests\test_simple.py`（共 8 项；2026-12-05 实测 PASS=8 FAIL=0 未执行=0）；服务不可达时相关步骤打印「未执行」且**不算 FAIL**，有 FAIL 才 `exit 1`

## 关键接口约定（2026-12-05 新增/变更）

数据归属：订单 / 充值记录 / 实名记录 / 余额归 Django；FastAPI 只做鉴权代理；支付中台只管支付单。金额 Django 用元、支付中台用分，FastAPI 负责换算。

- FastAPI（`backend/routers/user.py`，前缀 `/api`）：
  - 充值：`POST /user/recharge/create`（元）→ `POST /user/recharge/pay` → `GET /user/recharge/qr/{order_no}`（PNG，需 Authorization，前端必须 fetch blob，`<img src>` 带不了鉴权头）→ `GET /user/recharge/status/{order_no}`
  - **支付成功唯一判据 = 轮询 `status === 'SUCCESS'`**；`pay` 返回 SUCCESS 只代表下单成功（真实微信 `unified_order` 同样返回 SUCCESS），不能据此判定已支付。`paid=true` 才是本次新入账，重复查询为 `false`（幂等）。开发态 mock 渠道配了 `payment.mock_pay_delay_seconds`（默认 8 秒），延迟窗口内查单返回 `PAYING`，之后才 `SUCCESS`，所以必须轮询（间隔 1 秒 / 最多 30 秒），只查一次必然误判
  - `POST /user/recharge/notify`（无 JWT，`X-Notify-Key` 校验；`payment.notify_key` 为空时直接放行，仅限开发）
  - `GET /user/orders?page=&page_size=&order_type=`（`recharge` / `consumption`，**服务端过滤**；返回 `{items,total,page,page_size}`）
  - `POST /user/real-name/submit`、`GET /user/real-name/status`（待审或已通过时重复提交返回 409）
  - `POST /user/avatar`（multipart，PNG/JPG/WEBP ≤2MB，按文件头校验）+ `GET /avatars/{filename}`（**需要登录鉴权**；`<img src>` 带不了 Authorization 头，前端改用 fetch blob → `URL.createObjectURL` 显示，见 `user-frontend/src/composables/useAvatarUrl.ts`）
  - `POST /user/change-password`（Django 校验原密码；验证码登录建号的账号没有密码，返回 400 并说明原因）
- Django 内部 API（`admin_backend/apps/users/internal_views.py`，前缀 `/internal/user`，`X-Internal-Key`）：`recharge/create`、`recharge/paid`（CAS 条件更新 + `F()` 原子累加余额，幂等）、`recharge/by-order/{order_no}`、`{user_id}/orders/`、`{user_id}/real-name/`、`{user_id}/change-password/`
- 前端：`user-frontend/src/api/request.ts` 已处理 401 自动刷新（access / refresh 必须成对存）、blob 直通、以及 FormData 请求自动去掉实例默认的 `application/json`（axios 1.x 会把 FormData 转成 JSON）

## 架构约定（2026-12-05 第三轮：P0–P4）

- **P0 合成链路**：TTS 合成改走 arq 队列（`backend/tasks/`，`WorkerSettings`：`max_jobs=1`、`job_timeout=3600`、`max_tries=2`），进度写 Redis。`POST /api/novels/{id}/tts/{chapter}` 只入队（`task_id = tts:{novel_id}:{chapter_id}`），`GET .../tts/{chapter}/status` 从 Redis 读。**未验证**：VoxCPM2 模型文件缺失（`backend/tts/voxcpm_synthesizer.py` 硬编码 `~/.cache/modelscope/hub/models/OpenBMB/VoxCPM2`，无自动下载、无下载脚本），所以合成产物无法端到端验证
  - **运维注意**：Redis 断开时 arq worker 会**直接退出**（2026-12-05 实测：Redis 停掉后 worker 约 3 秒内退出、退出码 1），Redis 恢复后必须重启 worker（`start_all.bat` 没有守护/自动重启）；这段时间入队的任务会留在 Redis 里，等下一个 worker 起来才被消费
- **P1 鉴权不阻塞事件循环**：`get_current_user` / `get_current_user_optional` / `POST /auth/refresh` / `voices.py` 的内部 key 通道，回源 Django 一律 `await run_in_threadpool(django_client.get_user_profile, user_id)`（同步 httpx 放线程池）。实测探针 `.agent_tmp\probe_loop_blocking.py`：把回源换成 1 秒慢调用时心跳 ticks=33（不阻塞）；把 `run_in_threadpool` 换成内联同步调用的反例 ticks=0（阻塞）—— 探针不是恒真通过
- **P2 鉴权不缓存（曾加过 30s TTL，已回退）**：余额是资金字段，缓存会让「充值已入账但 `GET /api/user/balance` 仍是旧值」（实测 `api_e2e.py` 失败 1 项「回调后余额 +5」，回退后 0 失败、最终余额 18.0 = 期望 18.0）。代价是每请求 1 次跨进程 HTTP（与改动前一致），换来余额与封禁立即生效。`django_client.verify_user` / `invalidate_user_cache` 已删除；Django 侧 `POST /internal/user/verify/`（`VerifyTokenView`）现在**没有调用方**，属可清理的死端点
- **P2 附带（易踩）**：`GET /internal/user/{id}/profile/` **只过滤 `is_delete=False`，不过滤 `is_active`**（`verify` 接口两者都过滤），所以鉴权处必须显式判 `user_data.get("is_active", True)`，否则被封禁用户仍能通过鉴权
- **P3 schema 归属门禁**：`tests\check_schema_owners.py`（已进 `scripts\gate.ps1`）。断言 1 = SQLAlchemy × Django 表名交集必须落在 `ALLOWED_OVERLAP` 白名单内（实测 **10 张**：`users_user` / `users_social_auth` / `users_verify_code` / `users_real_name_verification` / `orders_order` / `orders_consumption_record` / `novels_novel` / `novels_chapter` / `novels_character` / `novels_voice`），出现新增重叠即 FAIL；断言 2 = 扫 `backend/auth/*.py` 找对 `User` 模型的显式写入。**已知盲区（脚本 docstring 自述）**：跨行写法与实例变量写入（`db.add(user)`）只算「宽松命中」、不判失败 —— `backends.py` 里 `PhoneBackend` / `EmailBackend` / `WechatBackend` 的 3 处 `db.add(user)` 正是这种，且这三个类全仓无人 import
- **P3 门禁没覆盖的两处风险**：门禁只比表名、不看列。① `backend/main.py` 启动时 `init_db()` 与 `init_novel_db()` 各调一次 `Base.metadata.create_all(_engine)`，而 `Base.metadata` 含 Django 所属的 `users_*` / `orders_*` 表 —— 现有库上 `checkfirst` 是空操作，但全新库上 FastAPI 先启动就会用 SQLAlchemy 的列定义把 Django 的表建出来；② `backend/models/novel.py` 的 `_migrate_add_narration_voice_id()` 手工给 `novels_novel` 加列，Django 的 `novels.Novel` 模型没有这个字段，所以 `makemigrations --check` 查不出这处列级漂移
- **P4 验证码上 Redis**：`backend/auth/backends.py` 的验证码记录改为 **Redis 优先 + 进程内字典回退**（同步 redis 客户端，连接参数取 `config.redis_host/port/password/db`，空密码必须传 `None`）；任何 Redis 异常都**永久**标记不可用并回退内存、绝不向上抛，登录不中断。Redis 5.0 不支持 `SET ... KEEPTTL`，所以回写尝试次数时先读剩余 TTL 再带 `ex=` 重写；TTL 下限钳 1 秒（`expire_seconds` 非正时记录仍会被 `expires_at` 判过期）

## 账号体系与用户列表口径

账号分两张表（终端用户 / 管理员），业务数据各归各表，别混。下文的「事实」= 读代码/实测得到；「推断」= 由证据推出但未直接验证；「未查清」= 没找到依据。

**表归属**

- 【事实】终端用户：`admin_backend/apps/users/models.py` 的 `User`（继承 `AbstractUser`，`Meta.db_table = 'users_user'`），并且是 Django 的 `AUTH_USER_MODEL`（`application/settings.py`：`AUTH_USER_MODEL = 'users.User'`）
- 【事实】管理员：`admin_backend/apps/system/models.py` 的 `AdminUser`（`Meta.db_table = 'system_admin_user'`），模型注释写明「与前端用户（apps.users.User）分离」
- 【事实】FastAPI 侧用 SQLAlchemy 映射的是**同一张** `users_user`（`backend/auth/models.py`：`__tablename__ = "users_user"`）；Django 与 FastAPI 共享同一个库（MySQL `novel_tts`，MySQL 不可用时两边都回退到 `data/admin.db`）

**管理后台「用户管理」页的链路与过滤口径**

- 【事实】菜单项 `/system/user`（标题「用户管理」，`admin-frontend/src/router/index.ts` 的 `menuGroups`）→ 页面 `admin-frontend/src/views/system/User.vue` → `getUsers()`（`admin-frontend/src/api/system.ts`）→ `GET /api/users/list/`
- 【事实】Django 侧：`application/urls.py` 的 `path('api/users/', include('apps.users.urls'))` → `apps/users/urls.py` 用 `SimpleRouter` 把 `UserViewSet` 注册成 `list` → `apps/users/views.py`
- 【事实】**过滤口径 = `User.objects.filter(is_delete=False)`**（`UserViewSet.queryset`）：被逻辑删除的用户不出现在列表里。其余：`search_fields = ['username','nickname','mobile','email']`、`filterset_fields = ['gender','identity','is_active']`（只有请求带了这些 query 参数才生效，前端只传 `page`/`limit`/`search`，`is_active` 为空时不传）、`ordering = ['-date_joined']`、分页 `utils/pagination.py` 的 `CustomPagination`（每页 10 条，`page_size_query_param='limit'`）
- 【事实】所以「页面显示 N 条」≠ `User.objects.count()`：差值就是 `is_delete=True` 的行

**为什么「显示 4 条」而 `users_user` 有 12 行**

- 【事实·实测】2026-12-05 只读查询 `data/admin.db`：`users_user` 共 12 行，其中 `is_delete=True` 9 行、`is_delete=False` 3 行（`test_16241`、`testuser2`、`user_13800138000`）
- 【事实】本轮浏览器实测截图 `.agent_tmp/shots/admin_system_user.png`（2026-12-05 09:0x）显示「共 4 条」，4 行是 `13666185636`、`test_16241`、`testuser2`、`user_13800138000` —— 多出来的第 4 条是本轮 e2e 用验证码登录自动建出来的临时账号，后来被 `cleanup_test_data.py` 硬删除，所以现在只剩 3 条
- 【事实】`AdminUser` 表 3 行（`admin`、`test_user_1779965872`、`test_user_1779966162`）；`AdminUser` **不**出现在「用户管理」页 —— 那个页查的是 `users_user`

**`/api/system/login/` 认证的是哪张表**

- 【事实】`admin_backend/apps/system/views.py` 的 `LoginViewSet.create`：`AdminUser.objects.get(username=username)` + `check_password(password, user.password)` → 认证的是 **`system_admin_user`（`AdminUser`）**，不是 `users_user`
- 【事实】token 由 `rest_framework_simplejwt` 签发（payload 含 `user_id`/`username`），后续请求由 `utils/authentication.py` 的 `AdminJWTAuthentication` 用 `AdminUser.objects.get(id=user_id)` 反查
- 【事实】后台登录**不能**用 `users_user` 里的同名账号 —— `users_user` 里确实有一行叫 `admin`，但它不是后台管理员

**`users_user` 里为什么会有 `admin`、`fix_v2` 这类账号**

- 【事实】`users_user` 的行由 FastAPI → Django 内部 API 创建：`admin_backend/apps/users/internal_views.py` 的 `RegisterView` / `UserByMobileView` / `UserByEmailView` / `UserBySocialView`（`POST /internal/user/...`，带 `X-Internal-Key`），对应 FastAPI 的注册 / 手机号登录 / 邮箱登录 / 微信登录自动建号（`backend/auth/backends.py`、`backend/auth/django_client.py`）
- 【事实】实测行级数据：`users_user` 里 `admin` 行的 `is_staff=True`、`is_superuser=True`、`password=''`、`mobile=NULL`、`nickname='管理员'`、已软删除；`fix_v2` / `fix_verify` / `disable_test` / `shared_test` / `test_crud_1` / `test_link_1` / `testuser_api` / `u84626` 全部 `is_delete=True`（`disable_test` 另外 `is_active=False`）
- 【事实】`shared_test` 这行来源能对上：仓库根目录 `test_shared_db.py` 用 FastAPI 注册 `shared_test`，脚本末尾调 `DELETE /api/users/list/{uid}/`，而 Django 的 `UserViewSet.destroy` 只置 `is_delete=True`（逻辑删除），所以它留在表里但不显示
- 【推断】`users_user` 里 `admin` 那行是早期调试轮次手工建的（`manage.py shell` 或 Django Admin 后台），不是当前代码里任何路径创建的 —— 依据：① 仓库内没有代码创建 `is_superuser=True` 且 `password` 为空的 `users_user` 行（`createsuperuser` 会写 `!` 开头的不可用密码，这里是空串）；② `nickname='管理员'` 是手工填的中文
- 【未查清】`fix_v2` / `fix_verify` / `test_crud_1` / `test_link_1` / `testuser_api` / `u84626` / `testuser2` / `test_16241` 的具体创建脚本没在仓库里找到（名字像 2026-05-28 那轮调试的临时账号），只能确认它们是 `users_user` 的行且多数已软删除
- 【未查清】`system_admin_user` 里两行 `test_user_<unix时间戳>` 的创建来源：名字格式与 `tests/test_api.py`、`tests/test_full.py`、`tests/test_api_updated.py` 里的 `f"test_user_{int(time.time())}"` 一致（创建时间比名字里的时间戳晚约 5 秒），但那些脚本 POST 的是 FastAPI 的 `/api/admin/users`（当前后端没有这个路由），推断是当年经 `POST /api/system/user/` 建的

**清理数据时该动哪张表**

- 终端用户侧：`users_user`（账号/余额/头像）、`orders_order`、`orders_recharge_record`、`orders_consumption_record`、`users_real_name_verification`
- 后台管理员侧：`system_admin_user`（`init_admin.bat` 建的 `admin` 在这张表）
- 两张表**都有**叫 `admin` 的行但互不相干：清终端用户别碰 `system_admin_user`（否则后台登不进去），清管理员别动 `users_user`
- 本轮 e2e 的清理脚本 `tests/e2e/cleanup_test_data.py` 只动终端用户侧（`users_user` + orders + 实名 + `data/avatars/`），演示账号只还原余额/昵称/头像、不删账号

## 前端约定（2026-12-05 变更）

- 错误提示去重：user-frontend 的 `src/api/request.ts` 已对齐 admin-frontend 的 `isHandledError` 模式 —— 全局拦截器提示过的错误会打上 `handled` 标记，视图层不再二次弹窗；同时新增 `silent` 请求配置项（`request.get(url, { silent: true })`），出错不弹全局 toast，由调用方自行处理
  - `silent` 是拦截器的完整契约：HTTP 错误、401 登录过期、**业务码失败（`code` 不在 0/200/2000）**都不弹全局 toast，只 reject 并打 `handled` 标记 —— 所以用 `silent` 的地方必须自己提示
  - 请求被取消不算故障：`ERR_CANCELED` / `ERR_ABORTED` / `CanceledError`（AbortController 或页面跳转中止）两个前端的拦截器都只 reject、不弹 toast
  - 轮询接口一律 `silent` + 调用方自己提示：`api/payment.ts` 的 `getRechargeStatus()`、`api/novel.ts` 的 `getAnalyzeStatus()` / `getAutoSynthesizeStatus()` / `getDesignVoicesStatus()`；`Synthesis.vue` 三个轮询在连续失败达上限时自己弹「状态查询连续失败，已停止轮询」（不要再套 `isHandledError` 守卫，否则这条提示会被吞掉）
  - **裸 `fetch` 不经过 axios 拦截器，`isHandledError()` 恒为 false**：这种地方加守卫就是死代码，必须自己提示（`Player.vue` 的下载、`ModelStatus.vue` 的模型预热都是裸 fetch）
- 支付轮询用静默请求：`api/payment.ts` 的 `getRechargeStatus()` 带 `{ silent: true }`，`PayDialog.vue` 累计连续 3 次失败才停止轮询并提示一次（否则 3 秒一次的轮询会刷屏全局 toast）
- 头像：后端 `GET /api/avatars/{filename}` 需鉴权，前端用 `useAvatarUrl()`（`user-frontend/src/composables/useAvatarUrl.ts`）fetch blob → `URL.createObjectURL` 显示，组件卸载时 `revokeObjectURL`；取回失败静默回退到首字母。**三处渲染头像的组件都要走它**：`Header.vue`、`views/Profile.vue`、`views/Dashboard.vue`（直接写 `:src="userStore.userInfo?.avatar"` 会 401）
- 拆包：两个前端的 `vite.config.ts` 都用 `manualChunks(id)` 按 node_modules 路径归组（vue / element-plus / element-plus-icons / zrender / echarts / wavesurfer）。实测（2026-12-05 构建，admin-frontend）：入口 `index` 54.98 kB、`vue` 112.30 kB、`element-plus-icons` 170.82 kB、`echarts` 341.87 kB、`zrender` 170.55 kB、`element-plus` 903.30 kB —— **只剩 `element-plus` 一个 chunk 超过 500 kB，构建仍会输出一条 "Some chunks are larger than 500 kB" 警告**（user-frontend 同理：element-plus 903.27 kB、入口 53.30 kB、`wavesurfer` 40.39 kB）。根因是 `main.ts` 里 `app.use(ElementPlus)` 全量注册；要消除得改成按组件注册或路由级懒加载（未做，也没用 `chunkSizeWarningLimit` 掩盖）。实测按组件名把 element-plus 散列成多个 chunk 会产生 8 条 `Circular chunk: el-3 -> el-2 -> el-0 -> el-3` 警告（组件互相 import 跨 chunk 成环，运行时有 TDZ 风险），比体积警告更糟，所以保持单 chunk
- ECharts 按需引入：三个图表页（`monitor/System.vue`、`finance/Statistics.vue`、`Dashboard.vue`）统一从 `admin-frontend/src/utils/echarts.ts` import（只注册 LineChart / PieChart / GaugeChart + Tooltip / Legend / Grid + CanvasRenderer，导出 `echarts` / `ECOption` / `ECharts`）；新增图表或组件要在该文件的 `use()` 里补上，否则运行时报「Component not found」。`vite.config.ts` 的 `optimizeDeps.include` 显式列了 `echarts/core`、`echarts/charts`、`echarts/components`、`echarts/renderers` —— 不列的话 Vite 要等页面第一次请求到这些深路径才重新预打包并整页 reload（实测这一下会打断正在跑的 Playwright 脚本）
- 监控页轮询：admin-frontend `src/views/monitor/System.vue` 在 `document.visibilityState === 'hidden'` 时暂停轮询，`visibilitychange` 时恢复（`onMounted` / `onUnmounted` 里绑定与解绑）；隐藏 / `onDeactivated` / `onUnmounted` 时还会 `abortInFlight()` 掐掉在途请求（`pollAbort` + `getSystemInfo({ signal })`），所以离开监控页时浏览器会报 `net::ERR_ABORTED` —— 这是预期行为不是故障（拦截器不弹 toast）。实测：隐藏 12 秒内 0 个新请求，恢复可见后立即补 1 次

## PR & commit conventions

- 仓库无远端、无 CI；当前分支 `1.0.3`，`init.defaultBranch=master`
- 提交信息用 conventional commits（`feat:` / `fix:` / `docs:` / `refactor:`）；历史里也混用过版本号前缀
- 不要用 `commit.bat`：它硬编码 `F:\project\xiaoshuo`（仓库现在在 `E:\project\xiaoshuo`），且会改本仓 `user.name` / `user.email`
- `node_modules` 曾被纳入版本控制，`git status` 噪音很大：提交前用 `git status --short` 确认只带上你要改的文件
- 本机 git 报 dubious ownership 时，用 `git -c safe.directory=E:/project/xiaoshuo ...` 临时放行，不要改全局 git 配置

## Security

- 密钥都放在 `config.json`（`llm.api_key`、`auth.jwt_secret`、`payment.*`、`database.password`），而 `config.json` 未被 `.gitignore` 忽略 —— 不要把真实密钥写进这个文件；用环境变量覆盖：`MINIMAX_API_KEY`、`AUTH_SECRET_KEY`
- `.env`、`.env.local` 已在 `.gitignore`
- 开发态兜底：MySQL / Redis 不可用时自动回退 SQLite（`data/auth.db`、`data/admin.db`）与本地内存缓存；支付中台回退纯内存模式
- 验证码存储：`save_verify_code()` / `check_verify_code()` 现在**优先写 Redis**（key 前缀见 `backends.py` 的 `_redis_key()`），Redis 不可用或运行期抛异常时**永久**回退进程内字典（不抛异常、登录不中断）；开发态固定码逻辑不变
- 验证码：`backend/auth/backends.py` 的 `check_verify_code()` **只在开发态开启时**接受固定 `123456`；开关已进 `config.json` 的 `auth.dev_mode`（默认 `true`），环境变量 `DEV_MODE=true` 优先级更高；原先 `SCREENSHOT_DEBUG=true` 的无条件放行后门**已删除**。开发态关闭时是随机 6 位码并打印到后端 stdout（`[DEV] 向 <手机号> 发送验证码: xxxxxx`），此时用 `123456` 登录会返回 400「验证码错误」（2026-12-05 实测：8011 端口起 `DEV_MODE=false` 实例，`123456` → 400，用 stdout 里的真实 6 位码 → 200 + token）
- `config.json` 的 `payment.dev_mode=true` 且微信/支付宝密钥为空时，支付中台会注册 **MOCK 渠道**（`payment_service/channels/mock.py`）；生产必须 `dev_mode=false` 并配置 `payment.notify_key` 与 `payment.api_keys`
- mock 渠道的支付延迟：`payment.mock_pay_delay_seconds`（默认 8 秒）—— 订单创建后这段时间内 `query_order` 返回 `PAYING`，超过才返回 `SUCCESS`，用来在开发态压测前端「支付中」的轮询体验
- 支付中台的 `/api/health` 带 `storage` 字段（`mysql` / `memory`）；`payment.dev_mode=false` 且 MySQL 不可用时**服务启动直接失败**（内存模式只允许开发态用，否则订单/退款重启即丢）。实测 `PAYMENT_DEV_MODE=false` + `PAYMENT_PORT=8012`：lifespan 抛 `RuntimeError`，uvicorn 打印 `Application startup failed. Exiting.`，进程退出码 3
- `payment_service/core/payment.py` 的 `pymysql.connect(...)` 带 `connect_timeout=3`：`/api/health` 的 `storage` 字段也要走这条连接，MySQL 丢包（而非拒绝）时不设超时会一直阻塞到 TCP 超时，门禁/监控会误判服务不可用
