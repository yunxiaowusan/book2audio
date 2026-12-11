# -*- coding: utf-8 -*-
"""
应用初始化

启用 pymysql 作为 MySQL 驱动的备选方案。
如果使用 mysqlclient 则无需此配置。
"""
try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:
    pass

# Celery 可选导入（未安装时不影响 Django 启动）
try:
    from .celery import app as celery_app
    __all__ = ('celery_app',)
except ImportError:
    __all__ = ()
