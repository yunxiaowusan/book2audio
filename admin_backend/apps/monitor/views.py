# -*- coding: utf-8 -*-
"""
系统监控视图

提供以下功能：
- 系统信息（CPU、内存、磁盘使用情况）
- 服务状态（FastAPI 服务、VoxCPM2 模型状态）
- 数据库统计
"""
import platform
import logging

from django.conf import settings
from django.db import connection
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response

logger = logging.getLogger(__name__)


class SystemInfoView(APIView):
    """
    系统信息

    GET /api/monitor/system_info/

    返回服务器的 CPU、内存、磁盘使用情况。
    需要安装 psutil 库：pip install psutil
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            import psutil

            # CPU 信息
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            cpu_freq = psutil.cpu_freq()

            # 内存信息
            memory = psutil.virtual_memory()

            # 磁盘信息（Windows 和 Linux 根路径不同）
            disk_path = 'C:\\' if platform.system() == 'Windows' else '/'
            disk = psutil.disk_usage(disk_path)

            # GPU 信息
            gpu_info = self._get_gpu_info()

            data = {
                'platform': {
                    'system': platform.system(),
                    'release': platform.release(),
                    'version': platform.version(),
                    'machine': platform.machine(),
                    'python_version': platform.python_version(),
                },
                'cpu': {
                    'percent': cpu_percent,
                    'count': cpu_count,
                    'freq_current': round(cpu_freq.current, 2) if cpu_freq else None,
                    'freq_max': round(cpu_freq.max, 2) if cpu_freq else None,
                },
                'memory': {
                    'total': round(memory.total / (1024 ** 3), 2),
                    'used': round(memory.used / (1024 ** 3), 2),
                    'available': round(memory.available / (1024 ** 3), 2),
                    'percent': memory.percent,
                },
                'disk': {
                    'total': round(disk.total / (1024 ** 3), 2),
                    'used': round(disk.used / (1024 ** 3), 2),
                    'free': round(disk.free / (1024 ** 3), 2),
                    'percent': disk.percent,
                },
                'gpu': gpu_info,
            }

            return Response({'code': 2000, 'msg': 'success', 'data': data})

        except ImportError:
            return Response({
                'code': 4000,
                'msg': 'psutil 未安装，请执行 pip install psutil',
                'data': None,
            })
        except Exception as e:
            logger.error('获取系统信息失败: %s', str(e))
            return Response({
                'code': 4000,
                'msg': f'获取系统信息失败: {str(e)}',
                'data': None,
            })

    @staticmethod
    def _get_gpu_info() -> dict:
        """获取 GPU 信息（使用 PyTorch CUDA）"""
        try:
            import torch
            if not torch.cuda.is_available():
                return {'available': False, 'message': 'CUDA 不可用'}

            device_count = torch.cuda.device_count()
            gpus = []

            for i in range(device_count):
                # 获取 GPU 名称
                name = torch.cuda.get_device_name(i)

                # 获取显存信息
                mem_info = torch.cuda.mem_get_info(i)
                free_mem = mem_info[0]  # 可用显存（字节）
                total_mem = mem_info[1]  # 总显存（字节）
                used_mem = total_mem - free_mem

                # 获取 GPU 利用率（通过显存使用率近似）
                # PyTorch 没有直接提供 GPU 利用率 API，使用显存使用率作为参考
                memory_percent = round((used_mem / total_mem) * 100, 1) if total_mem > 0 else 0

                # 尝试获取更详细的利用率信息（需要 pynvml）
                gpu_util = None
                try:
                    import pynvml
                    pynvml.nvmlInit()
                    handle = pynvml.nvmlDeviceGetHandleByIndex(i)
                    util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                    gpu_util = util.gpu  # GPU 算力利用率（%）
                    pynvml.nvmlShutdown()
                except Exception:
                    pass

                gpus.append({
                    'index': i,
                    'name': name,
                    'memory': {
                        'total': round(total_mem / (1024 ** 3), 2),  # GB
                        'used': round(used_mem / (1024 ** 3), 2),    # GB
                        'free': round(free_mem / (1024 ** 3), 2),    # GB
                        'percent': memory_percent,
                    },
                    'utilization': gpu_util,  # GPU 算力利用率（%），None 表示无法获取
                })

            return {
                'available': True,
                'count': device_count,
                'cuda_version': torch.version.cuda,
                'gpus': gpus,
            }
        except ImportError:
            return {'available': False, 'message': 'PyTorch 未安装'}
        except Exception as e:
            return {'available': False, 'message': str(e)}


class ServiceStatusView(APIView):
    """
    服务状态

    GET /api/monitor/service_status/

    检查相关服务的运行状态：
    - Django 后台管理服务
    - FastAPI 小说 TTS 服务
    - VoxCPM2 模型服务
    - Redis 缓存服务
    - MySQL 数据库
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        services = {}

        # Django 服务状态（自身）
        services['django_admin'] = {
            'name': 'Django 后台管理',
            'status': 'running',
            'host': request.get_host(),
        }

        # FastAPI 服务状态
        api_port = getattr(settings, 'API_PORT', 8001)
        services['fastapi'] = self._check_http_service(
            f'http://127.0.0.1:{api_port}/api/health',
            'FastAPI 小说 TTS 服务',
        )

        # Redis 状态
        services['redis'] = self._check_redis()

        # 数据库状态
        services['database'] = self._check_database()

        # 数据库统计
        db_stats = self._get_database_stats()
        services['database_stats'] = db_stats

        return Response({'code': 2000, 'msg': 'success', 'data': services})

    @staticmethod
    def _check_http_service(url: str, name: str) -> dict:
        """检查 HTTP 服务是否可达"""
        try:
            import requests
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                return {'name': name, 'status': 'running', 'url': url}
            return {'name': name, 'status': 'error', 'detail': f'HTTP {resp.status_code}'}
        except ImportError:
            return {'name': name, 'status': 'unknown', 'detail': 'requests 未安装'}
        except Exception as e:
            return {'name': name, 'status': 'offline', 'detail': str(e)}

    @staticmethod
    def _check_redis() -> dict:
        """检查 Redis 连接"""
        try:
            from django_redis import get_redis_connection
            conn = get_redis_connection('default')
            conn.ping()
            return {'name': 'Redis 缓存', 'status': 'running'}
        except Exception as e:
            return {'name': 'Redis 缓存', 'status': 'offline', 'detail': str(e)}

    @staticmethod
    def _check_database() -> dict:
        """检查数据库连接"""
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
            return {'name': 'MySQL 数据库', 'status': 'running'}
        except Exception as e:
            return {'name': 'MySQL 数据库', 'status': 'offline', 'detail': str(e)}

    @staticmethod
    def _get_database_stats() -> dict:
        """获取数据库表统计"""
        stats = {}
        try:
            from apps.users.models import User
            from apps.novels.models import Novel, Chapter
            from apps.orders.models import Order

            stats['users'] = User.objects.filter(is_delete=False).count()
            stats['novels'] = Novel.objects.count()
            stats['chapters'] = Chapter.objects.count()
            stats['orders'] = Order.objects.count()
        except Exception as e:
            stats['error'] = str(e)
        return stats
