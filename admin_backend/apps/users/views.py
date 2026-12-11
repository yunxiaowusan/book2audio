# -*- coding: utf-8 -*-
"""
用户管理视图

提供前端用户的管理功能：
- 用户列表/详情/编辑/删除（逻辑删除）
- 社交账号绑定管理
- 实名认证审核
"""
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import User, SocialAuth, VerifyCode, RealNameVerification
from .serializers import (
    UserSerializer, UserCreateUpdateSerializer,
    SocialAuthSerializer,
    VerifyCodeSerializer,
    RealNameVerificationSerializer, RealNameVerificationReviewSerializer,
)
from utils.permissions import CustomPermission


class UserViewSet(viewsets.ModelViewSet):
    """
    前端用户管理

    list: 用户列表（支持搜索、筛选、排序）
    create: 创建用户
    retrieve: 用户详情
    update: 更新用户
    destroy: 逻辑删除用户
    """
    queryset = User.objects.filter(is_delete=False)
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['username', 'nickname', 'mobile', 'email']
    filterset_fields = ['gender', 'identity', 'is_active']
    ordering_fields = ['date_joined', 'username', 'balance']
    ordering = ['-date_joined']
    permission_classes = [IsAuthenticated, CustomPermission]

    def get_serializer_class(self):
        if self.action in ('create', 'update', 'partial_update'):
            return UserCreateUpdateSerializer
        return UserSerializer

    def destroy(self, request, *args, **kwargs):
        """逻辑删除用户"""
        user = self.get_object()
        user.is_delete = True
        user.save(update_fields=['is_delete'])
        return Response({'code': 2000, 'msg': '删除成功', 'data': None})

    @action(detail=True, methods=['post'], url_path='restore')
    def restore(self, request, pk=None):
        """恢复逻辑删除的用户"""
        try:
            user = User.objects.get(pk=pk, is_delete=True)
        except User.DoesNotExist:
            return Response(
                {'code': 4000, 'msg': '用户不存在或未被删除', 'data': None},
            )
        user.is_delete = False
        user.save(update_fields=['is_delete'])
        return Response({'code': 2000, 'msg': '恢复成功', 'data': None})

    @action(detail=True, methods=['get'], url_path='social_auths')
    def social_auths(self, request, pk=None):
        """获取指定用户的社交账号绑定列表"""
        user = self.get_object()
        auths = SocialAuth.objects.filter(user=user)
        serializer = SocialAuthSerializer(auths, many=True)
        return Response({'code': 2000, 'msg': 'success', 'data': serializer.data})


class SocialAuthViewSet(viewsets.ModelViewSet):
    """
    社交账号绑定管理
    """
    queryset = SocialAuth.objects.select_related('user').all()
    serializer_class = SocialAuthSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['provider', 'user']
    http_method_names = ['get', 'delete', 'head', 'options']


class RealNameVerificationViewSet(viewsets.ModelViewSet):
    """
    实名认证管理

    list: 认证列表
    retrieve: 认证详情
    review: 审核认证
    """
    queryset = RealNameVerification.objects.select_related('user').all()
    serializer_class = RealNameVerificationSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['real_name', 'id_card', 'user__username']
    filterset_fields = ['status']
    ordering = ['-create_datetime']
    http_method_names = ['get', 'post', 'head', 'options']

    @action(detail=True, methods=['post'], url_path='review')
    def review(self, request, pk=None):
        """审核实名认证"""
        verification = self.get_object()
        if verification.status != 0:
            return Response(
                {'code': 4000, 'msg': '该认证已审核', 'data': None},
            )

        serializer = RealNameVerificationReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        verification.status = serializer.validated_data['status']
        if verification.status == 2:
            verification.reject_reason = serializer.validated_data.get('reject_reason', '')
        # 记录审核人与审核时间（审核人必须是后台管理员）
        from apps.system.models import AdminUser
        if isinstance(request.user, AdminUser):
            verification.reviewer = request.user
        verification.reviewed_at = timezone.now()
        verification.save()

        return Response({
            'code': 2000,
            'msg': '审核完成',
            'data': RealNameVerificationSerializer(verification).data,
        })
