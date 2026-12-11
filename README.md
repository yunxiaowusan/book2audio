# Novel-to-Audiobook Software

> English | [中文](README_zh.md)

An intelligent novel-to-speech system built on MiniMax LLM + VoxCPM2. It automatically identifies characters, assigns voices, and generates emotive audiobooks.

## Quick Start

### One-click start (recommended)
```bash
# Double-click start_all.bat
```

### Manual start
```bash
# 1. Start the FastAPI backend
venv312/Scripts/python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8001

# 2. Start the Django admin service
cd admin_backend
python manage.py runserver 8000

# 3. Start the user front end
cd user-frontend
npm run dev

# 4. Start the admin console
cd admin-frontend
npm run dev
```

### Access URLs
- **User front end**: http://localhost:15200
- **Admin console**: http://localhost:15201
- **API backend**: http://localhost:8001/docs
- **Django admin**: http://localhost:8000

### Deployment bundle (Windows)
```bash
python build_exe.py
# Output: dist/novel-tts/ (about 8.2 GB)
```

## Features

### User front end
- **User authentication** — phone number / email login, JWT tokens
- **Novel management** — TXT upload, chapter parsing, batch operations
- **Character analysis** — the LLM identifies characters and assigns a preferred + fallback voice
- **Speech synthesis** — VoxCPM2 voice cloning, with per-segment regeneration
- **Online playback** — waveform visualisation, reading mode, chapter navigation
- **Voice management** — 644 preset voices + custom voices
- **Payments** — WeChat / Alipay top-ups, balance-based spending

### Admin console
- **System management** — users, roles, menus, operation logs
- **Business management** — novels, voices, orders, real-name verification
- **Finance** — revenue statistics, top-up records, spending records
- **System monitoring** — CPU / memory / disk usage, service status

### Core technology
- **Automatic character detection** — the LLM analyses chapters and extracts characters, aliases, gender and age
- **Text structuring** — separates narration / dialogue / pauses and tags emotion and tone
- **Speech synthesis** — VoxCPM2 voice cloning, GPU accelerated
- **Pipelined batch processing** — synthesise chapter N while structuring chapter N+1

## Processing Pipeline

```
Upload .txt
  │
  ▼
Character analysis (Agent + tool calls)
  ├── The agent calls search_voices to search the 596-voice library
  ├── Each character gets a preferred + a fallback candidate voice
  ├── If nothing matches, mark need_create + voice_prompt
  └── Validator: review both candidates, pick one or reject
        │
        ▼  (automatic / manual trigger)
  VoxCPM2 generates a brand-new voice from voice_prompt
  └── Save custom_xxx.wav → register it in voice_map.json
        │
        ▼
Text structuring (LLM) ── processed in 5K-character chunks per chapter
  ├── Identify narration / dialogue / pauses
  ├── Dialogue only needs the speaker tagged (no voice)
  ├── Tag emotion and pinyin for polyphonic characters
  └── Validation loop (up to 3 reviews)
        │
        ▼
Speech synthesis (VoxCPM2) ── per-segment WAV generation, merged into chapter audio
  ├── High-fidelity cloning: 596 voices, consistent reference audio
  ├── Per-segment regeneration + re-merge
  ├── Split / merge / insert segments
  └── Voice cloning (using reference audio)
        │
        ▼
Playback / export WAV / MP3
```

### Automatic synthesis pipeline

Once triggered from "Auto synthesize", voice generation → structuring → synthesis run automatically, pipelined in parallel:

```
Timeline →
Assign voices |──|
          Structure ch.1 |──|
                    Synthesize ch.1 |──────────|
                    Structure ch.2            |───|
                                          Synthesize ch.2 |──────────|
                                          Structure ch.3            |───|
                                                                ...
```

| Step | Automation | Notes |
|------|------------|-------|
| Upload | Manual | Drag and drop, or click to upload a .txt |
| Character analysis | Manual | Click "Start analysis"; the agent calls search_voices over the 596-voice library |
| Voice generation | **Automatic** | Once the analysis thread finishes, all need_create voices are generated in one batch |
| Structuring | **Automatic** | The LLM structures chapter by chapter |
| Synthesis | **Automatic** | VoxCPM2 synthesises segment by segment, 596 cloned voices |

## API Endpoints

### File management
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/upload` | Upload a .txt (3+ consecutive newlines are normalised automatically) |
| GET | `/api/novels` | Novel list |
| GET | `/api/novels/{novel_id}` | Novel details |
| DELETE | `/api/novels/{novel_id}` | Delete a novel |
| GET | `/api/novels/{novel_id}/chapters` | Chapter list (supports a `limit` parameter) |
| GET | `/api/novels/{novel_id}/chapters/status` | Batch chapter status (structuring / synthesis) |
| GET | `/api/health` | Health check |
| GET | `/api/config` | Configuration info |
| GET | `/api/chapter-rules` | Chapter matching rules |

### Character analysis
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/novels/{novel_id}/analyze` | Start LLM character analysis |
| GET | `/api/novels/{novel_id}/analyze/status` | Analysis progress |
| GET | `/api/novels/{novel_id}/characters` | Character list (with voice assignment) |
| PUT | `/api/novels/{novel_id}/characters` | Save character edits in bulk |
| PUT | `/api/novels/{novel_id}/characters/{character_name}` | Update a single character |
| GET | `/api/novels/{novel_id}/verification-issues` | Verification issues |

### Custom voices
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/novels/{novel_id}/design-voices` | Generate voices with VoxCPM2 from a description (named in pinyin) |
| GET | `/api/novels/{novel_id}/design-voices/status` | Voice generation progress |
| POST | `/api/novels/{novel_id}/voices/generate` | Generate a custom voice |
| GET | `/api/novels/{novel_id}/voices/{voice_id}/audio` | Fetch the custom voice audio |
| PUT | `/api/novels/{novel_id}/voices/{voice_id}/assign` | Assign the voice to a character |

### Text structuring
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/novels/{novel_id}/structure/{chapter_id}` | Start structuring |
| GET | `/api/novels/{novel_id}/synthesis-json/{chapter_id}` | Fetch the structured JSON |
| PUT | `/api/novels/{novel_id}/synthesis-json/{chapter_id}` | Save the edited structured data |
| GET | `/api/novels/{novel_id}/structure/{chapter_id}/status` | Structuring status |

### Speech synthesis
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/novels/{novel_id}/tts/{chapter_id}` | Start chapter synthesis |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/status` | Synthesis status |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/audio?format=wav` | Download audio (wav/mp3) |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/segments` | Per-segment audio status (with duration) |
| GET | `/api/novels/{novel_id}/tts/{chapter_id}/audio/segment/{segment_idx}` | Play a single segment |
| POST | `/api/novels/{novel_id}/tts/{chapter_id}/segment/{segment_idx}` | Regenerate a single segment |
| POST | `/api/novels/{novel_id}/tts/{chapter_id}/merge` | Merge segment audio into a chapter |
| POST | `/api/novels/{novel_id}/auto-synthesize` | Start the automatic synthesis pipeline |
| GET | `/api/novels/{novel_id}/auto-synthesize/status` | Query pipeline status |
| GET | `/api/novels/{novel_id}/audio/full` | Download the full-book audio |

### Model management
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/model/status` | VoxCPM2 model load status |
| POST | `/api/model/warmup` | Warm up the model (loads in the background, ~2 minutes) |

### Voices
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/voices` | Voice list (grouped by gender) |
| GET | `/api/voice-map` | Full voice mapping table |
| POST | `/api/voices/{voice_id}/preview` | Preview a voice (supports query and JSON body) |

## Project Structure

```
xiaoshuo/
├── backend/                    # FastAPI business service
│   ├── main.py                 # Application entry point
│   ├── config.py               # Configuration (read centrally from config.json)
│   ├── minimax_client.py       # MiniMax API client
│   ├── auth/                   # Authentication module
│   ├── routers/                # API routes
│   ├── ai/                     # AI module (LLM calls)
│   ├── tts/                    # TTS module (VoxCPM2)
│   └── storage/                # File storage
│
├── user-frontend/              # User front end (Vue 3 + Element Plus)
├── admin-frontend/             # Admin console (Vue 3 + Element Plus)
├── admin_backend/              # Django admin service
├── payment_service/            # Payment hub
├── scripts/                    # Utility scripts
│   └── import_voices.py        # Voice data import tool
├── zhongzi/                    # Voice library (644 voices)
├── config.json                 # ⭐ Single source of configuration
├── start_all.bat               # One-click start
├── stop_all.bat                # One-click stop
└── data/                       # Data directory
```

## Unified Configuration

**Every parameter is managed by `config.json`**, and changes take effect automatically.

### Configuration items

| Category | Keys |
|----------|------|
| Service ports | `server.admin_port`, `server.api_port`, `server.payment_port` |
| Front-end ports | `server.user_frontend_port`, `server.admin_frontend_port` |
| Database | `database.host`, `database.port`, `database.user`, `database.password` |
| LLM | `llm.base_url`, `llm.api_key`, `llm.model`, `llm.max_tokens` |
| TTS | `tts.engine`, `tts.model`, `tts.enabled`, `tts.sample_rate` |
| Auth | `auth.jwt_secret`, `auth.access_token_expire_days` |
| Storage | `storage.type`, `storage.local_path` |

### Precedence

Environment variables > config.json > code defaults

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend framework | FastAPI (Python 3.12) |
| Admin service | Django + DRF |
| LLM | MiniMax-M2.7-highspeed |
| TTS | VoxCPM2 (2B, local GPU) |
| Front end | Vue 3 + TypeScript + Element Plus |
| Database | MySQL (falls back to SQLite) |
| Cache | Redis (falls back to in-memory) |
| Audio | 48 kHz WAV, ffmpeg |

## System Requirements

- Python 3.12
- Node.js 16+
- NVIDIA GPU with ≥ 8 GB VRAM (VoxCPM2 needs ~5 GB)
- ffmpeg (audio merging + MP3 export)
- A MiniMax API key

## Test Accounts

| Role | Account | Password |
|------|---------|----------|
| Administrator | admin | 123456 |
| Regular user | 13800138000 | 123456 |

## API Endpoints

### FastAPI backend (8001)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/phone/login` | Phone number login |
| POST | `/api/auth/phone/send-code` | Send a verification code |
| GET | `/api/auth/me` | Current user info |
| POST | `/api/upload` | Upload a novel |
| GET | `/api/novels` | Novel list |
| GET | `/api/voices` | Voice list |
| POST | `/api/voices/{voice_id}/preview` | Preview a voice |

### Django admin (8000)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/system/login/` | Administrator login |
| GET | `/api/users/list/` | User list |
| GET | `/api/voices/voice/` | Voice list |
| GET | `/api/voices/voice/statistics/` | Voice statistics |
| GET | `/api/monitor/system_info/` | System information |
| GET | `/api/monitor/service_status/` | Service status |
| GET | `/api/orders/statistics/` | Finance statistics |

## Development Notes

### Data import
```bash
# Import voice data (from voice_map.json into the Django database)
python scripts/import_voices.py
```

### Environment variables
- `MINIMAX_API_KEY` — MiniMax API key
- `AUTH_SECRET_KEY` — JWT secret (optional)

### Database
- Primary database: MySQL
- Fallback database: SQLite (used automatically in development)
- Data directory: `data/admin.db`

## Known Issues

- VoxCPM2 requires GPU support; speech synthesis is unavailable without a GPU
- Audio preview requires support from the FastAPI backend
- Some finance statistics features need complete backend endpoints

## Changelog

### 2026-06-06
- **TTS task queue (arq + Redis)**: synthesis jobs moved out of the FastAPI background into a separate worker process, so a crash / OOM / restart no longer affects the API service; segment-level checkpoints resume automatically
- **TTS module split**: `backend/tts/{constants, injection, merger, segment_manager, pipeline}.py` replaces the 800+ lines of mixed logic in `routers/tts.py`; the old `audio_merger.py` was deleted
- **Configurable narration voice**: when uploading a novel the user picks one voice from `/api/voices?category=narration` (49 candidates), and every narration segment uses it (no more hard-coded `audiobook_male_1`)
- **Polyphonic characters in structuring**: the LLM emits `pronunciations: [{char, pinyin, reason}]` during structuring, and the front end injects them into the text at synthesis time (so the text that is read aloud stays clean)
- **Emotion whitelist**: the `emotion` injected by TTS must be in `EMOTION_WHITELIST` (20 labels); anything else degrades to no label
- **Atomic segment regeneration**: the new file is written to a temp file first and then renamed, so the old file survives intact on failure
- **Truncation guard for structured output**: if the LLM returns fewer segments than 50% of the source paragraphs, the output is treated as truncated and retried automatically
- **DB migration**: the novels table gains a `narration_voice_id` column (SQLite / MySQL compatible, migrated automatically)
- **voice_map.json schema upgrade**: every voice gains a `category` field (narration / dialogue / general), tagged automatically by `scripts/tag_voice_categories.py`
- **Root directory cleanup**: removed 27 zero-byte stray files (IDE accidents / grep output) and tightened `.gitignore`

### Added / changed files
```
backend/
├── tasks/                          # New: arq task definitions
│   ├── __init__.py                 # WorkerSettings + REDIS_SETTINGS
│   ├── synthesis.py                # Chapter synthesis / segment regeneration tasks
│   └── redis_client.py             # Redis client factory
├── tts/                            # Refactored
│   ├── constants.py                # New: shared constants such as CLONE_PROMPT_TEXT
│   ├── injection.py                # New: pinyin + emotion label injection
│   ├── merger.py                   # New: unified ffmpeg merging
│   ├── segment_manager.py          # New: atomic segment regeneration
│   ├── pipeline.py                 # New: chapter-level checkpoint synthesis
│   ├── voxcpm_synthesizer.py       # Unchanged
│   └── audio_merger.py             # Deleted
├── routers/
│   └── tts.py                      # Rewritten: routing layer + arq enqueue
├── routers/upload.py               # Changed: accepts narration_voice_id
├── routers/voices.py               # Changed: ?category= filtering
├── routers/playback.py             # Changed: uses tts.merger.merge_chapters
├── ai/text_structurer.py           # Changed: SYSTEM_PROMPT + pronunciations + truncation guard
├── models/novel.py                 # Changed: narration_voice_id column + auto migration
└── requirements.txt                # Added arq, redis, pymysql

scripts/
└── tag_voice_categories.py         # New: automatic tagging of voice_map.json

start_worker.bat                    # New: start the arq worker
voice_map.json                      # Added the category field (49 narration voices tagged)
zhongzi/clone/voice_map.json.bak    # Automatic backup
```

### Start-up changes

TTS synthesis now **requires** an extra arq worker (otherwise nothing consumes the synthesis jobs):

```bash
# Start the FastAPI backend (API side)
venv312/Scripts/python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8001

# Start the arq worker (synthesis side, separate process)
Double-click start_worker.bat
# Or from the command line:
venv312/Scripts/python.exe -m arq backend.tasks.WorkerSettings
```

With a single GPU, run only 1 worker (`max_jobs=1` is hard-coded). Restarting the worker does not lose jobs — arq retries plus the task `job_id` (derived from `novel+chapter`) keep it idempotent.

### 2026-05-28
- Fixed voice display in the admin console (imported 644 voices)
- Fixed data binding in the user list
- Fixed the data structure of the system monitoring page
- Fixed the finance statistics API
- Fixed voice gender display logic
- Optimised the Django backend filters
