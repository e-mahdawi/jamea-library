"""
تایمرِ همیشه‌فعالِ هشدار دیرکرد (Overdue Monitor)

یک thread daemon که در راه‌اندازی سرور اجرا می‌شود و هر ۶۰ ثانیه یک بار
تابع check_overdue_loans() را صدا می‌زند. چون شرط دیرکرد بر اساس تاریخ
(due_date < امروز) است نه زمان اجرا، در اولین نوبت بعد از روشن‌شدن
سیستم، همهٔ دیرکردهای انباشته (حتی بعد از چند روز خاموشی) شناسایی می‌شوند.

نکات مهم:
  • thread فقط **یک بار** در هر پروسه اجرا می‌شود (guard روی _THREAD_STARTED).
  • در حالت runserverِ توسعه، فقط فرایندِ اصلیِ سرور (RUN_MAIN=true)
    شروعش می‌کند تا در reloader دو thread نسازد.
  • در حالت PyInstaller (--noreload)، لانچرِ launcher.py خودش start را
    صدا می‌زند؛ چون یک پروسه است، دقیقاً یک thread ساخته می‌شود.
  • صدا/بیپ فقط روی ویندوز و بدون وابستگی خارجی پخش می‌شود و هرگز
    نباید باعث خطای برنامه شود.
"""

import os
import sys
import time
import threading
import logging

logger = logging.getLogger('books.overdue')

# guard: فقط یک بار در هر پروسه
_THREAD_STARTED = False
_THREAD_LOCK = threading.Lock()

# بازهٔ چک، به ثانیه (پیش‌فرض ۶۰). با متغیر محیطی قابل تغییر است.
_INTERVAL_SECONDS = int(os.environ.get('LIBRARY_OVERDUE_INTERVAL', '60'))


def _desktop_beep():
    """سه بوقِ هشدار از بلندگوی سیستم (فقط ویندوز). خطا را می‌بلعد."""
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        # Beep(فرکانس، مدت_میلی‌ثانیه)
        kernel32.Beep(880, 180)   # A5
        kernel32.Beep(660, 180)   # E5
        kernel32.Beep(880, 240)   # A5 دوباره (درِازتر)
    except Exception:
        logger.debug('desktop beep unavailable', exc_info=True)


def _tick_once() -> int:
    """یک نوبت کامل: چک دیرکردها + پخش صدا اگر هشدار تازه‌ای ساخته شد."""
    from django.db import connection
    from .services import check_overdue_loans

    created = 0
    try:
        created = check_overdue_loans()
        if created:
            _desktop_beep()
            logger.info('Overdue monitor: %d new overdue notification(s).', created)
    except Exception:
        # اگر دیتابیس آماده نبود (مثلاً تازه ساخته نشده)، ثبت و در
        # نوبت بعد دوباره تلاش می‌کنیم — تایمر هرگز نمی‌میرد.
        logger.exception('Overdue monitor check failed; will retry next tick.')
    finally:
        # اتصال دیتابیسِ این thread را ببند تا با thread اصلی/درخواست‌ها
        # تداخل نشود (SQLite connection از طریق Django مشترک است).
        try:
            connection.close()
        except Exception:
            pass
    return created


def _run_forever():
    # نوبتِ فوری برای راه‌اندازی: دیرکردهای انباشته از قبل (خاموشی) همین‌جا
    _tick_once()
    while True:
        time.sleep(_INTERVAL_SECONDS)
        _tick_once()


def start_overdue_monitor() -> None:
    """راه‌اندازیِ thread daemonِ تایمر — فقط یک بار در هر پروسه."""
    global _THREAD_STARTED
    with _THREAD_LOCK:
        if _THREAD_STARTED:
            return
        _THREAD_STARTED = True

    thread = threading.Thread(
        target=_run_forever,
        name='overdue-monitor',
        daemon=True,
    )
    thread.start()
    logger.info('Overdue monitor thread started (interval=%ss).', _INTERVAL_SECONDS)
