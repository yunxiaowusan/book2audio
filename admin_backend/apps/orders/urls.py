# -*- coding: utf-8 -*-
"""
订单管理路由
"""
from django.urls import path
from rest_framework import routers

from .views import OrderViewSet, ConsumptionRecordViewSet, RechargeRecordViewSet, FinanceStatisticsView

order_router = routers.SimpleRouter()
order_router.register(r'order', OrderViewSet)
order_router.register(r'consumption', ConsumptionRecordViewSet)
order_router.register(r'recharge', RechargeRecordViewSet)

urlpatterns = [
    path(
        'statistics/',
        FinanceStatisticsView.as_view(),
        name='finance_statistics',
    ),
    path(
        'recharge/admin_recharge/',
        RechargeRecordViewSet.as_view({'post': 'admin_recharge'}),
        name='admin_recharge',
    ),
]
urlpatterns += order_router.urls
