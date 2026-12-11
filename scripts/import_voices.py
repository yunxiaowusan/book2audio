#!/usr/bin/env python3
"""
导入音色数据脚本

将 voice_map.json 中的音色数据导入到 Django 数据库中。
"""
import os
import sys
import json

# 添加 admin_backend 目录到 Python 路径
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
admin_backend_dir = os.path.join(project_root, 'admin_backend')

sys.path.insert(0, admin_backend_dir)

# 设置 Django 环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'application.settings')

import django
django.setup()

from apps.novels.models import Voice


def import_voices():
    """导入音色数据"""
    voice_map_path = os.path.join(project_root, 'zhongzi', 'clone', 'voice_map.json')

    if not os.path.exists(voice_map_path):
        print(f"错误: voice_map.json 不存在于 {voice_map_path}")
        return

    with open(voice_map_path, 'r', encoding='utf-8') as f:
        voice_map = json.load(f)

    print(f"voice_map.json 中共有 {len(voice_map)} 个音色")

    # 统计导入结果
    created_count = 0
    updated_count = 0
    skipped_count = 0

    for voice_id, info in voice_map.items():
        if not isinstance(info, dict):
            skipped_count += 1
            continue

        # 解析音色信息
        tags = info.get('tags', [])
        name = info.get('name', voice_id)
        desc = info.get('description', '')

        # 根据标签判断性别
        gender = 2  # 未知
        if '女' in tags:
            gender = 0
        elif '男' in tags:
            gender = 1

        # 判断音色类型
        voice_type = 'system'
        if voice_id.startswith('custom_'):
            voice_type = 'custom'

        # 检查是否已存在
        try:
            voice = Voice.objects.get(voice_id=voice_id)
            # 更新现有记录
            voice.name = name
            voice.description = desc
            voice.gender = gender
            voice.voice_type = voice_type
            voice.tags = tags
            voice.save()
            updated_count += 1
        except Voice.DoesNotExist:
            # 创建新记录
            Voice.objects.create(
                voice_id=voice_id,
                name=name,
                description=desc,
                gender=gender,
                voice_type=voice_type,
                tags=tags,
                is_available=True,
            )
            created_count += 1

    print(f"导入完成:")
    print(f"  - 新增: {created_count}")
    print(f"  - 更新: {updated_count}")
    print(f"  - 跳过: {skipped_count}")
    print(f"  - 总计: {Voice.objects.count()}")


if __name__ == '__main__':
    import_voices()
