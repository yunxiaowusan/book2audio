# -*- coding: utf-8 -*-
"""
系统监控路由
"""
from django.urls import path

from .views import SystemInfoView, ServiceStatusView

urlpatterns = [
    path('system_info/', SystemInfoView.as_view(), name='system_info'),
    path('service_status/', ServiceStatusView.as_view(), name='service_status'),
]
