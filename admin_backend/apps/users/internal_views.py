# -*- coding: utf-8 -*-
"""
内部 API 视图

供 FastAPI 后端通过内网调用，获取用户/订单/消费数据。
使用 X-Internal-Key 进行服务间认证，不走 JWT。
"""
import json
import logging
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.conf import settings

from .models import User, SocialAuth, RealNameVerification

logger = logging.getLogger(__name__)


def _check_internal_key(request):
    """验证内部 API 密钥"""
    key = request.META.get('HTTP_X_INTERNAL_KEY', '')
    valid_keys = getattr(settings, 'INTERNAL_API_KEYS', [])
    if not valid_keys:
        return True  # 开发模式允许无 key
    return key in valid_keys


def _json_response(data, code=200):
    return JsonResponse({'code': code, 'data': data}, status=200 if code == 200 else 400)


def _parse_body(request):
    try:
        return json.loads(request.body) if request.body else {}
    except json.JSONDecodeError:
        return {}


def _fen_to_yuan(amount_fen):
    """分转元，返回 Decimal（元）；无效或非正数返回 None"""
    if amount_fen is None:
        return None
    try:
        value = Decimal(str(amount_fen))
    except (InvalidOperation, TypeError, ValueError):
        return None
    try:
        amount = (value / Decimal('100')).quantize(Decimal('0.01'))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if amount <= 0:
        return None
    return amount


def _get_int_param(request, name, default, minimum=1, maximum=None):
    """读取整数 query 参数（带上下限保护）"""
    try:
        value = int(request.GET.get(name, default))
    except (TypeError, ValueError):
        value = default
    value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


@method_decorator(csrf_exempt, name='dispatch')
class VerifyTokenView(View):
    """验证 JWT token，返回用户信息"""

    def post(self, request):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        data = _parse_body(request)
        user_id = data.get('user_id')
        if not user_id:
            return _json_response({'error': 'Missing user_id'}, 400)

        try:
            user = User.objects.get(id=user_id, is_delete=False, is_active=True)
        except User.DoesNotExist:
            return _json_response({'error': 'User not found or inactive'}, 404)

        return _json_response({
            'id': user.id,
            'username': user.username,
            'nickname': user.nickname,
            'mobile': user.mobile,
            'email': user.email,
            'avatar': user.avatar,
            'balance': float(user.balance),
            'gender': user.gender,
            'identity': user.identity,
            'is_active': user.is_active,
        })


@method_decorator(csrf_exempt, name='dispatch')
class UserByMobileView(View):
    """按手机号查找或创建用户"""

    def post(self, request):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        data = _parse_body(request)
        mobile = data.get('mobile')
        if not mobile:
            return _json_response({'error': 'Missing mobile'}, 400)

        user = User.objects.filter(mobile=mobile, is_delete=False).first()
        if user:
            return _json_response({'found': True, 'user_id': user.id})

        # 自动创建用户
        username = data.get('username', mobile)
        nickname = data.get('nickname', f'用户{mobile[-4:]}')
        user = User.objects.create_user(
            username=username,
            mobile=mobile,
            nickname=nickname,
            password=None,
        )
        user.set_unusable_password()
        user.save()
        return _json_response({'found': False, 'user_id': user.id})


@method_decorator(csrf_exempt, name='dispatch')
class UserByEmailView(View):
    """按邮箱查找或创建用户"""

    def post(self, request):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        data = _parse_body(request)
        email = data.get('email')
        if not email:
            return _json_response({'error': 'Missing email'}, 400)

        user = User.objects.filter(email=email, is_delete=False).first()
        if user:
            return _json_response({'found': True, 'user_id': user.id})

        username = data.get('username', email.split('@')[0])
        nickname = data.get('nickname', username)
        user = User.objects.create_user(
            username=username,
            email=email,
            nickname=nickname,
            password=None,
        )
        user.set_unusable_password()
        user.save()
        return _json_response({'found': False, 'user_id': user.id})


@method_decorator(csrf_exempt, name='dispatch')
class UserBySocialView(View):
    """按社交账号查找或创建用户"""

    def post(self, request):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        data = _parse_body(request)
        provider = data.get('provider')
        uid = data.get('uid')
        if not provider or not uid:
            return _json_response({'error': 'Missing provider or uid'}, 400)

        social = SocialAuth.objects.filter(provider=provider, open_id=uid).first()
        if social:
            return _json_response({'found': True, 'user_id': social.user_id})

        # 创建新用户
        username = data.get('username', f'{provider}_{uid[:8]}')
        nickname = data.get('nickname', username)
        user = User.objects.create_user(
            username=username,
            nickname=nickname,
            password=None,
        )
        user.set_unusable_password()
        user.save()

        SocialAuth.objects.create(
            user=user,
            provider=provider,
            open_id=uid,
            extra_data=json.dumps(data.get('extra_data', {})),
        )
        return _json_response({'found': False, 'user_id': user.id})


@method_decorator(csrf_exempt, name='dispatch')
class RegisterView(View):
    """注册新用户"""

    def post(self, request):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        data = _parse_body(request)
        username = data.get('username')
        password = data.get('password')
        if not username or not password:
            return _json_response({'error': 'Missing username or password'}, 400)

        if User.objects.filter(username=username).exists():
            return _json_response({'error': 'Username already exists'}, 409)

        mobile = data.get('mobile')
        email = data.get('email')
        if mobile and User.objects.filter(mobile=mobile).exists():
            return _json_response({'error': 'Mobile already registered'}, 409)
        if email and User.objects.filter(email=email).exists():
            return _json_response({'error': 'Email already registered'}, 409)

        user = User.objects.create_user(
            username=username,
            password=password,
            mobile=mobile,
            email=email,
            nickname=data.get('nickname', username),
        )
        return _json_response({'user_id': user.id})


@method_decorator(csrf_exempt, name='dispatch')
class UserProfileView(View):
    """获取/更新用户资料"""

    def get(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        try:
            user = User.objects.get(id=user_id, is_delete=False)
        except User.DoesNotExist:
            return _json_response({'error': 'User not found'}, 404)

        return _json_response({
            'id': user.id,
            'username': user.username,
            'nickname': user.nickname,
            'mobile': user.mobile,
            'email': user.email,
            'avatar': user.avatar,
            'balance': float(user.balance),
            'gender': user.gender,
            'identity': user.identity,
            'is_active': user.is_active,
            'last_login': user.last_login.isoformat() if user.last_login else None,
            'create_datetime': user.date_joined.isoformat() if user.date_joined else None,
        })

    def put(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        try:
            user = User.objects.get(id=user_id, is_delete=False)
        except User.DoesNotExist:
            return _json_response({'error': 'User not found'}, 404)

        data = _parse_body(request)
        for field in ['nickname', 'avatar', 'mobile', 'email']:
            if field in data:
                setattr(user, field, data[field])
        user.save()
        return _json_response({'ok': True})


@method_decorator(csrf_exempt, name='dispatch')
class UserOrdersView(View):
    """查询用户订单（支持分页）"""

    def get(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        from apps.orders.models import Order
        page = _get_int_param(request, 'page', 1, minimum=1)
        page_size = _get_int_param(request, 'page_size', 20, minimum=1, maximum=100)

        # 订单类型过滤：recharge=充值订单；consumption=消费类订单（非充值）；空/all=全部
        order_type = (request.GET.get('order_type') or '').strip().lower()
        if order_type in ('', 'all'):
            order_type = ''
        elif order_type not in ('recharge', 'consumption'):
            return _json_response({'error': 'order_type 只能是 recharge 或 consumption'}, 400)

        queryset = Order.objects.filter(user_id=user_id).order_by('-create_datetime')
        if order_type == 'recharge':
            queryset = queryset.filter(order_type='recharge')
        elif order_type == 'consumption':
            queryset = queryset.exclude(order_type='recharge')
        total = queryset.count()
        offset = (page - 1) * page_size
        orders = queryset[offset:offset + page_size]
        items = [{
            'id': o.id,
            'order_no': o.order_no,
            'order_type': o.order_type,
            'title': o.title,
            'description': o.description,
            'amount': float(o.amount),
            'actual_amount': float(o.actual_amount) if o.actual_amount is not None else None,
            'status': o.status,
            'payment_method': o.payment_method,
            'paid_at': o.paid_at.isoformat() if o.paid_at else None,
            'create_datetime': o.create_datetime.isoformat() if o.create_datetime else None,
        } for o in orders]
        return _json_response({
            'items': items,
            'total': total,
            'page': page,
            'page_size': page_size,
        })


@method_decorator(csrf_exempt, name='dispatch')
class UserConsumptionView(View):
    """查询用户消费记录"""

    def get(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        from apps.orders.models import ConsumptionRecord
        records = ConsumptionRecord.objects.filter(user_id=user_id).order_by('-create_datetime')[:50]
        data = [{
            'id': r.id,
            'amount': float(r.amount),
            'balance_before': float(r.balance_before) if r.balance_before is not None else None,
            'balance_after': float(r.balance_after) if r.balance_after is not None else None,
            'description': r.description,
            'create_datetime': r.create_datetime.isoformat() if r.create_datetime else None,
        } for r in records]
        return _json_response(data)


@method_decorator(csrf_exempt, name='dispatch')
class RechargeCreateView(View):
    """创建充值订单（供 FastAPI 支付流程调用）

    POST /internal/user/{user_id}/recharge/create/
    body: {order_no, amount_fen, pay_method, title, description}
    """

    def post(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        from apps.orders.models import Order, RechargeRecord

        data = _parse_body(request)
        order_no = (data.get('order_no') or '').strip()
        if not order_no:
            return _json_response({'error': 'Missing order_no'}, 400)

        try:
            user = User.objects.get(id=user_id, is_delete=False)
        except User.DoesNotExist:
            return _json_response({'error': 'User not found'}, 404)

        # amount_fen 单位为分，模型金额单位为元
        amount = _fen_to_yuan(data.get('amount_fen'))
        if amount is None:
            return _json_response({'error': 'Invalid amount_fen'}, 400)

        pay_method = data.get('pay_method') or 'wechat'
        if pay_method not in ('wechat', 'alipay'):
            return _json_response({'error': 'Invalid pay_method'}, 400)

        title = data.get('title') or '余额充值'
        description = data.get('description') or '余额充值'

        if Order.objects.filter(order_no=order_no).exists():
            return _json_response({'error': '订单号已存在'}, 409)

        try:
            with transaction.atomic():
                order = Order.objects.create(
                    order_no=order_no,
                    user=user,
                    order_type='recharge',
                    title=title,
                    description=description,
                    amount=amount,
                    actual_amount=amount,
                    status=0,
                    payment_method=pay_method,
                )
                RechargeRecord.objects.create(
                    user=user,
                    order_no=order_no,
                    amount=amount,
                    payment_method=pay_method,
                    status=0,
                    description=description,
                )
        except IntegrityError:
            return _json_response({'error': '订单号已存在'}, 409)

        return _json_response({
            'order_id': order.id,
            'order_no': order.order_no,
            'amount': str(order.amount),
            'status': order.status,
        })


@method_decorator(csrf_exempt, name='dispatch')
class RechargePaidView(View):
    """充值订单支付回调（幂等，重复调用不会重复加余额）

    POST /internal/user/{user_id}/recharge/paid/
    body: {order_no, transaction_id, channel_code}
    """

    def post(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        from apps.orders.models import Order, RechargeRecord

        data = _parse_body(request)
        order_no = (data.get('order_no') or '').strip()
        if not order_no:
            return _json_response({'error': 'Missing order_no'}, 400)

        transaction_id = data.get('transaction_id')
        channel_code = data.get('channel_code')

        with transaction.atomic():
            order = Order.objects.filter(order_no=order_no).first()
            if order is None:
                return _json_response({'error': 'Order not found'}, 404)

            if str(order.user_id) != str(user_id):
                # 路径用户与订单归属不一致时，仍以订单归属用户为准加余额
                logger.warning(
                    '充值回调用户不匹配: path=%s order=%s owner=%s',
                    user_id, order_no, order.user_id,
                )

            owner = User.objects.get(id=order.user_id)

            # 幂等：订单已支付则不再加余额
            if order.status == 1:
                return _json_response({
                    'paid': False,
                    'already': True,
                    'balance': str(owner.balance),
                    'order_status': order.status,
                })

            # 只有「待支付」可以入账；已取消/已退款/已完成等状态一律拒绝，
            # 避免异常状态下错误加钱。HTTP 仍为 200，保持调用方契约不变。
            if order.status != 0:
                return _json_response({
                    'paid': False,
                    'already': False,
                    'balance': str(owner.balance),
                    'order_status': order.status,
                    'error': f'订单当前状态不可入账（status={order.status}）',
                })

            now = timezone.now()
            # 条件更新（CAS）：即使在 SQLite 这类没有行锁的库上，
            # 并发回调也只有一个请求能把 status 从 0 改成 1。
            updated = Order.objects.filter(pk=order.pk, status=0).update(
                status=1,
                paid_at=now,
                actual_amount=order.actual_amount or order.amount,
                update_datetime=now,
            )
            if updated == 0:
                # 并发下已被另一个请求入账，按幂等返回，不重复加钱
                owner.refresh_from_db()
                return _json_response({
                    'paid': False,
                    'already': True,
                    'balance': str(owner.balance),
                    'order_status': 1,
                })
            order.status = 1

            # 更新对应的充值记录（优先按 order_no 精确匹配）
            recharge = RechargeRecord.objects.filter(order_no=order.order_no).first()
            if recharge is None:
                recharge = RechargeRecord.objects.filter(
                    user_id=order.user_id,
                    status=0,
                    amount=order.amount,
                    payment_method=order.payment_method,
                ).order_by('-create_datetime').first()
            if recharge is not None:
                recharge.status = 1
                if transaction_id:
                    recharge.transaction_id = transaction_id
                recharge.save(update_fields=['status', 'transaction_id', 'update_datetime'])

            # 余额用 F() 原子累加，避免「读-改-写」在并发下丢更新
            User.objects.filter(pk=owner.pk).update(
                balance=F('balance') + order.amount,
                update_datetime=now,
            )
            owner.refresh_from_db()
            balance = str(owner.balance)

        return _json_response({
            'paid': True,
            'already': False,
            'balance': balance,
            'order_status': order.status,
        })


@method_decorator(csrf_exempt, name='dispatch')
class RechargeByOrderView(View):
    """按订单号反查充值订单（支付回调需要据此找到用户）

    GET /internal/user/recharge/by-order/{order_no}/
    """

    def get(self, request, order_no):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        from apps.orders.models import Order

        order = Order.objects.filter(order_no=order_no).first()
        if order is None:
            return _json_response({'error': 'Order not found'}, 404)

        return _json_response({
            'order_no': order.order_no,
            'user_id': str(order.user_id),
            'amount': str(order.amount),
            'status': order.status,
            'pay_method': order.payment_method,
        })


@method_decorator(csrf_exempt, name='dispatch')
class UserRealNameView(View):
    """查询/提交用户实名认证

    GET  /internal/user/{user_id}/real-name/  查询最新一条实名记录
    POST /internal/user/{user_id}/real-name/  提交实名认证
    body: {real_name, id_card}
    """

    @staticmethod
    def _latest(user_id):
        """取该用户最新一条实名认证记录（按创建时间倒序，无则按 id）"""
        return RealNameVerification.objects.filter(user_id=user_id).order_by(
            '-create_datetime', '-id'
        ).first()

    def get(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        try:
            User.objects.get(id=user_id, is_delete=False)
        except User.DoesNotExist:
            return _json_response({'error': 'User not found'}, 404)

        record = self._latest(user_id)
        if record is None:
            return _json_response({
                'exists': False,
                'status': None,
                'real_name': None,
                'reject_reason': None,
                'update_datetime': None,
            })

        return _json_response({
            'exists': True,
            'status': record.status,
            'real_name': record.real_name,
            'reject_reason': record.reject_reason,
            'update_datetime': record.update_datetime.isoformat() if record.update_datetime else None,
        })

    def post(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        data = _parse_body(request)
        real_name = (data.get('real_name') or '').strip()
        id_card = (data.get('id_card') or '').strip()
        if not real_name or not id_card:
            return _json_response({'error': 'Missing real_name or id_card'}, 400)

        try:
            user = User.objects.get(id=user_id, is_delete=False)
        except User.DoesNotExist:
            return _json_response({'error': 'User not found'}, 404)

        latest = self._latest(user_id)
        if latest is not None and latest.status in (0, 1):
            # 待审核或已通过时不允许重复提交
            return _json_response({'error': '实名认证已提交或已通过'}, 409)

        # 已拒绝或从未提交：新建一条，保留历史审核记录
        record = RealNameVerification.objects.create(
            user=user,
            real_name=real_name,
            id_card=id_card,
            status=0,
        )

        return _json_response({
            'id': str(record.id),
            'status': record.status,
        })


@method_decorator(csrf_exempt, name='dispatch')
class UserChangePasswordView(View):
    """修改密码（校验原密码）

    POST /internal/user/{user_id}/change-password/
    body: {old_password, new_password}
    """

    def post(self, request, user_id):
        if not _check_internal_key(request):
            return _json_response({'error': 'Invalid API Key'}, 401)

        data = _parse_body(request)
        old_password = data.get('old_password') or ''
        new_password = data.get('new_password') or ''

        if len(new_password) < 6:
            return _json_response({'error': '新密码长度不能少于 6 位'}, 400)

        try:
            user = User.objects.get(id=user_id, is_delete=False)
        except User.DoesNotExist:
            return _json_response({'error': 'User not found'}, 404)

        # 手机号/邮箱验证码创建的用户没有可用密码，不能走「原密码」校验
        if not user.has_usable_password():
            return _json_response({'error': '当前账号未设置密码，请使用验证码登录'}, 400)

        if not user.check_password(old_password):
            return _json_response({'error': '原密码不正确'}, 400)

        user.set_password(new_password)
        user.save(update_fields=['password', 'update_datetime'])
        return _json_response({'ok': True})
