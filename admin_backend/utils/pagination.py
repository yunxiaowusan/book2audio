# -*- coding: utf-8 -*-
"""
自定义分页器

提供统一的分页响应格式：
{
    "code": 2000,
    "msg": "success",
    "data": {
        "page": 1,
        "total": 100,
        "limit": 10,
        "data": [...]
    }
}
"""
from collections import OrderedDict

from django.core.paginator import Paginator as DjangoPaginator, EmptyPage, InvalidPage
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class CustomPagination(PageNumberPagination):
    """
    自定义分页器

    - 默认每页 10 条
    - 通过 query 参数 `limit` 控制每页数量
    - 最大每页 999 条
    - 超出页码范围时返回空列表而非 404 错误
    """
    page_size = 10
    page_size_query_param = 'limit'
    max_page_size = 999
    django_paginator_class = DjangoPaginator

    # 记录当前 paginator 和 page_number，用于 get_paginated_response
    _paginator = None
    _page_number = 1

    def paginate_queryset(self, queryset, request, view=None):
        """重写分页方法，超出页码范围时返回空列表"""
        page_size = self.get_page_size(request)
        if not page_size:
            return None
        paginator = self.django_paginator_class(queryset, page_size)
        self._paginator = paginator
        page_number = self.get_page_number(request, paginator)
        self._page_number = page_number
        try:
            self.page = paginator.page(page_number)
        except InvalidPage:
            # 超出页码范围：创建空 Page 对象以保持 .paginator 属性可用
            self.page = EmptyPage(paginator, page_number)
            self.page.object_list = []

        if paginator.num_pages > 1 and self.template is not None:
            self.display_page_controls = True

        self.request = request
        return list(self.page)

    def get_paginated_response(self, data):
        """返回统一格式的分页响应"""
        paginator = self._paginator
        current_page = self._page_number
        limit = int(self.get_page_size(self.request)) or 10
        total = paginator.count if paginator else 0

        return Response(OrderedDict([
            ('code', 2000),
            ('msg', 'success' if data else '暂无数据'),
            ('data', OrderedDict([
                ('page', current_page),
                ('total', total),
                ('limit', limit),
                ('data', data),
            ])),
        ]))
