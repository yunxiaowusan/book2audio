# 小说配音网站 (Novel TTS)

基于 MiniMax LLM + VoxCPM2 的小说转有声书商业化平台。

## 项目概述

将小说文本转换为高质量有声书，支持：
- 用户注册登录（手机号/邮箱/微信）
- 小说上传与章节解析
- AI 人物分析与音色分配
- 文本结构化（旁白/对话分离）
- VoxCPM2 语音合成
- 在线播放与下载
- 付费充值与消费

## 项目结构

```
xiaoshuo/
├── backend/                    # FastAPI 业务服务
│   ├── main.py                 # 应用入口
│   ├── config.py               # 配置管理（从 config.json 统一读取）
│   ├── minimax_client.py       # MiniMax API 客户端
│   ├── auth/                   # 认证模块
│   │   ├── models.py           # 用户模型（SQLAlchemy）
│   │   ├── jwt.py              # JWT 工具（密钥从 config.json 读取）
│   │   ├── backends.py         # 认证后端（手机/邮箱/微信）
│   │   └── dependencies.py     # FastAPI 依赖注入
│   ├── routers/
│   │   ├── auth.py             # 认证路由
│   │   ├── user.py             # 用户路由
│   │   ├── upload.py           # 上传 + 小说 CRUD
│   │   ├── analyze.py          # 人物分析 + 自动化合成
│   │   ├── synthesize.py       # 章节结构化
│   │   ├── tts.py              # 语音合成 + 模型管理
│   │   ├── playback.py         # 完整小说播放
│   │   └── voices.py           # 音色查询与预览
│   ├── ai/                     # AI 模块（参数从 config.json 的 llm 段读取）
│   ├── tts/                    # TTS 模块（参数从 config.json 的 tts 段读取）
│   └── storage/                # 文件存储
│
├── user-frontend/              # 用户前台
│   ├── src/
│   │   ├── views/              # 页面组件
│   │   ├── components/         # 公共组件
│   │   ├── api/                # API 模块
│   │   ├── store/              # 状态管理
│   │   └── router/             # 路由配置
│   ├── package.json
│   └── vite.config.ts          # 端口/代理从 config.json 读取
│
├── admin-frontend/             # 后台管理
│   ├── src/
│   │   ├── views/
│   │   ├── components/
│   │   ├── api/
│   │   ├── store/
│   │   └── router/
│   ├── package.json
│   └── vite.config.ts          # 端口/代理从 config.json 读取
│
├── admin_backend/              # Django 后台服务
│   ├── manage.py
│   ├── application/
│   │   ├── settings.py         # 从 config.json 读取数据库/Redis/CORS 等
│   │   └── urls.py
│   ├── apps/
│   │   ├── system/             # 系统管理
│   │   ├── users/              # 用户管理
│   │   ├── orders/             # 订单管理
│   │   ├── novels/             # 小说管理
│   │   ├── voices/             # 音色管理
│   │   └── monitor/            # 监控管理
│   └── utils/
│
├── payment_service/            # 支付中台
│   ├── main.py
│   ├── config.py               # Pydantic 配置（从 config.json 读取）
│   ├── core/
│   ├── channels/
│   │   ├── wechat.py           # 微信支付
│   │   └── alipay.py           # 支付宝
│   ├── models/
│   └── routers/
│
├── frontend/                   # 原始页面（已整合到 user-frontend）
├── zhongzi/                    # 音色库
├── sql/                        # 数据库脚本
├── docker/                     # Docker 配置
├── nginx/                      # Nginx 配置
├── config.json                 # ⭐ 统一配置文件（所有参数由此管理）
├── start_all.bat               # 一键启动（端口从 config.json 读取）
├── stop_all.bat                # 一键停止
└── init_admin.bat              # 初始化管理员
```

## 统一配置管理

**所有端口、API 参数、模型参数、数据库连接等均由 `config.json` 统一管理。** 修改此文件后，所有相关服务自动生效。

### 配置文件结构

```json
{
  "app":         { "name", "version", "debug", "secret_key" },
  "server":      { "admin_port", "api_port", "payment_port",
                   "user_frontend_port", "admin_frontend_port", "host" },
  "database":    { "host", "port", "user", "password", "database", "charset" },
  "redis":       { "host", "port", "password", "db" },
  "llm":         { "base_url", "api_key", "model", "max_tokens",
                   "thinking_budget_tokens", "reasoning_effort",
                   "context_window", "timeout" },
  "tts":         { "engine", "model", "enabled", "audio_format", "sample_rate",
                   "bitrate", "cuda_device", "concurrency",
                   "cfg_value", "inference_timesteps" },
  "payment":     { "wechat": {...}, "alipay": {...} },
  "auth":        { "jwt_secret", "jwt_algorithm", "access_token_expire_days",
                   "wechat": {...}, "sms": {...} },
  "storage":     { "type", "local_path", "minio": {...} },
  "cors_origins": ["http://localhost:15200", ...]
}
```

### 配置生效范围

| 修改 config.json 中的… | 生效范围 |
|------------------------|---------|
| `server.api_port` | FastAPI 后端、用户前台代理、start_all.bat |
| `server.admin_port` | Django 后端、管理后台代理、start_all.bat |
| `server.payment_port` | 支付服务、用户前台代理、start_all.bat |
| `server.user_frontend_port` | 用户前台端口、start_all.bat |
| `server.admin_frontend_port` | 管理后台端口、start_all.bat |
| `llm.model` | MiniMaxClient 使用的模型名称 |
| `llm.max_tokens` | 4 个 AI 模块的最大输出 token 数 |
| `llm.thinking_budget_tokens` | 4 个 AI 模块的思考 token 预算 |
| `llm.reasoning_effort` | 4 个 AI 模块的思考等级（low/medium/high） |
| `llm.timeout` | MiniMax API 请求超时秒数 |
| `llm.api_key` | MiniMax API 密钥（环境变量 `MINIMAX_API_KEY` 可覆盖） |
| `tts.*` | VoxCPM2 语音合成引擎的全部参数 |
| `auth.jwt_secret` | JWT 签名密钥（环境变量 `AUTH_SECRET_KEY` 可覆盖） |
| `auth.access_token_expire_days` | Access Token 有效期（天） |
| `database.*` | FastAPI、Django、支付服务的数据库连接 |
| `redis.*` | Django 后端的 Redis 缓存连接 |
| `cors_origins` | 所有 3 个后端服务的跨域白名单 |
| `app.debug` | Django 调试模式开关 |
| `app.secret_key` | Django SECRET_KEY |

### 配置优先级

环境变量 > config.json > 代码默认值

## 快速开始

### 方式一：一键启动

```bash
# 首次使用，初始化数据库
双击 init_admin.bat

# 启动所有服务（端口自动从 config.json 读取）
双击 start_all.bat
```

### 方式二：手动启动

```bash
# 终端1：启动 API 后端
cd F:\project\xiaoshuo
.\venv312\Scripts\python.exe -m uvicorn backend.main:app --port 8001

# 终端2：启动 Django 后台
cd admin_backend
python manage.py runserver 8000

# 终端3：启动支付服务
cd payment_service
python main.py

# 终端4：启动用户前台
cd user-frontend
npm run dev

# 终端5：启动后台管理
cd admin-frontend
npm run dev
```

### 访问地址

端口号可在 `config.json` 的 `server` 段修改，以下为默认值：

| 服务 | 地址 | 说明 |
|------|------|------|
| 用户前台 | http://localhost:15200 | 用户使用 |
| 后台管理 | http://localhost:15201 | 管理员使用 |
| API 后端 | http://localhost:8001 | 业务 API |
| Django 后台 | http://localhost:8000 | 管理 API |
| 支付服务 | http://localhost:8002 | 支付中台 |
| API 文档 | http://localhost:8001/docs | Swagger |

### 测试账号

| 角色 | 账号 | 密码 |
|------|------|------|
| 普通用户 | 13800138000 | 123456 |
| 管理员 | admin | 123456 |

## 功能说明

### 用户前台功能

1. **用户认证**
   - 手机号验证码登录
   - 邮箱验证码登录
   - 微信扫码登录
   - 用户注册

2. **小说管理**
   - 上传 TXT 小说
   - 小说列表与搜索
   - 章节匹配规则选择
   - 批量操作（全选/反选/批量结构化/批量合成）

3. **人物分析**
   - AI 自动识别角色
   - 音色分配（首选+备选）
   - 对话统计
   - 验证问题检查

4. **语音合成**
   - 文本结构化（旁白/对话分离）
   - VoxCPM2 语音合成
   - 合成进度监控
   - 段落级重生成

5. **音频播放**
   - 波形可视化
   - 阅读模式（文字同步高亮）
   - 章节导航
   - 下载（WAV/MP3/全本）

6. **音色管理**
   - 音色列表（643个）
   - 音色预览
   - 音色对比
   - 自定义音色创建

7. **支付系统**
   - 余额充值
   - 微信支付
   - 支付宝
   - 订单记录

### 后台管理功能

1. **系统管理**
   - 用户管理（CRUD + 状态切换）
   - 角色管理（权限分配）
   - 菜单管理（树形结构）
   - 操作日志

2. **业务管理**
   - 小说管理（章节/人物查看）
   - 音色管理（启用/禁用切换）
   - 订单管理（状态筛选 + 详情）
   - 实名认证审核（通过/拒绝）

3. **财务管理**
   - 收入统计（趋势图 + 饼图）
   - 充值记录
   - 消费记录

4. **监控管理**
   - 系统信息（CPU/内存/磁盘仪表盘）
   - 服务状态

## API 端点

### 认证 API
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/phone/send-code` | 发送手机验证码 |
| POST | `/api/auth/phone/login` | 手机号登录 |
| POST | `/api/auth/email/login` | 邮箱登录 |
| POST | `/api/auth/register` | 用户注册 |
| GET | `/api/auth/me` | 获取当前用户 |
| POST | `/api/auth/refresh` | 刷新 Token |

### 小说 API
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/upload` | 上传小说 |
| GET | `/api/novels` | 小说列表 |
| GET | `/api/novels/{id}/chapters` | 章节列表 |
| GET | `/api/novels/{id}/characters` | 人物列表 |
| POST | `/api/novels/{id}/analyze` | 启动分析 |
| POST | `/api/novels/{id}/structure/{chapter}` | 启动结构化 |
| POST | `/api/novels/{id}/tts/{chapter}` | 启动合成 |
| POST | `/api/novels/{id}/auto-synthesize` | 自动合成 |

### 音色 API
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/voices` | 音色列表 |
| POST | `/api/voices/{id}/preview` | 音色预览 |
| POST | `/api/novels/{id}/design-voices` | 创建音色 |

### 用户 API
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/user/balance` | 查询余额 |
| GET | `/api/user/orders` | 订单列表 |
| POST | `/api/user/real-name/submit` | 实名认证 |

### 模型 API
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/model/status` | 模型状态 |
| POST | `/api/model/warmup` | 预热模型 |

## 技术栈

### 后端
- **FastAPI** - API 框架
- **Django + DRF** - 后台管理
- **SQLAlchemy** - ORM
- **python-jose** - JWT 认证
- **VoxCPM2** - TTS 模型
- **MiniMax** - LLM（Anthropic 兼容接口）

### 前端
- **Vue 3** - 框架
- **TypeScript** - 类型系统
- **Element Plus** - UI 组件
- **Pinia** - 状态管理
- **Vue Router** - 路由
- **Axios** - HTTP 客户端
- **WaveSurfer.js** - 音频波形
- **ECharts** - 图表

### 支付
- **微信支付** - Native/JSAPI/H5
- **支付宝** - 电脑网站/手机网站

## 部署

### Docker 部署

```bash
# 构建镜像
docker-compose build

# 启动服务
docker-compose up -d

# 初始化数据库
docker exec -it novel-tts-backend python -c "from auth.models import init_db; init_db()"
```

### 手动部署

```bash
# 安装依赖
pip install -r backend/requirements.txt
pip install -r admin_backend/requirements.txt
pip install -r payment_service/requirements.txt

# 初始化数据库
cd admin_backend
python manage.py migrate
python manage.py shell -c "from apps.system.models import AdminUser; AdminUser.objects.create_superuser('admin', 'admin@example.com', '123456')"

# 启动服务（端口从 config.json 读取）
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8001
python admin_backend/manage.py runserver 0.0.0.0:8000
cd user-frontend && npm run build
cd admin-frontend && npm run build
```

## 开发说明

### 本地开发模式

- MySQL 未连接时自动回退到 SQLite（`data/auth.db` / `data/admin.db`）
- Redis 未连接时自动回退到本地内存缓存
- 验证码固定为 `123456`（DEV_MODE=true）
- `config.json` 中 `database.user` 为空串时自动回退到 `root`

### 配置读取架构

```
config.json（唯一配置源）
    │
    ├── backend/config.py ──→ Config 类（展平嵌套结构）
    │       ├── minimax_client.py（base_url, timeout, model）
    │       ├── auth/jwt.py（jwt_secret, 过期时间）
    │       ├── auth/models.py（数据库连接）
    │       └── ai/*.py（max_tokens, temperature 等）
    │
    ├── admin_backend/settings.py（直接读取 database/redis/app/cors）
    │
    ├── payment_service/config.py（Pydantic 模型读取 payment/server）
    │       └── core/payment.py（数据库连接）
    │
    ├── user-frontend/vite.config.ts（fs.readFileSync 读取 server 段）
    │
    ├── admin-frontend/vite.config.ts（fs.readFileSync 读取 server 段）
    │
    └── start_all.bat（PowerShell 解析 server 段端口）
```

### 线程安全

VoxCPM2 模型不是线程安全的，所有 `model.generate()` 调用必须通过 `_generate_lock` 串行执行。

### 数据持久化

所有 JSON 文件通过 `atomic_json_write()` 写入，防止崩溃损坏。

## 更新日志

### 2026-05-28
- **统一配置管理**：所有端口、API 参数、模型参数由 `config.json` 统一管理
- 重写 `backend/config.py`：展平嵌套结构，`llm`/`tts`/`auth` 等配置段正确生效
- AI 模块（4 个文件）的 `max_tokens`/`thinking_budget_tokens`/`reasoning_effort`/`temperature` 改为从 config 读取
- MiniMax 客户端的 `base_url` 和 `timeout` 改为从 config 读取
- JWT 密钥和过期时间改为从 `auth.jwt_secret`/`auth.access_token_expire_days` 读取
- 修复 Django `settings.py` 中 `debug`/`secret_key` 读取路径错误
- 修复支付服务数据库键名 `name` → `database`
- 前端 `vite.config.ts` 从 `config.json` 读取端口和代理目标地址
- `start_all.bat` 通过 PowerShell 从 `config.json` 解析端口
- 前端端口从 3000/3001 迁移到 15200/15201（避免 Hyper-V 端口保留冲突）
- 新增支付服务到 `start_all.bat`/`stop_all.bat`
- 修复管理面板通配符路由导致所有页面 404
- 修复管理面板 API 编译错误（缺失 refundOrder/createMenu 等）
- 修复管理面板订单状态值、类型字段、金额显示等前后端不匹配问题
- 修复管理面板实名认证审核参数（状态类型、字段名）
- 修复管理面板音色字段名 `enabled` → `is_available`
- 修复 Windows 下 `psutil.disk_usage('/')` 路径错误
- 修复登录失败时空值崩溃、业务错误码未拦截
- 修复用户管理 API 路径 `/users/detail/` → `/users/list/`

### 2026-05-27
- 完成商业化升级
- 新增用户认证系统
- 新增支付系统
- 新增后台管理
- 整合所有功能到用户前台
- 移除 58000 端口依赖
