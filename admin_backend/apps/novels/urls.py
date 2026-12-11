# -*- coding: utf-8 -*-
"""
小说管理路由
"""
from rest_framework import routers

from .views import NovelViewSet, ChapterViewSet, CharacterViewSet, VoiceViewSet

novel_router = routers.SimpleRouter()
novel_router.register(r'novel', NovelViewSet)
novel_router.register(r'chapter', ChapterViewSet)
novel_router.register(r'character', CharacterViewSet)
novel_router.register(r'voice', VoiceViewSet)

urlpatterns = []
urlpatterns += novel_router.urls
