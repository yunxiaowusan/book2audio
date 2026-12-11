# -*- coding: utf-8 -*-
"""
小说管理序列化器
"""
from rest_framework import serializers

from .models import Novel, Chapter, Character, Voice


class NovelListSerializer(serializers.ModelSerializer):
    """小说列表序列化器（轻量级）"""
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    character_count = serializers.SerializerMethodField(help_text='人物数量')

    class Meta:
        model = Novel
        fields = ['id', 'title', 'author', 'file_size', 'chapter_count',
                  'status', 'status_display', 'progress', 'owner_name',
                  'character_count', 'create_datetime', 'update_datetime']
        read_only_fields = ['id', 'create_datetime', 'update_datetime']

    def get_character_count(self, obj):
        # 视图层已用 annotate 预先聚合，避免 N+1 查询
        count = getattr(obj, 'character_count', None)
        if count is not None:
            return count
        return obj.characters.count()


class NovelDetailSerializer(serializers.ModelSerializer):
    """小说详情序列化器"""
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    character_count = serializers.SerializerMethodField(help_text='人物数量')

    class Meta:
        model = Novel
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime', 'update_datetime']

    def get_character_count(self, obj):
        return obj.characters.count()


class ChapterSerializer(serializers.ModelSerializer):
    """章节序列化器"""
    novel_title = serializers.CharField(source='novel.title', read_only=True)
    synthesis_status_display = serializers.CharField(
        source='get_synthesis_status_display', read_only=True,
    )

    class Meta:
        model = Chapter
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime', 'update_datetime']


class ChapterListSerializer(serializers.ModelSerializer):
    """章节列表序列化器（不含内容，节省带宽）"""
    synthesis_status_display = serializers.CharField(
        source='get_synthesis_status_display', read_only=True,
    )

    class Meta:
        model = Chapter
        fields = ['id', 'novel', 'chapter_index', 'title', 'char_count',
                  'synthesis_status', 'synthesis_status_display',
                  'audio_duration', 'create_datetime']
        read_only_fields = ['id', 'create_datetime']


class CharacterSerializer(serializers.ModelSerializer):
    """人物角色序列化器"""
    novel_title = serializers.CharField(source='novel.title', read_only=True)
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)

    class Meta:
        model = Character
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime']


class VoiceSerializer(serializers.ModelSerializer):
    """音色序列化器"""
    voice_type_display = serializers.CharField(source='get_voice_type_display', read_only=True)
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')

    class Meta:
        model = Voice
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime']
