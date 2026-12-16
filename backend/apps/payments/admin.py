from django.contrib import admin

from .models import Payment, PartyLedgerEntry


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'party',
        'direction',
        'method',
        'amount_money',
        'gold_weight_grams',
        'created_at'
    )

    list_filter = (
        'direction',
        'method',
        'created_at'
    )

    search_fields = (
        'party__full_name',
        'tracking_code',
        'notes'
    )

    readonly_fields = ('created_at',)


@admin.register(PartyLedgerEntry)
class PartyLedgerEntryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'party',
        'direction',
        'method',
        'amount_money',
        'gold_weight_grams',
        'created_at'
    )

    list_filter = (
        'direction',
        'method',
        'created_at'
    )

    search_fields = ('party__full_name',)

    readonly_fields = (
        'payment',
        'shop',
        'party',
        'direction',
        'method',
        'amount_money',
        'gold_weight_grams',
        'gold_purity',
        'description',
        'created_at'
    )