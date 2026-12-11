# -*- coding: utf-8 -*-
"""
自定义权限控制

- IsSuperUser: 仅超级管理员可访问
- IsAdminUser: 管理员（超级管理员或 staff）可访问
- CustomPermission: 基于角色的接口权限控制
"""
import re

from rest_framework.permissions import BasePermission


class IsSuperUser(BasePermission):
    """仅允许超级管理员访问"""

    def has_permission(self, request, view):
        return request.user and request.user.is_superuser


class IsAdminUser(BasePermission):
    """允许管理员（超级管理员或 staff 用户）访问"""

    def has_permission(self, request, view):
        return request.user and request.user.is_staff


def _match_api_pattern(request_api: str, valid_api: str) -> bool:
    """
    验证请求接口是否匹配权限接口模式

    将接口模式中的 {id} 替换为正则通配符后进行匹配。

    Args:
        request_api: 当前请求的接口地址
        valid_api: 权限中配置的接口模式

    Returns:
        是否匹配
    """
    if valid_api is None:
        return False
    pattern = valid_api.replace('{id}', '.*?')
    return bool(re.match(pattern, request_api, re.IGNORECASE))


class CustomPermission(BasePermission):
    """
    基于角色的接口权限控制

    超级管理员拥有所有权限。
    普通管理员通过角色关联的菜单按钮（MenuButton）进行接口级权限校验。
    """

    def has_permission(self, request, view):
        # 超级管理员直接放行
        if request.user.is_superuser:
            return True

        # 检查用户是否有关联角色
        if not hasattr(request.user, 'role'):
            return False

        api = request.path
        method = request.method
        method_list = ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'PATCH']

        try:
            method_index = method_list.index(method)
        except ValueError:
            return False

        # 获取用户所有角色关联的接口权限
        try:
            user_api_list = list(request.user.role.values(
                'permission__api', 'permission__method'
            ))
        except Exception:
            # 角色未关联可用的接口权限数据时，按无权限处理
            return False

        for item in user_api_list:
            if (_match_api_pattern(api, item.get('permission__api'))
                    and method_index == item.get('permission__method')):
                return True

        return False
