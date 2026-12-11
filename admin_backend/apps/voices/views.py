# -*- coding: utf-8 -*-
"""
音色管理视图

提供以下功能：
- 音色列表/详情/编辑
- 音色状态管理（启用/禁用）
- 音色预览（代理到 FastAPI 后端）
- 按类型、性别、标签筛选
"""
import json
from pathlib import Path

import httpx
from django.http import FileResponse, HttpResponse
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import Voice
from .serializers import (
    VoiceListSerializer, VoiceDetailSerializer, VoiceCreateUpdateSerializer,
)
from utils.permissions import CustomPermission


# 默认试听文案（前端未传 text 时使用）
DEFAULT_PREVIEW_TEXT = '你好，这是一段音色试听。'


def _get_internal_key():
    """获取内部 API 密钥"""
    from django.conf import settings
    keys = getattr(settings, 'INTERNAL_API_KEYS', [])
    return keys[0] if keys else ''


def _get_fastapi_base_url():
    """获取 FastAPI 后端地址"""
    config_path = Path(__file__).parent.parent.parent.parent / 'config.json'
    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                port = config.get('server', {}).get('api_port', 8001)
                return f'http://localhost:{port}'
        except (json.JSONDecodeError, IOError):
            pass
    return 'http://localhost:8001'


class VoiceViewSet(viewsets.ModelViewSet):
    """
    音色管理

    list: 音色列表（支持搜索、筛选、排序）
    create: 创建音色
    retrieve: 音色详情
    update: 更新音色
    destroy: 删除音色
    toggle_status: 切换音色启用/禁用状态
    preview: 音色预览
    by_type: 按类型分组统计
    """
    queryset = Voice.objects.select_related('owner').all()
    lookup_field = 'voice_id'
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['name', 'voice_id', 'description']
    filterset_fields = ['voice_type', 'gender', 'is_available', 'owner']
    ordering_fields = ['name', 'create_datetime', 'voice_type']
    ordering = ['voice_type', 'name']
    permission_classes = [IsAuthenticated, CustomPermission]

    def get_serializer_class(self):
        if self.action == 'list':
            return VoiceListSerializer
        if self.action in ('create', 'update', 'partial_update'):
            return VoiceCreateUpdateSerializer
        return VoiceDetailSerializer

    @action(detail=True, methods=['post'], url_path='toggle_status')
    def toggle_status(self, request, pk=None):
        """切换音色启用/禁用状态"""
        voice = self.get_object()
        voice.is_available = not voice.is_available
        voice.save(update_fields=['is_available'])
        return Response({
            'code': 2000,
            'msg': f'音色已{"启用" if voice.is_available else "禁用"}',
            'data': {'is_available': voice.is_available},
        })

    @action(detail=False, methods=['get'], url_path='statistics')
    def statistics(self, request):
        """音色统计信息（按类型、性别分组）"""
        from django.db.models import Count

        type_stats = (
            Voice.objects.values('voice_type')
            .annotate(count=Count('id'))
            .order_by('voice_type')
        )
        gender_stats = (
            Voice.objects.values('gender')
            .annotate(count=Count('id'))
            .order_by('gender')
        )

        return Response({
            'code': 2000,
            'msg': 'success',
            'data': {
                'total': Voice.objects.count(),
                'available': Voice.objects.filter(is_available=True).count(),
                'by_type': list(type_stats),
                'by_gender': list(gender_stats),
            },
        })

    @action(detail=True, methods=['post'], url_path='preview')
    def preview(self, request, voice_id=None):
        """音色预览（代理到 FastAPI 后端获取音频）"""
        voice = self.get_object()
        voice_id = voice.voice_id

        # 调用 FastAPI 后端的预览接口
        fastapi_url = _get_fastapi_base_url()
        internal_key = _get_internal_key()

        try:
            # 未指定试听文案时使用默认文案，避免直接报错
            text = (request.data.get('text') or '').strip()
            if not text:
                text = DEFAULT_PREVIEW_TEXT
            payload = {'text': text}

            resp = httpx.post(
                f'{fastapi_url}/api/voices/{voice_id}/preview',
                json=payload,
                headers={
                    'Content-Type': 'application/json',
                    'X-Internal-Key': internal_key,
                },
                timeout=30.0,
            )

            if resp.status_code == 200:
                # 返回音频文件
                import tempfile, os
                fd, tmp_path = tempfile.mkstemp(suffix='.wav')
                os.close(fd)
                with open(tmp_path, 'wb') as f:
                    f.write(resp.content)

                response = FileResponse(open(tmp_path, 'rb'), content_type='audio/wav')
                response['Content-Disposition'] = f'inline; filename="{voice_id}.wav"'
                # 清理临时文件（在响应发送后）
                import threading
                threading.Timer(5.0, os.unlink, args=[tmp_path]).start()
                return response
            else:
                return Response(
                    {'code': 4000, 'msg': f'预览失败: {resp.text}', 'data': None},
                    status=200,
                )
        except Exception as e:
            return Response(
                {'code': 5000, 'msg': f'预览请求失败: {str(e)}', 'data': None},
                status=200,
            )
