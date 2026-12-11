# 小说朗读软件

> [English](README.md) | 中文

基于 MiniMax LLM + VoxCPM2 的智能小说语音合成系统。自动识别人物、分配音色、生成带情感的有声小说。

## 快速开始

### 一键启动（推荐）
```bash
# 双击 start_all.bat
```

### 手动启动
```bash
# 1. 启动 FastAPI 后端
venv312/Scripts/python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8001

# 2. 启动 Django 后台
cd admin_backend
python manage.py runserver 8000

# 3. 启动用户前台
cd user-frontend
npm run dev

# 4. 启动管理后台
cd admin-frontend
npm run dev
```

### 访问地址
- **用户前台**: http://localhost:15200
- **管理后台**: http://localhost:15201
- **API 后端**: http://localhost:8001/docs
- **Django 后台**: http://localhost:8000

### 部署包（Windows）
```bash
python build_exe.py
# 输出 dist/novel-tts/ (约 8.2GB)
```

## 功能

### 用户前台
- **用户认证** — 手机号/邮箱登录，JWT Token
- **小说管理** — 上传 TXT、章节解析、批量操作
- **人物分析** — LLM 自动识别角色，分配首选+备选音色
- **语音合成** — VoxCPM2 声音克隆，支持段落级重生成
- **在线播放** — 波形可视化、阅读模式、章节导航
- **音色管理** — 644 个预设音色 + 自定义音色
- **支付系统** — 微信/支付宝充值，余额消费

### 管理后台
- **系统管理** — 用户、角色、菜单、操作日志
- **业务管理** — 小说、音色、订单、实名认证
- **财务管理** — 收入统计、充值记录、消费记录
- **系统监控** — CPU/内存/磁盘使用率、服务状态

### 核心技术
- **人物自动识别** — LLM 分析章节，提取人物、别名、性别、年龄
- **文本结构化** — 区分旁白/对话/停顿，标记情感语气
- **语音合成** — VoxCPM2 声音克隆，GPU 加速
- **管道式批量处理** — 合成第N章同时结构化第N+1章

## 处理流程

```
上传 .txt
  │
  ▼
人物分析 (Agent + 工具调用)
  ├── Agent 调用 search_voices 搜索 596 音色库
  ├── 每个角色分配首选 + 备选两个候选音色
  ├── 不匹配则标记 need_create + voice_prompt
  └── 验证器：双候选审查，二选一或否决
        │
        ▼  (自动/手动触发)
  VoxCPM2 根据 voice_prompt 生成全新音色
  └── 保存 custom_xxx.wav → 注册到 voice_map.json
        │
        ▼
文本结构化 (LLM) ── 每章 5K 字符分块处理
  ├── 识别旁白/对话/停顿
  ├── 对话只需标注说话人（不含音色）
  ├── 标注情感、多音字注音
  └── 验证循环（最多3次审查）
        │
        ▼
语音合成 (VoxCPM2) ── 逐段 WAV 生成，合并为章节音频
  ├── 极致克隆：596 个音色，参考音频内容统一
  ├── 段落级重生成 + 重新合并
  ├── 段落拆分/合并/插入
  └── 声音克隆（使用参考音频）
        │
        ▼
播放 / 导出 WAV/MP3
```

### 自动合成管道

从「自动合成」触发后，自动完成：音色生成 → 结构化 → 合成，管道式并行：

```
时序 →
分配音色 |──|
          结构第1章 |──|
                    合成第1章 |──────────|
                    结构第2章            |───|
                                          合成第2章 |──────────|
                                          结构第3章            |───|
                                                                ...
```

| 步骤 | 自动程度 | 说明 |
|------|----------|------|
| 上传 | 手动 | 拖拽或点击上传 .txt |
| 人物分析 | 手动 | 点击「开始分析」，Agent 调用 search_voices 搜索 596 音色库 |
| 音色生成 | **自动** | 分析线程完成后统一批量生成 need_create 音色 |
| 结构化 | **自动** | LLM 逐章结构化 |
| 合成 | **自动** | VoxCPM2 逐段合成，596 克隆音色 |

## API 端点

### 文件管理
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/upload` | 上传 .txt（3+换行自动归一） |
| GET | `/api/novels` | 小说列表 |
| GET | `/api/novels/{novel_id}` | 小说详情 |
| DELETE | `/api/novels/{novel_id}` | 删除小说 |
| GET | `/api/novels/{novel_id}/chapters` | 章节列表（支持 `limit` 参数） |
| GET | `/api/novels/{novel_id}/chapters/status` | 批量章节状态（结构化/合成） |
| GET | `/api/health` | 健康检查 |
| GET | `/api/config` | 配置信息 |
| GET | `/api/chapter-rules` | 章节匹配规则 |

### 人物分析
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/novels/{novel_id}/analyze` | 启动 LLM 人物分析 |
| GET | `/api/novels/{novel_id}/analyze/status` | 分析进度 |
| GET | `/api/novels/{novel_id}/characters` | 人物列表（含音色分配） |
| PUT | `/api/novels/{novel_id}/characters` | 批量保存人物修改 |
| PUT | `/api/novels/{novel_id}/characters/{character_name}` | 单个人物更新 |
| GET | `/api/novels/{novel_id}/verification-issues` | 验证问题 |

### 自定义音色
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/novels/{novel_id}/design-voices` | 用 VoxCPM2 根据描述生成音色（拼音命名） |
| GET | `/api/novels/{novel_id}/design-voices/status` | 音色生成进度 |
| POST | `/api/novels/{novel_id}/voices/generate` | 生成自定义音色 |
| GET | `/api/novels/{novel_id}/voices/{voice_id}/audio` | 获取自定义音色音频 |
| PUT | `/api/novels/{novel_id}/voices/{voice_id}/assign` | 分配音色给人物 |

### 文本结构化
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/novels/{novel_id}/structure/{chapter_id}` | 启动结构化 |
| GET | `/api/novels/{novel_id}/synthesis-json/{chapter_id}` | 获取结构化 JSON |
| PUT | `/api/novels/{novel_id}/synthesis-json/{chapter_id}` | 保存编辑后的结构化数据 |
| GET | `/api/novels/{novel_id}/structure/{chapter_id}/status` | 结构化状态 |

### 语音合成
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/novels/{novel_id}/tts/{chapter_id}` | 启动章节合成 |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/status` | 合成状态 |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/audio?format=wav` | 下载音频（wav/mp3） |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/segments` | 各段落音频状态（含时长） |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/audio/segment/{segment_idx}` | 单段音频播放 |
| POST | `/api/novels/{novel_id}/tts/{chapter_id}/segment/{segment_idx}` | 重新生成单段音频 |
| POST | `/api/novels/{novel_id}/tts/{chapter_id}/merge` | 合并段落音频为章节 |
| POST | `/api/novels/{novel_id}/auto-synthesize` | 启动自动合成管道 |
| GET | `/api/novels/{novel_id}/auto-synthesize/status` | 查询流水线状态 |
| GET | `/api/novels/{novel_id}/audio/full` | 全本音频下载 |

### 模型管理
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/model/status` | VoxCPM2 模型加载状态 |
| POST | `/api/model/warmup` | 预热模型（后台加载 ~2分钟） |

### 音色
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/voices` | 音色列表（按性别分组） |
| GET | `/api/voice-map` | 完整音色映射表 |
| POST | `/api/voices/{voice_id}/preview` | 预览音色（支持 query 和 JSON body） |

## 项目结构

```
xiaoshuo/
├── backend/                    # FastAPI 业务服务
│   ├── main.py                 # 应用入口
│   ├── config.py               # 配置管理（从 config.json 统一读取）
│   ├── minimax_client.py       # MiniMax API 客户端
│   ├── auth/                   # 认证模块
│   ├── routers/                # API 路由
│   ├── ai/                     # AI 模块（LLM 调用）
│   ├── tts/                    # TTS 模块（VoxCPM2）
│   └── storage/                # 文件存储
│
├── user-frontend/              # 用户前台（Vue 3 + Element Plus）
├── admin-frontend/             # 管理后台（Vue 3 + Element Plus）
├── admin_backend/              # Django 后台服务
├── payment_service/            # 支付中台
├── scripts/                    # 工具脚本
│   └── import_voices.py        # 音色数据导入工具
├── zhongzi/                    # 音色库（644 个音色）
├── config.json                 # ⭐ 统一配置文件
├── start_all.bat               # 一键启动
├── stop_all.bat                # 一键停止
└── data/                       # 数据目录
```

## 统一配置管理

**所有参数由 `config.json` 统一管理**，修改后自动生效。

### 配置项

| 分类 | 配置项 |
|------|--------|
| 服务端口 | `server.admin_port`, `server.api_port`, `server.payment_port` |
| 前端端口 | `server.user_frontend_port`, `server.admin_frontend_port` |
| 数据库 | `database.host`, `database.port`, `database.user`, `database.password` |
| LLM | `llm.base_url`, `llm.api_key`, `llm.model`, `llm.max_tokens` |
| TTS | `tts.engine`, `tts.model`, `tts.enabled`, `tts.sample_rate` |
| 认证 | `auth.jwt_secret`, `auth.access_token_expire_days` |
| 存储 | `storage.type`, `storage.local_path` |

### 配置优先级

环境变量 > config.json > 代码默认值

## 技术栈

| 组件 | 技术 |
|------|------|
| 后端框架 | FastAPI (Python 3.12) |
| 后台管理 | Django + DRF |
| LLM | MiniMax-M2.7-highspeed |
| TTS | VoxCPM2 (2B, 本地 GPU) |
| 前端 | Vue 3 + TypeScript + Element Plus |
| 数据库 | MySQL (回退 SQLite) |
| 缓存 | Redis (回退内存) |
| 音频 | 48kHz WAV, ffmpeg |

## 系统要求

- Python 3.12
- Node.js 16+
- NVIDIA GPU ≥ 8GB VRAM（VoxCPM2 ~5GB）
- ffmpeg（用于音频合并 + MP3 导出）
- MiniMax API 密钥

## 测试账号

| 角色 | 账号 | 密码 |
|------|------|------|
| 管理员 | admin | 123456 |
| 普通用户 | 13800138000 | 123456 |

## API 端点

### FastAPI 后端 (8001)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/phone/login` | 手机号登录 |
| POST | `/api/auth/phone/send-code` | 发送验证码 |
| GET | `/api/auth/me` | 获取用户信息 |
| POST | `/api/upload` | 上传小说 |
| GET | `/api/novels` | 小说列表 |
| GET | `/api/voices` | 音色列表 |
| POST | `/api/voices/{voice_id}/preview` | 预览音色 |

### Django 后台 (8000)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/system/login/` | 管理员登录 |
| GET | `/api/users/list/` | 用户列表 |
| GET | `/api/voices/voice/` | 音色列表 |
| GET | `/api/voices/voice/statistics/` | 音色统计 |
| GET | `/api/monitor/system_info/` | 系统信息 |
| GET | `/api/monitor/service_status/` | 服务状态 |
| GET | `/api/orders/statistics/` | 财务统计 |

## 开发说明

### 数据导入
```bash
# 导入音色数据（从 voice_map.json 到 Django 数据库）
python scripts/import_voices.py
```

### 环境变量
- `MINIMAX_API_KEY` — MiniMax API 密钥
- `AUTH_SECRET_KEY` — JWT 密钥（可选）

### 数据库
- 主数据库：MySQL
- 回退数据库：SQLite（开发环境自动使用）
- 数据目录：`data/admin.db`

## 已知问题

- VoxCPM2 需要 GPU 支持，无 GPU 环境下语音合成功能不可用
- 音频预览功能需要 FastAPI 后端支持
- 部分财务统计功能需要后端实现完整接口

## 更新日志

### 2026-06-06
- **TTS 任务队列（arq + Redis）**：合成任务从 FastAPI 后台抽到独立 worker 进程，崩溃 / OOM / 重启不会影响 API 服务；段级 checkpoint 自动续跑
- **TTS 模块拆分**：`backend/tts/{constants, injection, merger, segment_manager, pipeline}.py` 替代 `routers/tts.py` 里 800+ 行的混合逻辑；旧 `audio_merger.py` 删除
- **旁白音色可配置**：上传小说时用户从 `/api/voices?category=narration`（49 个候选）选 1 个，所有 narration 段落都用这个音色（不再硬编码 `audiobook_male_1`）
- **多音字结构化**：LLM 在结构化阶段输出 `pronunciations: [{char, pinyin, reason}]`，前端合成时再注入到 text（避免污染朗读文本）
- **情感白名单**：TTS 注入的 `emotion` 必须命中 `EMOTION_WHITELIST`（20 个标签），不命中则降级为无标签
- **段落原子重生成**：新文件先写临时再 rename，失败时旧文件完全保留
- **结构化输出截断保护**：LLM 输出段数 < 原文段落数 50% 视为截断，自动重试
- **DB 迁移**：novels 表新增 `narration_voice_id` 列（SQLite / MySQL 双兼容，已自动迁移）
- **voice_map.json schema 升级**：每个音色加 `category` 字段（narration / dialogue / general），通过 `scripts/tag_voice_categories.py` 自动打标
- **根目录治理**：删除 27 个 0 字节散落文件（IDE 误生成 / grep 误输出），`.gitignore` 加强

### 新增/修改文件
```
backend/
├── tasks/                          # 新增：arq 任务定义
│   ├── __init__.py                 # WorkerSettings + REDIS_SETTINGS
│   ├── synthesis.py                # 章节合成 / 段落重生成 任务
│   └── redis_client.py             # Redis 客户端工厂
├── tts/                            # 重构
│   ├── constants.py                # 新增：CLONE_PROMPT_TEXT 等共享常量
│   ├── injection.py                # 新增：音标 + 情感标签注入
│   ├── merger.py                   # 新增：统一 ffmpeg 合并
│   ├── segment_manager.py          # 新增：段落原子重生成
│   ├── pipeline.py                 # 新增：章节级 checkpoint 合成
│   ├── voxcpm_synthesizer.py       # 原有
│   └── audio_merger.py             # 删除
├── routers/
│   └── tts.py                      # 重写：路由层 + arq enqueue
├── routers/upload.py               # 修改：接 narration_voice_id
├── routers/voices.py               # 修改：?category= 筛选
├── routers/playback.py             # 修改：用 tts.merger.merge_chapters
├── ai/text_structurer.py           # 修改：SYSTEM_PROMPT + pronunciations + 截断保护
├── models/novel.py                 # 修改：narration_voice_id 列 + 自动迁移
└── requirements.txt                # 加 arq, redis, pymysql

scripts/
└── tag_voice_categories.py         # 新增：voice_map.json 自动打标

start_worker.bat                    # 新增：启动 arq worker
voice_map.json                      # 加 category 字段（49 个旁白已标）
zhongzi/clone/voice_map.json.bak    # 自动备份
```

### 启动方式变化

TTS 合成现在**必须**额外启动 arq worker（否则合成任务无人消费）：

```bash
# 启动 FastAPI 后端（API 端）
venv312/Scripts/python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8001

# 启动 arq worker（合成端，独立进程）
双击 start_worker.bat
# 或命令行：
venv312/Scripts/python.exe -m arq backend.tasks.WorkerSettings
```

单 GPU 下建议只跑 1 个 worker（`max_jobs=1` 已硬编码）。要重启 worker 不会丢任务——arq 的 retry + 任务的 `job_id`（基于 `novel+chapter`）保证幂等。

### 2026-05-28
- 修复管理面板音色显示问题（导入 644 个音色）
- 修复用户列表数据绑定
- 修复系统监控页面数据结构
- 修复财务统计 API 接口
- 修复音色性别显示逻辑
- 优化 Django 后端过滤器
