from django.contrib import admin

from .models import Invoice, InvoiceItem


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0
    can_delete = False


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        'invoice_number',
        'invoice_type',
        'status',
        'shop',
        'total_amount',
        'created_at',
    )
    list_filter = ('shop', 'invoice_type', 'status')
    search_fields = (
        'invoice_number',
        'party__full_name',
        'party__phone',
    )
    readonly_fields = (
        'finalized_at',
        'reversed_at',
        'created_at',
        'updated_at',
    )
    inlines = [InvoiceItemInline]


@admin.register(InvoiceItem)
class InvoiceItemAdmin(admin.ModelAdmin):
    list_display = (
        'invoice',
        'product',
        'quantity',
        'weight_grams',
        'total_amount',
    )
    readonly_fields = (
        'base_amount',
        'wage_amount',
        'profit_amount',
        'tax_amount',
        'total_amount',
    )