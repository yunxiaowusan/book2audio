"""数据模型定义"""
from pydantic import BaseModel
from typing import Optional, List


class Chapter(BaseModel):
    """章节模型"""
    id: int
    title: str
    start_line: int
    end_line: int
    text: str


class CandidateName(BaseModel):
    """候选人物名"""
    name: str
    chapters: List[int] = []  # 前三次出现的章节ID
    count: int = 0


class NovelInfo(BaseModel):
    """小说信息"""
    id: str
    title: str
    total_chapters: int
    file_size: int
    status: str = "uploaded"  # uploaded/analyzing/analyzed/synthesizing


class TaskStatus(BaseModel):
    """任务状态"""
    task_id: str
    task_type: str  # analyze/synthesize
    status: str  # pending/running/completed/failed
    progress: float = 0.0  # 0-100
    current_step: str = ""
    total_steps: int = 0
    current_step_num: int = 0
    error: Optional[str] = None


class AnalysisRequest(BaseModel):
    """分析请求"""
    start_chapter: int = 1
    chapter_count: int = 20
    rule_id: Optional[str] = None
    custom_pattern: Optional[str] = None
