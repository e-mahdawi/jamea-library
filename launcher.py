#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
کاشف کتابخانه جامعه‌الاسلام — نقطهٔ ورودِ یک‌کلیکه

این فایل (و خروجی EXEٔ ساخته‌شده از آن با build_exe.bat) کارهای زیر را می‌کند:
  1. دیتابیس را آماده می‌کند (ساخت خودکار در اولین اجرا + اعمال مایگریشن‌ها)
  2. در اولین اجرا، کاربر ادمین را با گذرواژهٔ تصادفی می‌سازد و مشخصات را
     در فایل FIRST_RUN_ADMIN.txt کنار دیتابیس می‌نویسد
  3. سرور را فقط روی 127.0.0.1 (همین رایانه) اجرا می‌کند
  4. مرورگر را به‌صورت خودکار باز می‌کند
  5. تایمر هشدار دیرکرد را در پس‌زمینه راه‌اندازی می‌کند

در حالت EXE (PyInstaller) داده‌ها (db.sqlite3) کنار خود فایل exe قرار می‌گیرند.
برای انتقال داده‌های موجود، فایل دیتابیس یا کل پوشهٔ برنامه را هم منتقل کنید.

گزینهٔ تست:
  LIBRARY_NO_BROWSER=1  → باز کردن خودکار مرورگر انجام نمی‌شود
"""

import os
import sys
import time
import socket
import logging
import threading
import webbrowser
from pathlib import Path

# ------------------------------------------------------------------
# محل داده‌ها:
#   • حالت EXE: کنار خود فایل exe
#   • حالت توسعه: ریشهٔ پروژه
# ------------------------------------------------------------------
if getattr(sys, 'frozen', False):
    DATA_DIR = Path(os.path.dirname(sys.executable)).resolve()
else:
    DATA_DIR = Path(__file__).resolve().parent

# در حالت frozen، ماژول‌ها در _internal بسته‌بندی شده‌اند؛
# فقط در حالت توسعه مسیر داده‌ها را به sys.path اضافه می‌کنیم
if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(DATA_DIR))

# ------------------------------------------------------------------
# لاگ خطاها (برای پشتیبانی، بدون نیاز به ترمینال)
# ------------------------------------------------------------------
LOG_FILE = DATA_DIR / 'library_error.log'
logging.basicConfig(
    filename=str(LOG_FILE),
    filemode='a',
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
)
log = logging.getLogger('launcher')

if getattr(sys, 'frozen', False):
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w', encoding='utf-8')


def show_error_box(title, text):
    """در صورت خطای فادح، یک جعبهٔ خطای ویندوزی نشان می‌دهیم."""
    try:
        import ctypes
        ctypes.windll.MessageBoxW(0, text, title, 0x10)
    except Exception:
        pass


def find_free_port(start=8000, count=11):
    """اولین پورتِ آزاد را برمی‌گرداند (۸۰۰۰ تا ۸۰۱۰)."""
    for port in range(start, start + count):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    return None


def open_browser_when_ready(port):
    """به محض آماده شدن سرور، مرورگر را خودکار باز می‌کند."""
    import urllib.request
    for _ in range(60):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{port}/', timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    webbrowser.open(f'http://127.0.0.1:{port}/')


def main():
    try:
        import django

        os.environ.setdefault(
            'DJANGO_SETTINGS_MODULE', 'library_project.settings')
        django.setup()

        # در حالت EXE: دیتابیس کنار خود برنامه باشد (پرتابل با کپی)
        if getattr(sys, 'frozen', False):
            from django.conf import settings
            db_path = DATA_DIR / 'db.sqlite3'
            db_path.parent.mkdir(parents=True, exist_ok=True)
            settings.DATABASES['default']['NAME'] = str(db_path)

        # 1) آماده‌سازی دیتابیس (ساخت در اولین اجرا + مایگریشن‌ها)
        from django.core.management import call_command
        call_command('migrate', interactive=False, verbosity=0)

        # 1b) جمع‌آوری فایل‌های استاتیک (نیازمند برای /admin/ وقتی DEBUG خاموش است)
        try:
            call_command('collectstatic', verbosity=0, interactive=False)
        except Exception as e:
            log.warning('collectstatic failed (admin static files may be missing): %s', e)

        # 2) اولین اجرا: ساخت ادمین با گذرواژهٔ تصادفی (دیگر admin/admin نیست)
        import secrets
        from datetime import datetime
        from django.contrib.auth.models import User
        if not User.objects.filter(is_superuser=True).exists():
            first_run_note = DATA_DIR / 'FIRST_RUN_ADMIN.txt'
            if not first_run_note.exists():
                admin_password = secrets.token_urlsafe(14)
                User.objects.create_superuser('admin', password=admin_password)
                now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                first_run_note.write_text(
                    'نام کاربری ادمین / Default admin username : admin\n'
                    f'رمز عبور اولیه / Initial password        : {admin_password}\n'
                    f'زمان ایجاد / Created at                   : {now}\n'
                    '\n'
                    'حتماً پسورد ادمین را از پنل تغییر دهید و این فایل را حذف کنید.\n'
                    'Be sure to change the admin password from the admin panel\n'
                    'and delete this file.\n'
                    , encoding='utf-8')
                log.info(
                    'First-run superuser created with random password; '
                    'credentials written to FIRST_RUN_ADMIN.txt')

        # اجرای تایمر پس از مایگریشن تا بررسی اولیه با جدول‌های ساخته‌نشده برخورد نکند.
        from books.overdue_monitor import start_overdue_monitor
        start_overdue_monitor()

        # 3) پورت آزاد
        port = find_free_port()
        if port is None:
            raise RuntimeError(
                'No free port found in range 8000-8010.')
        log.info('Using port %s', port)

        # 4) مرورگر را به‌محض آماده شدن باز می‌کنیم (مگر اینکه LIBRARY_NO_BROWSER=1 باشد)
        if os.environ.get('LIBRARY_NO_BROWSER') != '1':
            threading.Thread(
                target=open_browser_when_ready, args=(port,), daemon=True
            ).start()

        # خروجی کنسول ویندوز ممکن است cp1252 باشد؛ متن فارسی روی آن
        # UnicodeEncodeError می‌دهد. ایمن‌نویسی: فارسی یا در UTF-8 چاپ
        # می‌شود یا به متن ASCII جایگزین برمی‌گردد.
        def safe_console_print(text):
            try:
                print(text)
            except UnicodeEncodeError:
                try:
                    sys.stdout.buffer.write(
                        (text + '\n').encode('utf-8'))
                    sys.stdout.buffer.flush()
                except Exception:
                    print('Jamea Library is running at '
                          f'http://127.0.0.1:{port}')

        safe_console_print(
            f'کتابخانه جامعه‌الاسلام در http://127.0.0.1:{port} اجرا شد.')
        safe_console_print('برای توقف برنامه، همین پنجره را ببندید.')

        # 5) اجرای سرور (بلوک‌شونده) بدون reloader — تایمر فقط یک بار فعال می‌شود
        call_command(
            'runserver', f'127.0.0.1:{port}',
            use_reloader=False, verbosity=1)
    except Exception:
        log.exception('launcher fatal error')
        show_error_box(
            'کتابخانه جامعه‌الاسلام',
            'خطا در راه‌اندازی برنامه.\n'
            f'جزئیات در فایل لاگ: {LOG_FILE}',
        )
        raise


if __name__ == '__main__':
    main()
