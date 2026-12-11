"""数据库存储管理

替代文件存储，使用数据库保存小说、章节、人物、音色等数据。
数据按用户隔离，通过 owner_id 关联用户。
"""
import json
import os
import uuid
from typing import List, Optional, Dict
from pathlib import Path

from sqlalchemy.orm import Session

from ..models.novel import Novel, Chapter, Character, Voice, SynthesisData
from ..auth.models import get_db, SessionLocal
from ..config import config, ROOT_DIR


class DBStore:
    """数据库存储管理类"""

    def __init__(self):
        self.data_dir = ROOT_DIR / "data"
        self._ensure_directories()

    def _ensure_directories(self):
        """确保数据目录存在（音频文件仍需存储在文件系统）"""
        dirs = [
            "audio",
            "uploads"
        ]
        for d in dirs:
            (self.data_dir / d).mkdir(parents=True, exist_ok=True)

    def _get_db(self) -> Session:
        """获取数据库会话"""
        return SessionLocal()

    # ============================================================
    # 小说管理
    # ============================================================

    def save_novel(self, novel_data: dict, owner_id: str = None) -> str:
        """保存小说信息到数据库

        Args:
            novel_data: 小说数据
            owner_id: 所有者用户ID

        Returns:
            小说ID
        """
        db = self._get_db()
        try:
            novel = Novel(
                id=novel_data.get("id", str(uuid.uuid4())[:8]),
                title=novel_data.get("title", ""),
                author=novel_data.get("author"),
                description=novel_data.get("description"),
                file_path=novel_data.get("file_path", ""),
                file_size=novel_data.get("file_size", 0),
                chapter_count=novel_data.get("chapter_count", 0),
                status=novel_data.get("status", "uploaded"),
                progress=novel_data.get("progress", 0),
                owner_id=owner_id,
                extra_data=json.dumps(novel_data.get("extra_data", {}), ensure_ascii=False),
            )
            db.add(novel)
            db.commit()
            db.refresh(novel)
            return novel.id
        finally:
            db.close()

    def get_novel(self, novel_id: str, owner_id: str = None) -> Optional[dict]:
        """获取小说信息

        Args:
            novel_id: 小说ID
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            小说信息字典
        """
        db = self._get_db()
        try:
            query = db.query(Novel).filter(Novel.id == novel_id)
            if owner_id:
                query = query.filter(Novel.owner_id == owner_id)
            novel = query.first()
            return novel.to_dict() if novel else None
        finally:
            db.close()

    def list_novels(self, owner_id: str = None) -> List[dict]:
        """获取小说列表

        Args:
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            小说列表
        """
        db = self._get_db()
        try:
            query = db.query(Novel)
            if owner_id:
                query = query.filter(Novel.owner_id == owner_id)
            novels = query.order_by(Novel.create_datetime.desc()).all()
            return [novel.to_dict() for novel in novels]
        finally:
            db.close()

    def update_novel(self, novel_id: str, update_data: dict, owner_id: str = None) -> bool:
        """更新小说信息

        Args:
            novel_id: 小说ID
            update_data: 更新数据
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            是否更新成功
        """
        db = self._get_db()
        try:
            query = db.query(Novel).filter(Novel.id == novel_id)
            if owner_id:
                query = query.filter(Novel.owner_id == owner_id)
            novel = query.first()
            if not novel:
                return False

            for key, value in update_data.items():
                if hasattr(novel, key):
                    if key == "extra_data" and isinstance(value, dict):
                        value = json.dumps(value, ensure_ascii=False)
                    setattr(novel, key, value)

            db.commit()
            return True
        finally:
            db.close()

    def delete_novel(self, novel_id: str, owner_id: str = None) -> bool:
        """删除小说

        Args:
            novel_id: 小说ID
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            是否删除成功
        """
        db = self._get_db()
        try:
            query = db.query(Novel).filter(Novel.id == novel_id)
            if owner_id:
                query = query.filter(Novel.owner_id == owner_id)
            novel = query.first()
            if not novel:
                return False

            # 删除关联的音频文件
            audio_dir = self.data_dir / "audio" / novel_id
            if audio_dir.exists():
                import shutil
                shutil.rmtree(audio_dir)

            # 删除数据库记录（级联删除章节、人物等）
            db.delete(novel)
            db.commit()
            return True
        finally:
            db.close()

    def file_exists(self, novel_id: str, owner_id: str = None) -> bool:
        """检查小说是否存在

        Args:
            novel_id: 小说ID
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            是否存在
        """
        db = self._get_db()
        try:
            query = db.query(Novel).filter(Novel.id == novel_id)
            if owner_id:
                query = query.filter(Novel.owner_id == owner_id)
            return query.first() is not None
        finally:
            db.close()

    # ============================================================
    # 章节管理
    # ============================================================

    def save_chapters(self, novel_id: str, chapters: List[dict], owner_id: str = None):
        """保存章节数据

        Args:
            novel_id: 小说ID
            chapters: 章节列表
            owner_id: 所有者用户ID（用于数据隔离）
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return

            for chapter_data in chapters:
                # 检查章节是否已存在
                existing = db.query(Chapter).filter(
                    Chapter.novel_id == novel_id,
                    Chapter.chapter_index == chapter_data.get("id")
                ).first()

                if existing:
                    # 更新现有章节
                    existing.title = chapter_data.get("title", "")
                    existing.content = chapter_data.get("text", "")
                    existing.char_count = len(chapter_data.get("text", ""))
                else:
                    # 创建新章节
                    chapter = Chapter(
                        novel_id=novel_id,
                        chapter_index=chapter_data.get("id"),
                        title=chapter_data.get("title", ""),
                        content=chapter_data.get("text", ""),
                        char_count=len(chapter_data.get("text", "")),
                    )
                    db.add(chapter)

            # 更新小说章节数
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if novel:
                novel.chapter_count = db.query(Chapter).filter(Chapter.novel_id == novel_id).count()

            db.commit()
        finally:
            db.close()

    def get_chapters(self, novel_id: str, owner_id: str = None) -> List[dict]:
        """获取章节列表

        Args:
            novel_id: 小说ID
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            章节列表
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return []

            chapters = db.query(Chapter).filter(
                Chapter.novel_id == novel_id
            ).order_by(Chapter.chapter_index).all()

            return [{"id": c.chapter_index, "title": c.title} for c in chapters]
        finally:
            db.close()

    def get_chapter(self, novel_id: str, chapter_id: int, owner_id: str = None) -> Optional[dict]:
        """获取章节详情

        Args:
            novel_id: 小说ID
            chapter_id: 章节ID
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            章节信息
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return None

            chapter = db.query(Chapter).filter(
                Chapter.novel_id == novel_id,
                Chapter.chapter_index == chapter_id
            ).first()

            if not chapter:
                return None

            return {
                "id": chapter.chapter_index,
                "title": chapter.title,
                "text": chapter.content,
                "start_line": 0,
                "end_line": 0,
            }
        finally:
            db.close()

    # ============================================================
    # 人物管理
    # ============================================================

    def save_characters(self, novel_id: str, characters: List[Dict], last_analyzed_chapter: int = None, owner_id: str = None):
        """保存人物数据

        Args:
            novel_id: 小说ID
            characters: 人物列表
            last_analyzed_chapter: 最后分析到的章节号
            owner_id: 所有者用户ID（用于数据隔离）
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return

            for char_data in characters:
                main_name = char_data.get("main_name", "")
                if not main_name:
                    continue

                # 检查人物是否已存在
                existing = db.query(Character).filter(
                    Character.novel_id == novel_id,
                    Character.name == main_name
                ).first()

                if existing:
                    # 更新现有人物
                    existing.description = char_data.get("description", "")
                    existing.gender = char_data.get("gender", 2)
                    existing.primary_voice_id = char_data.get("voice_id")
                    existing.alternative_voice_id = char_data.get("alternative_voice_id")
                    existing.custom_voice_id = char_data.get("custom_voice_id")
                    existing.other_names = json.dumps(char_data.get("other_names", []), ensure_ascii=False)
                    existing.age_group = char_data.get("age_group", "unknown")
                    existing.voice_prompt = char_data.get("voice_prompt", "")
                else:
                    # 创建新人物
                    character = Character(
                        novel_id=novel_id,
                        name=main_name,
                        description=char_data.get("description", ""),
                        gender=char_data.get("gender", 2),
                        role_type=char_data.get("role_type", "character"),
                        primary_voice_id=char_data.get("voice_id"),
                        alternative_voice_id=char_data.get("alternative_voice_id"),
                        custom_voice_id=char_data.get("custom_voice_id"),
                        other_names=json.dumps(char_data.get("other_names", []), ensure_ascii=False),
                        age_group=char_data.get("age_group", "unknown"),
                        voice_prompt=char_data.get("voice_prompt", ""),
                    )
                    db.add(character)

            # 更新小说的额外数据（记录分析进度）
            if last_analyzed_chapter is not None:
                novel = db.query(Novel).filter(Novel.id == novel_id).first()
                if novel:
                    extra_data = json.loads(novel.extra_data) if novel.extra_data else {}
                    extra_data["last_analyzed_chapter"] = last_analyzed_chapter
                    novel.extra_data = json.dumps(extra_data, ensure_ascii=False)

            db.commit()
        finally:
            db.close()

    def get_characters(self, novel_id: str, owner_id: str = None) -> List[Dict]:
        """获取人物列表

        Args:
            novel_id: 小说ID
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            人物列表
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return []

            characters = db.query(Character).filter(
                Character.novel_id == novel_id
            ).all()

            return [
                {
                    "main_name": c.name,
                    "description": c.description,
                    "gender": c.gender,
                    "role_type": c.role_type,
                    "voice_id": c.primary_voice_id,
                    "alternative_voice_id": c.alternative_voice_id,
                    "custom_voice_id": c.custom_voice_id,
                    "other_names": json.loads(c.other_names) if c.other_names else [],
                    "age_group": c.age_group or "unknown",
                    "voice_prompt": c.voice_prompt or "",
                }
                for c in characters
            ]
        finally:
            db.close()

    def get_characters_raw(self, novel_id: str, owner_id: str = None) -> Dict:
        """获取原始人物数据（含元信息）"""
        db = self._get_db()
        try:
            # 始终查询 novel 以确保变量已定义
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return {"characters": [], "last_analyzed_chapter": 0}

            # 验证小说属于该用户（数据隔离）
            if owner_id and novel.owner_id != owner_id:
                return {"characters": [], "last_analyzed_chapter": 0}

            characters = db.query(Character).filter(
                Character.novel_id == novel_id
            ).all()

            extra_data = json.loads(novel.extra_data) if novel.extra_data else {}
            last_analyzed = extra_data.get("last_analyzed_chapter", 0)

            return {
                "characters": [
                    {
                        "main_name": c.name,
                        "description": c.description,
                        "gender": c.gender,
                        "role_type": c.role_type,
                        "voice_id": c.primary_voice_id,
                        "alternative_voice_id": c.alternative_voice_id,
                        "custom_voice_id": c.custom_voice_id,
                        "other_names": json.loads(c.other_names) if c.other_names else [],
                        "age_group": c.age_group or "unknown",
                        "voice_prompt": c.voice_prompt or "",
                    }
                    for c in characters
                ],
                "last_analyzed_chapter": last_analyzed,
            }
        finally:
            db.close()

    def get_last_analyzed_chapter(self, novel_id: str, owner_id: str = None) -> int:
        """获取最后分析到的章节号"""
        db = self._get_db()
        try:
            novel = db.query(Novel).filter(Novel.id == novel_id).first()
            if not novel:
                return 0
            extra_data = json.loads(novel.extra_data) if novel.extra_data else {}
            return extra_data.get("last_analyzed_chapter", 0)
        finally:
            db.close()

    # ============================================================
    # 合成数据管理
    # ============================================================

    def save_synthesis_data(self, novel_id: str, chapter_id: int, segments: list, owner_id: str = None):
        """保存合成数据

        Args:
            novel_id: 小说ID
            chapter_id: 章节ID
            segments: 段落数据
            owner_id: 所有者用户ID（用于数据隔离）
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return

            # 获取章节
            chapter = db.query(Chapter).filter(
                Chapter.novel_id == novel_id,
                Chapter.chapter_index == chapter_id
            ).first()
            if not chapter:
                return

            # 检查合成数据是否已存在
            existing = db.query(SynthesisData).filter(
                SynthesisData.novel_id == novel_id,
                SynthesisData.chapter_id == chapter.id
            ).first()

            if existing:
                existing.segments = json.dumps(segments, ensure_ascii=False)
            else:
                synthesis_data = SynthesisData(
                    novel_id=novel_id,
                    chapter_id=chapter.id,
                    segments=json.dumps(segments, ensure_ascii=False),
                )
                db.add(synthesis_data)

            # 更新章节合成状态
            chapter.synthesis_status = "structured"

            db.commit()
        finally:
            db.close()

    def get_synthesis_data(self, novel_id: str, chapter_id: int, owner_id: str = None) -> Optional[dict]:
        """获取合成数据

        Args:
            novel_id: 小说ID
            chapter_id: 章节ID
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            合成数据
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return None

            # 获取章节
            chapter = db.query(Chapter).filter(
                Chapter.novel_id == novel_id,
                Chapter.chapter_index == chapter_id
            ).first()
            if not chapter:
                return None

            synthesis_data = db.query(SynthesisData).filter(
                SynthesisData.novel_id == novel_id,
                SynthesisData.chapter_id == chapter.id
            ).first()

            if not synthesis_data:
                return None

            return {
                "segments": json.loads(synthesis_data.segments) if synthesis_data.segments else [],
            }
        finally:
            db.close()

    # ============================================================
    # 音频路径管理
    # ============================================================

    def get_chapter_audio_path(self, novel_id: str, chapter_id: int) -> str:
        """获取章节音频路径

        Args:
            novel_id: 小说ID
            chapter_id: 章节ID

        Returns:
            音频文件路径
        """
        audio_dir = self.data_dir / "audio" / novel_id
        audio_dir.mkdir(parents=True, exist_ok=True)
        return str(audio_dir / f"chapter_{chapter_id}.wav")

    def update_chapter_audio(self, novel_id: str, chapter_id: int, audio_path: str, duration: float = None, owner_id: str = None):
        """更新章节音频信息

        Args:
            novel_id: 小说ID
            chapter_id: 章节ID
            audio_path: 音频文件路径
            duration: 音频时长
            owner_id: 所有者用户ID（用于数据隔离）
        """
        db = self._get_db()
        try:
            # 验证小说属于该用户
            if owner_id:
                novel = db.query(Novel).filter(Novel.id == novel_id, Novel.owner_id == owner_id).first()
                if not novel:
                    return

            chapter = db.query(Chapter).filter(
                Chapter.novel_id == novel_id,
                Chapter.chapter_index == chapter_id
            ).first()

            if chapter:
                chapter.audio_path = audio_path
                chapter.audio_duration = duration
                chapter.synthesis_status = "completed"
                db.commit()
        finally:
            db.close()

    # ============================================================
    # 上传文件管理
    # ============================================================

    def save_uploaded_file(self, file_content: bytes, filename: str) -> str:
        """保存上传的文件

        Args:
            file_content: 文件内容
            filename: 文件名

        Returns:
            文件ID（UUID）
        """
        file_id = str(uuid.uuid4())[:8]
        file_path = self.data_dir / "uploads" / f"{file_id}.txt"

        with open(file_path, "wb") as f:
            f.write(file_content)

        return file_id

    def get_upload_path(self, file_id: str) -> str:
        """获取上传文件路径

        Args:
            file_id: 文件ID

        Returns:
            文件路径
        """
        return str(self.data_dir / "uploads" / f"{file_id}.txt")

    # ============================================================
    # 音色管理
    # ============================================================

    def save_voice(self, voice_data: dict, owner_id: str = None) -> str:
        """保存音色信息

        Args:
            voice_data: 音色数据
            owner_id: 所有者用户ID

        Returns:
            音色ID
        """
        db = self._get_db()
        try:
            voice = Voice(
                voice_id=voice_data.get("voice_id", f"custom_{uuid.uuid4().hex[:8]}"),
                name=voice_data.get("name", ""),
                voice_type=voice_data.get("voice_type", "custom"),
                gender=voice_data.get("gender", 2),
                description=voice_data.get("description", ""),
                audio_path=voice_data.get("audio_path"),
                tags=json.dumps(voice_data.get("tags", []), ensure_ascii=False),
                is_available=voice_data.get("is_available", True),
                owner_id=owner_id,
            )
            db.add(voice)
            db.commit()
            db.refresh(voice)
            return voice.voice_id
        finally:
            db.close()

    def get_voice(self, voice_id: str) -> Optional[dict]:
        """获取音色信息

        Args:
            voice_id: 音色ID

        Returns:
            音色信息
        """
        db = self._get_db()
        try:
            voice = db.query(Voice).filter(Voice.voice_id == voice_id).first()
            return voice.to_dict() if voice else None
        finally:
            db.close()

    def list_voices(self, owner_id: str = None) -> List[dict]:
        """获取音色列表

        Args:
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            音色列表
        """
        db = self._get_db()
        try:
            query = db.query(Voice)
            if owner_id:
                query = query.filter(Voice.owner_id == owner_id)
            voices = query.order_by(Voice.create_datetime.desc()).all()
            return [voice.to_dict() for voice in voices]
        finally:
            db.close()

    def update_voice(self, voice_id: str, update_data: dict, owner_id: str = None) -> bool:
        """更新音色信息

        Args:
            voice_id: 音色ID
            update_data: 更新数据
            owner_id: 所有者用户ID（用于数据隔离）

        Returns:
            是否更新成功
        """
        db = self._get_db()
        try:
            query = db.query(Voice).filter(Voice.voice_id == voice_id)
            if owner_id:
                query = query.filter(Voice.owner_id == owner_id)
            voice = query.first()
            if not voice:
                return False

            for key, value in update_data.items():
                if hasattr(voice, key):
                    if key == "tags" and isinstance(value, list):
                        value = json.dumps(value, ensure_ascii=False)
                    setattr(voice, key, value)

            db.commit()
            return True
        finally:
            db.close()


# 全局存储实例
store = DBStore()
