# -*- coding: utf-8 -*-
"""
系统管理过滤器
"""
import datetime

import django_filters
from django_filters.constants import EMPTY_VALUES

from .models import OperationLog


class EndDateFilter(django_filters.DateFilter):
    """结束日期过滤：包含当天全天（create_datetime < end_date + 1 天）"""

    def filter(self, qs, value):
        if value in EMPTY_VALUES:
            return qs
        if isinstance(value, datetime.datetime):
            value = value.date()
        return qs.filter(**{f'{self.field_name}__lt': value + datetime.timedelta(days=1)})


class OperationLogFilter(django_filters.FilterSet):
    """操作日志过滤器"""
    start_date = django_filters.DateFilter(field_name='create_datetime', lookup_expr='gte')
    end_date = EndDateFilter(field_name='create_datetime')

    class Meta:
        model = OperationLog
        fields = ['request_method', 'request_modular', 'status']
