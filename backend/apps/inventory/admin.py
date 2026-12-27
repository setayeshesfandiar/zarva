from django.contrib import admin

from .models import InventoryItem, InventoryMovement


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'category',
        'purity',
        'weight_grams',
        'ownership_type',
        'shop',
        'is_active',
    )

    list_filter = (
        'category',
        'ownership_type',
        'is_active',
        'shop',
    )

    search_fields = (
        'name',
        'qr_code_id',
    )


@admin.register(InventoryMovement)
class InventoryMovementAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'product',
        'movement_type',
        'quantity_change',
        'weight_change_grams',
        'shop',
        'created_by',
        'created_at',
    )

    list_filter = (
        'movement_type',
        'shop',
    )

    search_fields = (
        'product__name',
        'reason',
    )

    readonly_fields = (
        'shop',
        'product',
        'movement_type',
        'quantity_change',
        'weight_change_grams',
        'reason',
        'party',
        'source_type',
        'source_id',
        'created_by',
        'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False