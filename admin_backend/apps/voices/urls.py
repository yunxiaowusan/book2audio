# -*- coding: utf-8 -*-
"""
音色管理路由
"""
from rest_framework import routers

from .views import VoiceViewSet

voice_router = routers.SimpleRouter()
voice_router.register(r'voice', VoiceViewSet)

urlpatterns = []
urlpatterns += voice_router.urls
