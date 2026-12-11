#!/usr/bin/env python
"""Django 管理脚本"""
import os
import sys


def main():
    """运行管理命令"""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'application.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "无法导入 Django。请确认已安装 Django 并配置了 PYTHONPATH 环境变量。"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
