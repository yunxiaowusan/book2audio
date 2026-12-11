# -*- coding: utf-8 -*-
"""
订单管理序列化器
"""
from rest_framework import serializers

from .models import Order, ConsumptionRecord, RechargeRecord


class OrderSerializer(serializers.ModelSerializer):
    """订单序列化器"""
    username = serializers.CharField(source='user.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Order
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime', 'update_datetime']


class OrderCreateSerializer(serializers.ModelSerializer):
    """订单创建序列化器"""
    class Meta:
        model = Order
        fields = ['order_no', 'user', 'order_type', 'title', 'description',
                  'amount', 'actual_amount', 'novel_id', 'chapter_range', 'extra_data']


class ConsumptionRecordSerializer(serializers.ModelSerializer):
    """消费记录序列化器"""
    username = serializers.CharField(source='user.username', read_only=True)
    order_no = serializers.CharField(source='order.order_no', read_only=True, default='')

    class Meta:
        model = ConsumptionRecord
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime']


class RechargeRecordSerializer(serializers.ModelSerializer):
    """充值记录序列化器"""
    username = serializers.CharField(source='user.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = RechargeRecord
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime']


class AdminRechargeSerializer(serializers.Serializer):
    """管理员手动充值序列化器"""
    user_id = serializers.CharField(required=True, help_text='用户ID')
    amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=0.01, help_text='充值金额',
    )
    description = serializers.CharField(
        required=False, allow_blank=True, max_length=255, help_text='充值说明',
    )
