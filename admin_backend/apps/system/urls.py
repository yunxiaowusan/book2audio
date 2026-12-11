# -*- coding: utf-8 -*-
"""
系统管理路由
"""
from django.urls import path, re_path
from rest_framework import routers

from .views import (
    LoginViewSet,
    AdminUserViewSet,
    RoleViewSet,
    MenuViewSet,
    OperationLogViewSet,
)

# 注册路由
system_router = routers.SimpleRouter()
system_router.register(r'user', AdminUserViewSet)
system_router.register(r'role', RoleViewSet)
system_router.register(r'menu', MenuViewSet)
system_router.register(r'operation_log', OperationLogViewSet)

urlpatterns = [
    # 登录
    path('login/', LoginViewSet.as_view({'post': 'create'}), name='admin_login'),

    # 菜单树
    re_path(r'menu_tree/$', MenuViewSet.as_view({'get': 'menu_tree'}), name='menu_tree'),

    # 角色权限数据
    re_path(
        r'role_data/(?P<pk>.*?)/$',
        RoleViewSet.as_view({'get': 'role_data'}),
        name='role_data',
    ),

    # 当前用户信息
    path(
        'user/user_info/',
        AdminUserViewSet.as_view({'get': 'user_info', 'put': 'user_info'}),
        name='user_info',
    ),

    # 修改密码
    re_path(
        r'user/change_password/(?P<pk>.*?)/$',
        AdminUserViewSet.as_view({'put': 'change_password'}),
        name='change_password',
    ),

    # 清空日志
    path(
        'operation_log/deletealllogs/',
        OperationLogViewSet.as_view({'delete': 'deletealllogs'}),
        name='deletealllogs',
    ),
]

urlpatterns += system_router.urls
