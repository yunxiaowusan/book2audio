# -*- coding: utf-8 -*-
"""
订单管理视图

提供以下功能：
- 订单列表/详情/状态管理
- 消费记录查询
- 充值记录查询
- 管理员手动充值
- 财务统计
"""
import datetime
from datetime import timedelta
from django.db import transaction
from django.db.models import Sum, Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django_filters.rest_framework import DjangoFilterBackend

from .models import Order, ConsumptionRecord, RechargeRecord
from .serializers import (
    OrderSerializer, OrderCreateSerializer,
    ConsumptionRecordSerializer,
    RechargeRecordSerializer, AdminRechargeSerializer,
)
from .filters import OrderFilter, ConsumptionRecordFilter, RechargeRecordFilter
from utils.permissions import CustomPermission


def _day_key(value):
    """把数据库返回的日期值统一成 datetime.date（兼容字符串返回的后端）"""
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.datetime.strptime(str(value)[:10], '%Y-%m-%d').date()
    except ValueError:
        return None


class FinanceStatisticsView(APIView):
    """
    财务统计接口

    GET /api/orders/statistics/

    返回财务统计数据，包括总收入、今日收入、总充值、总消费等。
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            # 获取时间范围参数
            start_date = request.query_params.get('start_date')
            now = timezone.now()
            today = now.replace(hour=0, minute=0, second=0, microsecond=0)

            # 总收入（已支付订单）
            total_income = Order.objects.filter(status=1).aggregate(
                total=Sum('actual_amount')
            )['total'] or 0

            # 今日收入
            today_income = Order.objects.filter(
                status=1,
                create_datetime__gte=today
            ).aggregate(total=Sum('actual_amount'))['total'] or 0

            # 总充值
            total_recharge = RechargeRecord.objects.filter(status=1).aggregate(
                total=Sum('amount')
            )['total'] or 0

            # 总消费
            total_consumption = ConsumptionRecord.objects.aggregate(
                total=Sum('amount')
            )['total'] or 0

            # 总用户数
            from apps.users.models import User
            total_users = User.objects.filter(is_delete=False).count()

            # 总订单数
            total_orders = Order.objects.count()

            # 活跃用户数（今日有登录的用户）
            active_users = User.objects.filter(
                last_login__gte=today,
                is_delete=False
            ).count()

            # 收入趋势（根据 start_date 参数决定时间范围）
            if start_date == 'month':
                days = 30
            elif start_date == 'year':
                days = 365
            else:
                days = 7

            # 按天真实聚合：充值（已到账）与消费
            recharge_by_day = {}
            for row in (
                RechargeRecord.objects.filter(status=1)
                .annotate(day=TruncDate('create_datetime'))
                .values('day')
                .annotate(total=Sum('amount'))
            ):
                key = _day_key(row['day'])
                if key is not None:
                    recharge_by_day[key] = recharge_by_day.get(key, 0.0) + float(row['total'] or 0)

            consumption_by_day = {}
            for row in (
                ConsumptionRecord.objects
                .annotate(day=TruncDate('create_datetime'))
                .values('day')
                .annotate(total=Sum('amount'))
            ):
                key = _day_key(row['day'])
                if key is not None:
                    consumption_by_day[key] = consumption_by_day.get(key, 0.0) + float(row['total'] or 0)

            trend_dates = []
            trend_recharge = []
            trend_consumption = []
            for i in range(days - 1, -1, -1):
                day = (now - timedelta(days=i)).date()
                trend_dates.append(day.strftime('%m-%d'))
                trend_recharge.append(recharge_by_day.get(day, 0.0))
                trend_consumption.append(consumption_by_day.get(day, 0.0))
            # values 与 recharge 同义（到账充值即总收入）
            trend_values = list(trend_recharge)

            # 充值方式统计
            recharge_by_method = {}
            for method, _ in RechargeRecord.PAYMENT_METHOD_CHOICES:
                amount = RechargeRecord.objects.filter(
                    status=1, payment_method=method
                ).aggregate(total=Sum('amount'))['total'] or 0
                recharge_by_method[method] = float(amount)

            # 消费类型统计（按关联订单类型聚合，无关联订单归入 other）
            consumption_by_type = {
                'tts': 0.0,
                'voice': 0.0,
                'other': 0.0,
            }
            type_key_map = {
                'tts_synthesis': 'tts',
                'voice_clone': 'voice',
            }
            for row in (
                ConsumptionRecord.objects.values('order__order_type')
                .annotate(total=Sum('amount'))
            ):
                key = type_key_map.get(row['order__order_type'], 'other')
                consumption_by_type[key] += float(row['total'] or 0)

            # 消费明细（按消费说明聚合）
            consumption_by_description = [
                {
                    'description': row['description'] or '其他',
                    'amount': float(row['total'] or 0),
                }
                for row in (
                    ConsumptionRecord.objects.values('description')
                    .annotate(total=Sum('amount'))
                    .order_by('-total')
                )
            ]

            return Response({
                'code': 2000,
                'msg': 'success',
                'data': {
                    'totalIncome': float(total_income),
                    'todayIncome': float(today_income),
                    'totalRecharge': float(total_recharge),
                    'totalConsumption': float(total_consumption),
                    'totalUsers': total_users,
                    'totalOrders': total_orders,
                    'activeUsers': active_users,
                    'trend': {
                        'dates': trend_dates,
                        'values': trend_values,
                        'recharge': trend_recharge,
                        'consumption': trend_consumption,
                    },
                    'rechargeByMethod': recharge_by_method,
                    'consumptionByType': consumption_by_type,
                    'consumptionByDescription': consumption_by_description,
                }
            })

        except Exception as e:
            return Response({
                'code': 5000,
                'msg': f'获取统计数据失败: {str(e)}',
                'data': None,
            })


class OrderViewSet(viewsets.ModelViewSet):
    """
    订单管理

    list: 订单列表
    create: 创建订单
    retrieve: 订单详情
    update: 更新订单
    """
    queryset = Order.objects.select_related('user').all()
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['order_no', 'title', 'user__username']
    filterset_class = OrderFilter
    ordering_fields = ['create_datetime', 'amount', 'actual_amount']
    ordering = ['-create_datetime']
    permission_classes = [IsAuthenticated, CustomPermission]

    def get_serializer_class(self):
        if self.action == 'create':
            return OrderCreateSerializer
        return OrderSerializer

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):
        """取消订单"""
        order = self.get_object()
        if order.status != 0:
            return Response(
                {'code': 4000, 'msg': '只能取消待支付的订单', 'data': None},
            )
        order.status = 2
        order.save(update_fields=['status'])
        return Response({'code': 2000, 'msg': '订单已取消', 'data': None})

    @action(detail=True, methods=['post'], url_path='complete')
    def complete(self, request, pk=None):
        """完成订单"""
        order = self.get_object()
        if order.status != 1:
            return Response(
                {'code': 4000, 'msg': '只能完成已支付的订单', 'data': None},
            )
        order.status = 4
        order.save(update_fields=['status'])
        return Response({'code': 2000, 'msg': '订单已完成', 'data': None})


class ConsumptionRecordViewSet(viewsets.ReadOnlyModelViewSet):
    """
    消费记录（只读）

    list: 消费记录列表
    retrieve: 消费记录详情
    """
    queryset = ConsumptionRecord.objects.select_related('user', 'order').all()
    serializer_class = ConsumptionRecordSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['user__username', 'description']
    filterset_class = ConsumptionRecordFilter
    ordering_fields = ['create_datetime', 'amount']
    ordering = ['-create_datetime']


class RechargeRecordViewSet(viewsets.ModelViewSet):
    """
    充值记录管理

    list: 充值记录列表
    retrieve: 充值记录详情
    admin_recharge: 管理员手动充值
    """
    queryset = RechargeRecord.objects.select_related('user').all()
    serializer_class = RechargeRecordSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['user__username', 'transaction_id', 'description']
    filterset_class = RechargeRecordFilter
    ordering_fields = ['create_datetime', 'amount']
    ordering = ['-create_datetime']
    http_method_names = ['get', 'post', 'head', 'options']

    @action(detail=False, methods=['post'], url_path='admin_recharge')
    def admin_recharge(self, request):
        """
        管理员手动充值

        直接为指定用户增加余额，同时创建充值记录。
        """
        serializer = AdminRechargeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_id = serializer.validated_data['user_id']
        amount = serializer.validated_data['amount']
        description = serializer.validated_data.get('description', '管理员手动充值')

        try:
            from apps.users.models import User
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response(
                {'code': 4000, 'msg': '用户不存在', 'data': None},
            )

        with transaction.atomic():
            # 更新余额
            balance_before = user.balance
            user.balance += amount
            user.save(update_fields=['balance'])

            # 创建充值记录
            RechargeRecord.objects.create(
                user=user,
                amount=amount,
                payment_method='admin',
                status=1,  # 已到账
                description=description,
            )

        return Response({
            'code': 2000,
            'msg': f'充值成功，余额 {balance_before} -> {user.balance}',
            'data': {
                'balance_before': str(balance_before),
                'balance_after': str(user.balance),
                'amount': str(amount),
            },
        })
