from django.urls import path
from . import views

urlpatterns = [
    path('',                         views.home,           name='home'),
    path('books/',                   views.book_list,      name='book_list'),
    path('books/search/',            views.book_search,    name='book_search'),
    path('books/<int:pk>/',          views.book_detail,    name='book_detail'),

    path('members/',                 views.member_list,    name='member_list'),
    path('members/add/',             views.member_create,  name='member_create'),

    path('loans/',                   views.loan_list,      name='loan_list'),
    path('loans/issue/',             views.issue_loan_view, name='issue_loan'),
    path('loans/<int:pk>/return/',   views.return_loan_view, name='return_loan'),
    path('loans/<int:pk>/renew/',    views.renew_loan_view, name='renew_loan'),

    path('compensations/',                    views.compensation_list,          name='compensation_list'),
    path('compensations/<int:pk>/fulfill/',   views.compensation_fulfill_view,  name='compensation_fulfill'),
    path('compensations/<int:pk>/waive/',     views.compensation_waive_view,    name='compensation_waive'),
    path('add-book/', views.add_book_simple, name='add_book_simple'),
    path('notifications/<int:pk>/read/', views.notification_mark_read, name='notification_mark_read'),
]