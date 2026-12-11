# -*- coding: utf-8 -*-
"""音色管理应用配置"""
from django.apps import AppConfig


class VoicesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.voices'
    verbose_name = '音色管理'
