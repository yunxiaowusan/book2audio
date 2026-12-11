# -*- coding: utf-8 -*-
"""
订单管理模型

与现有 FastAPI 服务共享数据，模型设计与原系统兼容。

包含：
- Order: 订单
- ConsumptionRecord: 消费记录
- RechargeRecord: 充值记录
"""
import uuid

from django.db import models


def _make_uuid() -> str:
    return uuid.uuid4().hex


class CoreModel(models.Model):
    """核心抽象模型（订单模块专用）"""
    id = models.CharField(
        max_length=32, primary_key=True, default=_make_uuid,
        verbose_name='ID', help_text='ID',
    )
    creator = models.ForeignKey(
        'users.User', related_query_name='order_creator_query',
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


class Order(CoreModel):
    """
    订单模型

    记录用户的 TTS 合成服务订单。
    """
    ORDER_TYPE_CHOICES = (
        ('tts_synthesis', 'TTS 合成'),
        ('voice_clone', '声音克隆'),
        ('subscription', '订阅服务'),
        ('recharge', '余额充值'),
    )
    STATUS_CHOICES = (
        (0, '待支付'),
        (1, '已支付'),
        (2, '已取消'),
        (3, '已退款'),
        (4, '已完成'),
    )
    PAYMENT_METHOD_CHOICES = (
        ('balance', '余额支付'),
        ('wechat', '微信支付'),
        ('alipay', '支付宝'),
    )

    order_no = models.CharField(
        max_length=64, unique=True, db_index=True,
        verbose_name='订单号', help_text='订单号',
    )
    user = models.ForeignKey(
        'users.User', on_delete=models.PROTECT, related_name='orders',
        verbose_name='用户', help_text='用户', db_constraint=False,
    )
    order_type = models.CharField(
        max_length=32, choices=ORDER_TYPE_CHOICES,
        verbose_name='订单类型', help_text='订单类型',
    )
    title = models.CharField(
        max_length=200, verbose_name='订单标题', help_text='订单标题',
    )
    description = models.TextField(
        verbose_name='订单描述', null=True, blank=True, help_text='订单描述',
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        verbose_name='订单金额', help_text='订单金额',
    )
    actual_amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        verbose_name='实付金额', help_text='实付金额',
    )
    status = models.SmallIntegerField(
        choices=STATUS_CHOICES, default=0,
        verbose_name='订单状态', help_text='订单状态',
    )
    payment_method = models.CharField(
        max_length=16, choices=PAYMENT_METHOD_CHOICES,
        null=True, blank=True, verbose_name='支付方式', help_text='支付方式',
    )
    paid_at = models.DateTimeField(
        null=True, blank=True, verbose_name='支付时间', help_text='支付时间',
    )
    # 关联小说（可选，用于 TTS 合成订单）
    novel_id = models.CharField(
        max_length=32, null=True, blank=True,
        verbose_name='关联小说ID', help_text='关联小说ID',
    )
    chapter_range = models.CharField(
        max_length=100, null=True, blank=True,
        verbose_name='章节范围', help_text='章节范围',
    )
    extra_data = models.JSONField(
        default=dict, blank=True, verbose_name='扩展数据', help_text='扩展数据',
    )

    class Meta:
        db_table = 'orders_order'
        verbose_name = '订单表'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return self.order_no


class ConsumptionRecord(CoreModel):
    """
    消费记录

    记录用户每次消费的详细信息。
    """
    user = models.ForeignKey(
        'users.User', on_delete=models.PROTECT, related_name='consumption_records',
        verbose_name='用户', help_text='用户', db_constraint=False,
    )
    order = models.ForeignKey(
        Order, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='consumption_records',
        verbose_name='关联订单', help_text='关联订单', db_constraint=False,
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        verbose_name='消费金额', help_text='消费金额',
    )
    balance_before = models.DecimalField(
        max_digits=10, decimal_places=2,
        verbose_name='消费前余额', help_text='消费前余额',
    )
    balance_after = models.DecimalField(
        max_digits=10, decimal_places=2,
        verbose_name='消费后余额', help_text='消费后余额',
    )
    description = models.CharField(
        max_length=255, verbose_name='消费说明', null=True, blank=True, help_text='消费说明',
    )

    class Meta:
        db_table = 'orders_consumption_record'
        verbose_name = '消费记录'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return f'{self.user.username} - {self.amount}'


class RechargeRecord(CoreModel):
    """
    充值记录

    记录用户充值的详细信息。
    """
    PAYMENT_METHOD_CHOICES = (
        ('wechat', '微信支付'),
        ('alipay', '支付宝'),
        ('admin', '管理员充值'),
    )
    STATUS_CHOICES = (
        (0, '待支付'),
        (1, '已到账'),
        (2, '已取消'),
    )

    user = models.ForeignKey(
        'users.User', on_delete=models.PROTECT, related_name='recharge_records',
        verbose_name='用户', help_text='用户', db_constraint=False,
    )
    # 关联的支付订单号（用于与 orders_order 对账，可为空）
    order_no = models.CharField(
        max_length=64, null=True, blank=True, db_index=True,
        verbose_name='关联订单号', help_text='关联订单号',
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2,
        verbose_name='充值金额', help_text='充值金额',
    )
    payment_method = models.CharField(
        max_length=16, choices=PAYMENT_METHOD_CHOICES,
        verbose_name='支付方式', help_text='支付方式',
    )
    status = models.SmallIntegerField(
        choices=STATUS_CHOICES, default=0,
        verbose_name='充值状态', help_text='充值状态',
    )
    transaction_id = models.CharField(
        max_length=128, null=True, blank=True,
        verbose_name='交易流水号', help_text='交易流水号',
    )
    description = models.CharField(
        max_length=255, verbose_name='充值说明', null=True, blank=True, help_text='充值说明',
    )

    class Meta:
        db_table = 'orders_recharge_record'
        verbose_name = '充值记录'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return f'{self.user.username} +{self.amount}'
