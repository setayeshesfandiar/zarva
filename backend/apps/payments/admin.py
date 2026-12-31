from django.contrib import admin

from .models import Payment, PartyLedgerEntry, BankCard, DepositSubmission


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


@admin.register(BankCard)
class BankCardAdmin(admin.ModelAdmin):
    list_display = ('id', 'shop', 'bank_name', 'cardholder_name', 'is_active', 'is_default')
    list_filter = ('is_active', 'is_default', 'bank_name')
    search_fields = ('cardholder_name', 'card_number', 'shop__name')


@admin.register(DepositSubmission)
class DepositSubmissionAdmin(admin.ModelAdmin):
    list_display = ('id', 'shop', 'party', 'amount', 'bank_card', 'status', 'submitted_by', 'reviewed_by', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('party__full_name', 'tracking_code', 'shop__name')
    readonly_fields = ('shop', 'party', 'bank_card', 'amount', 'tracking_code', 'notes', 'receipt_image', 'submitted_by', 'reviewed_by', 'reviewed_at', 'payment', 'created_at')
