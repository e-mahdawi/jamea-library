from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.views import serve as staticfiles_serve
from django.views.static import serve as media_serve

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('books.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
else:
    # حالت غیر-DEBUG: فایل‌های استاتیک (نیازمند برای /admin/) از STATIC_ROOT سرو می‌شوند؛
    # launcher پیش از اجرای سرور collectstatic را اجرا می‌کند.
    urlpatterns += [
        re_path(
            r'^static/(?P<path>.*)$',
            staticfiles_serve,
            {'insecure': True},
        ),
        re_path(
            r'^media/(?P<path>.*)$',
            media_serve,
            {'document_root': settings.MEDIA_ROOT},
        ),
    ]

admin.site.site_header = "کتابخانه جامعه‌الاسلام"
admin.site.site_title  = "پنل مدیریت"
admin.site.index_title = "خوش آمدید"