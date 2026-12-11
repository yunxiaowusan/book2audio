# -*- coding: utf-8 -*-
"""
用户管理序列化器
"""
from rest_framework import serializers

from .models import User, SocialAuth, VerifyCode, RealNameVerification


class UserSerializer(serializers.ModelSerializer):
    """用户序列化器"""
    social_auth_count = serializers.SerializerMethodField(help_text='绑定社交账号数')

    class Meta:
        model = User
        fields = ['id', 'username', 'nickname', 'mobile', 'email', 'avatar',
                  'gender', 'identity', 'balance', 'is_active', 'is_delete',
                  'social_auth_count', 'date_joined', 'last_login']
        read_only_fields = ['id', 'date_joined', 'last_login']

    def get_social_auth_count(self, obj):
        return obj.social_auths.count()


class UserCreateUpdateSerializer(serializers.ModelSerializer):
    """用户创建/更新序列化器

    username 在创建时必填，更新（PATCH/PUT）时可省略。
    """
    username = serializers.CharField(
        max_length=50, required=False, help_text='用户账号',
    )

    class Meta:
        model = User
        fields = ['id', 'username', 'nickname', 'mobile', 'email', 'avatar',
                  'gender', 'identity', 'balance', 'is_active']
        read_only_fields = ['id']

    def validate(self, attrs):
        # 创建时用户名必填，更新时允许缺省
        if self.instance is None and not attrs.get('username'):
            raise serializers.ValidationError({'username': '用户名不能为空'})
        return attrs


class SocialAuthSerializer(serializers.ModelSerializer):
    """社交账号绑定序列化器"""
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = SocialAuth
        fields = '__all__'


class VerifyCodeSerializer(serializers.ModelSerializer):
    """验证码序列化器"""
    class Meta:
        model = VerifyCode
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime']


class RealNameVerificationSerializer(serializers.ModelSerializer):
    """实名认证序列化器"""
    username = serializers.CharField(source='user.username', read_only=True)
    reviewer_name = serializers.CharField(
        source='reviewer.username', read_only=True, default='',
    )

    class Meta:
        model = RealNameVerification
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime', 'reviewer', 'reviewed_at']


class RealNameVerificationReviewSerializer(serializers.Serializer):
    """实名认证审核序列化器"""
    status = serializers.ChoiceField(
        choices=[(1, '通过'), (2, '拒绝')], help_text='审核结果',
    )
    reject_reason = serializers.CharField(
        required=False, allow_blank=True, max_length=255, help_text='拒绝原因',
    )

    def validate(self, attrs):
        if attrs['status'] == 2 and not attrs.get('reject_reason'):
            raise serializers.ValidationError({'reject_reason': '拒绝时必须填写拒绝原因'})
        return attrs
