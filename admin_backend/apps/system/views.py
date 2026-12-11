# -*- coding: utf-8 -*-
"""
系统管理视图

提供以下功能：
- 管理员用户管理（CRUD + 修改密码 + 个人信息）
- 角色管理（CRUD + 菜单权限分配）
- 菜单管理（CRUD + 树形结构）
- 操作日志（查询 + 清空）
- 登录认证（JWT）
"""
import json

from django.contrib.auth.hashers import check_password, make_password
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django_filters.rest_framework import DjangoFilterBackend

from .models import AdminUser, Role, Menu, OperationLog
from .serializers import (
    AdminUserSerializer, AdminUserCreateSerializer, AdminUserUpdateSerializer,
    ChangePasswordSerializer,
    RoleSerializer, RoleListSerializer,
    MenuSerializer, MenuCreateUpdateSerializer, MenuTreeSerializer,
    OperationLogSerializer,
)
from utils.permissions import IsSuperUser, CustomPermission
from .filters import OperationLogFilter


# ================================================= #
# ******************* 登录视图 ******************** #
# ================================================= #

class LoginViewSet(viewsets.ViewSet):
    """
    登录认证视图

    POST /api/system/login/  管理员登录，返回 JWT Token
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def create(self, request):
        username = request.data.get('username', '').strip()
        password = request.data.get('password', '').strip()

        if not username or not password:
            return Response(
                {'code': 4000, 'msg': '用户名和密码不能为空', 'data': None},
                status=200,
            )

        try:
            user = AdminUser.objects.get(username=username)
        except AdminUser.DoesNotExist:
            return Response(
                {'code': 4000, 'msg': '用户名或密码错误', 'data': None},
                status=200,
            )

        if not user.is_active:
            return Response(
                {'code': 4000, 'msg': '该账号已被禁用', 'data': None},
                status=200,
            )

        if not check_password(password, user.password):
            return Response(
                {'code': 4000, 'msg': '用户名或密码错误', 'data': None},
                status=200,
            )

        # 更新最后登录时间
        from django.utils import timezone
        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])

        # 生成 JWT Token（使用自定义 payload）
        refresh = RefreshToken()
        refresh['user_id'] = user.id
        refresh['username'] = user.username

        # 获取用户角色和菜单权限
        roles = list(user.role.values('id', 'name', 'key'))
        menu_ids = list(
            user.role.filter(status=1).values_list('menu__id', flat=True)
        )

        return Response({
            'code': 2000,
            'msg': '登录成功',
            'data': {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'name': user.name,
                    'avatar': user.avatar,
                    'is_superuser': user.is_superuser,
                    'roles': roles,
                    'menu_ids': menu_ids,
                },
            },
        })


# ================================================= #
# *************** 管理员用户视图 ****************** #
# ================================================= #

class AdminUserViewSet(viewsets.ModelViewSet):
    """
    管理员用户管理

    list: 获取管理员列表
    create: 创建管理员
    retrieve: 获取管理员详情
    update: 更新管理员
    destroy: 删除管理员
    user_info: 获取当前登录管理员信息
    change_password: 修改密码
    """
    queryset = AdminUser.objects.all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['username', 'name', 'mobile']
    ordering_fields = ['create_datetime', 'username']
    ordering = ['-create_datetime']
    permission_classes = [IsAuthenticated, CustomPermission]

    def get_serializer_class(self):
        if self.action == 'create':
            return AdminUserCreateSerializer
        if self.action in ('update', 'partial_update'):
            return AdminUserUpdateSerializer
        if self.action == 'change_password':
            return ChangePasswordSerializer
        return AdminUserSerializer

    @action(detail=False, methods=['get', 'put'], url_path='user_info',
            permission_classes=[IsAuthenticated])
    def user_info(self, request):
        """获取/更新当前登录管理员信息"""
        user = request.user
        if request.method == 'GET':
            serializer = AdminUserSerializer(user)
            return Response({
                'code': 2000,
                'msg': 'success',
                'data': serializer.data,
            })
        # PUT 更新
        serializer = AdminUserUpdateSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            'code': 2000,
            'msg': '更新成功',
            'data': serializer.data,
        })

    @action(detail=True, methods=['put'], url_path='change_password')
    def change_password(self, request, pk=None):
        """修改指定管理员的密码"""
        user = self.get_object()
        serializer = ChangePasswordSerializer(
            data=request.data, context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        user.password = make_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])
        return Response({'code': 2000, 'msg': '密码修改成功', 'data': None})


# ================================================= #
# ***************** 角色视图 ********************* #
# ================================================= #

class RoleViewSet(viewsets.ModelViewSet):
    """
    角色管理

    list: 角色列表
    create: 创建角色
    retrieve: 角色详情
    update: 更新角色
    destroy: 删除角色
    role_data: 获取指定角色的菜单权限
    """
    queryset = Role.objects.all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['name', 'key']
    ordering_fields = ['sort', 'create_datetime']
    ordering = ['sort']
    permission_classes = [IsAuthenticated, CustomPermission]

    def get_serializer_class(self):
        if self.action == 'list':
            return RoleListSerializer
        return RoleSerializer

    @action(detail=True, methods=['get'], url_path='role_data')
    def role_data(self, request, pk=None):
        """获取指定角色关联的菜单 ID 列表"""
        role = self.get_object()
        menu_ids = list(role.menu.values_list('id', flat=True))
        return Response({
            'code': 2000,
            'msg': 'success',
            'data': {'role_id': role.id, 'menu_ids': menu_ids},
        })


# ================================================= #
# ***************** 菜单视图 ********************* #
# ================================================= #

class MenuViewSet(viewsets.ModelViewSet):
    """
    菜单管理

    list: 菜单列表
    create: 创建菜单
    retrieve: 菜单详情
    update: 更新菜单
    destroy: 删除菜单
    menu_tree: 获取菜单树形结构
    """
    queryset = Menu.objects.all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['name']
    ordering_fields = ['sort', 'create_datetime']
    ordering = ['sort']
    permission_classes = [IsAuthenticated, CustomPermission]

    def get_serializer_class(self):
        if self.action in ('create', 'update', 'partial_update'):
            return MenuCreateUpdateSerializer
        return MenuSerializer

    @action(detail=False, methods=['get'], url_path='menu_tree')
    def menu_tree(self, request):
        """获取菜单树形结构（仅顶层菜单，子菜单通过递归字段获取）"""
        root_menus = Menu.objects.filter(parent__isnull=True, status=1).order_by('sort')
        serializer = MenuTreeSerializer(root_menus, many=True)
        return Response({
            'code': 2000,
            'msg': 'success',
            'data': serializer.data,
        })


# ================================================= #
# *************** 操作日志视图 ******************** #
# ================================================= #

class OperationLogViewSet(viewsets.ModelViewSet):
    """
    操作日志管理

    list: 日志列表
    retrieve: 日志详情
    deletealllogs: 清空所有日志
    """
    queryset = OperationLog.objects.select_related('creator').all()
    serializer_class = OperationLogSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['request_path', 'request_ip', 'request_msg',
                     'request_modular', 'creator__username']
    filterset_class = OperationLogFilter
    ordering_fields = ['create_datetime']
    ordering = ['-create_datetime']
    http_method_names = ['get', 'delete', 'head', 'options']

    @action(detail=False, methods=['delete'], url_path='deletealllogs')
    def deletealllogs(self, request):
        """清空所有操作日志"""
        count, _ = OperationLog.objects.all().delete()
        return Response({
            'code': 2000,
            'msg': f'已清空 {count} 条日志',
            'data': None,
        })
