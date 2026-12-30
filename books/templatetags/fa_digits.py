from django import template

register = template.Library()

_FA = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')


@register.filter
def fa_digits(value):
    """تبدیل ارقام لاتین به ارقام فارسی برای نمایش در صفحه‌بندی."""
    return str(value).translate(_FA)
