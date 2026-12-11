# -*- coding: utf-8 -*-
"""
小说朗读后台管理 - Django 配置文件

从上层目录的 config.json 读取数据库和 Redis 等配置。
"""
import os
import sys
import json
from pathlib import Path
from datetime import timedelta

# ================================================= #
# ******************** 路径配置 ******************** #
# ================================================= #

# 项目根目录（admin_backend/）
BASE_DIR = Path(__file__).resolve().parent.parent

# 上层项目根目录（xiaoshuo/）
PROJECT_ROOT = BASE_DIR.parent

# 将 apps 目录加入 Python 路径
sys.path.insert(0, os.path.join(BASE_DIR, 'apps'))
sys.path.insert(1, os.path.join(BASE_DIR, 'utils'))

# ================================================= #
# ******************** 动态配置 ******************** #
# ================================================= #

# 从上层项目的 config.json 读取配置
_config_path = os.path.join(PROJECT_ROOT, 'config.json')
_config = {}
if os.path.exists(_config_path):
    with open(_config_path, 'r', encoding='utf-8') as _f:
        _config = json.load(_f)

# 数据库配置 - 从嵌套结构读取，支持 MySQL → SQLite 回退
_db_config = _config.get('database', {})
DATABASE_NAME = _db_config.get('database', 'novel_tts')
# 注意：.get('user', 'root') 在值为空字符串时返回空串而非默认值，需要显式处理
DATABASE_USER = _db_config.get('user') or 'root'
DATABASE_PASSWORD = _db_config.get('password') or ''
DATABASE_HOST = _db_config.get('host') or '127.0.0.1'
DATABASE_PORT = _db_config.get('port') or 3306
DATABASE_CHARSET = _db_config.get('charset') or 'utf8mb4'
DATABASE_CONN_MAX_AGE = _config.get('database_conn_max_age', 60)

# 测试 MySQL 连接，失败则回退到 SQLite
_sqlite_path = os.path.join(PROJECT_ROOT, 'data', 'admin.db')
DATABASE_ENGINE = 'django.db.backends.mysql'
try:
    import pymysql
    _test_conn = pymysql.connect(
        host=DATABASE_HOST,
        port=int(DATABASE_PORT),
        user=DATABASE_USER,
        password=DATABASE_PASSWORD,
        database=DATABASE_NAME,
        connect_timeout=2
    )
    _test_conn.close()
    print(f"[ADMIN] 使用 MySQL: {DATABASE_HOST}:{DATABASE_PORT}/{DATABASE_NAME}")
except Exception as _e:
    DATABASE_ENGINE = 'django.db.backends.sqlite3'
    DATABASE_NAME = _sqlite_path
    os.makedirs(os.path.dirname(_sqlite_path), exist_ok=True)
    print(f"[ADMIN] MySQL 连接失败，回退到 SQLite: {_sqlite_path}")

# Redis 配置 - 从嵌套结构构建 URL，支持回退
_redis_config = _config.get('redis', {})
_redis_host = _redis_config.get('host', '127.0.0.1')
_redis_port = _redis_config.get('port', 6379)
_redis_password = _redis_config.get('password', '')
_redis_db = _redis_config.get('db', 0)
REDIS_URL = f"redis://:{_redis_password}@{_redis_host}:{_redis_port}" if _redis_password else f"redis://{_redis_host}:{_redis_port}"

# 测试 Redis 连接
REDIS_AVAILABLE = False
try:
    import redis as _redis_lib
    _redis_test = _redis_lib.from_url(REDIS_URL, socket_connect_timeout=2)
    _redis_test.ping()
    REDIS_AVAILABLE = True
    print(f"[ADMIN] Redis 连接成功: {REDIS_URL}")
except Exception:
    REDIS_URL = "redis://127.0.0.1:6379"
    print("[ADMIN] Redis 连接失败，使用本地内存缓存")

# 调试模式（从 app.debug 读取）
_app_config = _config.get('app', {})
DEBUG = _app_config.get('debug', True) if isinstance(_app_config, dict) else True

# 密钥（从 app.secret_key 读取，未配置时自动生成并持久化）
_app_secret = _app_config.get('secret_key', '') if isinstance(_app_config, dict) else ''
_SECRET_KEY_FILE = os.path.join(PROJECT_ROOT, 'data', '.django_secret')
if _app_secret:
    SECRET_KEY = _app_secret
elif os.path.exists(_SECRET_KEY_FILE):
    with open(_SECRET_KEY_FILE, 'r') as _f:
        SECRET_KEY = _f.read().strip()
else:
    import secrets as _secrets
    SECRET_KEY = _secrets.token_urlsafe(50)
    os.makedirs(os.path.dirname(_SECRET_KEY_FILE), exist_ok=True)
    with open(_SECRET_KEY_FILE, 'w') as _f:
        _f.write(SECRET_KEY)
    print("[ADMIN] 已自动生成 SECRET_KEY 并保存到 data/.django_secret")

# ================================================= #
# ******************* 安全配置 ******************** #
# ================================================= #

ALLOWED_HOSTS = _config.get('allowed_hosts', ['*'])

# 内部 API 密钥（供 FastAPI 后端调用 Django 内部接口）
INTERNAL_API_KEYS = _config.get('internal_api_keys', [])
if not INTERNAL_API_KEYS:
    import secrets as _internal_secrets
    _INTERNAL_KEY_FILE = os.path.join(PROJECT_ROOT, 'data', '.internal_api_key')
    if os.path.exists(_INTERNAL_KEY_FILE):
        with open(_INTERNAL_KEY_FILE, 'r') as _f:
            INTERNAL_API_KEYS = [_f.read().strip()]
    else:
        _key = _internal_secrets.token_urlsafe(32)
        INTERNAL_API_KEYS = [_key]
        os.makedirs(os.path.dirname(_INTERNAL_KEY_FILE), exist_ok=True)
        with open(_INTERNAL_KEY_FILE, 'w') as _f:
            _f.write(_key)
        print(f"[ADMIN] 已自动生成内部 API 密钥: {_INTERNAL_KEY_FILE}")

# ================================================= #
# ******************* 应用注册 ******************** #
# ================================================= #

INSTALLED_APPS = [
    # Django 内置
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # 第三方
    'rest_framework',
    'django_filters',
    'corsheaders',
    # 业务应用
    'apps.system',
    'apps.users',
    'apps.orders',
    'apps.novels',
    'apps.voices',
    'apps.monitor',
]

# Celery 可选（安装后自动启用）
try:
    import celery
    INSTALLED_APPS += ['django_celery_results', 'django_celery_beat']
except ImportError:
    pass

# ================================================= #
# ******************* 中间件配置 ******************* #
# ================================================= #

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',  # 跨域中间件，必须在 CommonMiddleware 之前
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'utils.middleware.ApiLoggingMiddleware',  # 自定义 API 日志中间件
]

ROOT_URLCONF = 'application.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'application.wsgi.application'
ASGI_APPLICATION = 'application.asgi.application'

# ================================================= #
# ******************* 数据库配置 ******************* #
# ================================================= #

DATABASES = {
    'default': {
        'ENGINE': DATABASE_ENGINE,
        'NAME': DATABASE_NAME,
        'USER': DATABASE_USER,
        'PASSWORD': DATABASE_PASSWORD,
        'HOST': DATABASE_HOST,
        'PORT': DATABASE_PORT,
        'CONN_MAX_AGE': DATABASE_CONN_MAX_AGE,
    },
}

# MySQL 特定选项
if DATABASE_ENGINE == 'django.db.backends.mysql':
    DATABASES['default']['OPTIONS'] = {
        'charset': DATABASE_CHARSET,
        'init_command': 'SET default_storage_engine=INNODB',
    }

# 自定义用户模型
AUTH_USER_MODEL = 'users.User'

# FastAPI 服务端口（供监控模块使用）
API_PORT = _config.get('server', {}).get('api_port', 8001)

# ================================================= #
# ******************* 缓存配置 ******************** #
# ================================================= #

if REDIS_AVAILABLE:
    CACHES = {
        'default': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': [f'{REDIS_URL}/0'],
            'KEY_PREFIX': 'novel_tts',
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
                'CONNECTION_POOL_KWARGS': {
                    'max_connections': 512,
                },
            },
        },
        'session': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': [f'{REDIS_URL}/1'],
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            },
        },
        'singletoken': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': [f'{REDIS_URL}/5'],
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
                'CONNECTION_POOL_KWARGS': {'decode_responses': True},
            },
        },
    }
    # Session 使用 Redis 缓存
    SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
    SESSION_CACHE_ALIAS = 'session'
else:
    # Redis 不可用时使用本地内存缓存
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        },
    }
    SESSION_ENGINE = 'django.contrib.sessions.backends.db'

# Redis 超时配置
REDIS_TIMEOUT = 7 * 24 * 60 * 60  # 7 天
NEVER_REDIS_TIMEOUT = 365 * 24 * 60 * 60  # 365 天

# ================================================= #
# ******************* 密码验证 ******************** #
# ================================================= #

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ================================================= #
# ******************* 国际化配置 ******************* #
# ================================================= #

LANGUAGE_CODE = 'zh-Hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_L10N = True
USE_TZ = False  # 使用中国本地时间

# ================================================= #
# **************** 静态文件与媒体 ****************** #
# ================================================= #

STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'static')

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')
os.makedirs(MEDIA_ROOT, exist_ok=True)

# ================================================= #
# ******************* 跨域配置 ******************** #
# ================================================= #

# 跨域配置（从 config.json 的 cors_origins 读取）
_cors_origins = _config.get('cors_origins', [])
if _cors_origins and isinstance(_cors_origins, list):
    CORS_ALLOWED_ORIGINS = _cors_origins
    CORS_ALLOW_ALL_ORIGINS = False
else:
    CORS_ALLOW_ALL_ORIGINS = True
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'None'
CORS_EXPOSE_HEADERS = ['Content-Disposition']
from corsheaders.defaults import default_headers
CORS_ALLOW_HEADERS = list(default_headers) + ['authorization']

# ================================================= #
# ********************* 日志 ********************** #
# ================================================= #

LOGS_DIR = os.path.join(BASE_DIR, 'logs')
os.makedirs(LOGS_DIR, exist_ok=True)

SERVER_LOGS_FILE = os.path.join(LOGS_DIR, 'server.log')
ERROR_LOGS_FILE = os.path.join(LOGS_DIR, 'error.log')

STANDARD_LOG_FORMAT = '[%(asctime)s][%(name)s.%(funcName)s():%(lineno)d] [%(levelname)s] %(message)s'
CONSOLE_LOG_FORMAT = '[%(asctime)s][%(name)s.%(funcName)s():%(lineno)d] [%(levelname)s] %(message)s'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': STANDARD_LOG_FORMAT,
        },
        'console': {
            'format': CONSOLE_LOG_FORMAT,
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': SERVER_LOGS_FILE,
            'maxBytes': 1024 * 1024 * 10,  # 10 MB
            'backupCount': 10,
            'formatter': 'standard',
            'encoding': 'utf-8',
        },
        'error': {
            'level': 'ERROR',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': ERROR_LOGS_FILE,
            'maxBytes': 1024 * 1024 * 10,
            'backupCount': 10,
            'formatter': 'standard',
            'encoding': 'utf-8',
        },
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'console',
        },
    },
    'loggers': {
        '': {
            'handlers': ['console', 'error', 'file'],
            'level': 'INFO',
        },
        'django': {
            'handlers': ['console', 'error', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.db.backends': {
            'handlers': ['console', 'error', 'file'],
            'propagate': False,
            'level': 'INFO',
        },
    },
}

# ================================================= #
# ************** REST_FRAMEWORK 配置 ************** #
# ================================================= #

REST_FRAMEWORK = {
    'DATETIME_FORMAT': '%Y-%m-%d %H:%M:%S',
    'DATE_FORMAT': '%Y-%m-%d',
    'DEFAULT_FILTER_BACKENDS': (
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ),
    'DEFAULT_PAGINATION_CLASS': 'utils.pagination.CustomPagination',
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'utils.authentication.AdminJWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ),
    'EXCEPTION_HANDLER': 'utils.exceptions.custom_exception_handler',
}

# ================================================= #
# ***************** SimpleJWT 配置 **************** #
# ================================================= #

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=7),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=15),
    'AUTH_HEADER_TYPES': ('Bearer',),
    'ROTATE_REFRESH_TOKENS': True,
}

# ================================================= #
# ******************* Celery 配置 ***************** #
# ================================================= #

CELERY_TIMEZONE = 'Asia/Shanghai'
CELERY_BROKER_URL = f'{REDIS_URL}/3'
CELERY_RESULT_BACKEND = 'django-db'
CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'
CELERY_RESULT_PERSISTENT = True
CELERY_RESULT_EXTENDED = True
DJANGO_CELERY_BEAT_TZ_AWARE = False
CELERY_ENABLE_UTC = False
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_WORKER_CONCURRENCY = 2
CELERYD_FORCE_EXECV = True
CELERY_TASK_TIME_LIMIT = 60 * 30 * 5
CELERYD_MAX_TASKS_PER_CHILD = 100
CELERYD_TASK_SOFT_TIME_LIMIT = 6000
CELERY_DISABLE_RATE_LIMITS = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# ================================================= #
# ******************* 其他配置 ******************** #
# ================================================= #

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# API 日志控制
API_LOG_ENABLE = True
API_LOG_METHODS = ['POST', 'PUT', 'PATCH', 'DELETE', 'GET']

# 日志模块映射
API_MODEL_MAP = {
    '/api/token/': '登录模块',
    '/api/token/refresh/': '登录模块',
}
