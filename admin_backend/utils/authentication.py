# -*- coding: utf-8 -*-
"""
自定义 JWT 认证后端

SimpleJWT 默认使用 AUTH_USER_MODEL (users.User) 解析 token，
但管理员模型是 system.AdminUser。此模块提供自定义认证类，
将 JWT token 中的 user_id 解析为 AdminUser。
"""
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken


class AdminJWTAuthentication(JWTAuthentication):
    """管理员 JWT 认证

    从 JWT token 的 user_id 查找 AdminUser，而非 users.User。
    """

    def get_user(self, validated_token):
        """根据 token 中的 user_id 获取 AdminUser"""
        from apps.system.models import AdminUser

        user_id = validated_token.get('user_id')
        if user_id is None:
            raise InvalidToken('Token 中缺少 user_id')

        try:
            user = AdminUser.objects.get(id=user_id)
        except AdminUser.DoesNotExist:
            raise AuthenticationFailed('用户不存在或已被删除')

        if not user.is_active:
            raise AuthenticationFailed('用户已被禁用')

        return user
