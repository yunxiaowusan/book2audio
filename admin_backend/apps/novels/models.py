# -*- coding: utf-8 -*-
"""
小说管理模型

与现有 FastAPI 服务共享数据，模型设计与原系统兼容。

包含：
- Novel: 小说
- Chapter: 章节
- Character: 人物角色
- Voice: 音色

这些模型用于管理后台对小说数据的查看和管理，
实际的 TTS 合成逻辑仍在 FastAPI 服务中处理。
"""
import uuid

from django.db import models


def _make_uuid() -> str:
    return uuid.uuid4().hex


class CoreModel(models.Model):
    """核心抽象模型（小说模块专用）"""
    id = models.CharField(
        max_length=32, primary_key=True, default=_make_uuid,
        verbose_name='ID', help_text='ID',
    )
    creator = models.ForeignKey(
        'users.User', related_query_name='novel_creator_query',
        null=True, blank=True, verbose_name='创建人', help_text='创建人',
        on_delete=models.SET_NULL, db_constraint=False,
    )
    update_datetime = models.DateTimeField(
        auto_now=True, null=True, blank=True, verbose_name='修改时间', help_text='修改时间',
    )
    create_datetime = models.DateTimeField(
        auto_now_add=True, null=True, blank=True, verbose_name='创建时间', help_text='创建时间',
    )

    class Meta:
        abstract = True


class Novel(CoreModel):
    """
    小说模型

    记录上传的小说基本信息和处理状态。
    """
    STATUS_CHOICES = (
        ('uploaded', '已上传'),
        ('analyzing', '分析中'),
        ('analyzed', '已分析'),
        ('structuring', '结构化中'),
        ('synthesizing', '合成中'),
        ('completed', '已完成'),
        ('failed', '处理失败'),
    )

    title = models.CharField(
        max_length=200, verbose_name='小说标题', help_text='小说标题',
    )
    author = models.CharField(
        max_length=100, null=True, blank=True,
        verbose_name='作者', help_text='作者',
    )
    description = models.TextField(
        null=True, blank=True, verbose_name='简介', help_text='简介',
    )
    file_path = models.CharField(
        max_length=500, verbose_name='文件路径', help_text='文件路径',
    )
    file_size = models.BigIntegerField(
        default=0, verbose_name='文件大小（字节）', help_text='文件大小（字节）',
    )
    chapter_count = models.IntegerField(
        default=0, verbose_name='章节数', help_text='章节数',
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='uploaded',
        verbose_name='处理状态', help_text='处理状态',
    )
    progress = models.IntegerField(
        default=0, verbose_name='处理进度（0-100）', help_text='处理进度（0-100）',
    )
    owner = models.ForeignKey(
        'users.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='novels', verbose_name='所有者', help_text='所有者',
        db_constraint=False,
    )
    extra_data = models.JSONField(
        default=dict, blank=True, verbose_name='扩展数据', help_text='扩展数据',
    )

    class Meta:
        db_table = 'novels_novel'
        verbose_name = '小说表'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return self.title


class Chapter(CoreModel):
    """
    章节模型

    记录小说的章节信息和处理状态。
    """
    SYNTHESIS_STATUS_CHOICES = (
        ('pending', '待处理'),
        ('structuring', '结构化中'),
        ('structured', '已结构化'),
        ('synthesizing', '合成中'),
        ('completed', '已完成'),
        ('failed', '失败'),
    )

    novel = models.ForeignKey(
        Novel, on_delete=models.CASCADE, related_name='chapters',
        verbose_name='所属小说', help_text='所属小说', db_constraint=False,
    )
    chapter_index = models.IntegerField(
        verbose_name='章节序号', help_text='章节序号',
    )
    title = models.CharField(
        max_length=200, verbose_name='章节标题', help_text='章节标题',
    )
    content = models.TextField(
        verbose_name='章节内容', help_text='章节内容',
    )
    char_count = models.IntegerField(
        default=0, verbose_name='字符数', help_text='字符数',
    )
    synthesis_status = models.CharField(
        max_length=20, choices=SYNTHESIS_STATUS_CHOICES, default='pending',
        verbose_name='合成状态', help_text='合成状态',
    )
    audio_path = models.CharField(
        max_length=500, null=True, blank=True,
        verbose_name='音频文件路径', help_text='音频文件路径',
    )
    audio_duration = models.FloatField(
        null=True, blank=True, verbose_name='音频时长（秒）', help_text='音频时长（秒）',
    )

    class Meta:
        db_table = 'novels_chapter'
        verbose_name = '章节表'
        verbose_name_plural = verbose_name
        ordering = ('novel', 'chapter_index')
        unique_together = [('novel', 'chapter_index')]

    def __str__(self):
        return f'{self.novel.title} - {self.title}'


class Character(CoreModel):
    """
    人物角色模型

    记录 LLM 分析出的小说人物及其音色分配。
    """
    GENDER_CHOICES = (
        (0, '女'),
        (1, '男'),
        (2, '未知'),
    )
    ROLE_TYPE_CHOICES = (
        ('narrator', '旁白'),
        ('character', '角色'),
    )

    novel = models.ForeignKey(
        Novel, on_delete=models.CASCADE, related_name='characters',
        verbose_name='所属小说', help_text='所属小说', db_constraint=False,
    )
    name = models.CharField(
        max_length=100, verbose_name='角色名称', help_text='角色名称',
    )
    description = models.TextField(
        null=True, blank=True, verbose_name='角色描述', help_text='角色描述',
    )
    gender = models.SmallIntegerField(
        choices=GENDER_CHOICES, default=2,
        verbose_name='性别', help_text='性别',
    )
    role_type = models.CharField(
        max_length=20, choices=ROLE_TYPE_CHOICES, default='character',
        verbose_name='角色类型', help_text='角色类型',
    )
    # 音色分配
    primary_voice_id = models.CharField(
        max_length=100, null=True, blank=True,
        verbose_name='首选音色ID', help_text='首选音色ID',
    )
    alternative_voice_id = models.CharField(
        max_length=100, null=True, blank=True,
        verbose_name='备选音色ID', help_text='备选音色ID',
    )
    custom_voice_id = models.CharField(
        max_length=100, null=True, blank=True,
        verbose_name='自定义音色ID', help_text='自定义音色ID',
    )
    # LLM 分析附加字段
    other_names = models.JSONField(
        default=list, blank=True,
        verbose_name='别名列表', help_text='角色的其他名字（小名、化名、称号等）',
    )
    age_group = models.CharField(
        max_length=20, null=True, blank=True, default='unknown',
        verbose_name='年龄段', help_text='年龄段: child/young/middle/elderly/unknown',
    )
    voice_prompt = models.TextField(
        null=True, blank=True,
        verbose_name='音色描述', help_text='当音色ID为need_create时的理想音色描述',
    )

    class Meta:
        db_table = 'novels_character'
        verbose_name = '人物角色表'
        verbose_name_plural = verbose_name
        ordering = ('novel', 'name')
        unique_together = [('novel', 'name')]

    def __str__(self):
        return f'{self.novel.title} - {self.name}'


class Voice(CoreModel):
    """
    音色模型

    记录可用的音色信息，包括系统预设音色和用户自定义克隆音色。
    """
    VOICE_TYPE_CHOICES = (
        ('system', '系统预设'),
        ('clone', '克隆音色'),
        ('custom', '自定义生成'),
    )

    voice_id = models.CharField(
        max_length=100, unique=True, db_index=True,
        verbose_name='音色ID', help_text='音色ID',
    )
    name = models.CharField(
        max_length=100, verbose_name='音色名称', help_text='音色名称',
    )
    voice_type = models.CharField(
        max_length=20, choices=VOICE_TYPE_CHOICES, default='system',
        verbose_name='音色类型', help_text='音色类型',
    )
    gender = models.SmallIntegerField(
        choices=((0, '女'), (1, '男'), (2, '未知')), default=2,
        verbose_name='性别', help_text='性别',
    )
    description = models.TextField(
        null=True, blank=True, verbose_name='音色描述', help_text='音色描述',
    )
    audio_path = models.CharField(
        max_length=500, null=True, blank=True,
        verbose_name='参考音频路径', help_text='参考音频路径',
    )
    tags = models.JSONField(
        default=list, blank=True, verbose_name='标签', help_text='标签',
    )
    is_available = models.BooleanField(
        default=True, verbose_name='是否可用', help_text='是否可用',
    )
    owner = models.ForeignKey(
        'users.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='voices', verbose_name='所有者', help_text='所有者',
        db_constraint=False,
    )

    class Meta:
        db_table = 'novels_voice'
        verbose_name = '音色表'
        verbose_name_plural = verbose_name
        ordering = ('voice_type', 'name')

    def __str__(self):
        return f'{self.name} ({self.get_voice_type_display()})'
