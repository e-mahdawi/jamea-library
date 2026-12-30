from django.core.management.base import BaseCommand
from books.models import LibrarySettings


class Command(BaseCommand):
    help = "داده‌های اولیه کتابخانه را می‌سازد"

    def handle(self, *args, **kwargs):
        LibrarySettings.get()
        self.stdout.write(self.style.SUCCESS("✓ تنظیمات پیش‌فرض آماده شد"))
