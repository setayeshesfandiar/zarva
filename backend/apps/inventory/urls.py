from django.urls import path

from .views import (
    ProductListCreateView,
    ProductDetailView,
    InventorySummaryView,
    InventoryMovementListView,
    InventoryAdjustmentView,
)

urlpatterns = [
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
]