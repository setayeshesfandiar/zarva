from django.urls import path

from .views import (
    PaymentListCreateView,
    PaymentDetailView,
    PartyStatementView,
    PaymentReverseView,
    BankCardListCreateView,
    BankCardDetailView,
    DepositSubmissionListCreateView,
    DepositSubmissionReviewView,
    DepositReceiptView,
)

urlpatterns = [
    path('bank-cards/', BankCardListCreateView.as_view()),
    path('bank-cards/<int:card_id>/', BankCardDetailView.as_view()),
    path('deposit-submissions/', DepositSubmissionListCreateView.as_view()),
    path('deposit-submissions/<int:submission_id>/receipt/', DepositReceiptView.as_view()),
    path('deposit-submissions/<int:submission_id>/review/', DepositSubmissionReviewView.as_view()),
    path('payments/', PaymentListCreateView.as_view()),

    path(
        'payments/<int:payment_id>/reverse/',
        PaymentReverseView.as_view()
    ),

    path('payments/<int:payment_id>/', PaymentDetailView.as_view()),

    path(
        'parties/<int:party_id>/statement/',
        PartyStatementView.as_view()
    ),
]