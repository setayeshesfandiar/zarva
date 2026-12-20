from django.urls import path

from .views import (
    PaymentListCreateView,
    PaymentDetailView,
    PartyStatementView,
    PaymentReverseView
)

urlpatterns = [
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