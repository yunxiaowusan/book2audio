"""合成路由"""
import asyncio
import json
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query, Depends
from typing import Dict, List, Optional

from ..storage.db_store import store
from ..parsers.novel_parser import parse_novel
from ..ai.text_structurer import structure_chapters, extract_chapter_characters, save_synthesis_json
from ..models.schemas import TaskStatus
from ..config import config, ROOT_DIR
from ..auth.dependencies import get_current_user
from ..auth.dependencies import UserInfo as User

router = APIRouter(tags=["synthesize"])


def _resolve_pattern(rule_id: Optional[str], custom_pattern: Optional[str]) -> str:
    """根据规则ID解析正则表达式"""
    from ..chapter_rules import get_rule_by_id
    if rule_id:
        rule = get_rule_by_id(rule_id)
        if rule:
            if rule_id == "custom" and custom_pattern:
                return custom_pattern
            return rule["pattern"]
    return config.chapter_pattern

# 任务状态存储
synthesis_tasks: Dict[str, TaskStatus] = {}


@router.post("/novels/{novel_id}/structure/{chapter_id}")
async def start_structuring(
    novel_id: str,
    chapter_id: int,
    batch_size: int = 10,
    rule_id: Optional[str] = Query(None, description="章节匹配规则ID"),
    custom_pattern: Optional[str] = Query(None, description="自定义正则表达式"),
    background_tasks: BackgroundTasks = None,
    user: User = Depends(get_current_user),
):
    """开始结构化章节内容

    Args:
        novel_id: 小说ID
        chapter_id: 起始章节ID
        batch_size: 批次大小（默认10章）
        rule_id: 章节匹配规则ID
        custom_pattern: 自定义正则表达式
        background_tasks: 后台任务
        user: 当前登录用户

    Returns:
        任务信息
    """
    # 检查小说是否存在（验证用户权限）
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    # 检查人物数据是否存在
    characters = store.get_characters(novel_id, owner_id=user.id)
    if not characters:
        raise HTTPException(status_code=400, detail="请先分析小说以获取人物信息")

    # 创建任务ID
    task_id = f"structure_{novel_id}_{chapter_id}"

    # 初始化任务状态
    synthesis_tasks[task_id] = TaskStatus(
        task_id=task_id,
        task_type="structure",
        status="pending",
        progress=0,
        current_step="等待开始",
        total_steps=1
    )

    # 解析规则
    pattern = _resolve_pattern(rule_id, custom_pattern)

    # 启动后台任务
    if background_tasks:
        background_tasks.add_task(
            run_structuring, novel_id, chapter_id, batch_size, task_id, pattern, user.id
        )

    return {"task_id": task_id, "status": "pending"}


@router.get("/novels/{novel_id}/structure/{chapter_id}/status")
async def get_structuring_status(
    novel_id: str,
    chapter_id: int,
    user: User = Depends(get_current_user),
):
    """获取结构化任务状态

    Args:
        novel_id: 小说ID
        chapter_id: 章节ID
        user: 当前登录用户

    Returns:
        任务状态
    """
    task_id = f"structure_{novel_id}_{chapter_id}"

    if task_id not in synthesis_tasks:
        # 检查是否已经完成
        synthesis_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=user.id)
        if synthesis_data:
            return TaskStatus(
                task_id=task_id,
                task_type="structure",
                status="completed",
                progress=100,
                current_step="结构化完成",
                total_steps=1,
                current_step_num=1
            ).model_dump()
        return TaskStatus(
            task_id=task_id,
            task_type="structure",
            status="not_started",
            progress=0,
            current_step="未开始",
            total_steps=1
        ).model_dump()

    status = synthesis_tasks[task_id]
    if status.status in ("completed", "failed"):
        synthesis_tasks.pop(task_id, None)
    return status.model_dump()


@router.get("/novels/{novel_id}/synthesis-json/{chapter_id}")
async def get_synthesis_json(
    novel_id: str,
    chapter_id: int,
    user: User = Depends(get_current_user),
):
    """获取语音合成JSON

    Args:
        novel_id: 小说ID
        chapter_id: 章节ID
        user: 当前登录用户

    Returns:
        语音合成JSON
    """
    # 从数据库获取合成数据
    synthesis_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=user.id)
    if synthesis_data:
        return synthesis_data

    # 如果数据库中没有，尝试从文件系统读取（兼容旧数据）
    json_file = ROOT_DIR / "data" / "synthesis" / novel_id / f"chapter_{chapter_id}.json"
    if not json_file.exists():
        raise HTTPException(status_code=404, detail="语音合成JSON不存在，请先进行结构化")

    with open(json_file, "r", encoding="utf-8") as f:
        return json.load(f)


@router.put("/novels/{novel_id}/synthesis-json/{chapter_id}")
async def save_synthesis_json_endpoint(
    novel_id: str,
    chapter_id: int,
    data: dict,
    user: User = Depends(get_current_user),
):
    """保存修改后的语音合成JSON，自动重排受影响的音频文件

    策略：
    - 找到第一个文本变化的位置 change_pos
    - 合并（段落变少）：删除被合并的音频，后面的往前移动
    - 拆分（段落变多）：后面的往后移动，为新段落腾出空间
    - 文本修改（数量不变）：删除修改位置的音频
    """
    # 验证用户权限
    if not store.file_exists(novel_id, owner_id=user.id):
        raise HTTPException(status_code=404, detail="小说不存在")

    new_segments = data.get("segments", [])
    new_count = len(new_segments)

    # 读取旧数据
    old_data = store.get_synthesis_data(novel_id, chapter_id, owner_id=user.id)
    old_segments = old_data.get("segments", []) if old_data else []
    old_count = len(old_segments)

    seg_dir = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}_segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    # 找到第一个文本变化的位置
    change_pos = min(old_count, new_count)
    for i in range(min(old_count, new_count)):
        old_text = old_segments[i].get("text", "").strip()
        new_text = new_segments[i].get("text", "").strip()
        if old_text != new_text:
            change_pos = i
            break

    has_changes = (change_pos < min(old_count, new_count)) or (old_count != new_count)

    if has_changes and seg_dir.exists():
        if new_count < old_count:
            # ===== 合并/删除：段落变少了 =====
            deleted_count = old_count - new_count

            # 1. 删除被合并/删除的音频
            for i in range(change_pos, change_pos + deleted_count):
                seg_file = seg_dir / f"segment_{i:04d}.wav"
                if seg_file.exists():
                    seg_file.unlink()
                bak_file = seg_dir / f"segment_{i:04d}.bak"
                if bak_file.exists():
                    bak_file.unlink()

            # 2. 后面的音频往前移动
            for i in range(change_pos + deleted_count, old_count):
                old_file = seg_dir / f"segment_{i:04d}.wav"
                new_file = seg_dir / f"segment_{i - deleted_count:04d}.wav"
                if old_file.exists():
                    old_file.rename(new_file)

            # 3. 删除变化位置的音频（内容已变）
            changed_file = seg_dir / f"segment_{change_pos:04d}.wav"
            if changed_file.exists():
                changed_file.unlink()

            print(f"[INFO] 章节{chapter_id}合并: 删除{change_pos}-{change_pos + deleted_count - 1}段, "
                  f"移动{change_pos + deleted_count}-{old_count-1}段 -> {change_pos}-{new_count-1}段")

        elif new_count > old_count:
            # ===== 拆分/插入：段落变多了 =====
            added_count = new_count - old_count

            # 1. 后面的音频往后移动（从后往前，避免覆盖）
            for i in range(old_count - 1, change_pos - 1, -1):
                old_file = seg_dir / f"segment_{i:04d}.wav"
                new_file = seg_dir / f"segment_{i + added_count:04d}.wav"
                if old_file.exists():
                    old_file.rename(new_file)

            # 2. 删除变化位置的音频（内容已变）
            changed_file = seg_dir / f"segment_{change_pos:04d}.wav"
            if changed_file.exists():
                changed_file.unlink()

            print(f"[INFO] 章节{chapter_id}拆分: 移动{change_pos}-{old_count-1}段 -> "
                  f"{change_pos + added_count}-{new_count-1}段, 新增{change_pos}-{change_pos + added_count - 1}段")

        else:
            # ===== 文本修改：数量不变 =====
            # 删除变化位置的音频
            for i in range(change_pos, new_count):
                old_text = old_segments[i].get("text", "").strip()
                new_text = new_segments[i].get("text", "").strip()
                if old_text != new_text:
                    seg_file = seg_dir / f"segment_{i:04d}.wav"
                    if seg_file.exists():
                        seg_file.unlink()

            print(f"[INFO] 章节{chapter_id}修改: 删除{change_pos}-{new_count-1}段")

        # 删除所有 .bak 备份文件
        for bak_file in seg_dir.glob("*.bak"):
            bak_file.unlink()

        # 删除合并后的章节音频（需要重新合成）
        merged = ROOT_DIR / "data" / "audio" / novel_id / f"chapter_{chapter_id}.wav"
        if merged.exists():
            merged.unlink()

    # 保存到数据库
    store.save_synthesis_data(novel_id, chapter_id, new_segments, owner_id=user.id)

    return {"message": "保存成功", "segments": new_count, "need_resynthesize_from": change_pos if has_changes else None}


async def run_structuring(
    novel_id: str,
    start_chapter: int,
    batch_size: int,
    task_id: str,
    chapter_pattern: str = None,
    owner_id: str = None,
):
    """执行结构化任务

    Args:
        novel_id: 小说ID
        start_chapter: 起始章节
        batch_size: 批次大小
        task_id: 任务ID
        chapter_pattern: 章节匹配正则（不传则用默认）
        owner_id: 所有者用户ID
    """
    try:
        # 更新状态
        synthesis_tasks[task_id].status = "running"
        synthesis_tasks[task_id].current_step = "解析章节"
        synthesis_tasks[task_id].progress = 10

        # 优先使用已缓存的章节列表（避免重复解析）
        cached_chapters = store.get_chapters(novel_id, owner_id=owner_id)
        if cached_chapters:
            # 使用缓存的章节，按ID筛选范围
            selected_chapters = []
            for ch in cached_chapters:
                if start_chapter <= ch["id"] < start_chapter + batch_size:
                    chapter_detail = store.get_chapter(novel_id, ch["id"], owner_id=owner_id)
                    if chapter_detail:
                        selected_chapters.append({"id": ch["id"], "text": chapter_detail.get("text", "")})
        else:
            # 缓存不存在，重新解析
            upload_path = store.get_upload_path(novel_id)
            pattern = chapter_pattern or config.chapter_pattern
            chapters = parse_novel(upload_path, pattern)
            end_chapter = min(start_chapter + batch_size, len(chapters) + 1)
            selected_chapters = [
                {"id": c.id, "text": c.text}
                for c in chapters
                if start_chapter <= c.id < end_chapter
            ]

        if not selected_chapters:
            raise Exception(f"未找到章节 {start_chapter}-{start_chapter + batch_size - 1}")

        # 获取人物信息
        characters = store.get_characters(novel_id, owner_id=owner_id)

        # 更新状态
        synthesis_tasks[task_id].current_step = "结构化内容"
        synthesis_tasks[task_id].progress = 30

        # 在线程池中运行阻塞的LLM调用
        loop = asyncio.get_running_loop()
        chapters_map = await loop.run_in_executor(
            None, structure_chapters, selected_chapters, characters
        )

        # 更新状态
        synthesis_tasks[task_id].current_step = "保存JSON"
        synthesis_tasks[task_id].progress = 90

        # 保存到数据库
        for chapter_id, chapter_segments in chapters_map.items():
            store.save_synthesis_data(novel_id, chapter_id, chapter_segments, owner_id=owner_id)

        # 更新状态：完成
        synthesis_tasks[task_id].status = "completed"
        synthesis_tasks[task_id].current_step = "结构化完成"
        synthesis_tasks[task_id].progress = 100

        try:
            from ..sse import notify_event
            notify_event("structure_completed", {"novel_id": novel_id, "chapter_id": start_chapter})
        except Exception: pass

    except Exception as e:
        # 更新状态：失败
        synthesis_tasks[task_id].status = "failed"
        synthesis_tasks[task_id].error = str(e)
        print(f"结构化失败: {str(e)}")
