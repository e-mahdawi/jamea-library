from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from .models import Book, Loan, Member, LibrarySettings, Reservation, Compensation


def can_member_borrow(member: Member):
    """(bool, message) — آیا این عضو می‌تونه کتاب بگیره؟"""
    settings = LibrarySettings.get()

    if not member.is_active:
        return False, "عضویت این شخص غیرفعال است."

    if member.active_loans_count() >= settings.max_loans_per_member:
        return False, f"این عضو حداکثر ({settings.max_loans_per_member}) کتاب مجاز را دارد."

    if member.loans.filter(returned_date__isnull=True,
                           due_date__lt=timezone.now().date()).exists():
        return False, "این عضو کتاب دیرکرد دارد. ابتدا آن را برگرداند."

    pending = Compensation.objects.filter(loan__member=member, status='pending').first()
    if pending:
        return False, (f"این عضو یک جبران حل‌نشده دارد "
                       f"({pending.book_title_snapshot} — {pending.get_reason_display()}). "
                       "ابتدا باید کتاب جایگزین را بیاورد.")

    return True, ""


def issue_loan(book: Book, member: Member, days: int = None, user=None) -> Loan:
    """
    امانت دادن کتاب به یک عضو.

    بررسی‌ها:
      • کتاب موجود باشد
      • عضو مجاز به امانت گرفتن باشد (فعال، حد کتاب، بدون دیرکرد، بدون جبران باز)

    پس از ثبت: کتاب ناموجود می‌شود تا بازگشت.
    """
    settings = LibrarySettings.get()
    days = days or settings.loan_period_days

    if not book.is_available:
        raise ValueError("این کتاب موجود نیست.")

    ok, msg = can_member_borrow(member)
    if not ok:
        raise ValueError(msg)

    with transaction.atomic():
        loan = Loan.objects.create(
            book=book,
            member=member,
            borrow_date=timezone.now().date(),
            due_date=timezone.now().date() + timedelta(days=days),
            handled_by=user,
        )
        book.is_available = False
        book.save(update_fields=['is_available'])
        return loan


def return_loan(loan: Loan, condition: str = None,
                reason: str = None, notes: str = "", user=None):
    """برگشت یک امانت.

    • بدون دلیل: کتاب دوباره موجود می‌شود و اولین رزرو در انتظار «آماده» می‌شود.
    • با دلیل (آسیب‌دیده / گم‌شده): کتاب ناموجود می‌شود و یک جبران «در انتظار»
      ساخته می‌شود تا عضو با یک کتاب جایگزین آن را جبران کند.

    (مدل Book ساده‌شده، فیلد condition/is_lost ندارد؛ وضعیت فقط با
    is_available و رکورد جبران پیگیری می‌شود.)
    """
    if loan.returned_date:
        raise ValueError("این امانت قبلاً برگشت داده شده.")

    today = timezone.now().date()
    book = loan.book
    condition = condition or "good"

    with transaction.atomic():
        loan.returned_date = today
        loan.condition_at_return = condition
        loan.save(update_fields=['returned_date', 'condition_at_return'])

        if reason in ('damaged', 'lost'):
            book.is_available = False
        else:
            book.is_available = True
        book.save(update_fields=['is_available'])

        if reason in ('damaged', 'lost'):
            Compensation.objects.create(
                loan=loan, reason=reason, notes=notes, handled_by=user,
            )
        else:
            next_res = Reservation.objects.filter(
                book=book, status='pending'
            ).order_by('reserved_at').first()
            if next_res:
                next_res.status = 'ready'
                next_res.save(update_fields=['status'])


def renew_loan(loan: Loan, extra_days: int = None) -> Loan:
    settings = LibrarySettings.get()
    if loan.returned_date:
        raise ValueError("امانت بسته است.")
    if loan.renew_count >= settings.max_renewals:
        raise ValueError("به حد مجاز تمدید رسیده.")
    if Reservation.objects.filter(book=loan.book,
                                   status__in=['pending', 'ready']).exists():
        raise ValueError("کتاب رزرو شده، تمدید ممکن نیست.")

    extra_days = extra_days or settings.loan_period_days
    loan.due_date = loan.due_date + timedelta(days=extra_days)
    loan.renew_count += 1
    loan.last_renew_date = timezone.now().date()
    loan.save(update_fields=['due_date', 'renew_count', 'last_renew_date'])
    return loan


def fulfill_compensation(comp: Compensation, replacement_book: Book, user=None):
    if comp.status != 'pending':
        raise ValueError("این جبران قبلاً بسته شده است.")
    if replacement_book is None:
        raise ValueError("کتاب جایگزین انتخاب نشده.")
    if not replacement_book.is_available:
        raise ValueError("کتاب جایگزین باید در وضعیت «موجود» ثبت شده باشد.")

    with transaction.atomic():
        comp.status = 'fulfilled'
        comp.replacement_book = replacement_book
        comp.fulfilled_at = timezone.now()
        comp.handled_by = user
        comp.save()


def waive_compensation(comp: Compensation, user=None, notes: str = ""):
    if comp.status != 'pending':
        raise ValueError("این جبران قبلاً بسته شده است.")
    comp.status = 'waived'
    comp.fulfilled_at = timezone.now()
    comp.handled_by = user
    if notes:
        comp.notes = (comp.notes + "\n" + notes).strip()
    comp.save()


# =====================================================================
# سیستم هشدار دیرکرد (Overdue Notification)
# =====================================================================
def check_overdue_loans() -> int:
    """
    امانت‌های بازِ دیرکرد را بررسی می‌کند و برای هر امانتی که هنوز
    هشدارِ خوانده‌نشده ندارد، یک Notification می‌سازد.

    خواص:
      • شرطِ دیرکرد بر اساس تاریخ است (due_date < امروز)، نه زمان اجرا؛
        بنابراین بعد از روشن‌شدن سیستم، در اولین نوبتِ چک، همهٔ
        دیرکردهای جدید (حتی بعد از چند روز خاموشی) شناسایی می‌شوند.
      • idempotent است: اجرای چندباره (نوبت‌های بعدی تایمر، روشن/خاموش
        شدن سیستم) هیچ هشدار تکراری نمی‌سازد؛ برای هر امانت فقط یک
        هشدارِ باز (is_read=False) وجود دارد (قید یکتایی + منطق کد).

    مقدار برگشتی: تعداد هشدارهای تازهٔ ساخته‌شده در این نوبت (۰ اگر
    چیزی جدید نباشد). این را تایمر برای تصمیم‌گیری دربارهٔ پخش صدا/هشدار
    به‌کار می‌گیرد.
    """
    from .models import Loan, Notification
    from django.db import transaction, IntegrityError

    today = timezone.now().date()
    # امانت‌های باز که موعدشان گذشته است
    overdue_loans = Loan.objects.filter(
        returned_date__isnull=True,
        due_date__lt=today,
    ).select_related('member', 'book')

    created = 0
    for loan in overdue_loans:
        # اگر از قبل هشدار (در هر وضعیت خواندن) برای این امانت وجود
        # دارد، تکرار نمی‌کنیم — idempotent و هماهنگ با قید یکتاییِ
        # «حداکثر یک هشدار دیرکرد برای هر امانت» در مدل.
        if Notification.objects.filter(loan=loan).exists():
            continue

        days = (today - loan.due_date).days
        message = (
            f"کتاب «{loan.book_title_snapshot}» (کد {loan.book.book_code}) "
            f"دستِ {loan.member_name_snapshot} (کد {loan.member.member_code}) "
            f"{days} روز دیرکرد است و باید بازگردد."
        )
        if loan.member.phone:
            message += f" شماره تماس عضو: {loan.member.phone}"
        try:
            with transaction.atomic():
                Notification.objects.create(
                    loan=loan, message=message, is_read=False,
                )
            created += 1
        except IntegrityError:
            # قید یکتایی: اگر رکورد تکراری به‌طور رقابتی ایجاد شده،
            # نادیده می‌گیریم (بدون خطا)
            pass

    return created