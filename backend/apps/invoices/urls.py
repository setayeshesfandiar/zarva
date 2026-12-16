from django.urls import path

from .views import (
    InvoiceListCreateView,
    InvoiceDetailView,
    InvoiceFinalizeView,
    InvoiceReverseView,
)

urlpatterns = [
    path('invoices/', InvoiceListCreateView.as_view(), name='invoice-list'),
    path('invoices/<int:invoice_id>/', InvoiceDetailView.as_view(), name='invoice-detail'),
    path('invoices/<int:invoice_id>/finalize/', InvoiceFinalizeView.as_view(), name='invoice-finalize'),
    path('invoices/<int:invoice_id>/reverse/', InvoiceReverseView.as_view(), name='invoice-reverse'),
]