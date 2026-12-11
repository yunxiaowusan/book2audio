# -*- coding: utf-8 -*-
"""
小说朗读后台管理 - 主路由配置

路由结构：
- admin/      — Django Admin 后台
- api/system/ — 系统管理（登录、用户、角色、菜单、日志）
- api/users/  — 前端用户管理
- api/orders/ — 订单管理
- api/novels/ — 小说管理（小说、章节、人物、音色）
- api/voices/ — 音色管理（独立模块）
- api/monitor/ — 系统监控
"""
from django.contrib import admin
from django.urls import path, include
from django.views.static import serve
from django.conf import settings
from rest_framework_simplejwt.views import TokenRefreshView

urlpatterns = [
    # ==================== Django Admin ====================
    path('admin/', admin.site.urls),

    # ==================== JWT 认证 ====================
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # ==================== 业务 API ====================
    # 系统管理接口
    path('api/system/', include('apps.system.urls')),

    # 用户管理接口
    path('api/users/', include('apps.users.urls')),

    # 订单管理接口
    path('api/orders/', include('apps.orders.urls')),

    # 小说管理接口（含小说、章节、人物、音色）
    path('api/novels/', include('apps.novels.urls')),

    # 音色管理接口（独立模块）
    path('api/voices/', include('apps.voices.urls')),

    # 系统监控接口
    path('api/monitor/', include('apps.monitor.urls')),

    # 内部 API（供 FastAPI 后端调用）
    path('internal/user/', include('apps.users.internal_urls')),

    # ==================== 静态文件 ====================
    path('static/<path:path>', serve, {'document_root': settings.STATIC_ROOT}),

    # 媒体文件
    path('media/<path:path>', serve, {'document_root': settings.MEDIA_ROOT}),
]
