# -*- coding: utf-8 -*-
"""
前端用户模型

与现有 FastAPI 服务共享数据，模型设计与原系统兼容。

包含：
- User: 前端用户（继承 AbstractUser，与 Django Auth 集成）
- SocialAuth: 第三方社交账号绑定
- VerifyCode: 短信/邮箱验证码
- RealNameVerification: 实名认证
"""
import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models


def _make_uuid() -> str:
    return uuid.uuid4().hex


class CoreModel(models.Model):
    """核心抽象模型（用户模块专用）"""
    id = models.CharField(
        max_length=32, primary_key=True, default=_make_uuid,
        verbose_name='ID', help_text='ID',
    )
    creator = models.ForeignKey(
        'User', related_query_name='creator_query',
        null=True, blank=True, verbose_name='创建人', help_text='创建人',
        on_delete=models.SET_NULL, db_constraint=False,
    )
    update_datetime = models.DateTimeField(
        auto_now=True, null=True, blank=True, verbose_name='修改时间', help_text='修改时间',
    )
    create_datetime = models.DateTimeField(
        auto_now_add=True, null=True, blank=True, verbose_name='创建时间', help_text='创建时间',
    )

    class Meta:
        abstract = True


GENDER_CHOICES = ((0, '女'), (1, '男'), (2, '未知'))


class User(AbstractUser, CoreModel):
    """
    前端用户模型

    继承 Django AbstractUser 以获得认证支持，
    同时兼容现有 FastAPI 系统的用户数据结构。
    """
    IDENTITY_CHOICES = (
        (0, '超级管理员'),
        (1, '系统管理员'),
        (2, '普通用户'),
    )

    # AbstractUser 已有: username, email, password, first_name, last_name,
    # is_staff, is_active, is_superuser, date_joined, last_login
    username = models.CharField(
        max_length=50, unique=True, db_index=True,
        verbose_name='用户账号', help_text='用户账号',
    )
    mobile = models.CharField(
        max_length=30, verbose_name='手机号', null=True, blank=True, help_text='手机号',
    )
    avatar = models.CharField(
        max_length=200, verbose_name='头像', null=True, blank=True, help_text='头像',
    )
    nickname = models.CharField(
        max_length=100, verbose_name='昵称', default='', help_text='昵称',
    )
    gender = models.SmallIntegerField(
        choices=GENDER_CHOICES, verbose_name='性别',
        null=True, blank=True, default=2, help_text='性别',
    )
    identity = models.SmallIntegerField(
        choices=IDENTITY_CHOICES, verbose_name='身份标识',
        null=True, blank=True, default=2, help_text='身份标识',
    )
    balance = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        verbose_name='钱包余额', help_text='钱包余额',
    )
    is_delete = models.BooleanField(
        default=False, verbose_name='是否逻辑删除', help_text='是否逻辑删除',
    )

    class Meta:
        db_table = 'users_user'
        verbose_name = '用户表'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return self.username


class SocialAuth(CoreModel):
    """
    第三方社交账号绑定

    支持微信、QQ 等第三方登录方式的账号关联。
    """
    PROVIDER_CHOICES = (
        ('wechat_gzh', '微信公众号'),
        ('wechat_xcx', '微信小程序'),
        ('qq', 'QQ'),
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='social_auths',
        verbose_name='用户', help_text='用户',
    )
    provider = models.CharField(
        max_length=32, choices=PROVIDER_CHOICES,
        verbose_name='第三方平台', help_text='第三方平台',
    )
    open_id = models.CharField(
        max_length=128, verbose_name='第三方唯一标识', help_text='第三方唯一标识',
    )
    union_id = models.CharField(
        max_length=128, verbose_name='UnionID', null=True, blank=True, help_text='UnionID',
    )
    extra_data = models.JSONField(
        default=dict, blank=True, verbose_name='额外数据', help_text='额外数据',
    )

    class Meta:
        db_table = 'users_social_auth'
        verbose_name = '社交账号绑定'
        verbose_name_plural = verbose_name
        unique_together = [('provider', 'open_id')]

    def __str__(self):
        return f'{self.provider} - {self.open_id}'


class VerifyCode(CoreModel):
    """
    验证码记录

    用于短信验证码和邮箱验证码的发送与校验。
    """
    CODE_TYPE_CHOICES = (
        ('sms', '短信'),
        ('email', '邮箱'),
    )
    target = models.CharField(
        max_length=64, verbose_name='目标（手机号/邮箱）', help_text='目标（手机号/邮箱）',
    )
    code = models.CharField(
        max_length=16, verbose_name='验证码', help_text='验证码',
    )
    code_type = models.CharField(
        max_length=8, choices=CODE_TYPE_CHOICES, default='sms',
        verbose_name='验证码类型', help_text='验证码类型',
    )
    is_used = models.BooleanField(
        default=False, verbose_name='是否已使用', help_text='是否已使用',
    )
    expires_at = models.DateTimeField(
        verbose_name='过期时间', help_text='过期时间',
    )

    class Meta:
        db_table = 'users_verify_code'
        verbose_name = '验证码'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return f'{self.target} - {self.code}'


class RealNameVerification(CoreModel):
    """
    实名认证记录
    """
    STATUS_CHOICES = (
        (0, '待审核'),
        (1, '已通过'),
        (2, '已拒绝'),
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='verifications',
        verbose_name='用户', help_text='用户',
    )
    real_name = models.CharField(
        max_length=32, verbose_name='真实姓名', help_text='真实姓名',
    )
    id_card = models.CharField(
        max_length=18, verbose_name='身份证号', help_text='身份证号',
    )
    id_card_front = models.CharField(
        max_length=255, verbose_name='身份证正面照', null=True, blank=True, help_text='身份证正面照',
    )
    id_card_back = models.CharField(
        max_length=255, verbose_name='身份证反面照', null=True, blank=True, help_text='身份证反面照',
    )
    status = models.SmallIntegerField(
        choices=STATUS_CHOICES, default=0,
        verbose_name='审核状态', help_text='审核状态',
    )
    reject_reason = models.CharField(
        max_length=255, verbose_name='拒绝原因', null=True, blank=True, help_text='拒绝原因',
    )
    # 审核人（后台管理员）与审核时间
    reviewer = models.ForeignKey(
        'system.AdminUser', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_verifications', db_constraint=False,
        verbose_name='审核人', help_text='审核人',
    )
    reviewed_at = models.DateTimeField(
        null=True, blank=True, verbose_name='审核时间', help_text='审核时间',
    )

    class Meta:
        db_table = 'users_real_name_verification'
        verbose_name = '实名认证'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return f'{self.real_name} - {self.get_status_display()}'
