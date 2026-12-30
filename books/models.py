from django.db import models, transaction, IntegrityError
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator

# =====================================================================
# شمارنده برای کدهای سه‌رقمی امن
# =====================================================================
class Sequence(models.Model):
    name  = models.CharField(max_length=50, unique=True)
    value = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "آیدی نمبر"
        verbose_name_plural = "آیدی نمبر ها"

    @classmethod
    def next_value(cls, name: str, seed: int = 0) -> int:
        with transaction.atomic():
            try:
                seq = cls.objects.select_for_update().get(name=name)
            except cls.DoesNotExist:
                try:
                    seq = cls.objects.create(name=name, value=seed)
                except IntegrityError:
                    seq = cls.objects.select_for_update().get(name=name)
            # ترمیم خودکار: اگر ردیف موجود از بزرگترین کد واقعی عقب مانده،
            # آن را به seed برسانید تا هرگز با رکورد موجود تکراری نشود
            if seq.value < seed:
                seq.value = seed
            seq.value += 1
            seq.save(update_fields=['value'])
            return seq.value

    @classmethod
    def peek(cls, name: str) -> int:
        try:
            return cls.objects.get(name=name).value
        except cls.DoesNotExist:
            return 0


# =====================================================================
# نویسنده
# =====================================================================
class Author(models.Model):
    full_name   = models.CharField(max_length=200, verbose_name="نام کامل")
    bio         = models.TextField(blank=True, verbose_name="زندگینامه")
    birth_year  = models.CharField(max_length=20, blank=True, verbose_name="سال تولد")
    death_year  = models.CharField(max_length=20, blank=True, verbose_name="سال وفات")
    nationality = models.CharField(max_length=100, blank=True, verbose_name="ملیت")
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "نویسنده"
        verbose_name_plural = "نویسندگان"
        ordering = ['full_name']

    def __str__(self):
        return self.full_name


# =====================================================================
# کتاب (نسخه ساده شده با قفسه و ردیف متنی)
# =====================================================================
class Book(models.Model):
    book_code = models.CharField(max_length=10, unique=True, editable=False, verbose_name="آیدی کتاب")
    title      = models.CharField(max_length=300, db_index=True, verbose_name="نام کتاب")
    author     = models.ForeignKey(Author, on_delete=models.PROTECT, related_name='books', verbose_name="نویسنده")
    
    shelf_number = models.PositiveIntegerField(
        verbose_name="شماره قفسه",
        validators=[
            MinValueValidator(1, message="شماره قفسه باید حداقل ۱ باشد."),
            MaxValueValidator(100, message="شماره قفسه نمی‌تواند بیشتر از ۱۰۰ باشد.")
        ]
    )
    
    row = models.PositiveIntegerField(
        verbose_name="شماره ردیف",
        validators=[
            MinValueValidator(1, message="شماره ردیف باید حداقل ۱ باشد."),
            MaxValueValidator(50, message="شماره ردیف نمی‌تواند بیشتر از ۵۰ باشد.")
        ]
    )
    
    is_available = models.BooleanField(default=True, db_index=True, verbose_name="موجود")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "کتاب"
        verbose_name_plural = "کتاب‌ها"
        ordering = ['title']

    def __str__(self):
        return f"{self.book_code} — {self.title}"

    def save(self, *args, **kwargs):
        if not self.book_code:
            seed = 0
            for code in Book.objects.exclude(pk=self.pk).values_list('book_code', flat=True):
                try:
                    seed = max(seed, int(code))
                except (TypeError, ValueError):
                    pass
            n = Sequence.next_value('book', seed=seed)
            self.book_code = f"{n:03d}"
        super().save(*args, **kwargs)

    @property
    def location(self):
        return f"قفسه {self.shelf_number}، ردیف {self.row}"


# =====================================================================
# عضو (امانت‌گیرنده)
# =====================================================================
class Member(models.Model):
    member_code = models.CharField(max_length=10, unique=True, editable=False, verbose_name="کد عضویت")
    national_id   = models.CharField(max_length=30, unique=True, verbose_name="نمبر تذکره")
    first_name    = models.CharField(max_length=100, verbose_name="اسم")
    last_name     = models.CharField(max_length=100, verbose_name="تخلص")
    father_name   = models.CharField(max_length=100, verbose_name="نام پدر")
    gender        = models.CharField(max_length=10, choices=[('M', 'مرد'), ('F', 'زن')], default='M', verbose_name="جنسیت")
    phone        = models.CharField(max_length=20, verbose_name="شماره تماس")
    phone_alt    = models.CharField(max_length=20, blank=True, verbose_name="تماس دوم")
    address      = models.TextField(verbose_name="آدرس")
    membership_type = models.CharField(
        max_length=20,
        choices=[('temporary', 'موقت'), ('permanent', 'دایمی')],
        default='permanent',
        verbose_name="نوع عضویت",
    )
    membership_date   = models.DateField(default=timezone.now, verbose_name="تاریخ عضویت")
    membership_expiry = models.DateField(null=True, blank=True, verbose_name="تاریخ انقضا")
    is_active         = models.BooleanField(default=True, verbose_name="فعال")
    deposit_amount  = models.DecimalField(max_digits=10, decimal_places=2, default=500, verbose_name="مقدار ودیعه")
    deposit_paid    = models.BooleanField(default=False, verbose_name="ودیعه پرداخت شده")
    notes      = models.TextField(blank=True, verbose_name="یادداشت")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "عضو"
        verbose_name_plural = "اعضا"
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f"{self.member_code} — {self.first_name} {self.last_name}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def save(self, *args, **kwargs):
        if not self.member_code:
            seed = 0
            for code in Member.objects.exclude(pk=self.pk).values_list('member_code', flat=True):
                try:
                    seed = max(seed, int(code))
                except (TypeError, ValueError):
                    pass
            n = Sequence.next_value('member', seed=seed)
            self.member_code = f"{n:03d}"
        super().save(*args, **kwargs)

    def active_loans_count(self):
        return self.loans.filter(returned_date__isnull=True).count()


# =====================================================================
# امانت
# =====================================================================
class Loan(models.Model):
    loan_code = models.CharField(max_length=15, unique=True, editable=False, verbose_name="کد امانت")
    book   = models.ForeignKey(Book, on_delete=models.PROTECT, related_name='loans', verbose_name="کتاب")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name='loans', verbose_name="عضو")
    borrow_date     = models.DateField(default=timezone.now, verbose_name="تاریخ اخذ")
    due_date        = models.DateField(verbose_name="تاریخ بازگشت")
    returned_date   = models.DateField(null=True, blank=True, verbose_name="تاریخ برگشت واقعی")
    renew_count     = models.PositiveIntegerField(default=0, verbose_name="تعداد تمدید")
    last_renew_date = models.DateField(null=True, blank=True, verbose_name="آخرین تمدید")
    book_title_snapshot  = models.CharField(max_length=300, blank=True, editable=False)
    member_name_snapshot = models.CharField(max_length=200, blank=True, editable=False)
    condition_at_borrow = models.CharField(max_length=20, blank=True, verbose_name="وضعیت هنگام تحویل")
    condition_at_return = models.CharField(max_length=20, blank=True, verbose_name="وضعیت هنگام برگشت")
    handled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='loans_handled', verbose_name="ثبت‌کننده")
    notes = models.TextField(blank=True, verbose_name="یادداشت")

    class Meta:
        verbose_name = "امانت"
        verbose_name_plural = "امانت‌ها"
        ordering = ['-borrow_date']
        indexes = [
            models.Index(fields=['due_date'], name='due_idx'),
            models.Index(fields=['returned_date'], name='returned_idx'),
        ]

    def __str__(self):
        return f"{self.loan_code} — {self.book.title} → {self.member.full_name}"

    def save(self, *args, **kwargs):
        if not self.loan_code:
            seed = 0
            for code in Loan.objects.exclude(pk=self.pk).values_list('loan_code', flat=True):
                try:
                    seed = max(seed, int(code.split('-')[-1]))
                except (TypeError, ValueError, IndexError):
                    pass
            n = Sequence.next_value('loan', seed=seed)
            self.loan_code = f"L-{n:04d}"
        if not self.book_title_snapshot:
            self.book_title_snapshot = self.book.title
        if not self.member_name_snapshot:
            self.member_name_snapshot = self.member.full_name
        super().save(*args, **kwargs)

    @property
    def is_overdue(self):
        return self.returned_date is None and self.due_date < timezone.now().date()

    @property
    def days_overdue(self):
        if not self.is_overdue:
            return 0
        return (timezone.now().date() - self.due_date).days

    @property
    def status(self):
        if self.returned_date:
            return 'returned'
        if self.is_overdue:
            return 'overdue'
        return 'active'


# =====================================================================
# جبران
# =====================================================================
class Compensation(models.Model):
    REASON_CHOICES = [('damaged', 'آسیب‌دیده'), ('lost', 'گم‌شده')]
    STATUS_CHOICES = [('pending', 'در انتظار جبران'), ('fulfilled', 'جبران شد'), ('waived', 'بخشیده شد')]
    loan   = models.OneToOneField(Loan, on_delete=models.PROTECT, related_name='compensation', verbose_name="امانت مربوطه")
    reason = models.CharField(max_length=20, choices=REASON_CHOICES, verbose_name="دلیل جبران")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name="وضعیت")
    book_title_snapshot = models.CharField(max_length=300, editable=False)
    book_code_snapshot  = models.CharField(max_length=10, editable=False)
    replacement_book = models.ForeignKey(Book, on_delete=models.SET_NULL, null=True, blank=True, related_name='compensations', verbose_name="کتاب جایگزین")
    notes        = models.TextField(blank=True, verbose_name="یادداشت")
    created_at   = models.DateTimeField(auto_now_add=True)
    fulfilled_at = models.DateTimeField(null=True, blank=True, verbose_name="تاریخ جبران")
    handled_by   = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='compensations_handled', verbose_name="ثبت‌کننده")

    class Meta:
        verbose_name = "جبران"
        verbose_name_plural = "جبران‌ها"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.loan.loan_code} — {self.get_reason_display()} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if self.loan_id and not self.book_title_snapshot:
            self.book_title_snapshot = self.loan.book.title
            self.book_code_snapshot  = self.loan.book.book_code
        super().save(*args, **kwargs)


# =====================================================================
# هشدار دیرکرد (Overdue Notification)
# =====================================================================
class Notification(models.Model):
    """
    هشدارِ دیرکرد که تایمرِ پس‌زمینه می‌سازد.

    برای هر امانت، حداکثر **یک** هشدار دیرکرد وجود دارد (قید یکتایی
    روی loan). این قید باعث می‌شود اجرای چندباره‌ی check_overdue_loans
    (نوبت‌های بعدی تایمر، روشن‌شدن مجدد سیستم و...) هیچ هشدار تکراری
    نسازد (idempotent بودن). علامت‌گذاری «خوانده‌شده» فقط is_read را
    تغییر می‌دهد؛ رکورد تکراری ساخته نمی‌شود.
    """
    loan     = models.ForeignKey(Loan, on_delete=models.CASCADE,
                                 related_name='notifications',
                                 verbose_name="امانت مربوطه")
    message  = models.TextField(verbose_name="متن هشدار")
    created_at = models.DateTimeField(auto_now_add=True,
                                      verbose_name="زمان ثبت")
    is_read  = models.BooleanField(default=False, verbose_name="خوانده شده")

    class Meta:
        verbose_name = "هشدار"
        verbose_name_plural = "هشدارها"
        ordering = ['is_read', '-created_at']
        # حداکثر یک هشدار دیرکرد برای هر امانت (جلوگیری از تکرار / idempotent)
        constraints = [
            models.UniqueConstraint(
                fields=['loan'],
                name='unique_one_overdue_notification_per_loan',
            ),
        ]

    def __str__(self):
        return f"هشدار {self.loan.loan_code} — {'خوانده' if self.is_read else 'باز'}"


# =====================================================================
# رزرو
# =====================================================================
class Reservation(models.Model):
    book        = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reservations', verbose_name="کتاب")
    member      = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='reservations', verbose_name="عضو")
    reserved_at = models.DateTimeField(default=timezone.now, verbose_name="تاریخ رزرو")
    expires_at  = models.DateTimeField(verbose_name="تا تاریخ")
    status      = models.CharField(max_length=20, choices=[('pending', 'در انتظار'), ('ready', 'آماده تحویل'), ('fulfilled', 'تحویل شد'), ('cancelled', 'لغو شد')], default='pending', verbose_name="وضعیت")
    notes = models.TextField(blank=True, verbose_name="یادداشت")

    class Meta:
        verbose_name = "رزرو"
        verbose_name_plural = "رزروها"
        ordering = ['-reserved_at']

    def __str__(self):
        return f"{self.book.title} → {self.member.full_name}"


# =====================================================================
# تنظیمات
# =====================================================================
class LibrarySettings(models.Model):
    library_name = models.CharField(max_length=200, default="کتابخانه جامعه‌الاسلام")
    address      = models.TextField(blank=True, verbose_name="آدرس")
    phone        = models.CharField(max_length=20, blank=True, verbose_name="تلفن")
    email        = models.EmailField(blank=True, verbose_name="ایمیل")
    loan_period_days     = models.PositiveIntegerField(default=14, verbose_name="مدت امانت (روز)")
    max_loans_per_member = models.PositiveIntegerField(default=3,  verbose_name="حداکثر کتاب همزمان")
    max_renewals         = models.PositiveIntegerField(default=2,  verbose_name="حداکثر تمدید")
    default_deposit      = models.DecimalField(max_digits=10, decimal_places=2, default=500, verbose_name="ودیعه پیش‌فرض")

    class Meta:
        verbose_name = "تنظیمات کتابخانه"
        verbose_name_plural = "تنظیمات کتابخانه"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj