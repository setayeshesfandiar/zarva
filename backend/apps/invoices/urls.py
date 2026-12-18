from django.urls import path

from .views import (
    InvoiceListCreateView,
    InvoicePreviewView,
    InvoiceDetailView,
    InvoiceFinalizeView,
    InvoiceReverseView,
    InvoiceReturnView,
    InvoiceCorrectionView,
)

urlpatterns = [
    path('invoices/preview/', InvoicePreviewView.as_view(), name='invoice-preview'),
    path('invoices/', InvoiceListCreateView.as_view(), name='invoice-list'),
    path('invoices/<int:invoice_id>/', InvoiceDetailView.as_view(), name='invoice-detail'),
    path('invoices/<int:invoice_id>/finalize/', InvoiceFinalizeView.as_view(), name='invoice-finalize'),
    path('invoices/<int:invoice_id>/reverse/', InvoiceReverseView.as_view(), name='invoice-reverse'),
    path('invoices/<int:invoice_id>/return/', InvoiceReturnView.as_view(), name='invoice-return'),
    path('invoices/<int:invoice_id>/correction/', InvoiceCorrectionView.as_view(), name='invoice-correction'),
]