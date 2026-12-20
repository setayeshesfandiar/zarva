from django.urls import path

from .views import (
    ProductListCreateView,
    ProductDetailView,
    InventorySummaryView,
    InventoryMovementListView,
    InventoryAdjustmentView,
)
from .views import (
    ProductListCreateView,
    ProductDetailView,
    InventorySummaryView,
    InventoryMovementListView,
    InventoryAdjustmentView,
    InventoryOpeningBalanceView,
    ProductQrLookupView,
)
urlpatterns = [
    path('qr/<str:qr_id>/', ProductQrLookupView.as_view(), name='product-qr-lookup'),
    path(
        'products/',
        ProductListCreateView.as_view(),
        name='product-list-create'
    ),

    path(
        'products/<int:product_id>/',
        ProductDetailView.as_view(),
        name='product-detail'
    ),

    path(
        'inventory/summary/',
        InventorySummaryView.as_view(),
        name='inventory-summary'
    ),

    path(
        'inventory/movements/',
        InventoryMovementListView.as_view(),
        name='inventory-movements'
    ),

    path(
        'inventory/adjustments/',
        InventoryAdjustmentView.as_view(),
        name='inventory-adjustment'
    ),
    path(
    'inventory/opening-balances/',
    InventoryOpeningBalanceView.as_view(),
    name='inventory-opening-balance'
),
]