from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from .models import Author, Book, LibrarySettings, Member
from .services import issue_loan


class BookInventoryTests(TestCase):
    def setUp(self):
        self.author = Author.objects.create(full_name='نویسنده آزمایشی')

    def add_book(self, total=4, available=2):
        return self.client.post(reverse('add_book_simple'), {
            'title': 'بینوایان',
            'author': self.author.pk,
            'shelf_number': 1,
            'row': 1,
            'total_copies': total,
            'available_copies': available,
        })

    def test_add_book_records_total_and_available_physical_copies(self):
        response = self.add_book()

        self.assertRedirects(response, reverse('home'))
        books = list(Book.objects.order_by('book_code'))
        self.assertEqual(len(books), 4)
        self.assertEqual(len({book.book_code for book in books}), 4)
        self.assertEqual(sum(book.is_available for book in books), 2)

        response = self.client.get(reverse('book_list'))
        self.assertContains(response, '2 / 4')

        response = self.client.get(
            reverse('book_search'),
            {'q': books[0].book_code},
        )
        self.assertContains(response, '2 / 4')

    def test_available_copies_cannot_exceed_total(self):
        response = self.add_book(total=2, available=3)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Book.objects.exists())
        self.assertContains(response, 'تعداد نسخه‌های آمادهٔ امانت نمی‌تواند از تعداد کل بیشتر باشد.')

    def test_zero_available_copies_are_displayed_as_unavailable(self):
        self.add_book(total=2, available=0)

        response = self.client.get(reverse('book_list'))

        self.assertContains(response, '0 / 2')
        self.assertContains(response, 'غیرقابل امانت')

    def test_django_admin_book_add_accepts_copy_counts(self):
        user = get_user_model().objects.create_superuser(
            username='book-admin',
            email='admin@example.test',
            password='test-password',
        )
        self.client.force_login(user)

        response = self.client.post(reverse('admin:books_book_add'), {
            'title': 'بینوایان',
            'author': self.author.pk,
            'shelf_number': 1,
            'row': 1,
            'total_copies': 3,
            'available_copies': 2,
            '_save': 'ذخیره',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Book.objects.count(), 3)
        self.assertEqual(Book.objects.filter(is_available=True).count(), 2)

    def test_loan_reduces_available_stock_without_changing_total(self):
        self.add_book(total=4, available=2)
        book = Book.objects.filter(is_available=True).first()
        member = Member.objects.create(
            national_id='test-member-1',
            first_name='عضو',
            last_name='آزمایشی',
            father_name='پدر',
            phone='0700000000',
            address='نشانی آزمایشی',
            membership_type='temporary',
        )

        issue_loan(book, member)

        response = self.client.get(reverse('book_list'))
        self.assertContains(response, '1 / 4')


class MembershipTypeTests(TestCase):
    def test_membership_types_are_temporary_and_permanent(self):
        field = Member._meta.get_field('membership_type')

        self.assertEqual(
            field.choices,
            [('temporary', 'موقت'), ('permanent', 'دایمی')],
        )
        self.assertEqual(field.default, 'permanent')
        user = get_user_model().objects.create_user(
            username='admin-test',
            password='test-password',
        )
        self.client.force_login(user)
        self.assertContains(
            self.client.get(reverse('member_create')),
            '<option value="temporary">موقت</option>',
        )
        self.assertContains(
            self.client.get(reverse('member_create')),
            '<option value="permanent" selected>دایمی</option>',
        )


class ReleaseFooterTests(TestCase):
    def test_application_footer_shows_requested_version_and_date(self):
        response = self.client.get(reverse('home'))

        self.assertContains(response, 'نسخهٔ ۴')
        self.assertContains(response, '۹ جدی ۱۴۰۵')


class LoanIssueSearchTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='lending-admin',
            password='test-password',
        )
        self.client.force_login(self.user)
        self.author = Author.objects.create(full_name='نویسنده جستجو')
        self.available_book = Book.objects.create(
            title='بینوایان',
            author=self.author,
            shelf_number=1,
            row=1,
        )
        self.unavailable_book = Book.objects.create(
            title='بینوایان',
            author=self.author,
            shelf_number=1,
            row=1,
            is_available=False,
        )
        self.member = Member.objects.create(
            national_id='member-search-test',
            first_name='عضو',
            last_name='جستجو',
            father_name='پدر',
            phone='0700000000',
            address='نشانی آزمایشی',
        )

    def test_initial_issue_page_contains_no_book_or_member_results(self):
        response = self.client.get(reverse('issue_loan'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.available_book.title)
        self.assertNotContains(response, self.member.full_name)
        self.assertNotContains(response, f'<option value="{self.available_book.pk}">')

    def test_book_search_matches_title_code_or_author_but_only_returns_available(self):
        url = reverse('issue_loan')
        for query in (
            {'book_q': 'بینوا'},
            {'book_q': self.available_book.book_code},
            {'book_q': self.author.full_name},
        ):
            with self.subTest(query=query):
                response = self.client.get(url, query)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    [item['id'] for item in response.json()['results']],
                    [self.available_book.pk],
                )

    def test_member_search_matches_name_or_member_code_and_hides_inactive(self):
        inactive_member = Member.objects.create(
            national_id='inactive-member-search-test',
            first_name='عضو',
            last_name='غیرفعال',
            father_name='پدر',
            phone='0700000001',
            address='نشانی آزمایشی',
            is_active=False,
        )
        url = reverse('issue_loan')

        for query in (
            {'member_q': 'جستجو'},
            {'member_q': self.member.member_code},
        ):
            with self.subTest(query=query):
                response = self.client.get(url, query)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    [item['id'] for item in response.json()['results']],
                    [self.member.pk],
                )
                self.assertNotIn(
                    inactive_member.pk,
                    [item['id'] for item in response.json()['results']],
                )

    def test_empty_search_queries_return_no_results(self):
        url = reverse('issue_loan')

        self.assertEqual(self.client.get(url, {'book_q': ''}).json()['results'], [])
        self.assertEqual(self.client.get(url, {'member_q': ''}).json()['results'], [])

    def test_blank_member_deposit_uses_500_afn_and_custom_value_is_preserved(self):
        create_url = reverse('member_create')
        common_data = {
            'national_id': 'deposit-default-test',
            'first_name': 'عضو',
            'last_name': 'ودیعه',
            'father_name': 'پدر',
            'phone': '0700000000',
            'address': 'نشانی آزمایشی',
        }
        response = self.client.post(create_url, {**common_data, 'deposit_amount': ''})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Member.objects.get(national_id='deposit-default-test').deposit_amount,
            500,
        )

        response = self.client.post(create_url, {
            **common_data,
            'national_id': 'deposit-custom-test',
            'deposit_amount': '750',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Member.objects.get(national_id='deposit-custom-test').deposit_amount,
            750,
        )

    def test_library_default_deposit_is_500_afn(self):
        self.assertEqual(LibrarySettings.get().default_deposit, 500)

    def test_selected_book_and_member_can_be_issued(self):
        response = self.client.post(reverse('issue_loan'), {
            'book': self.available_book.pk,
            'member': self.member.pk,
        })

        self.assertEqual(response.status_code, 302)
        self.available_book.refresh_from_db()
        self.assertFalse(self.available_book.is_available)

