"""小说章节解析器"""
import re
from typing import List
from ..models.schemas import Chapter
from ..config import config


def parse_novel(file_path: str, chapter_pattern: str = None) -> List[Chapter]:
    """解析小说文件，分割章节

    Args:
        file_path: 小说文件路径
        chapter_pattern: 章节识别正则表达式，默认使用配置中的模式

    Returns:
        章节列表
    """
    pattern = chapter_pattern or config.chapter_pattern
    chapter_regex = re.compile(pattern)

    with open(file_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    chapters = []
    current_chapter = None
    chapter_id = 0

    for line_num, line in enumerate(lines):
        line_stripped = line.strip()

        # 检测章节标题（使用match确保从行首匹配，避免误报）
        if chapter_regex.match(line_stripped):
            # 保存前一章
            if current_chapter is not None:
                current_chapter["end_line"] = line_num - 1
                current_chapter["text"] = "".join(
                    lines[current_chapter["start_line"]:line_num]
                )
                chapters.append(Chapter(**current_chapter))

            # 开始新章节
            chapter_id += 1
            current_chapter = {
                "id": chapter_id,
                "title": line_stripped,
                "start_line": line_num,
                "end_line": None,
                "text": ""
            }

    # 保存最后一章
    if current_chapter is not None:
        current_chapter["end_line"] = len(lines) - 1
        current_chapter["text"] = "".join(
            lines[current_chapter["start_line"]:]
        )
        chapters.append(Chapter(**current_chapter))

    return chapters


def get_chapter_text(file_path: str, chapter_id: int, chapter_pattern: str = None) -> str:
    """获取指定章节的文本内容

    Args:
        file_path: 小说文件路径
        chapter_id: 章节ID
        chapter_pattern: 章节识别正则表达式

    Returns:
        章节文本内容
    """
    chapters = parse_novel(file_path, chapter_pattern)
    for chapter in chapters:
        if chapter.id == chapter_id:
            return chapter.text
    return ""


def get_chapter_list(file_path: str, chapter_pattern: str = None) -> List[dict]:
    """获取章节列表（仅标题和ID）

    Args:
        file_path: 小说文件路径
        chapter_pattern: 章节识别正则表达式

    Returns:
        章节列表 [{"id": int, "title": str}]
    """
    chapters = parse_novel(file_path, chapter_pattern)
    return [{"id": c.id, "title": c.title} for c in chapters]
