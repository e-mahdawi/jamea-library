"""
Django settings for library_project project.
"""

from pathlib import Path
import os
import sys
import secrets

BASE_DIR = Path(__file__).resolve().parent.parent

# ----------------------------------------------------------------
# محل دیتابیس:
#   • حالت عادی (توسعه / اجرا با python): کنار خود پروژه (db.sqlite3)
#   • حالت EXE (PyInstaller): کنار خود فایل exe تا برنامه «پرتابل» باشد
#     (برای انتقال داده باید فایل db.sqlite3 یا کل پوشهٔ خروجی را هم کپی کرد)
# ----------------------------------------------------------------
if getattr(sys, "frozen", False):
    DATA_DIR = Path(os.path.dirname(sys.executable)).resolve()
else:
    DATA_DIR = BASE_DIR

# ----------------------------------------------------------------
# SECRET_KEY: هرگز سفت‌وسخت (hardcode) نمی‌شود.
# ترتیب: متغیر LIBRARY_SECRET_KEY → فایل DATA_DIR/.secret_key → ساخت تازه
# ----------------------------------------------------------------
SECRET_KEY = os.environ.get('LIBRARY_SECRET_KEY')
if not SECRET_KEY:
    key_file = DATA_DIR / '.secret_key'
    try:
        if key_file.exists():
            SECRET_KEY = key_file.read_text(encoding='utf-8').strip()
    except Exception:
        SECRET_KEY = None
    if not SECRET_KEY:
        try:
            SECRET_KEY = secrets.token_urlsafe(64)
            key_file.write_text(SECRET_KEY, encoding='utf-8')
        except Exception:
            SECRET_KEY = secrets.token_urlsafe(64)  # صرفاً در حافظه

# DEBUG به‌صورت پیش‌فرض خاموش است؛ فقط با LIBRARY_DEBUG=1 روشن می‌شود.
DEBUG = os.environ.get('LIBRARY_DEBUG') == '1'

ALLOWED_HOSTS = ['127.0.0.1', 'localhost']

# ---------------- سرتیبل‌های امنیتی (سرور محلی http روی 127.0.0.1) ----------------
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'

# ---------------- اپ‌ها ----------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'books',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'library_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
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

WSGI_APPLICATION = 'library_project.wsgi.application'

# ---------------- دیتابیس ----------------
# SQLite: بدون نیاز به نصب سرور دیتابیس (فایل db.sqlite3 کنار پروژه).
# timeout: اگر هم‌زمانی باعث قفل دیتابیس شود، اتصال تا timeout منتظر می‌ماند؛
# این تنظیم تضمین نمی‌کند که خطای «database is locked» در همهٔ شرایط حذف شود.
# در حالت EXE، DATA_DIR کنار خود فایل exe است (نه پوشهٔ موقت _internal).
# برای جابه‌جایی داده‌ها، فایل db.sqlite3 باید همراه پوشهٔ برنامه منتقل شود.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': DATA_DIR / 'db.sqlite3',
        'OPTIONS': {
            'timeout': 20,
        },
    }
}

# ---------------- اعتبارسنجی پسورد ----------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ---------------- زبان و زمان ----------------
LANGUAGE_CODE = 'fa-ir'                # ← فارسی
TIME_ZONE = 'Asia/Kabul'               # ← افغانستان
USE_I18N = True
USE_TZ = True

# ---------------- فایل‌های استاتیک و مدیا ----------------
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
