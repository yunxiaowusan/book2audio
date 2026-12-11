# -*- coding: utf-8 -*-
"""TTS 合成链路端到端验证（上传 → 写结构化数据 → arq 入队 → worker 消费 → 音频产出）

⚠️ 前置条件（缺一不可，第 0 步会逐项检查并明确报出缺哪个）：
  1. FastAPI 8001 + Django 8000 在跑
  2. Redis 在跑（arq 队列与合成进度状态）
  3. arq worker 在跑：`.\venv312\Scripts\python.exe -m arq backend.tasks.WorkerSettings`
  4. VoxCPM2 模型可加载（首次合成自动加载，约 1-2 分钟，需要 GPU）

⚠️ 本脚本**不覆盖** AI 结构化 / 人物分析 / 音色设计 —— 这三个环节要调 MiniMax LLM，
   而 config.json 的 llm.api_key 当前为空。结构化 JSON 由本脚本直接 PUT 写入，
   目的是把「合成」这一段单独验证清楚（它此前从未被任何回归覆盖）。

用法：venv312\Scripts\python.exe tests\e2e\tts_e2e.py
"""
import os
import shutil
import sys
import time

import requests

API = "http://127.0.0.1:8001/api"
DEMO_PHONE = "13800138000"
CODE = "123456"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

POLL_INTERVAL = 5.0
POLL_TIMEOUT = 1200.0  # 20 分钟：模型加载 1-2 分钟 + 合成

NOVEL_TEXT = "第一章 测试章节\n\n清晨的阳光穿过古老的窗棂，洒在青石板上。\n"
SEGMENTS = [
    {"type": "narration", "text": "清晨的阳光穿过古老的窗棂，洒在青石板上。"},
]

FAILED = []


def check(name, cond, detail=""):
    ok = bool(cond)
    if not ok:
        FAILED.append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ((" | " + str(detail)) if detail else ""), flush=True)
    return ok


def section(title):
    print("=" * 72)
    print(title)
    print("=" * 72)


def main():
    section("0. 前置条件")
    try:
        r = requests.get(API + "/health", timeout=5)
        check("FastAPI /api/health 200", r.status_code == 200, r.text.strip()[:80])
    except Exception as e:
        check("FastAPI /api/health 200", False, str(e)[:120])
        print("中止：FastAPI 不可达")
        return 1

    redis_ok = False
    redis_info = ""
    try:
        import redis
        rc = redis.Redis(host="127.0.0.1", port=6379, db=0, decode_responses=True)
        redis_ok = rc.ping()
        redis_info = "redis_version=%s" % rc.info("server").get("redis_version")
    except Exception as e:
        redis_info = str(e)[:120]
    if not check("Redis 可连通（arq 队列依赖）", redis_ok, redis_info):
        print("中止：Redis 不可用，arq 无法入队")
        return 1

    section("1. 登录")
    requests.post(API + "/auth/phone/send-code", json={"phone": DEMO_PHONE}, timeout=10)
    r = requests.post(API + "/auth/phone/login", json={"phone": DEMO_PHONE, "code": CODE}, timeout=10)
    if not check("登录 200", r.status_code == 200, r.status_code):
        return 1
    token = r.json().get("access_token")
    H = {"Authorization": "Bearer " + token}

    section("2. 上传最小小说")
    r = requests.post(
        API + "/upload",
        headers=H,
        files={"file": ("tts_e2e.txt", NOVEL_TEXT.encode("utf-8"), "text/plain")},
        data={"narration_voice_id": "audiobook_male_1"},
        timeout=60,
    )
    if not check("上传 200", r.status_code == 200, r.status_code if r.status_code != 200 else ""):
        print("响应：", r.text[:300])
        return 1
    novel = r.json()
    novel_id = novel.get("id") or novel.get("novel_id")
    check("拿到 novel_id", bool(novel_id), novel_id)

    chapter_id = None
    try:
        r = requests.get(API + "/novels/%s/chapters" % novel_id, headers=H, timeout=30)
        ch = r.json()
        items = ch if isinstance(ch, list) else (ch.get("items") or ch.get("chapters") or [])
        check("章节列表非空", len(items) > 0, len(items))
        if items:
            chapter_id = items[0].get("id") or items[0].get("chapter_id") or 1
    except Exception as e:
        check("章节列表可读", False, str(e)[:120])
    if chapter_id is None:
        chapter_id = 1
    print("INFO  使用 chapter_id=%s" % chapter_id)

    section("3. 写入结构化数据（绕过 LLM）")
    r = requests.put(
        API + "/novels/%s/synthesis-json/%s" % (novel_id, chapter_id),
        headers=H,
        json={"segments": SEGMENTS},
        timeout=30,
    )
    check("PUT synthesis-json 200", r.status_code == 200, r.status_code if r.status_code != 200 else r.text[:120])

    r = requests.get(API + "/novels/%s/synthesis-json/%s" % (novel_id, chapter_id), headers=H, timeout=30)
    segs = (r.json() or {}).get("segments", []) if r.status_code == 200 else []
    check("结构化数据可回读且段落数正确", len(segs) == len(SEGMENTS), len(segs))

    section("4. 发起合成（arq 入队）")
    r = requests.post(API + "/novels/%s/tts/%s" % (novel_id, chapter_id), headers=H, timeout=30)
    if not check("POST tts 200", r.status_code == 200, r.status_code if r.status_code != 200 else ""):
        print("响应：", r.text[:300])
        return 1
    task_id = r.json().get("task_id")
    check("返回 task_id", bool(task_id), task_id)

    section("5. 轮询合成进度（worker 消费 → VoxCPM2 合成 → 合并）")
    start = time.time()
    last = None
    final = None
    while time.time() - start < POLL_TIMEOUT:
        r = requests.get(API + "/novels/%s/tts/%s/status" % (novel_id, chapter_id), headers=H, timeout=15)
        if r.status_code != 200:
            print("  状态查询失败 %s" % r.status_code)
            time.sleep(POLL_INTERVAL)
            continue
        d = r.json()
        st = d.get("status")
        if st != last:
            print("  [%4ds] status=%s progress=%s step=%s" % (
                int(time.time() - start), st, d.get("progress"), d.get("current_step")), flush=True)
            last = st
        if st in ("completed", "failed"):
            final = d
            break
        if st in ("pending", "not_started") and time.time() - start > 90:
            print("  ⚠️ 90 秒仍是 %s —— arq worker 很可能没在跑（任务入队了但无人消费）" % st)
            try:
                q = rc.zcard("arq:queue")
                print("  Redis arq:queue 排队数 = %s（>0 说明 worker 没消费）" % q)
            except Exception:
                pass
            break
        time.sleep(POLL_INTERVAL)

    if final is None:
        check("合成在超时内结束", False, "超时或 worker 未消费")
        print("提示：确认 arq worker 在跑（python -m arq backend.tasks.WorkerSettings）")
    else:
        check("合成状态 completed", final.get("status") == "completed",
              "%s / error=%s" % (final.get("status"), final.get("error")))
        check("进度 100", str(final.get("progress")) == "100", final.get("progress"))

    section("6. 验证音频产出")
    wav = os.path.join(ROOT, "data", "audio", str(novel_id), "chapter_%s.wav" % chapter_id)
    exists = os.path.exists(wav)
    size = os.path.getsize(wav) if exists else 0
    check("章节音频文件存在", exists, wav.replace(ROOT + os.sep, ""))
    check("音频文件非空（>1KB）", size > 1024, "%d bytes" % size)

    r = requests.get(API + "/novels/%s/tts/%s/audio" % (novel_id, chapter_id), headers=H, timeout=60)
    check("GET 章节音频 200", r.status_code == 200, r.status_code)
    check("Content-Type 为音频", "audio" in (r.headers.get("Content-Type") or ""), r.headers.get("Content-Type"))
    check("下载内容与文件大小一致", len(r.content) == size, "http=%d file=%d" % (len(r.content), size))

    section("7. 清理本次创建的数据")
    try:
        r = requests.delete(API + "/novels/%s" % novel_id, headers=H, timeout=30)
        print("INFO  DELETE /novels/%s -> %s" % (novel_id, r.status_code))
    except Exception as e:
        print("INFO  删除小说失败（不阻塞）：%s" % str(e)[:120])
    audio_dir = os.path.join(ROOT, "data", "audio", str(novel_id))
    if os.path.isdir(audio_dir):
        shutil.rmtree(audio_dir, ignore_errors=True)
        print("INFO  已清理音频目录 data/audio/%s" % novel_id)

    print("=" * 72)
    print("失败项：%d" % len(FAILED))
    if FAILED:
        print("失败清单：%s" % FAILED)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
