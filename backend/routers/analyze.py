"""分析路由"""
import asyncio
import json
import uuid
import threading
import soundfile as sf
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query, Depends
from typing import Dict, Optional, List
from pathlib import Path

from ..storage.db_store import store
from ..parsers.novel_parser import parse_novel
from ..ai.character_analyzer import analyze_chapters
from ..models.schemas import TaskStatus, AnalysisRequest
from ..config import config, ROOT_DIR
from ..chapter_rules import get_rule_by_id
from ..locks import voice_map_lock
from ..auth.dependencies import get_current_user
from ..auth.dependencies import UserInfo as User

router = APIRouter(tags=["analyze"])

# 任务状态存储（线程安全）
task_statuses: Dict[str, TaskStatus] = {}
task_statuses_lock = threading.Lock()

# 自动化流程状态（线程安全）
auto_synthesize_tasks: Dict[str, Dict] = {}
auto_synthesize_tasks_lock = threading.Lock()

# 自定义音色任务状态（线程安全）
design_voice_tasks: Dict[str, Dict] = {}
design_voice_tasks_lock = threading.Lock()


@router.post("/novels/{novel_id}/analyze")
async def start_analysis(
    novel_id: str,
    body: AnalysisRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
):
    """开始分析小说"""
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    # 创建任务ID
    task_id = f"analyze_{novel_id}"

    # 初始化任务状态（线程安全）
    with task_statuses_lock:
        task_statuses[task_id] = TaskStatus(
            task_id=task_id,
            task_type="analyze",
            status="pending",
            progress=0,
            current_step="等待开始",
            total_steps=2
        )

    # 启动后台任务
    background_tasks.add_task(run_analysis, novel_id, task_id, body.start_chapter, body.chapter_count, user.id, body.rule_id, body.custom_pattern)

    return {"task_id": task_id, "status": "pending"}


@router.get("/novels/{novel_id}/analyze/status")
async def get_analysis_status(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    """获取分析任务状态"""
    task_id = f"analyze_{novel_id}"

    if task_id not in task_statuses:
        # 检查是否已经完成分析
        characters = store.get_characters(novel_id, owner_id=user.id)
        if characters:
            return TaskStatus(
                task_id=task_id,
                task_type="analyze",
                status="completed",
                progress=100,
                current_step="分析完成",
                total_steps=2,
                current_step_num=2
            ).model_dump()
        return TaskStatus(
            task_id=task_id,
            task_type="analyze",
            status="not_started",
            progress=0,
            current_step="未开始",
            total_steps=2
        ).model_dump()

    with task_statuses_lock:
        status = task_statuses.get(task_id)
        if status and status.status in ("completed", "failed"):
            task_statuses.pop(task_id, None)
    return status.model_dump() if status else {"task_id": task_id, "status": "unknown"}


@router.get("/novels/{novel_id}/chapters")
async def get_chapters(
    novel_id: str,
    rule_id: Optional[str] = Query(None, description="章节匹配规则ID"),
    custom_pattern: Optional[str] = Query(None, description="自定义正则表达式"),
    force_refresh: bool = Query(False, description="强制刷新"),
    limit: Optional[int] = Query(None, description="限制返回章节数，不传则返回全部"),
    user: User = Depends(get_current_user),
):
    """获取章节列表"""
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    # 确定使用的正则表达式
    pattern = None
    if rule_id:
        rule = get_rule_by_id(rule_id)
        if rule:
            if rule_id == "custom" and custom_pattern:
                pattern = custom_pattern
            else:
                pattern = rule["pattern"]
    if not pattern:
        pattern = config.chapter_pattern

    # 获取章节列表（如果强制刷新或没有缓存）
    chapters = store.get_chapters(novel_id, owner_id=user.id) if not force_refresh else None
    if not chapters:
        # 如果没有缓存，解析小说
        upload_path = store.get_upload_path(novel_id)
        parsed_chapters = parse_novel(upload_path, pattern)

        # 应用 limit 截断（不传则保存全部）
        saved_chapters = parsed_chapters[:limit] if limit else parsed_chapters

        # 转换为字典格式
        chapter_dicts = [{"id": c.id, "title": c.title, "text": c.text} for c in saved_chapters]
        store.save_chapters(novel_id, chapter_dicts, owner_id=user.id)

        chapters = [{"id": c.id, "title": c.title} for c in saved_chapters]

    return chapters


@router.get("/novels/{novel_id}/characters")
async def get_characters(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    """获取人物列表"""
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    characters = store.get_characters(novel_id, owner_id=user.id)
    return characters


@router.get("/novels/{novel_id}/verification-issues")
async def get_verification_issues(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    """获取验证问题列表"""
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    issues_file = ROOT_DIR / "data" / "characters" / novel_id / "verification_issues.json"
    if not issues_file.exists():
        return []

    with open(issues_file, "r", encoding="utf-8") as f:
        return json.load(f)


@router.put("/novels/{novel_id}/characters/{character_name}")
async def update_character(
    novel_id: str,
    character_name: str,
    update_data: Dict,
    user: User = Depends(get_current_user),
):
    """更新人物信息

    Args:
        novel_id: 小说ID
        character_name: 人物名字
        update_data: 更新数据
        user: 当前登录用户

    Returns:
        更新结果
    """
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    characters = store.get_characters(novel_id, owner_id=user.id)

    # 查找并更新所有匹配的人物
    updated = False
    for char in characters:
        if char.get("main_name") == character_name:
            # 更新字段
            for key, value in update_data.items():
                if key in ["voice_id", "voice_prompt", "gender", "age_group"]:
                    char[key] = value
            updated = True

    if updated:
        store.save_characters(novel_id, characters, owner_id=user.id)
        return {"message": "更新成功"}

    raise HTTPException(status_code=404, detail="人物不存在")


@router.put("/novels/{novel_id}/characters")
async def update_characters_bulk(
    novel_id: str,
    characters: List[Dict],
    user: User = Depends(get_current_user),
):
    """批量更新人物信息"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")
    store.save_characters(novel_id, characters, owner_id=user.id)
    return {"message": "批量更新成功", "count": len(characters)}


def _resolve_pattern(rule_id: Optional[str], custom_pattern: Optional[str]) -> str:
    """根据规则ID解析正则表达式"""
    if rule_id:
        rule = get_rule_by_id(rule_id)
        if rule:
            if rule_id == "custom" and custom_pattern:
                return custom_pattern
            return rule["pattern"]
    return config.chapter_pattern


@router.post("/novels/{novel_id}/auto-synthesize")
async def start_auto_synthesize(
    novel_id: str,
    start_chapter: int = Query(1, description="起始章节"),
    end_chapter: Optional[int] = Query(None, description="结束章节（None表示全部）"),
    rule_id: Optional[str] = Query(None, description="章节匹配规则ID"),
    custom_pattern: Optional[str] = Query(None, description="自定义正则表达式"),
    background_tasks: BackgroundTasks = None,
    user: User = Depends(get_current_user),
):
    """启动自动化流程：结构化第N章 + 合成第N-1章并行"""
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    # 检查人物数据是否存在
    characters = store.get_characters(novel_id, owner_id=user.id)
    if not characters:
        raise HTTPException(status_code=400, detail="请先分析小说以获取人物信息")

    # 创建任务ID
    task_id = f"auto_synthesize_{novel_id}"

    # 初始化任务状态（线程安全）
    with auto_synthesize_tasks_lock:
        auto_synthesize_tasks[task_id] = {
            "task_id": task_id,
            "status": "pending",
            "progress": 0,
            "current_step": "等待开始",
            "current_chapter": 0,
            "total_chapters": 0,
            "completed_chapters": [],
            "error": None
        }

    # 解析规则
    pattern = _resolve_pattern(rule_id, custom_pattern)

    # 启动后台任务
    background_tasks.add_task(
        _auto_synthesize_sync, novel_id, task_id, start_chapter, end_chapter, pattern, user.id
    )

    return {"task_id": task_id, "status": "pending"}


@router.get("/novels/{novel_id}/auto-synthesize/status")
async def get_auto_synthesize_status(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    """获取自动化流程状态"""
    task_id = f"auto_synthesize_{novel_id}"

    with auto_synthesize_tasks_lock:
        if task_id not in auto_synthesize_tasks:
            return {"task_id": task_id, "status": "not_started"}

        status = auto_synthesize_tasks[task_id].copy()
        if status.get("status") in ("completed", "failed"):
            auto_synthesize_tasks.pop(task_id, None)
    return status


@router.post("/novels/{novel_id}/design-voices")
async def design_voices(
    novel_id: str,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
):
    """为 voice_id=need_create 的人物创建自定义音色"""
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    characters = store.get_characters(novel_id, owner_id=user.id)
    if not characters:
        raise HTTPException(status_code=400, detail="请先分析小说以获取人物信息")

    need_create = [c for c in characters if c.get("voice_id") == "need_create"]
    if not need_create:
        return {"message": "没有需要创建的自定义音色", "count": 0}

    task_id = f"design_voices_{novel_id}"
    with design_voice_tasks_lock:
        design_voice_tasks[task_id] = {
            "task_id": task_id, "status": "running", "progress": 0,
            "current_step": "开始创建音色", "total": len(need_create),
            "completed": 0, "error": None
        }

    background_tasks.add_task(_design_voices_sync, novel_id, task_id, need_create, user.id)
    return {"task_id": task_id, "status": "running", "count": len(need_create)}


@router.get("/novels/{novel_id}/design-voices/status")
async def get_design_voices_status(
    novel_id: str,
    user: User = Depends(get_current_user),
):
    task_id = f"design_voices_{novel_id}"
    with design_voice_tasks_lock:
        if task_id not in design_voice_tasks:
            return {"task_id": task_id, "status": "not_started"}
        s = design_voice_tasks[task_id].copy()
        if s.get("status") in ("completed", "failed"):
            design_voice_tasks.pop(task_id, None)
    return s


@router.post("/novels/{novel_id}/voices/generate")
async def generate_voice(
    novel_id: str,
    body: dict,
    user: User = Depends(get_current_user),
):
    """根据提示词生成音色（不保存，返回临时 voice_id 和音频 URL）"""
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    prompt = body.get("prompt", "")
    if not prompt:
        raise HTTPException(status_code=400, detail="请填写音色提示词")
    voice_name = body.get("name", "") or "自定义"

    voice_map_file = ROOT_DIR / "zhongzi" / "clone" / "voice_map.json"
    voice_dir = ROOT_DIR / "zhongzi" / "clone"

    from ..tts.voxcpm_synthesizer import get_synthesizer, _generate_lock
    synth = get_synthesizer()
    if synth is None:
        raise HTTPException(status_code=500, detail="VoxCPM2 模型未加载")

    gen_text = f"[{prompt}]你好，欢迎收听有声小说朗读，这里有动人的故事和精彩的人生。"
    with _generate_lock:
        audio = synth.model.generate(text=gen_text, cfg_value=1.5, normalize=True, retry_badcase_ratio_threshold=1.5, inference_timesteps=15)

    new_id = f"custom_{uuid.uuid4().hex[:8]}"
    output_path = voice_dir / f"{new_id}.wav"
    try:
        import numpy as np
        rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))
        if rms > 1e-8:
            audio = audio * max(0.3, min(3.0, 0.0895 / rms))
    except Exception: pass
    sf.write(str(output_path), audio, 48000)

    # 注册到 voice_map（线程安全写入）
    with voice_map_lock:
        voice_map = {}
        if voice_map_file.exists():
            with open(voice_map_file, "r", encoding="utf-8") as f:
                voice_map = json.load(f)
        voice_map[new_id] = {
            "name": voice_name,
            "description": prompt[:80],
            "gender": body.get("gender", "unknown"),
            "age_group": body.get("age_group", "unknown")
        }
        from ..storage.file_store import atomic_json_write
        atomic_json_write(voice_map_file, voice_map)

    # 保存到数据库
    store.save_voice({
        "voice_id": new_id,
        "name": voice_name,
        "voice_type": "custom",
        "description": prompt[:80],
        "audio_path": str(output_path),
    }, owner_id=user.id)

    return {
        "voice_id": new_id,
        "audio_url": f"/api/novels/{novel_id}/voices/{new_id}/audio",
        "prompt": prompt,
        "name": voice_name
    }


@router.get("/novels/{novel_id}/voices/{voice_id}/audio")
async def get_generated_voice_audio(
    novel_id: str,
    voice_id: str,
    user: User = Depends(get_current_user),
):
    """获取生成的音色音频"""
    from fastapi.responses import FileResponse
    audio_path = ROOT_DIR / "zhongzi" / "clone" / f"{voice_id}.wav"
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="音频不存在")
    return FileResponse(str(audio_path), media_type="audio/wav")


@router.put("/novels/{novel_id}/voices/{voice_id}/assign")
async def assign_voice_to_character(
    novel_id: str,
    voice_id: str,
    body: dict,
    user: User = Depends(get_current_user),
):
    """将生成的音色分配给人物"""
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    character_name = body.get("character_name", "")
    if not character_name:
        raise HTTPException(status_code=400, detail="请指定人物名")

    characters = store.get_characters(novel_id, owner_id=user.id)
    char = next((c for c in characters if c.get("main_name") == character_name), None)
    if not char:
        raise HTTPException(status_code=404, detail="人物不存在")

    char["voice_id"] = voice_id
    store.save_characters(novel_id, characters, owner_id=user.id)

    # 更新 voice_map 中的 name（线程安全写入）
    voice_map_file = ROOT_DIR / "zhongzi" / "clone" / "voice_map.json"
    with voice_map_lock:
        if voice_map_file.exists():
            with open(voice_map_file, "r", encoding="utf-8") as f:
                voice_map = json.load(f)
            if voice_id in voice_map:
                voice_map[voice_id]["name"] = f"自定义-{character_name}"
                from ..storage.file_store import atomic_json_write
                atomic_json_write(voice_map_file, voice_map)

    return {"message": f"音色 {voice_id} 已分配给 {character_name}"}


def _design_voices_sync(novel_id: str, task_id: str, need_create: list, owner_id: str = None):
    """后台用 VoxCPM2 根据描述生成自定义音色"""
    import json

    with design_voice_tasks_lock:
        task = design_voice_tasks[task_id]
    voice_map_file = ROOT_DIR / "zhongzi" / "clone" / "voice_map.json"
    voice_dir = ROOT_DIR / "zhongzi" / "clone"

    with voice_map_lock:
        voice_map = {}
        if voice_map_file.exists():
            with open(voice_map_file, "r", encoding="utf-8") as f:
                voice_map = json.load(f)

    try:
        # 加载 VoxCPM2 模型
        from ..tts.voxcpm_synthesizer import get_synthesizer
        synth = get_synthesizer()
        if synth is None:
            raise RuntimeError("VoxCPM2 模型加载失败")
        model = synth.model

        all_chars = store.get_characters(novel_id, owner_id=owner_id)
        # 建立 name → char 索引，用于同步更新 all_chars
        char_index = {c.get("main_name"): c for c in all_chars if c.get("main_name")}

        for idx, char in enumerate(need_create):
            name = char.get("main_name", "")
            prompt = char.get("voice_prompt", "")
            gender = char.get("gender", "unknown")
            age = char.get("age_group", "unknown")

            with design_voice_tasks_lock:
                task["current_step"] = f"生成: {name} ({idx+1}/{len(need_create)})"
                task["progress"] = (idx / len(need_create)) * 90

            try:
                # 纯描述生成音色（统一文本内容，方便对比）
                gen_text = f"[{prompt}]你好，欢迎收听有声小说朗读，这里有动人的故事和精彩的人生。"
                if not prompt:
                    gen_text = "你好，欢迎收听有声小说朗读，这里有动人的故事和精彩的人生。"

                from ..tts.voxcpm_synthesizer import _generate_lock
                with _generate_lock:
                    audio = synth.model.generate(
                        text=gen_text,
                        cfg_value=1.5, normalize=True, retry_badcase_ratio_threshold=1.5, inference_timesteps=15
                    )

                # 用人物拼音命名音色
                from pypinyin import lazy_pinyin
                pinyin_name = "".join(lazy_pinyin(name))
                new_id = f"custom_{pinyin_name}"
                # 处理重名：如果已存在则追加数字后缀
                if new_id in voice_map:
                    for suffix in range(2, 100):
                        candidate = f"custom_{pinyin_name}_{suffix}"
                        if candidate not in voice_map:
                            new_id = candidate
                            break

                output_path = voice_dir / f"{new_id}.wav"
                # 对齐到参考音频平均音量
                try:
                    import numpy as np
                    rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))
                    target_rms = 0.0895
                    if rms > 1e-8:
                        gain = max(0.3, min(3.0, target_rms / rms))
                        audio = audio * gain
                except Exception:
                    pass
                sf.write(str(output_path), audio, 48000)

                # 注册到 voice_map，描述使用创建音色的提示词
                voice_map[new_id] = {
                    "name": name,
                    "description": (prompt or f"{gender}声{age}")[:80],
                    "gender": gender,
                    "age_group": age
                }

                # 保存到数据库
                store.save_voice({
                    "voice_id": new_id,
                    "name": name,
                    "voice_type": "custom",
                    "description": (prompt or f"{gender}声{age}")[:80],
                    "audio_path": str(output_path),
                }, owner_id=owner_id)

                # 同步更新 all_chars 和 need_create 中的 voice_id
                char["voice_id"] = new_id
                if name in char_index:
                    char_index[name]["voice_id"] = new_id
                with design_voice_tasks_lock:
                    task["completed"] += 1
                print(f"[OK] {name} → {new_id}")

            except Exception as e:
                print(f"[ERROR] {name} 音色生成失败: {e}")
                # 保底：从现有音色库按性别年龄匹配
                matched = None
                fallback_pool = [vid for vid, info in voice_map.items() if isinstance(info, dict) and info.get("gender") == gender]
                if fallback_pool:
                    same_age = [vid for vid in fallback_pool if isinstance(voice_map.get(vid), dict) and voice_map[vid].get("age_group") == age]
                    matched = same_age[0] if same_age else fallback_pool[0]
                fallback_id = matched or "audiobook_male_1"
                char["voice_id"] = fallback_id
                if name in char_index:
                    char_index[name]["voice_id"] = fallback_id
                with design_voice_tasks_lock:
                    task["completed"] += 1
                print(f"[FALLBACK] {name} → {fallback_id}")

        # 一次性写入 voice_map（线程安全）
        with voice_map_lock:
            from ..storage.file_store import atomic_json_write
            atomic_json_write(voice_map_file, voice_map)

        # 保存更新后的人物数据
        store.save_characters(novel_id, all_chars, owner_id=owner_id)

        with design_voice_tasks_lock:
            task["status"] = "completed"
            task["progress"] = 100
            task["current_step"] = f"完成，生成了 {task['completed']} 个自定义音色"

    except Exception as e:
        with design_voice_tasks_lock:
            task["status"] = "failed"
            task["error"] = str(e)
        print(f"自定义音色创建失败: {e}")
        import traceback
        traceback.print_exc()


def _analyze_batch_sync(
    novel_id: str, chapter_ids: list,
    existing_characters: list, used_voices: set,
    all_chapter_text: dict, owner_id: str = None
) -> list:
    """分析一批章节的新角色（同步，可在线程中调用）"""
    from ..ai.character_analyzer import analyze_chapters
    from ..ai.character_verifier import verify_characters
    import json

    batch_text = {cid: all_chapter_text[cid] for cid in chapter_ids if cid in all_chapter_text}
    if not batch_text:
        return []

    verification_issues = []
    review_status = "optimize"
    for attempt in range(4):
        batch_characters = analyze_chapters(
            [batch_text],
            used_voices=used_voices,
            existing_characters=existing_characters,
            verification_issues=verification_issues
        )

        if not batch_characters:
            continue

        # 最后一次分析（attempt=3）不校验，直接作为最终结果
        if attempt == 3:
            review_status = "pass"
            break

        # 每次分析后只做一次校验
        verification_result = verify_characters(
            "\n".join(batch_text.values()), batch_characters
        )
        review_status = verification_result.get("review_status", "optimize")
        corrected = verification_result.get("corrected_characters", [])
        issues = verification_result.get("issues", [])

        if review_status == "pass":
            print(f"第{attempt+1}次分析校验通过")
            break

        if review_status == "retry":
            # 校验器返回异常，将问题传给下轮分析修正
            verification_issues = issues or [{"type": "parse_error", "description": "校验器解析失败，请重新分析"}]
            print(f"第{attempt+1}次分析校验异常，准备第{attempt+2}次分析")
            continue

        if corrected:
            # 校验发现问题且提供了修正 → 使用修正结果作为下轮分析的起点
            batch_characters = corrected
            verification_issues = issues
            print(f"第{attempt+1}次分析校验发现问题({len(issues)}个)，已应用修正")

        if not corrected and issues:
            # 校验发现但无修正 → 将问题传给下轮分析
            verification_issues = issues
            print(f"第{attempt+1}次分析校验发现问题({len(issues)}个)，准备第{attempt+2}次分析")

    # 保存验证问题
    if verification_issues:
        issues_dir = ROOT_DIR / "data" / "characters" / novel_id
        issues_dir.mkdir(parents=True, exist_ok=True)
        with open(issues_dir / "verification_issues.json", "w", encoding="utf-8") as f:
            json.dump(verification_issues, f, ensure_ascii=False, indent=2)

    return batch_characters


def _merge_characters(all_characters: list, new_chars: list) -> list:
    """按 main_name 去重合并角色列表（新覆盖旧）"""
    merged = {c.get("main_name", ""): c for c in all_characters}
    for c in new_chars:
        name = c.get("main_name", "")
        if name:
            merged[name] = c
    return list(merged.values())


def _update_auto_task(task_id: str, **kwargs):
    """线程安全地更新 auto_synthesize_tasks 条目"""
    with auto_synthesize_tasks_lock:
        if task_id in auto_synthesize_tasks:
            auto_synthesize_tasks[task_id].update(kwargs)


def _auto_synthesize_sync(novel_id: str, task_id: str, start_chapter: int, end_chapter: Optional[int],
                          chapter_pattern: str = None, owner_id: str = None):
    """自动化流程：角色分析 + 结构化 + 合成 三管齐下"""
    import threading
    import json
    from ..parsers.novel_parser import parse_novel
    from ..config import config, ROOT_DIR

    try:
        _update_auto_task(task_id, status="running")

        # 获取章节列表（使用传入的规则，不传则用默认）
        upload_path = store.get_upload_path(novel_id)
        pattern = chapter_pattern or config.chapter_pattern
        chapters = parse_novel(upload_path, pattern)

        # 确定范围
        if end_chapter is None:
            end_chapter = len(chapters)
        end_chapter = min(end_chapter, len(chapters))

        # 获取指定范围的章节
        target_chapters = [c for c in chapters if start_chapter <= c.id <= end_chapter]
        _update_auto_task(task_id, total_chapters=len(target_chapters))

        # 保存章节
        chapter_dicts = [{"id": c.id, "title": c.title, "text": c.text} for c in target_chapters]
        store.save_chapters(novel_id, chapter_dicts, owner_id=owner_id)

        # 获取初始人物数据（已有分析结果）
        characters = store.get_characters(novel_id, owner_id=owner_id)
        all_chapter_text = {c.id: c.text for c in target_chapters}

        # === 角色分析线程准备 ===
        # 按15章一批、步进10章生成批次
        batch_size = 5
        step_size = 3
        chapter_batches = []
        for i in range(0, len(target_chapters), step_size):
            batch_ids = [c.id for c in target_chapters[i:i + batch_size]]
            if batch_ids:
                chapter_batches.append(batch_ids)
            if i + batch_size >= len(target_chapters):
                break

        # 已使用的音色集合
        used_voices = set(c.get("voice_id") for c in characters if c.get("voice_id"))
        characters_lock = threading.Lock()
        synthesis_dir = ROOT_DIR / "data" / "synthesis" / novel_id

        # 角色分析线程：逐批分析新章节，合并到 characters
        # 不再内联音色生成，统一在分析完成后处理
        last_analyzed = store.get_last_analyzed_chapter(novel_id, owner_id=owner_id)

        def _analysis_worker():
            nonlocal characters, last_analyzed
            for batch_ids in chapter_batches:
                # 使用 last_analyzed_chapter 判断是否需要分析此批次
                max_batch_id = max(batch_ids)
                if max_batch_id <= last_analyzed:
                    continue
                print(f"[分析线程] 分析批次: 第{batch_ids[0]}章-第{batch_ids[-1]}章")
                new_chars = _analyze_batch_sync(
                    novel_id, batch_ids, characters, used_voices, all_chapter_text, owner_id
                )
                if new_chars:
                    with characters_lock:
                        characters = _merge_characters(characters, new_chars)
                        for c in new_chars:
                            if c.get("voice_id"):
                                used_voices.add(c["voice_id"])

                    # 增量保存人物数据（含分析进度）
                    with characters_lock:
                        last_analyzed = max_batch_id
                        store.save_characters(novel_id, characters, last_analyzed_chapter=last_analyzed, owner_id=owner_id)
                    print(f"[分析线程] 新增/更新 {len(new_chars)} 个角色，共计 {len(characters)}，分析到第{last_analyzed}章")
                else:
                    # 即使无新角色也更新进度
                    with characters_lock:
                        last_analyzed = max_batch_id
                        store.save_characters(novel_id, characters, last_analyzed_chapter=last_analyzed, owner_id=owner_id)

        # 启动分析线程（后台运行）
        analysis_thread = threading.Thread(target=_analysis_worker, daemon=True)
        analysis_thread.start()

        # === 结构化 + 合成主循环 ===
        from ..ai.text_structurer import structure_chapter_with_verification, save_synthesis_json

        # 第一步：结构化第1章（与后台分析并行）
        first_chapter = target_chapters[0]
        _update_auto_task(task_id,
            current_chapter=first_chapter.id,
            current_step=f"结构化第{first_chapter.id}章",
            progress=0
        )

        with characters_lock:
            current_characters = list(characters)
        first_json = synthesis_dir / f"chapter_{first_chapter.id}.json"
        if not first_json.exists():
            segments = structure_chapter_with_verification(first_chapter.text, first_chapter.id, current_characters)
            save_synthesis_json(segments, novel_id, first_chapter.id)
            # 保存到数据库
            store.save_synthesis_data(novel_id, first_chapter.id, segments, owner_id=owner_id)
        else:
            print(f"第{first_chapter.id}章已结构化，跳过")
        with auto_synthesize_tasks_lock:
            if task_id in auto_synthesize_tasks:
                auto_synthesize_tasks[task_id]["completed_chapters"].append(first_chapter.id)

        # 等待分析线程完成，然后统一生成所有 need_create 音色
        analysis_thread.join(timeout=300)
        with characters_lock:
            characters = store.get_characters(novel_id, owner_id=owner_id)
            need_create = [c for c in characters if c.get("voice_id") == "need_create"]
        if need_create:
            print(f"[INFO] 分析完成，为 {len(need_create)} 个人物生成自定义音色...")
            design_task_id = f"design_{novel_id}_auto"
            with design_voice_tasks_lock:
                design_voice_tasks[design_task_id] = {
                    "status": "running", "progress": 0,
                    "current_step": "创建音色", "total": len(need_create),
                    "completed": 0, "error": None
                }
            _design_voices_sync(novel_id, design_task_id, need_create, owner_id)
            with design_voice_tasks_lock:
                design_voice_tasks.pop(design_task_id, None)
            with characters_lock:
                characters = store.get_characters(novel_id, owner_id=owner_id)
        else:
            _update_auto_task(task_id, current_step="分析完成，无需创建自定义音色")

        # 主循环：合成第i章 + 结构化第i+1章
        for i in range(len(target_chapters)):
            current_chapter = target_chapters[i]
            current_chapter_id = current_chapter.id

            _update_auto_task(task_id,
                current_step=f"合成第{current_chapter_id}章音频",
                progress=(i / len(target_chapters)) * 100
            )

            tts_thread = threading.Thread(
                target=_synthesize_chapter,
                args=(novel_id, current_chapter_id, owner_id)
            )
            tts_thread.start()

            # 如果有下一章，同时结构化（使用最新的角色数据）
            if i + 1 < len(target_chapters):
                next_chapter = target_chapters[i + 1]
                next_chapter_id = next_chapter.id
                _update_auto_task(task_id,
                    current_chapter=next_chapter_id,
                    current_step=f"合成第{current_chapter_id}章 + 结构化第{next_chapter_id}章"
                )

                next_json = synthesis_dir / f"chapter_{next_chapter_id}.json"
                if not next_json.exists():
                    with characters_lock:
                        current_characters = list(characters)
                    segments = structure_chapter_with_verification(next_chapter.text, next_chapter_id, current_characters)
                    save_synthesis_json(segments, novel_id, next_chapter_id)
                    # 保存到数据库
                    store.save_synthesis_data(novel_id, next_chapter_id, segments, owner_id=owner_id)
                else:
                    print(f"第{next_chapter_id}章已结构化，跳过")
                with auto_synthesize_tasks_lock:
                    if task_id in auto_synthesize_tasks:
                        auto_synthesize_tasks[task_id]["completed_chapters"].append(next_chapter_id)

            tts_thread.join()

        # 最终保存角色数据和进度
        with characters_lock:
            store.save_characters(novel_id, characters, owner_id=owner_id)

        _update_auto_task(task_id, status="completed", progress=100, current_step="完成")

    except Exception as e:
        _update_auto_task(task_id, status="failed", error=str(e))
        print(f"自动化流程失败: {str(e)}")
        import traceback
        traceback.print_exc()


def _synthesize_chapter(novel_id: str, chapter_id: int, owner_id: str = None):
    """合成单个章节的音频"""
    from ..routers.tts import _run_tts_sync

    # 检查音频文件是否已存在
    audio_file = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}.wav"
    if audio_file.exists():
        print(f"第{chapter_id}章音频已存在，跳过合成")
        return

    task_id = f"tts_{novel_id}_{chapter_id}"
    # 初始化任务状态
    from ..routers.tts import tts_tasks, tts_tasks_lock
    with tts_tasks_lock:
        tts_tasks[task_id] = {
            "task_id": task_id,
            "status": "pending",
            "progress": 0,
            "current_step": "等待开始",
            "error": None
        }

    _run_tts_sync(novel_id, chapter_id, task_id, owner_id)


def _update_task_status(task_id: str, **kwargs):
    """线程安全地更新任务状态"""
    with task_statuses_lock:
        if task_id in task_statuses:
            for key, value in kwargs.items():
                setattr(task_statuses[task_id], key, value)


def _run_analysis_sync(novel_id: str, task_id: str, start_chapter: int = 1, chapter_count: int = 20, owner_id: str = None, rule_id: str = None, custom_pattern: str = None):
    """执行分析任务（同步版本，在线程池中运行）"""
    try:
        # 更新状态：解析章节
        _update_task_status(task_id, status="running", current_step="解析章节", current_step_num=1, progress=10)

        # 获取文件路径
        upload_path = store.get_upload_path(novel_id)

        # 解析章节（支持自定义规则）
        pattern = _resolve_pattern(rule_id, custom_pattern)
        chapters = parse_novel(upload_path, pattern)

        # 根据起始章节和章数筛选
        start_idx = max(0, start_chapter - 1)
        end_idx = min(start_idx + chapter_count, len(chapters))
        test_chapters = chapters[start_idx:end_idx]

        # 保存章节到数据库
        chapter_dicts = [{"id": c.id, "title": c.title, "text": c.text} for c in test_chapters]
        store.save_chapters(novel_id, chapter_dicts, owner_id=owner_id)

        # 更新状态：分析人物
        _update_task_status(task_id, current_step="分析人物（调用LLM）", progress=30)

        # 按章节数生成批次（每次10章，步进10章）
        batch_size = 10
        step_size = 10
        chapter_batches = []
        for i in range(0, len(test_chapters), step_size):
            batch = [c.id for c in test_chapters[i:i + batch_size]]
            if batch:
                chapter_batches.append(batch)
            if i + batch_size >= len(test_chapters):
                break

        # 合并所有章节文本用于验证
        all_text = "\n".join([c.text for c in test_chapters])

        # 分析每个批次
        all_chapter_text = {}
        for chapter in test_chapters:
            all_chapter_text[chapter.id] = chapter.text

        # 循环处理批次
        all_characters = []
        for batch_idx, batch in enumerate(chapter_batches):
            batch_text = {}
            for chapter_id in batch:
                if chapter_id in all_chapter_text:
                    batch_text[chapter_id] = all_chapter_text[chapter_id]

            if not batch_text:
                continue

            _update_task_status(task_id, current_step=f"分析批次 {batch_idx+1}/{len(chapter_batches)}", progress=30 + (batch_idx / len(chapter_batches)) * 30)

            # 流程：Agent分析 → LLM审查 → Agent修改 → 审查 → Agent修改 → 审查 → Agent修改
            batch_characters = []
            verification_issues = []

            # 第1步：Agent 分析
            _update_task_status(task_id, current_step=f"批次{batch_idx+1} Agent分析人物")
            batch_characters = analyze_chapters(
                [batch_text],
                used_voices=set(c.get("voice_id") for c in all_characters if c.get("voice_id")),
                existing_characters=all_characters,
                verification_issues=verification_issues
            )

            # 第2-7步：审查 → Agent修改 → 审查 → Agent修改 → 审查 → Agent修改（最多3轮审查）
            from ..ai.character_verifier import verify_characters
            for round_idx in range(3):
                # 审查
                _update_task_status(task_id, current_step=f"批次{batch_idx+1} 第{round_idx+1}轮审查")
                verification_result = verify_characters(all_text, batch_characters)

                review_status = verification_result.get("review_status", "optimize")
                issues = verification_result.get("issues", [])
                corrected = verification_result.get("corrected_characters", [])

                # 如果审查通过，结束
                if review_status == "pass":
                    _update_task_status(task_id, current_step=f"批次{batch_idx+1} 审查通过")
                    break

                # 如果审查失败，重新调用 Agent 分析，传入审查意见
                verification_issues = issues
                _update_task_status(task_id, current_step=f"批次{batch_idx+1} Agent修正（第{round_idx+1}轮）")
                batch_characters = analyze_chapters(
                    [batch_text],
                    used_voices=set(c.get("voice_id") for c in all_characters if c.get("voice_id")),
                    existing_characters=all_characters,
                    verification_issues=verification_issues
                )

            # 合并到总人物列表（按main_name去重，保留最新的）
            for new_char in batch_characters:
                main_name = new_char.get("main_name", "")
                # 检查是否已存在
                found = False
                for i, existing_char in enumerate(all_characters):
                    if existing_char.get("main_name") == main_name:
                        # 覆盖已有的
                        all_characters[i] = new_char
                        found = True
                        break
                if not found:
                    all_characters.append(new_char)

        # 保存验证问题（如果有）
        if verification_issues:
            issues_dir = ROOT_DIR / "data" / "characters" / novel_id
            issues_dir.mkdir(parents=True, exist_ok=True)
            with open(issues_dir / "verification_issues.json", "w", encoding="utf-8") as f:
                json.dump(verification_issues, f, ensure_ascii=False, indent=2)

        # 保存人物数据到数据库（含分析进度）
        last_chapter = test_chapters[-1].id if test_chapters else 0
        store.save_characters(novel_id, all_characters, last_analyzed_chapter=last_chapter, owner_id=owner_id)

        # 统计需要创建的音色
        need_create = [c for c in all_characters if c.get("voice_id") == "need_create"]

        # 更新状态：完成（不自动触发音色创建，等待用户手动操作）
        _update_task_status(task_id,
            status="completed",
            current_step=f"分析完成（{len(all_characters)}个人物，{len(need_create)}个需要创建音色）",
            current_step_num=2,
            progress=100
        )

    except Exception as e:
        # 更新状态：失败
        _update_task_status(task_id, status="failed", error=str(e))
        print(f"分析失败: {str(e)}")


async def run_analysis(novel_id: str, task_id: str, start_chapter: int = 1, chapter_count: int = 20, owner_id: str = None, rule_id: str = None, custom_pattern: str = None):
    """执行分析任务（异步包装器）"""
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _run_analysis_sync, novel_id, task_id, start_chapter, chapter_count, owner_id, rule_id, custom_pattern)
