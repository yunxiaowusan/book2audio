# -*- coding: utf-8 -*-
"""
音色管理序列化器
"""
from rest_framework import serializers

from .models import Voice


class VoiceListSerializer(serializers.ModelSerializer):
    """音色列表序列化器"""
    voice_type_display = serializers.CharField(source='get_voice_type_display', read_only=True)
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')

    class Meta:
        model = Voice
        fields = ['id', 'voice_id', 'name', 'voice_type', 'voice_type_display',
                  'gender', 'gender_display', 'description', 'tags',
                  'audio_path', 'is_available', 'owner_name', 'create_datetime']
        read_only_fields = ['id', 'create_datetime']


class VoiceDetailSerializer(serializers.ModelSerializer):
    """音色详情序列化器"""
    voice_type_display = serializers.CharField(source='get_voice_type_display', read_only=True)
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')

    class Meta:
        model = Voice
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime']


class VoiceCreateUpdateSerializer(serializers.ModelSerializer):
    """音色创建/更新序列化器"""
    class Meta:
        model = Voice
        fields = ['id', 'voice_id', 'name', 'voice_type', 'gender',
                  'description', 'audio_path', 'tags', 'is_available', 'owner']
        read_only_fields = ['id']
