"""文件存储管理"""
import json
import os
import re
import shutil
import tempfile
import uuid
from typing import List, Optional, Dict
from pathlib import Path

from ..models.schemas import Chapter, NovelInfo, TaskStatus, CandidateName
from ..config import config, ROOT_DIR


def _sanitize_file_id(file_id: str) -> str:
    """清理文件ID，防止路径遍历攻击"""
    if not re.match(r'^[a-zA-Z0-9\-_]+$', file_id):
        raise ValueError(f"Invalid file_id: {file_id}")
    return file_id


def atomic_json_write(path: Path, data, **kwargs):
    """原子写入JSON：先写临时文件，再os.replace重命名，防止崩溃时文件损坏"""
    dir_name = path.parent
    dir_name.mkdir(parents=True, exist_ok=True)

    # 使用临时文件避免竞态
    fd, tmp_path = tempfile.mkstemp(dir=str(dir_name), suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, **kwargs)
        os.replace(tmp_path, str(path))
    except:
        # 清理临时文件
        try:
            os.unlink(tmp_path)
        except:
            pass
        raise


class FileStore:
    """文件存储管理类"""

    def __init__(self):
        self.data_dir = ROOT_DIR / "data"
        self._ensure_directories()

    def _ensure_directories(self):
        """确保数据目录存在"""
        dirs = [
            "uploads",
            "chapters",
            "characters",
            "synthesis",
            "audio"
        ]
        for d in dirs:
            (self.data_dir / d).mkdir(parents=True, exist_ok=True)

    def save_uploaded_file(self, file_content: bytes, filename: str) -> str:
        """保存上传的文件

        Args:
            file_content: 文件内容
            filename: 文件名

        Returns:
            文件ID（UUID）
        """
        # 生成唯一文件ID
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
        file_id = _sanitize_file_id(file_id)
        return str(self.data_dir / "uploads" / f"{file_id}.txt")

    def save_chapters(self, file_id: str, chapters: List[Chapter]):
        """保存章节数据

        Args:
            file_id: 文件ID
            chapters: 章节列表
        """
        chapters_dir = self.data_dir / "chapters" / file_id
        chapters_dir.mkdir(parents=True, exist_ok=True)

        # 保存章节列表
        chapter_list = [{"id": c.id, "title": c.title} for c in chapters]
        atomic_json_write(chapters_dir / "chapter_list.json", chapter_list)

        for chapter in chapters:
            atomic_json_write(chapters_dir / f"chapter_{chapter.id}.json", chapter.model_dump())

    def get_chapters(self, file_id: str) -> List[dict]:
        """获取章节列表

        Args:
            file_id: 文件ID

        Returns:
            章节列表
        """
        chapter_list_path = self.data_dir / "chapters" / file_id / "chapter_list.json"
        if not chapter_list_path.exists():
            return []

        with open(chapter_list_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def get_chapter(self, file_id: str, chapter_id: int) -> Optional[Chapter]:
        """获取章节详情

        Args:
            file_id: 文件ID
            chapter_id: 章节ID

        Returns:
            章节信息
        """
        chapter_path = self.data_dir / "chapters" / file_id / f"chapter_{chapter_id}.json"
        if not chapter_path.exists():
            return None

        with open(chapter_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return Chapter(**data)

    def save_characters(self, file_id: str, characters: List[Dict], last_analyzed_chapter: int = None):
        """保存人物数据

        Args:
            file_id: 文件ID
            characters: 人物列表
            last_analyzed_chapter: 最后分析到的章节号
        """
        char_dir = self.data_dir / "characters" / file_id
        char_dir.mkdir(parents=True, exist_ok=True)

        data = {"characters": characters}
        if last_analyzed_chapter is not None:
            data["last_analyzed_chapter"] = last_analyzed_chapter
        else:
            existing = self.get_characters_raw(file_id)
            data["last_analyzed_chapter"] = existing.get("last_analyzed_chapter", 0)

        atomic_json_write(char_dir / "characters.json", data)

    def get_characters(self, file_id: str) -> List[Dict]:
        """获取人物列表（兼容新旧格式）

        Args:
            file_id: 文件ID

        Returns:
            人物列表
        """
        data = self.get_characters_raw(file_id)
        return data.get("characters", [])

    def get_characters_raw(self, file_id: str) -> Dict:
        """获取原始人物数据（含元信息）"""
        char_path = self.data_dir / "characters" / file_id / "characters.json"
        if not char_path.exists():
            return {"characters": [], "last_analyzed_chapter": 0}

        with open(char_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return {"characters": data, "last_analyzed_chapter": 0}
        return data

    def get_last_analyzed_chapter(self, file_id: str) -> int:
        """获取最后分析到的章节号"""
        data = self.get_characters_raw(file_id)
        return data.get("last_analyzed_chapter", 0)

    def save_candidates(self, file_id: str, candidates: List[CandidateName]):
        """保存待定人物数据

        Args:
            file_id: 文件ID
            candidates: 待定人物列表
        """
        char_dir = self.data_dir / "characters" / file_id
        char_dir.mkdir(parents=True, exist_ok=True)

        atomic_json_write(char_dir / "candidates.json", [c.model_dump() for c in candidates])

    def get_candidates(self, file_id: str) -> List[CandidateName]:
        """获取待定人物列表

        Args:
            file_id: 文件ID

        Returns:
            待定人物列表
        """
        candidates_path = self.data_dir / "characters" / file_id / "candidates.json"
        if not candidates_path.exists():
            return []

        with open(candidates_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return [CandidateName(**c) for c in data]

    def get_chapter_audio_path(self, file_id: str, chapter_id: int) -> str:
        """获取章节合并音频路径

        Args:
            file_id: 文件ID
            chapter_id: 章节ID

        Returns:
            文件路径
        """
        audio_dir = self.data_dir / "audio" / file_id
        audio_dir.mkdir(parents=True, exist_ok=True)
        return str(audio_dir / f"chapter_{chapter_id}.wav")

    def save_novel_info(self, novel_info: NovelInfo):
        """保存小说信息

        Args:
            novel_info: 小说信息
        """
        info_path = self.data_dir / "uploads" / f"{novel_info.id}_info.json"
        atomic_json_write(info_path, novel_info.model_dump())

    def get_novel_info(self, file_id: str) -> Optional[NovelInfo]:
        """获取小说信息

        Args:
            file_id: 文件ID

        Returns:
            小说信息
        """
        info_path = self.data_dir / "uploads" / f"{file_id}_info.json"
        if not info_path.exists():
            return None

        with open(info_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return NovelInfo(**data)

    def list_novels(self) -> List[NovelInfo]:
        """列出所有小说

        Returns:
            小说信息列表
        """
        novels = []
        uploads_dir = self.data_dir / "uploads"

        for info_file in uploads_dir.glob("*_info.json"):
            try:
                with open(info_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    novels.append(NovelInfo(**data))
            except json.JSONDecodeError as e:
                print(f"[WARNING] 跳过损坏的小说信息文件 {info_file}: {e}")
            except Exception as e:
                print(f"[WARNING] 读取小说信息文件失败 {info_file}: {e}")

        return novels

    def file_exists(self, file_id: str) -> bool:
        """检查文件是否存在

        Args:
            file_id: 文件ID

        Returns:
            是否存在
        """
        upload_path = self.data_dir / "uploads" / f"{file_id}.txt"
        return upload_path.exists()

    def delete_novel(self, file_id: str):
        """删除小说数据

        Args:
            file_id: 文件ID
        """
        file_id = _sanitize_file_id(file_id)
        errors = []

        # 删除上传文件
        upload_path = self.data_dir / "uploads" / f"{file_id}.txt"
        if upload_path.exists():
            try:
                upload_path.unlink()
            except Exception as e:
                errors.append(f"删除上传文件失败: {e}")

        # 删除小说信息
        info_path = self.data_dir / "uploads" / f"{file_id}_info.json"
        if info_path.exists():
            try:
                info_path.unlink()
            except Exception as e:
                errors.append(f"删除小说信息失败: {e}")

        # 删除章节数据
        chapters_dir = self.data_dir / "chapters" / file_id
        if chapters_dir.exists():
            try:
                shutil.rmtree(chapters_dir)
            except Exception as e:
                errors.append(f"删除章节数据失败: {e}")

        # 删除人物数据
        chars_dir = self.data_dir / "characters" / file_id
        if chars_dir.exists():
            try:
                shutil.rmtree(chars_dir)
            except Exception as e:
                errors.append(f"删除人物数据失败: {e}")

        # 删除合成数据
        synthesis_dir = self.data_dir / "synthesis" / file_id
        if synthesis_dir.exists():
            try:
                shutil.rmtree(synthesis_dir)
            except Exception as e:
                errors.append(f"删除合成数据失败: {e}")

        # 删除音频数据（TTS 实际写入的是 data/audio/{file_id}/）
        audio_dir = self.data_dir / "audio" / file_id
        if audio_dir.exists():
            try:
                shutil.rmtree(audio_dir)
            except Exception as e:
                errors.append(f"删除音频数据失败: {e}")

        # 旧路径兼容清理
        audio_segments_dir = self.data_dir / "audio" / "segments" / file_id
        if audio_segments_dir.exists():
            try:
                shutil.rmtree(audio_segments_dir)
            except Exception as e:
                errors.append(f"删除旧音频段落失败: {e}")

        audio_chapters_dir = self.data_dir / "audio" / "chapters" / file_id
        if audio_chapters_dir.exists():
            try:
                shutil.rmtree(audio_chapters_dir)
            except Exception as e:
                errors.append(f"删除旧音频章节失败: {e}")

        if errors:
            print(f"[WARNING] 删除小说 {file_id} 时出现错误: {'; '.join(errors)}")


# 全局存储实例
store = FileStore()
