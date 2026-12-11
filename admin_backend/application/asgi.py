# -*- coding: utf-8 -*-
"""
ASGI 配置 - 小说朗读后台管理
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'application.settings')

application = get_asgi_application()
