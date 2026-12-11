# -*- coding: utf-8 -*-
"""
WSGI 配置 - 小说朗读后台管理
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'application.settings')

application = get_wsgi_application()
