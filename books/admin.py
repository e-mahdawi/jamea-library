from django.contrib import admin, messages
from django.db import transaction
from .forms import SimpleBookForm
from .models import (
    Sequence, Author,
    Book, Member, Loan, Compensation, Reservation,
    LibrarySettings, Notification
)


# =====================================================================
# تنظیمات نمایش کتاب‌ها در پنل ادمین
# =====================================================================
class BookAdminForm(SimpleBookForm):
    class Meta(SimpleBookForm.Meta):
        fields = SimpleBookForm.Meta.fields + ['is_available']


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    form = BookAdminForm
    list_display = ('book_code', 'title', 'author', 'shelf_number', 'row', 'is_available')
    readonly_fields = ('book_code',)

    def get_fields(self, request, obj=None):
        if obj is None:
            return (
                'title', 'author', 'shelf_number', 'row',
                'total_copies', 'available_copies',
            )
        return (
            'book_code', 'title', 'author', 'shelf_number', 'row',
            'is_available',
        )

    # فیلتر category رو از اینجا حذف کردیم
    list_filter = ('is_available',)
    
    search_fields = ('book_code', 'title', 'author__full_name')

    def save_model(self, request, obj, form, change):
        if change:
            return super().save_model(request, obj, form, change)

        total_copies = form.cleaned_data['total_copies']
        available_copies = form.cleaned_data['available_copies']
        obj.is_available = available_copies > 0
        with transaction.atomic():
            super().save_model(request, obj, form, change)
            for copy_number in range(1, total_copies):
                Book.objects.create(
                    title=obj.title,
                    author=obj.author,
                    shelf_number=obj.shelf_number,
                    row=obj.row,
                    is_available=copy_number < available_copies,
                )
        if total_copies > 1:
            self.message_user(
                request,
                f'{total_copies} نسخه ثبت شد؛ '
                f'{available_copies} نسخه آمادهٔ امانت است.',
                messages.SUCCESS,
            )


# =====================================================================
# تنظیمات نمایش نویسنده‌ها (فقط نام کامل)
# =====================================================================
@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ('full_name',)
    search_fields = ('full_name',)
    fields = ('full_name',)


# =====================================================================
# تنظیمات نمایش اعضا در پنل ادمین
# =====================================================================
@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ('member_code', 'first_name', 'last_name', 'national_id', 'phone', 'membership_type', 'is_active')
    list_filter = ('is_active', 'membership_type', 'gender')
    search_fields = ('member_code', 'national_id', 'first_name', 'last_name', 'phone')


# =====================================================================
# تنظیمات نمایش امانت‌ها در پنل ادمین
# =====================================================================
@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ('loan_code', 'book', 'member', 'borrow_date', 'due_date', 'returned_date')
    list_filter = ('returned_date', 'borrow_date')
    search_fields = ('loan_code', 'book__title', 'member__last_name', 'member__national_id')


# =====================================================================
# ثبت بقیه مدل‌ها (با تنظیمات پیش‌فرض جنگو)
# =====================================================================
admin.site.register(Sequence)
admin.site.register(Compensation)
admin.site.register(Reservation)
admin.site.register(LibrarySettings)
admin.site.register(Notification)