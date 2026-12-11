# -*- coding: utf-8 -*-
"""
自定义异常处理

统一拦截所有异常，返回标准格式的错误响应：
{
    "code": 4000,
    "msg": "错误信息",
    "data": null
}
"""
import logging
import traceback

from django.db.models import ProtectedError
from rest_framework import exceptions
from rest_framework.exceptions import (
    APIException as DRFAPIException,
    AuthenticationFailed,
    NotAuthenticated,
)
from rest_framework.views import exception_handler, set_rollback
from django.http.response import Http404

logger = logging.getLogger(__name__)


def _build_error_response(msg: str, code: int = 4000, data=None):
    """构建标准错误响应"""
    from rest_framework.response import Response
    return Response(
        {'code': code, 'msg': msg, 'data': data},
        status=200,
    )


def _extract_validation_error(detail) -> str:
    """
    从 DRF ValidationError 中提取可读的错误信息

    处理各种嵌套格式：
    - dict: {'field': ['error msg']}
    - list: ['error msg']
    - nested dict: {'field': {'non_field_errors': ['error msg']}}
    """
    if isinstance(detail, list):
        return str(detail[0])
    if isinstance(detail, dict):
        values_list = list(detail.values())
        keys_list = list(detail.keys())
        if not values_list:
            return str(detail)
        first_value = values_list[0]
        if isinstance(first_value, dict) and 'non_field_errors' in first_value:
            return f"{keys_list[0]}:{first_value['non_field_errors'][0]}"
        if isinstance(first_value, list):
            return f"{keys_list[0]}:{first_value[0]}"
        return str(detail)
    return str(detail)


def custom_exception_handler(ex, context):
    """
    统一异常拦截处理

    - 取消所有 500 异常响应，统一返回标准错误格式
    - 准确显示错误信息
    """
    msg = ''
    code = 4000
    response = exception_handler(ex, context)

    if isinstance(ex, AuthenticationFailed):
        code = 4001
        if 'User is inactive' in str(ex.detail):
            msg = '该账号已被禁用，请联系管理员'
        elif (response
              and response.data.get('detail') == 'Given token not valid for any token type'):
            msg = '身份认证已过期'
        else:
            msg = str(ex.detail)

    elif isinstance(ex, NotAuthenticated):
        code = 4001
        msg = str(ex.detail)

    elif isinstance(ex, exceptions.ValidationError):
        msg = _extract_validation_error(ex.detail)

    elif 'django.db.utils.IntegrityError' in str(type(ex)):
        msg = str(ex)
        if '(1062' in msg:
            msg = f'数据有重复，请检查后重试: {msg}'

    elif isinstance(ex, Http404):
        code = 404
        msg = '404错误：您访问的地址不存在'

    elif isinstance(ex, DRFAPIException):
        set_rollback()
        msg = str(ex.detail)

    elif isinstance(ex, ProtectedError):
        set_rollback()
        msg = '删除失败：该条数据与其他数据有相关绑定'

    elif isinstance(ex, Exception):
        logger.error(traceback.format_exc())
        msg = str(ex)

    return _build_error_response(msg=msg, code=code)
