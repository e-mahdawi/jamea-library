from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Exists, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.utils import timezone
from django.db import transaction
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST
from .models import (Book, Member, Loan, Reservation,
                    LibrarySettings, Compensation, Notification)
from .services import (issue_loan, return_loan, renew_loan,
                        fulfill_compensation, waive_compensation,
                        can_member_borrow)
from .forms import SimpleBookForm


def _with_book_stock_counts(queryset):
    grouped_books = Book.objects.filter(
        title=OuterRef('title'),
        author_id=OuterRef('author_id'),
    ).order_by().values('title', 'author_id')
    total_copies = grouped_books.annotate(total=Count('pk')).values('total')[:1]
    available_copies = grouped_books.filter(is_available=True).annotate(
        total=Count('pk')
    ).values('total')[:1]
    active_loan = Loan.objects.filter(
        book_id=OuterRef('pk'),
        returned_date__isnull=True,
    )
    return queryset.annotate(
        stock_total=Subquery(total_copies),
        stock_available=Coalesce(Subquery(available_copies), Value(0)),
        is_on_loan=Exists(active_loan),
    )


def home(request):
    stats = {
        'total_books':   Book.objects.count(),  # is_lost حذف شد
        'available':     Book.objects.filter(is_available=True).count(),
        'on_loan':       Loan.objects.filter(returned_date__isnull=True).count(),
        'overdue':       Loan.objects.filter(
                            returned_date__isnull=True,
                            due_date__lt=timezone.now().date()
                         ).count(),
        'pending_comp':  Compensation.objects.filter(status='pending').count(),
        'total_members': Member.objects.filter(is_active=True).count(),
    }
    recent_loans = Loan.objects.filter(returned_date__isnull=True)\
                                .select_related('book', 'member')[:10]
    pending_comps = Compensation.objects.filter(status='pending')\
                                          .select_related('loan__book', 'loan__member')[:10]
    # هشدارهای دیرکردِ خوانده‌نشده (بخش «هشدارهای دیرکرد» در داشبورد)
    unread_notifications = Notification.objects.filter(is_read=False)\
                                                .select_related('loan__member', 'loan__book')
    return render(request, 'books/home.html', {
        'stats': stats,
        'recent_loans': recent_loans,
        'pending_comps': pending_comps,
        'unread_notifications': unread_notifications,
    })


def notification_mark_read(request, pk):
    """علامت‌گذاری یک هشدار دیرکرد به‌عنوان خوانده‌شده."""
    if request.method != 'POST':
        return redirect('home')
    notification = get_object_or_404(Notification, pk=pk)
    notification.is_read = True
    notification.save(update_fields=['is_read'])
    messages.success(request, "هشدار به‌عنوان خوانده‌شده ثبت شد.")
    return redirect('home')


def book_search(request):
    q = request.GET.get('q', '').strip()
    books = _with_book_stock_counts(
        Book.objects.select_related('author').all()
    )  # category حذف شد
    if q:
        books = books.filter(
            Q(title__icontains=q) |
            Q(book_code__iexact=q) |
            Q(author__full_name__icontains=q)
        )
    return render(request, 'books/book_search.html', {'books': books, 'q': q})


def book_list(request):
    books = _with_book_stock_counts(Book.objects.select_related('author').all())
    paginator = Paginator(books, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'books/book_list.html', {
        'books': books, 'paginator': paginator, 'page_obj': page_obj,
    })


def book_detail(request, pk):
    book = get_object_or_404(
        _with_book_stock_counts(Book.objects.select_related('author')), pk=pk
    )
    return render(request, 'books/book_detail.html', {'book': book})


def member_list(request):
    members = Member.objects.all()
    q = request.GET.get('q', '').strip()
    if q:
        members = members.filter(
            Q(member_code__iexact=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(national_id__icontains=q)
        )
    paginator = Paginator(members, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'books/member_list.html', {
        'members': members, 'paginator': paginator, 'page_obj': page_obj,
        'q': q,
    })


@login_required
def member_create(request):
    if request.method == 'POST':
        try:
            m = Member(
                national_id   = request.POST['national_id'],
                first_name    = request.POST['first_name'],
                last_name     = request.POST['last_name'],
                father_name   = request.POST['father_name'],
                gender        = request.POST.get('gender', 'M'),
                phone         = request.POST['phone'],
                phone_alt     = request.POST.get('phone_alt', ''),
                address       = request.POST['address'],
                membership_type = request.POST.get('membership_type', 'permanent'),
                deposit_amount  = (
                    request.POST.get('deposit_amount')
                    or LibrarySettings.get().default_deposit
                ),
                deposit_paid    = request.POST.get('deposit_paid') == 'on',
                notes           = request.POST.get('notes', ''),
            )
            m.save()
            messages.success(request, f"عضو جدید با کد {m.member_code} ثبت شد.")
            return redirect('member_list')
        except Exception as e:
            messages.error(request, f"خطا در ثبت: {e}")

    return render(request, 'books/member_form.html')


def loan_list(request):
    loans = Loan.objects.filter(returned_date__isnull=True)\
                        .select_related('book', 'member')
    paginator = Paginator(loans, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'books/loan_list.html', {
        'loans': loans, 'today': timezone.now().date(),
        'paginator': paginator, 'page_obj': page_obj,
    })


@login_required
def issue_loan_view(request):
    if 'book_q' in request.GET:
        query = request.GET.get('book_q', '').strip()
        books = Book.objects.none()
        if query:
            books = _with_book_stock_counts(
                Book.objects.filter(is_available=True).select_related('author')
            ).filter(
                Q(book_code__iexact=query)
                | Q(title__icontains=query)
                | Q(author__full_name__icontains=query)
            )[:20]
        response = JsonResponse({
            'results': [
                {
                    'id': book.pk,
                    'label': (
                        f'{book.book_code} — {book.title} / {book.author.full_name} '
                        f'(نسخه‌های آماده: {book.stock_available} از {book.stock_total})'
                    ),
                }
                for book in books
            ]
        })
        response['Cache-Control'] = 'no-store'
        return response

    if 'member_q' in request.GET:
        query = request.GET.get('member_q', '').strip()
        members = Member.objects.none()
        if query:
            members = Member.objects.filter(is_active=True).filter(
                Q(member_code__iexact=query)
                | Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
                | Q(national_id__icontains=query)
            ).order_by('last_name', 'first_name')[:20]
        response = JsonResponse({
            'results': [
                {
                    'id': member.pk,
                    'label': (
                        f'{member.member_code} — {member.full_name} '
                        f'({member.national_id})'
                    ),
                }
                for member in members
            ]
        })
        response['Cache-Control'] = 'no-store'
        return response

    if request.method == 'POST':
        try:
            book_id = request.POST.get('book')
            member_id = request.POST.get('member')
            if not book_id or not member_id:
                raise ValueError("ابتدا یک کتاب و یک عضو را جستجو و انتخاب کنید.")
            book = get_object_or_404(Book, pk=book_id)
            if not book.is_available:
                raise ValueError("این نسخه دیگر موجود نیست؛ دوباره جستجو کنید.")
            member = get_object_or_404(Member, pk=member_id)
            days   = int(request.POST.get('days') or 0) or None
            issue_loan(book, member, days=days, user=request.user)
            messages.success(request, "امانت با موفقیت ثبت شد.")
            return redirect('home')
        except ValueError as e:
            messages.error(request, str(e))

    return render(request, 'books/loan_form.html', {})


@login_required
def return_loan_view(request, pk):
    loan = get_object_or_404(Loan, pk=pk)
    if loan.returned_date:
        messages.error(request, "این امانت قبلاً برگشت داده شده.")
        return redirect('loan_list')

    if request.method == 'POST':
        try:
            is_ok  = request.POST.get('is_ok') == 'on'
            reason = None
            if not is_ok:
                reason = request.POST.get('reason')
                if reason not in ('damaged', 'lost'):
                    raise ValueError("دلیل جبران را انتخاب کنید.")

            return_loan(
                loan,
                condition=request.POST.get('condition') or None,
                reason=reason,
                notes=request.POST.get('notes', ''),
                user=request.user,
            )
            if reason:
                label = dict(Compensation.REASON_CHOICES)[reason]
                messages.warning(
                    request,
                    f"کتاب با وضعیت «{label}» ثبت شد. برای این عضو، جبران در انتظار ثبت شد."
                )
            else:
                messages.success(request, "برگشت سالم ثبت شد.")
            return redirect('loan_list')
        except ValueError as e:
            messages.error(request, str(e))

    return render(request, 'books/loan_return.html', {'loan': loan})


@login_required
@require_POST
def renew_loan_view(request, pk):
    loan = get_object_or_404(Loan, pk=pk)
    try:
        renew_loan(loan)
        messages.success(request, "تمدید انجام شد.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect('loan_list')


def compensation_list(request):
    status_filter = request.GET.get('status', 'pending')
    comps = Compensation.objects.select_related('loan__book', 'loan__member').all()
    if status_filter in ('pending', 'fulfilled', 'waived'):
        comps = comps.filter(status=status_filter)
    paginator = Paginator(comps, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'books/compensation_list.html', {
        'comps': comps, 'status_filter': status_filter,
        'paginator': paginator, 'page_obj': page_obj,
    })


@login_required
def compensation_fulfill_view(request, pk):
    comp = get_object_or_404(Compensation, pk=pk, status='pending')

    if request.method == 'POST':
        try:
            replacement_id = request.POST.get('replacement_book')
            if not replacement_id:
                raise ValueError("یک کتاب جایگزین انتخاب کنید.")
            replacement = get_object_or_404(Book, pk=replacement_id)
            fulfill_compensation(comp, replacement, user=request.user)
            messages.success(request, "جبران ثبت شد. عضو آزاد شد.")
            return redirect('compensation_list')
        except ValueError as e:
            messages.error(request, str(e))

    available_books = Book.objects.filter(is_available=True).order_by('-created_at')[:100]
    return render(request, 'books/compensation_fulfill.html', {
        'comp': comp, 'available_books': available_books,
    })


@login_required
@require_POST
def compensation_waive_view(request, pk):
    comp = get_object_or_404(Compensation, pk=pk, status='pending')
    if request.method == 'POST':
        try:
            waive_compensation(comp, user=request.user,
                               notes=request.POST.get('notes', ''))
            messages.success(request, "جبران بخشیده شد.")
        except ValueError as e:
            messages.error(request, str(e))
    return redirect('compensation_list')


def add_book_simple(request):
    if request.method == 'POST':
        form = SimpleBookForm(request.POST)
        if form.is_valid():
            total_copies = form.cleaned_data['total_copies']
            available_copies = form.cleaned_data['available_copies']

            with transaction.atomic():
                created_books = []
                for copy_number in range(total_copies):
                    book = Book.objects.create(
                        title         = form.cleaned_data['title'],
                        author        = form.cleaned_data['author'],
                        shelf_number  = form.cleaned_data['shelf_number'],
                        row           = form.cleaned_data['row'],
                        is_available  = copy_number < available_copies,
                    )
                    created_books.append(book)

            codes = '، '.join(b.book_code for b in created_books)
            messages.success(
                request,
                f"کتاب «{form.cleaned_data['title']}» ثبت شد: "
                f"{available_copies} نسخه از {total_copies} نسخه آمادهٔ امانت است. "
                f"آیدی نمبرها: {codes}"
            )
            return redirect('home')
    else:
        form = SimpleBookForm()

    return render(request, 'books/add_book_simple.html', {'form': form})