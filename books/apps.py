from django.apps import AppConfig
import os


class BooksConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'books'
    verbose_name = 'کتابخانه'

    def ready(self):
        """
        راه‌اندازی تایمرِ هشدار دیرکرد در زمان آماده‌سازی سرور.

        • guard داخل start_overdue_monitor تضمین می‌کند thread فقط یک بار
          در هر پروسه ساخته شود.
        • در حالت runserver (با reloader)، فقط فرایند اصلیِ سرور که
          RUN_MAIN=true است شروع می‌کند تا دو thread موازی نسازیم.
        • لانچر مستقل thread را بعد از اجرای مایگریشن‌ها شروع می‌کند.
        """
        if os.environ.get('RUN_MAIN') == 'true':
            from .overdue_monitor import start_overdue_monitor
            start_overdue_monitor()
