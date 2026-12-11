# -*- coding: utf-8 -*-
"""
系统管理模型

包含管理后台所需的核心模型：
- AdminUser: 管理员用户
- Role: 角色
- Menu: 菜单/权限
- OperationLog: 操作日志
"""
import uuid

from django.db import models


def _make_uuid() -> str:
    """生成 32 位 UUID 字符串"""
    return uuid.uuid4().hex


# ================================================= #
# ******************* 基础模型 ******************** #
# ================================================= #

class CoreModel(models.Model):
    """
    核心抽象模型

    提供统一的审计字段，所有业务模型应继承此类。
    """
    id = models.CharField(
        max_length=32, primary_key=True, default=_make_uuid,
        verbose_name='ID', help_text='ID',
    )
    description = models.CharField(
        max_length=255, verbose_name='描述', null=True, blank=True, help_text='描述',
    )
    creator = models.ForeignKey(
        'users.User', related_query_name='creator_query',
        null=True, blank=True, verbose_name='创建人', help_text='创建人',
        on_delete=models.SET_NULL, db_constraint=False,
    )
    modifier = models.CharField(
        max_length=100, null=True, blank=True, verbose_name='修改人', help_text='修改人',
    )
    update_datetime = models.DateTimeField(
        auto_now=True, null=True, blank=True, verbose_name='修改时间', help_text='修改时间',
    )
    create_datetime = models.DateTimeField(
        auto_now_add=True, null=True, blank=True, verbose_name='创建时间', help_text='创建时间',
    )

    class Meta:
        abstract = True
        verbose_name = '核心模型'
        verbose_name_plural = verbose_name


# ================================================= #
# ******************* 业务模型 ******************** #
# ================================================= #

class Role(CoreModel):
    """角色模型"""
    name = models.CharField(max_length=64, verbose_name='角色名称', help_text='角色名称')
    key = models.CharField(max_length=64, verbose_name='权限字符', help_text='权限字符')
    sort = models.IntegerField(default=1, verbose_name='角色排序', help_text='角色排序')
    status = models.SmallIntegerField(
        choices=((0, '禁用'), (1, '启用')), default=1,
        verbose_name='角色状态', help_text='角色状态',
    )
    admin = models.SmallIntegerField(
        choices=((0, '否'), (1, '是')), default=0,
        verbose_name='是否为管理员', help_text='是否为管理员',
    )
    remark = models.TextField(
        verbose_name='备注', help_text='备注', null=True, blank=True,
    )
    menu = models.ManyToManyField(
        'Menu', verbose_name='关联菜单', db_constraint=False, help_text='关联菜单', blank=True,
    )

    class Meta:
        db_table = 'system_role'
        verbose_name = '角色表'
        verbose_name_plural = verbose_name
        ordering = ('sort',)

    def __str__(self):
        return self.name


class Menu(CoreModel):
    """菜单模型（同时作为权限节点）"""
    parent = models.ForeignKey(
        'self', on_delete=models.CASCADE, verbose_name='上级菜单',
        null=True, blank=True, db_constraint=False, help_text='上级菜单',
    )
    icon = models.CharField(
        max_length=64, verbose_name='菜单图标', null=True, blank=True, help_text='菜单图标',
    )
    name = models.CharField(max_length=64, verbose_name='菜单名称', help_text='菜单名称')
    sort = models.IntegerField(
        default=1, verbose_name='显示排序', null=True, blank=True, help_text='显示排序',
    )
    is_link = models.SmallIntegerField(
        choices=((0, '否'), (1, '是')), default=0,
        verbose_name='是否外链', help_text='是否外链',
    )
    web_path = models.CharField(
        max_length=128, verbose_name='路由地址', null=True, blank=True, help_text='路由地址',
    )
    component = models.CharField(
        max_length=128, verbose_name='组件地址', null=True, blank=True, help_text='组件地址',
    )
    component_name = models.CharField(
        max_length=50, verbose_name='组件名称', null=True, blank=True, help_text='组件名称',
    )
    status = models.SmallIntegerField(
        choices=((0, '禁用'), (1, '启用')), default=1,
        verbose_name='菜单状态', help_text='菜单状态',
    )
    visible = models.SmallIntegerField(
        choices=((0, '不可见'), (1, '可见')), default=1,
        verbose_name='侧边栏中是否显示', help_text='侧边栏中是否显示',
    )
    cache = models.SmallIntegerField(
        choices=((0, '禁用'), (1, '启用')), default=0,
        verbose_name='是否页面缓存', help_text='是否页面缓存',
    )

    class Meta:
        db_table = 'system_menu'
        verbose_name = '菜单表'
        verbose_name_plural = verbose_name
        ordering = ('sort',)

    def __str__(self):
        return self.name


class AdminUser(CoreModel):
    """
    管理员用户模型

    与前端用户（apps.users.User）分离，专门用于后台管理。
    """
    username = models.CharField(
        max_length=50, unique=True, db_index=True,
        verbose_name='用户账号', help_text='用户账号',
    )
    password = models.CharField(
        max_length=128, verbose_name='密码', help_text='密码',
    )
    name = models.CharField(
        max_length=40, verbose_name='姓名', help_text='姓名',
    )
    email = models.EmailField(
        max_length=60, verbose_name='邮箱', null=True, blank=True, help_text='邮箱',
    )
    mobile = models.CharField(
        max_length=30, verbose_name='电话', null=True, blank=True, help_text='电话',
    )
    avatar = models.CharField(
        max_length=200, verbose_name='头像', null=True, blank=True, help_text='头像',
    )
    role = models.ManyToManyField(
        Role, verbose_name='关联角色', db_constraint=False, help_text='关联角色', blank=True,
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用', help_text='是否启用')
    is_superuser = models.BooleanField(default=False, verbose_name='是否超级管理员', help_text='是否超级管理员')
    last_login = models.DateTimeField(
        null=True, blank=True, verbose_name='最后登录时间', help_text='最后登录时间',
    )

    class Meta:
        db_table = 'system_admin_user'
        verbose_name = '管理员表'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)

    def __str__(self):
        return self.username

    # Django REST Framework 兼容属性
    @property
    def is_authenticated(self):
        """DRF 要求此属性来识别已认证用户"""
        return True

    @property
    def is_anonymous(self):
        return False

    def has_perm(self, perm, obj=None):
        return self.is_superuser

    def has_module_perms(self, app_label):
        return self.is_superuser


class OperationLog(CoreModel):
    """操作日志模型"""
    # 操作日志的创建人是后台管理员，覆盖 CoreModel 中指向前台用户的 creator
    creator = models.ForeignKey(
        'system.AdminUser', related_query_name='operation_log_query',
        null=True, blank=True, verbose_name='创建人', help_text='创建人',
        on_delete=models.SET_NULL, db_constraint=False,
    )
    request_modular = models.CharField(
        max_length=64, verbose_name='请求模块', null=True, blank=True, help_text='请求模块',
    )
    request_path = models.TextField(
        verbose_name='请求地址', null=True, blank=True, help_text='请求地址',
    )
    request_body = models.TextField(
        verbose_name='请求参数', null=True, blank=True, help_text='请求参数',
    )
    request_method = models.CharField(
        max_length=8, verbose_name='请求方式', null=True, blank=True, help_text='请求方式',
    )
    request_msg = models.TextField(
        verbose_name='操作说明', null=True, blank=True, help_text='操作说明',
    )
    request_ip = models.CharField(
        max_length=64, verbose_name='请求IP地址', null=True, blank=True, help_text='请求IP地址',
    )
    request_browser = models.CharField(
        max_length=64, verbose_name='请求浏览器', null=True, blank=True, help_text='请求浏览器',
    )
    response_code = models.CharField(
        max_length=32, verbose_name='响应状态码', null=True, blank=True, help_text='响应状态码',
    )
    request_os = models.CharField(
        max_length=64, verbose_name='操作系统', null=True, blank=True, help_text='操作系统',
    )
    json_result = models.TextField(
        verbose_name='返回信息', null=True, blank=True, help_text='返回信息',
    )
    status = models.BooleanField(
        default=False, verbose_name='响应状态', help_text='响应状态',
    )

    class Meta:
        db_table = 'system_operation_log'
        verbose_name = '操作日志'
        verbose_name_plural = verbose_name
        ordering = ('-create_datetime',)
