"""数据库模型模块"""
from .novel import Novel, Chapter, Character, Voice, SynthesisData, init_novel_db

__all__ = ['Novel', 'Chapter', 'Character', 'Voice', 'SynthesisData', 'init_novel_db']
