# -*- coding: utf-8 -*-
"""
音色管理模型

代理模型，直接引用 novels 模块中的 Voice，避免重复定义导致的迁移冲突。
"""
from apps.novels.models import Voice as NovelVoice


class Voice(NovelVoice):
    """音色代理模型 - 用于 admin 后台管理"""

    class Meta:
        proxy = True
        verbose_name = '音色管理'
        verbose_name_plural = verbose_name
