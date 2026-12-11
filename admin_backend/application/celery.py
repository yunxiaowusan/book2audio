# -*- coding: utf-8 -*-
"""
Celery 应用配置

用于异步任务处理，如：
- 音色批量生成
- 长章节异步合成
- 定时任务调度
"""
import os

from celery import Celery

# 设置 Django 设置模块
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'application.settings')

# 创建 Celery 实例
app = Celery('novel_tts_admin')

# 从 Django 配置中加载 Celery 配置（以 CELERY_ 为前缀）
app.config_from_object('django.conf:settings', namespace='CELERY')

# 自动发现所有已注册 app 中的 tasks.py
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """调试任务，用于验证 Celery 配置是否正确"""
    print(f'Request: {self.request!r}')
