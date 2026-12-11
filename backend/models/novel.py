"""小说相关数据库模型

与 Django novels 模块的表结构保持一致，实现数据共享。
数据按用户隔离，通过 owner 字段关联用户。
"""
import datetime
import json
import os
import uuid

from sqlalchemy import (
    Column, String, Boolean, DateTime, Float, Text, Integer,
    ForeignKey, create_engine, Index
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from ..auth.models import Base, _engine, SessionLocal, _generate_uuid, _utcnow, get_db


class Novel(Base):
    """小说表

    与 Django novels_novel 表结构保持一致。
    通过 owner_id 关联用户，实现数据隔离。
    """
    __tablename__ = "novels_novel"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    title = Column(String(200), nullable=False)
    author = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False, default=0)
    chapter_count = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="uploaded")  # uploaded/analyzing/analyzed/structuring/synthesizing/completed/failed
    progress = Column(Integer, nullable=False, default=0)

    # 旁白音色 ID（用户上传小说时选定，章节合成时所有 narration 段使用）
    # 默认 audiobook_male_1，但运行时通过 init_db 迁移兜底
    narration_voice_id = Column(String(100), nullable=True, default="audiobook_male_1")

    # 关联用户（数据隔离的关键字段）
    owner_id = Column(String(32), ForeignKey("users_user.id", ondelete="SET NULL"), nullable=True, index=True)

    # 扩展数据（JSON格式）
    extra_data = Column(Text, nullable=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    # 关系
    owner = relationship("User", backref="novels")
    chapters = relationship("Chapter", back_populates="novel", cascade="all, delete-orphan")
    characters = relationship("Character", back_populates="novel", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        """转换为可序列化的字典"""
        return {
            "id": self.id,
            "title": self.title,
            "author": self.author,
            "description": self.description,
            "file_path": self.file_path,
            "file_size": self.file_size,
            "chapter_count": self.chapter_count,
            "status": self.status,
            "progress": self.progress,
            "narration_voice_id": self.narration_voice_id or "audiobook_male_1",
            "owner_id": self.owner_id,
            "extra_data": json.loads(self.extra_data) if self.extra_data else {},
            "create_datetime": self.create_datetime.isoformat() if self.create_datetime else None,
            "update_datetime": self.update_datetime.isoformat() if self.update_datetime else None,
        }


class Chapter(Base):
    """章节表

    与 Django novels_chapter 表结构保持一致。
    """
    __tablename__ = "novels_chapter"
    __table_args__ = (
        Index("ix_chapter_novel_index", "novel_id", "chapter_index", unique=True),
    )

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    novel_id = Column(String(32), ForeignKey("novels_novel.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_index = Column(Integer, nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text, nullable=False)
    char_count = Column(Integer, nullable=False, default=0)
    synthesis_status = Column(String(20), nullable=False, default="pending")  # pending/structuring/structured/synthesizing/completed/failed
    audio_path = Column(String(500), nullable=True)
    audio_duration = Column(Float, nullable=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    # 关系
    novel = relationship("Novel", back_populates="chapters")

    def to_dict(self) -> dict:
        """转换为可序列化的字典"""
        return {
            "id": self.id,
            "novel_id": self.novel_id,
            "chapter_index": self.chapter_index,
            "title": self.title,
            "content": self.content,
            "char_count": self.char_count,
            "synthesis_status": self.synthesis_status,
            "audio_path": self.audio_path,
            "audio_duration": self.audio_duration,
            "create_datetime": self.create_datetime.isoformat() if self.create_datetime else None,
            "update_datetime": self.update_datetime.isoformat() if self.update_datetime else None,
        }


class Character(Base):
    """人物角色表

    与 Django novels_character 表结构保持一致。
    """
    __tablename__ = "novels_character"
    __table_args__ = (
        Index("ix_character_novel_name", "novel_id", "name", unique=True),
    )

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    novel_id = Column(String(32), ForeignKey("novels_novel.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    gender = Column(Integer, nullable=True, default=2)  # 0=女, 1=男, 2=未知
    role_type = Column(String(20), nullable=False, default="character")  # narrator/character

    # 音色分配
    primary_voice_id = Column(String(100), nullable=True)
    alternative_voice_id = Column(String(100), nullable=True)
    custom_voice_id = Column(String(100), nullable=True)

    # LLM 分析附加字段
    other_names = Column(Text, nullable=True)  # JSON 数组字符串
    age_group = Column(String(20), nullable=True, default='unknown')
    voice_prompt = Column(Text, nullable=True)

    # CoreModel 字段
    creator_id = Column(String(32), nullable=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    # 关系
    novel = relationship("Novel", back_populates="characters")

    def to_dict(self) -> dict:
        """转换为可序列化的字典"""
        import json as _json
        return {
            "id": self.id,
            "novel_id": self.novel_id,
            "name": self.name,
            "description": self.description,
            "gender": self.gender,
            "role_type": self.role_type,
            "primary_voice_id": self.primary_voice_id,
            "alternative_voice_id": self.alternative_voice_id,
            "custom_voice_id": self.custom_voice_id,
            "other_names": _json.loads(self.other_names) if self.other_names else [],
            "age_group": self.age_group or "unknown",
            "voice_prompt": self.voice_prompt or "",
            "create_datetime": self.create_datetime.isoformat() if self.create_datetime else None,
            "update_datetime": self.update_datetime.isoformat() if self.update_datetime else None,
        }


class Voice(Base):
    """音色表

    与 Django novels_voice 表结构保持一致。
    通过 owner_id 关联用户，实现数据隔离。
    """
    __tablename__ = "novels_voice"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    voice_id = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    voice_type = Column(String(20), nullable=False, default="system")  # system/clone/custom
    gender = Column(Integer, nullable=True, default=2)  # 0=女, 1=男, 2=未知
    description = Column(Text, nullable=True)
    audio_path = Column(String(500), nullable=True)
    tags = Column(Text, nullable=True)  # JSON格式
    is_available = Column(Boolean, nullable=False, default=True)

    # 关联用户（数据隔离的关键字段）
    owner_id = Column(String(32), ForeignKey("users_user.id", ondelete="SET NULL"), nullable=True, index=True)

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    # 关系
    owner = relationship("User", backref="voices")

    def to_dict(self) -> dict:
        """转换为可序列化的字典"""
        return {
            "id": self.id,
            "voice_id": self.voice_id,
            "name": self.name,
            "voice_type": self.voice_type,
            "gender": self.gender,
            "description": self.description,
            "audio_path": self.audio_path,
            "tags": json.loads(self.tags) if self.tags else [],
            "is_available": self.is_available,
            "owner_id": self.owner_id,
            "create_datetime": self.create_datetime.isoformat() if self.create_datetime else None,
            "update_datetime": self.update_datetime.isoformat() if self.update_datetime else None,
        }


class SynthesisData(Base):
    """合成数据表

    存储章节的结构化数据（JSON格式）。
    """
    __tablename__ = "novels_synthesis_data"

    id = Column(String(32), primary_key=True, default=_generate_uuid)
    novel_id = Column(String(32), ForeignKey("novels_novel.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id = Column(String(32), ForeignKey("novels_chapter.id", ondelete="CASCADE"), nullable=False, index=True)
    segments = Column(Text, nullable=False)  # JSON格式的段落数据

    create_datetime = Column(DateTime, nullable=False, default=_utcnow)
    update_datetime = Column(DateTime, nullable=False, default=_utcnow, onupdate=_utcnow)

    def to_dict(self) -> dict:
        """转换为可序列化的字典"""
        return {
            "id": self.id,
            "novel_id": self.novel_id,
            "chapter_id": self.chapter_id,
            "segments": json.loads(self.segments) if self.segments else [],
            "create_datetime": self.create_datetime.isoformat() if self.create_datetime else None,
            "update_datetime": self.update_datetime.isoformat() if self.update_datetime else None,
        }


def init_novel_db():
    """初始化小说相关数据库表 + 轻量迁移

    create_all 只建新表，不修改已存在的表结构。
    这里手动补 narration_voice_id 列（如果不存在）。
    """
    from ..auth.models import Base
    Base.metadata.create_all(_engine)
    _migrate_add_narration_voice_id()


def _migrate_add_narration_voice_id():
    """轻量迁移：给 novels_novel 表加 narration_voice_id 列（如果不存在）"""
    from sqlalchemy import inspect, text
    from ..auth.models import _engine
    inspector = inspect(_engine)
    if "novels_novel" not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns("novels_novel")}
    if "narration_voice_id" in cols:
        return

    dialect = _engine.dialect.name
    with _engine.begin() as conn:
        if dialect == "sqlite":
            # SQLite ALTER TABLE 不支持 DEFAULT NOT NULL 一次性建好
            # 拆成两步：加列（可空），回填 NULL，再修改为 NOT NULL
            conn.execute(text(
                "ALTER TABLE novels_novel ADD COLUMN narration_voice_id VARCHAR(100)"
            ))
            conn.execute(text(
                "UPDATE novels_novel SET narration_voice_id = 'audiobook_male_1' "
                "WHERE narration_voice_id IS NULL"
            ))
        elif dialect == "mysql":
            conn.execute(text(
                "ALTER TABLE novels_novel ADD COLUMN narration_voice_id VARCHAR(100) "
                "DEFAULT 'audiobook_male_1'"
            ))
        else:
            # 通用
            conn.execute(text(
                "ALTER TABLE novels_novel ADD COLUMN narration_voice_id VARCHAR(100)"
            ))
    print(f"[MIGRATE] novels_novel.narration_voice_id 列已添加 (dialect={dialect})")
