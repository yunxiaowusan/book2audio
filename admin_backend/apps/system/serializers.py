# -*- coding: utf-8 -*-
"""
系统管理序列化器
"""
from rest_framework import serializers

from .models import AdminUser, Role, Menu, OperationLog


# ================================================= #
# ******************* 菜单序列化 ****************** #
# ================================================= #

class MenuSerializer(serializers.ModelSerializer):
    """菜单序列化器（含子菜单递归）"""
    children = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Menu
        fields = '__all__'

    def get_children(self, obj):
        """递归获取子菜单"""
        children = Menu.objects.filter(parent=obj, status=1).order_by('sort')
        if not children.exists():
            return []
        return MenuTreeSerializer(children, many=True).data


class MenuCreateUpdateSerializer(serializers.ModelSerializer):
    """菜单创建/更新序列化器"""
    class Meta:
        model = Menu
        fields = '__all__'


class MenuTreeSerializer(serializers.ModelSerializer):
    """菜单树形结构序列化器"""
    children = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Menu
        fields = ['id', 'parent', 'icon', 'name', 'sort', 'is_link',
                  'web_path', 'component', 'component_name', 'status',
                  'visible', 'cache', 'children']

    def get_children(self, obj):
        children = Menu.objects.filter(parent=obj, status=1).order_by('sort')
        if not children.exists():
            return []
        return MenuTreeSerializer(children, many=True).data


# ================================================= #
# ******************* 角色序列化 ****************** #
# ================================================= #

class RoleSerializer(serializers.ModelSerializer):
    """角色序列化器"""
    menu_ids = serializers.PrimaryKeyRelatedField(
        queryset=Menu.objects.all(), many=True, source='menu',
        required=False, help_text='关联菜单ID列表',
    )

    class Meta:
        model = Role
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime', 'update_datetime']

    def create(self, validated_data):
        """创建角色

        多对多字段不能直接赋值（Role.objects.create(menu=[...]) 会抛 TypeError），
        必须先建对象再 set()。update() 由 DRF 默认实现处理，无需覆写。
        """
        menus = validated_data.pop('menu', [])
        role = Role.objects.create(**validated_data)
        if menus:
            role.menu.set(menus)
        return role


class RoleListSerializer(serializers.ModelSerializer):
    """角色列表序列化器"""
    menu_count = serializers.SerializerMethodField(help_text='关联菜单数量')
    menu_ids = serializers.SerializerMethodField(help_text='关联菜单ID列表')

    class Meta:
        model = Role
        fields = ['id', 'name', 'key', 'sort', 'status', 'admin',
                  'remark', 'menu_count', 'menu_ids', 'create_datetime']

    def get_menu_count(self, obj):
        return obj.menu.count()

    def get_menu_ids(self, obj):
        return list(obj.menu.values_list('id', flat=True))


# ================================================= #
# *************** 管理员序列化器 ****************** #
# ================================================= #

class AdminUserSerializer(serializers.ModelSerializer):
    """管理员序列化器"""
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(), many=True, source='role',
        required=False, help_text='关联角色ID列表',
    )
    role_names = serializers.SerializerMethodField(help_text='角色名称列表')
    roles = serializers.SerializerMethodField(help_text='角色列表')
    menu_ids = serializers.SerializerMethodField(help_text='菜单ID列表')

    class Meta:
        model = AdminUser
        fields = ['id', 'username', 'name', 'email', 'mobile', 'avatar',
                  'role_ids', 'role_names', 'roles', 'menu_ids',
                  'is_active', 'is_superuser',
                  'last_login', 'create_datetime']
        read_only_fields = ['id', 'last_login', 'create_datetime']

    def get_role_names(self, obj):
        return list(obj.role.values_list('name', flat=True))

    def get_roles(self, obj):
        """角色列表（与登录接口返回结构保持一致）"""
        return [
            {'id': role['id'], 'name': role['name'], 'key': role['key']}
            for role in obj.role.values('id', 'name', 'key')
        ]

    def get_menu_ids(self, obj):
        """管理员可访问的菜单ID列表（取启用角色关联的菜单）"""
        menu_ids = obj.role.filter(status=1).values_list('menu__id', flat=True)
        return [menu_id for menu_id in menu_ids if menu_id]


class AdminUserCreateSerializer(serializers.ModelSerializer):
    """管理员创建序列化器"""
    password = serializers.CharField(write_only=True, min_length=6, help_text='密码')
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(), many=True, source='role',
        required=False, help_text='关联角色ID列表',
    )

    class Meta:
        model = AdminUser
        fields = ['id', 'username', 'password', 'name', 'email', 'mobile',
                  'avatar', 'role_ids', 'is_active', 'is_superuser']

    def create(self, validated_data):
        from django.contrib.auth.hashers import make_password
        roles = validated_data.pop('role', [])
        password = validated_data.pop('password')
        user = AdminUser(**validated_data)
        user.password = make_password(password)
        user.save()
        if roles:
            user.role.set(roles)
        return user


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    """管理员更新序列化器"""
    role_ids = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(), many=True, source='role',
        required=False, help_text='关联角色ID列表',
    )

    class Meta:
        model = AdminUser
        fields = ['id', 'name', 'email', 'mobile', 'avatar',
                  'role_ids', 'is_active', 'is_superuser']
        read_only_fields = ['id']


class ChangePasswordSerializer(serializers.Serializer):
    """修改密码序列化器"""
    old_password = serializers.CharField(required=True, help_text='旧密码')
    new_password = serializers.CharField(required=True, min_length=6, help_text='新密码')

    def validate_old_password(self, value):
        user = self.context['request'].user
        from django.contrib.auth.hashers import check_password
        if not check_password(value, user.password):
            raise serializers.ValidationError('旧密码不正确')
        return value


# ================================================= #
# *************** 操作日志序列化器 **************** #
# ================================================= #

class OperationLogSerializer(serializers.ModelSerializer):
    """操作日志序列化器"""
    # creator 是 FK，前端需要可读的操作人名称；creator 为空时回退空串
    creator_name = serializers.CharField(source='creator.username', read_only=True, default='')

    class Meta:
        model = OperationLog
        fields = '__all__'
        read_only_fields = ['id', 'create_datetime']
