# -*- coding: utf-8 -*-
"""
用户管理路由
"""
from rest_framework import routers

from .views import UserViewSet, SocialAuthViewSet, RealNameVerificationViewSet

user_router = routers.SimpleRouter()
user_router.register(r'list', UserViewSet)
user_router.register(r'social_auth', SocialAuthViewSet)
user_router.register(r'verification', RealNameVerificationViewSet)

urlpatterns = []
urlpatterns += user_router.urls
