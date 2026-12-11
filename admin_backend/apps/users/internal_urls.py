# -*- coding: utf-8 -*-
"""内部 API 路由（供 FastAPI 后端调用）"""
from django.urls import path

from .internal_views import (
    VerifyTokenView,
    UserByMobileView,
    UserByEmailView,
    UserBySocialView,
    RegisterView,
    UserProfileView,
    UserOrdersView,
    UserConsumptionView,
    RechargeCreateView,
    RechargePaidView,
    RechargeByOrderView,
    UserRealNameView,
    UserChangePasswordView,
)

urlpatterns = [
    path('verify/', VerifyTokenView.as_view(), name='internal_verify'),
    path('by-mobile/', UserByMobileView.as_view(), name='internal_by_mobile'),
    path('by-email/', UserByEmailView.as_view(), name='internal_by_email'),
    path('by-social/', UserBySocialView.as_view(), name='internal_by_social'),
    path('register/', RegisterView.as_view(), name='internal_register'),
    path('<str:user_id>/profile/', UserProfileView.as_view(), name='internal_profile'),
    path('<str:user_id>/orders/', UserOrdersView.as_view(), name='internal_orders'),
    path('<str:user_id>/consumption/', UserConsumptionView.as_view(), name='internal_consumption'),
    # 充值支付流程
    path('recharge/by-order/<str:order_no>/', RechargeByOrderView.as_view(), name='internal_recharge_by_order'),
    path('<str:user_id>/recharge/create/', RechargeCreateView.as_view(), name='internal_recharge_create'),
    path('<str:user_id>/recharge/paid/', RechargePaidView.as_view(), name='internal_recharge_paid'),
    # 实名认证
    path('<str:user_id>/real-name/', UserRealNameView.as_view(), name='internal_real_name'),
    # 修改密码
    path('<str:user_id>/change-password/', UserChangePasswordView.as_view(), name='internal_change_password'),
]
