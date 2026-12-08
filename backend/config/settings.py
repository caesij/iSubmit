from pathlib import Path
import os
from celery.schedules import crontab
from datetime import timedelta
import dj_database_url
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

load_dotenv()

# Core Paths
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get('SECRET_KEY')

if not SECRET_KEY:
    raise ImproperlyConfigured('SECRET_KEY must be configured.')

DEBUG = os.getenv('DEBUG', 'False').lower() in {'true', '1', 'yes'}

def get_env_list(name):
    return [
        item.strip()
        for item in os.getenv(name, "").split(",")
        if item.strip()
    ]

ALLOWED_HOSTS = get_env_list('ALLOWED_HOSTS')
CSRF_TRUSTED_ORIGINS = get_env_list('CSRF_TRUSTED_ORIGINS')

RAILWAY_PUBLIC_DOMAIN = os.getenv('RAILWAY_PUBLIC_DOMAIN', '').strip().strip('/')

if RAILWAY_PUBLIC_DOMAIN:
    if RAILWAY_PUBLIC_DOMAIN not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(RAILWAY_PUBLIC_DOMAIN)

    railway_origin = f'https://{RAILWAY_PUBLIC_DOMAIN}'
    if railway_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(railway_origin)


# Applications
INSTALLED_APPS = [
    'channels',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.postgres',
    'storages',
    'axes',
    'anymail',
    'accounts',
    'audits.apps.AuditsConfig',
    'role_management.apps.RoleManagementConfig',
    'user_management',
    'programs',
    'submissions.apps.SubmissionsConfig',
    'notifications.apps.NotificationsConfig',
    'admin_staff_portal',
    'faculty_portal',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'accounts.middleware.UserPreferencesMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'axes.middleware.AxesMiddleware',
]

ROOT_URLCONF = 'config.urls'

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Templates
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR.parent / 'frontend' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
            'libraries': {
                'core_extras': 'core.templatetags.core_extras',
            },
        },
    },
]


# Database
DATABASE_URL = os.getenv('DATABASE_URL') or os.getenv('DB_URL')

if not DATABASE_URL:
    raise ImproperlyConfigured('Database connection URL is not configured.')

DATABASE_CONFIG = dj_database_url.parse(
    DATABASE_URL,
    conn_max_age=0,
    ssl_require=os.getenv('DB_SSL_REQUIRE', 'True').lower() in {'true', '1', 'yes'},
)

DATABASE_CONFIG.setdefault('OPTIONS', {})
DATABASE_CONFIG['OPTIONS']['options'] = '-c search_path=public,extensions'

DATABASES = {'default': DATABASE_CONFIG,}


# File storage
STORAGE_PROVIDER = os.getenv('STORAGE_PROVIDER', '').strip().lower()
if not STORAGE_PROVIDER:
    raise ImproperlyConfigured('STORAGE_PROVIDER must be explicitly set to either "r2" or "supabase".')


def require_storage_env(name):
    value = os.getenv(name, '').strip()
    if not value:
        raise ImproperlyConfigured(
            f'{name} must be configured for {STORAGE_PROVIDER} storage.'
        )
    return value


if STORAGE_PROVIDER == 'r2':
    r2_account_id = require_storage_env('R2_ACCOUNT_ID')
    
    storage_options = {
        'access_key': require_storage_env('R2_ACCESS_KEY_ID'),
        'secret_key': require_storage_env('R2_SECRET_ACCESS_KEY'),
        'bucket_name': require_storage_env('R2_BUCKET_NAME'),
        'endpoint_url': f'https://{r2_account_id}.r2.cloudflarestorage.com',
        'region_name': 'auto',
        'addressing_style': 'path',
        'signature_version': 's3v4',
        'default_acl': None,
        'querystring_auth': True,
        'file_overwrite': False,
    }
    
elif STORAGE_PROVIDER == 'supabase':
    storage_options = {
        'access_key': require_storage_env('SUPABASE_S3_ACCESS_KEY_ID'),
        'secret_key': require_storage_env('SUPABASE_S3_SECRET_ACCESS_KEY'),
        'bucket_name': require_storage_env('SUPABASE_S3_BUCKET_NAME'),
        'endpoint_url': require_storage_env('SUPABASE_S3_ENDPOINT').rstrip('/'),
        'region_name': require_storage_env('SUPABASE_S3_REGION'),
        'addressing_style': 'path',
        'signature_version': 's3v4',
        'default_acl': None,
        'querystring_auth': True,
        'file_overwrite': False,
    }
    
else:
    raise ImproperlyConfigured("STORAGE_PROVIDER must be either 'r2' or 'supabase'.")

STORAGES = {
    'default': {
        'BACKEND': 'storages.backends.s3.S3Storage',
        'OPTIONS': storage_options,
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}

# Password Validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Manila'
USE_I18N = True
USE_TZ = True


# Static and local development media files
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR.parent / 'frontend' / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'


# Auth
AUTH_USER_MODEL = 'accounts.User'
LOGIN_URL = 'accounts:login'

AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesStandaloneBackend',
    'django.contrib.auth.backends.ModelBackend',
]


# Django Axes
AXES_ENABLE_ADMIN = True
AXES_FAILURE_LIMIT = 5
AXES_LOCK_OUT_AT_FAILURE = True
AXES_COOLOFF_TIME = timedelta(hours=1)
AXES_LOCKOUT_PARAMETERS = [['username', 'ip_address']]
AXES_USERNAME_FORM_FIELD = 'username'
AXES_LOCKOUT_CALLABLE = 'accounts.axes_handlers.lockout_response'
AXES_RESET_ON_SUCCESS = True
AXES_DISABLE_ACCESS_LOG = True
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = False

# IP addresses are retained only as long as they are useful for security investigations.
SECURITY_IP_RETENTION_DAYS = max(1, int(os.getenv('SECURITY_IP_RETENTION_DAYS', '90')))


# Email Transactional Provider
DEFAULT_EMAIL_BACKEND = (
    'django.core.mail.backends.console.EmailBackend'
    if DEBUG else 'anymail.backends.brevo.EmailBackend'
)
EMAIL_BACKEND = os.getenv('EMAIL_BACKEND', DEFAULT_EMAIL_BACKEND)
ANYMAIL = {'BREVO_API_KEY': os.getenv('EMAIL_API_KEY')}
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL')


# Security
X_FRAME_OPTIONS = 'SAMEORIGIN'
SECURE_SSL_REDIRECT = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_HSTS_SECONDS = int(os.getenv('SECURE_HSTS_SECONDS', '0'))

# (temporary) Enable public Faculty self-registration only during the onboarding period.
FACULTY_SELF_REGISTRATION_ENABLED = os.getenv('FACULTY_SELF_REGISTRATION_ENABLED', 'False').lower() in {'true', '1', 'yes'}

RAILWAY_ENVIRONMENT_NAME = os.getenv('RAILWAY_ENVIRONMENT_NAME', '')

if RAILWAY_ENVIRONMENT_NAME or RAILWAY_PUBLIC_DOMAIN:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

    if 'healthcheck.railway.app' not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append('healthcheck.railway.app')

REDIS_URL = os.getenv('REDIS_URL') or 'redis://redis:6379/0'
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL') or REDIS_URL


CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [REDIS_URL],
        },
    },
}


# Celery Settings
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_SERIALIZER = 'json'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

CELERY_BEAT_SCHEDULE = {
    'delete-expired-archived-documents-daily': {
        'task': 'submissions.delete_expired_archived_documents',
        'schedule': crontab(hour=3, minute=0),
    },
    
    'release-expired-account-lockouts': {
        'task': 'accounts.tasks.release_expired_account_lockouts',
        'schedule': 60.0,
    },

    'send-two-day-deadline-reminders-daily': {
        'task': 'notifications.send_two_day_deadline_reminders',
        'schedule': crontab(hour=8, minute=0),
    },

    'purge-expired-security-ip-data-daily': {
        'task': 'audits.purge_expired_security_ip_data',
        'schedule': crontab(hour=3, minute=30),
    },
}


# Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}
