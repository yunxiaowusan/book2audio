# -*- coding: utf-8 -*-
"""
订单管理过滤器
"""
import django_filters
from .models import Order, ConsumptionRecord, RechargeRecord


class OrderFilter(django_filters.FilterSet):
    """订单过滤器"""
    order_no = django_filters.CharFilter(field_name='order_no', lookup_expr='icontains')
    start_date = django_filters.DateFilter(field_name='create_datetime', lookup_expr='gte')
    end_date = django_filters.DateFilter(field_name='create_datetime', lookup_expr='lte')

    class Meta:
        model = Order
        fields = ['status', 'order_type', 'payment_method', 'user']


class ConsumptionRecordFilter(django_filters.FilterSet):
    """消费记录过滤器"""
    start_date = django_filters.DateFilter(field_name='create_datetime', lookup_expr='gte')
    end_date = django_filters.DateFilter(field_name='create_datetime', lookup_expr='lte')

    class Meta:
        model = ConsumptionRecord
        fields = ['user', 'order']


class RechargeRecordFilter(django_filters.FilterSet):
    """充值记录过滤器"""
    start_date = django_filters.DateFilter(field_name='create_datetime', lookup_expr='gte')
    end_date = django_filters.DateFilter(field_name='create_datetime', lookup_expr='lte')

    class Meta:
        model = RechargeRecord
        fields = ['status', 'payment_method', 'user']
