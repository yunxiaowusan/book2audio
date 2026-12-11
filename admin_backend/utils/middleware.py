# -*- coding: utf-8 -*-
"""
API 日志中间件

记录所有 API 请求的操作日志，包括：
- 请求 IP、路径、方法、参数
- 响应状态码
- 操作用户
- 操作系统和浏览器信息
"""
import json
import logging

from django.conf import settings
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)


def _get_request_ip(request) -> str:
    """获取请求的真实 IP 地址"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def _get_request_data(request) -> dict:
    """获取请求参数"""
    try:
        if request.method in ('POST', 'PUT', 'PATCH'):
            body = request.body.decode('utf-8')
            if body:
                return json.loads(body)
        return dict(request.GET)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _get_user_agent_info(request) -> tuple:
    """从 User-Agent 提取操作系统和浏览器信息"""
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    # 简单提取，后续可引入 user_agents 库做更精确的解析
    os_info = 'unknown'
    browser = 'unknown'
    ua_lower = user_agent.lower()
    if 'windows' in ua_lower:
        os_info = 'Windows'
    elif 'mac' in ua_lower:
        os_info = 'macOS'
    elif 'linux' in ua_lower:
        os_info = 'Linux'
    elif 'android' in ua_lower:
        os_info = 'Android'
    elif 'iphone' in ua_lower or 'ipad' in ua_lower:
        os_info = 'iOS'

    if 'chrome' in ua_lower and 'edg' not in ua_lower:
        browser = 'Chrome'
    elif 'firefox' in ua_lower:
        browser = 'Firefox'
    elif 'safari' in ua_lower and 'chrome' not in ua_lower:
        browser = 'Safari'
    elif 'edg' in ua_lower:
        browser = 'Edge'

    return os_info, browser


def _get_log_creator(user):
    """操作日志的创建人必须是后台管理员（system.AdminUser），其他情况返回 None"""
    if user is None:
        return None
    try:
        from apps.system.models import AdminUser
    except Exception:
        return None
    return user if isinstance(user, AdminUser) else None


def _mask_sensitive_data(data: dict) -> dict:
    """对敏感字段进行掩码处理"""
    if not isinstance(data, dict):
        return data
    masked = data.copy()
    sensitive_fields = ['password', 'old_password', 'new_password', 'token', 'secret']
    for field in sensitive_fields:
        if field in masked and isinstance(masked[field], str):
            masked[field] = '*' * len(masked[field])
    return masked


class ApiLoggingMiddleware(MiddlewareMixin):
    """
    API 访问日志记录中间件

    通过 settings 中的以下配置控制：
    - API_LOG_ENABLE: 全局开关
    - API_LOG_METHODS: 需要记录的请求方法列表，或 'ALL'
    """

    def __init__(self, get_response=None):
        super().__init__(get_response)
        self.enable = getattr(settings, 'API_LOG_ENABLE', False)
        self.methods = getattr(settings, 'API_LOG_METHODS', set())
        self.request_modular = ''

    def process_view(self, request, view_func, view_args, view_kwargs):
        """在视图执行前，获取请求对应的模块名称"""
        # 模块名挂在 request 上，避免多线程共享中间件实例造成串号
        request.request_modular = ''
        if hasattr(view_func, 'cls') and hasattr(view_func.cls, 'queryset'):
            if self.enable:
                if self.methods == 'ALL' or request.method in self.methods:
                    queryset = view_func.cls.queryset
                    if queryset is not None:
                        request.request_modular = str(queryset.model._meta.verbose_name)
        return None

    def process_request(self, request):
        """在请求处理前，记录请求基础信息"""
        request.request_ip = _get_request_ip(request)
        request.request_data = _get_request_data(request)
        request.request_path = request.path

    def process_response(self, request, response):
        """在响应返回后，记录操作日志"""
        if not self.enable:
            return response

        if self.methods != 'ALL' and request.method not in self.methods:
            return response

        # 静态资源与媒体文件不记录操作日志
        req_path = getattr(request, 'path', '') or ''
        if req_path.startswith('/static/') or req_path.startswith('/media/'):
            return response

        try:
            body = getattr(request, 'request_data', {})
            body = _mask_sensitive_data(body)

            # 尝试从响应中提取 JSON 数据
            response_data = {}
            if hasattr(response, 'data') and isinstance(response.data, dict):
                response_data = response.data
            elif hasattr(response, 'content'):
                try:
                    content = json.loads(response.content.decode())
                    if isinstance(content, dict):
                        response_data = content
                except (json.JSONDecodeError, UnicodeDecodeError):
                    pass

            os_info, browser = _get_user_agent_info(request)
            user = request.user if hasattr(request, 'user') and request.user.is_authenticated else None

            code = response_data.get('code')
            log_data = {
                'request_ip': getattr(request, 'request_ip', 'unknown'),
                'request_method': request.method,
                'request_path': getattr(request, 'request_path', ''),
                'request_body': json.dumps(body, ensure_ascii=False) if body else '',
                'response_code': code,
                'request_os': os_info,
                'request_browser': browser,
                # 有业务码时按业务码判断，无业务码（原生 DRF 响应）时按 HTTP 状态判断
                'status': (code in (2000, 200)) if code is not None else (response.status_code < 400),
                'json_result': json.dumps(
                    {'code': code, 'msg': response_data.get('msg')}, ensure_ascii=False,
                ),
            }

            # 同时输出到日志文件
            logger.info(
                'API日志 | 用户: %s | 方法: %s | 路径: %s | IP: %s | 状态: %s',
                user,
                log_data['request_method'],
                log_data['request_path'],
                log_data['request_ip'],
                '成功' if log_data['status'] else '失败',
            )

            # 写入数据库操作日志
            try:
                from apps.system.models import OperationLog
                OperationLog.objects.create(
                    creator=_get_log_creator(user),
                    request_modular=getattr(request, 'request_modular', ''),
                    **log_data,
                )
            except Exception as e:
                logger.error('操作日志写入失败: %s', str(e))

        except Exception as e:
            logger.error('API日志记录失败: %s', str(e))

        finally:
            self.request_modular = ''

        return response
