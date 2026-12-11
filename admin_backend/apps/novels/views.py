# -*- coding: utf-8 -*-
"""
小说管理视图

提供以下功能：
- 小说列表/详情/删除
- 章节列表/详情
- 人物角色管理
- 音色管理
"""
import os

from django.conf import settings
from django.db.models import Count
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import Novel, Chapter, Character, Voice
from .serializers import (
    NovelListSerializer, NovelDetailSerializer,
    ChapterSerializer, ChapterListSerializer,
    CharacterSerializer,
    VoiceSerializer,
)
from utils.permissions import CustomPermission


class NovelViewSet(viewsets.ModelViewSet):
    """
    小说管理

    list: 小说列表（支持搜索、筛选、排序）
    create: 创建小说记录
    retrieve: 小说详情
    update: 更新小说
    destroy: 删除小说（同时清理关联数据）
    """
    queryset = Novel.objects.select_related('owner').annotate(
        character_count=Count('characters', distinct=True),
    ).all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['title', 'author', 'owner__username']
    filterset_fields = ['status', 'owner']
    ordering_fields = ['create_datetime', 'title', 'chapter_count', 'progress']
    ordering = ['-create_datetime']
    permission_classes = [IsAuthenticated, CustomPermission]

    def get_serializer_class(self):
        if self.action == 'list':
            return NovelListSerializer
        return NovelDetailSerializer

    def destroy(self, request, *args, **kwargs):
        """删除小说及关联的章节、人物、音频文件"""
        novel = self.get_object()

        # 清理音频文件目录
        audio_dir = os.path.join(settings.MEDIA_ROOT, 'audio', str(novel.id))
        if os.path.exists(audio_dir):
            import shutil
            shutil.rmtree(audio_dir, ignore_errors=True)

        # 关联数据会通过 CASCADE 自动删除
        novel.delete()
        return Response({'code': 2000, 'msg': '删除成功', 'data': None})

    @action(detail=True, methods=['get'], url_path='chapters')
    def chapters(self, request, pk=None):
        """获取指定小说的章节列表"""
        novel = self.get_object()
        chapters = Chapter.objects.filter(novel=novel).order_by('chapter_index')
        serializer = ChapterListSerializer(chapters, many=True)
        return Response({'code': 2000, 'msg': 'success', 'data': serializer.data})

    @action(detail=True, methods=['get'], url_path='characters')
    def characters(self, request, pk=None):
        """获取指定小说的人物角色列表"""
        novel = self.get_object()
        characters = Character.objects.filter(novel=novel)
        serializer = CharacterSerializer(characters, many=True)
        return Response({'code': 2000, 'msg': 'success', 'data': serializer.data})

    @action(detail=True, methods=['get'], url_path='statistics')
    def statistics(self, request, pk=None):
        """获取指定小说的统计信息"""
        novel = self.get_object()
        chapters = Chapter.objects.filter(novel=novel)

        total_chars = sum(ch.char_count for ch in chapters)
        completed_chapters = chapters.filter(synthesis_status='completed').count()
        total_duration = sum(
            ch.audio_duration for ch in chapters if ch.audio_duration
        )

        return Response({
            'code': 2000,
            'msg': 'success',
            'data': {
                'total_chapters': chapters.count(),
                'completed_chapters': completed_chapters,
                'total_chars': total_chars,
                'total_duration': round(total_duration, 2),
                'progress': novel.progress,
                'status': novel.status,
            },
        })


class ChapterViewSet(viewsets.ModelViewSet):
    """
    章节管理

    list: 章节列表
    retrieve: 章节详情（含内容）
    """
    queryset = Chapter.objects.select_related('novel').all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['title', 'novel__title']
    filterset_fields = ['novel', 'synthesis_status']
    ordering_fields = ['chapter_index', 'char_count', 'create_datetime']
    ordering = ['novel', 'chapter_index']

    def get_serializer_class(self):
        if self.action == 'list':
            return ChapterListSerializer
        return ChapterSerializer


class CharacterViewSet(viewsets.ModelViewSet):
    """
    人物角色管理

    list: 角色列表
    retrieve: 角色详情
    update: 更新角色（如修改音色分配）
    """
    queryset = Character.objects.select_related('novel').all()
    serializer_class = CharacterSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['name', 'novel__title']
    filterset_fields = ['novel', 'gender', 'role_type']
    ordering_fields = ['name', 'create_datetime']
    ordering = ['novel', 'name']


class VoiceViewSet(viewsets.ModelViewSet):
    """
    音色管理

    list: 音色列表
    retrieve: 音色详情
    """
    queryset = Voice.objects.select_related('owner').all()
    serializer_class = VoiceSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['name', 'voice_id', 'description']
    filterset_fields = ['voice_type', 'gender', 'is_available', 'owner']
    ordering_fields = ['name', 'create_datetime']
    ordering = ['voice_type', 'name']
