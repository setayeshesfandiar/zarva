from django.conf import settings
from django.db import models
from django.db.models import Q


class Payment(models.Model):

    class Direction(models.TextChoices):
        RECEIVED = 'RECEIVED', 'دریافت'
        PAID = 'PAID', 'پرداخت'

    class Method(models.TextChoices):
        MONEY = 'MONEY', 'نقدی'
        GOLD = 'GOLD', 'طلا'

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='payments'
    )

    party = models.ForeignKey(
        'parties.Party',
        on_delete=models.PROTECT,
        related_name='payments'
    )

    invoice = models.ForeignKey(
        'invoices.Invoice',
        on_delete=models.PROTECT,
        related_name='payments',
        null=True,
        blank=True
    )

    direction = models.CharField(
        max_length=10,
        choices=Direction.choices
    )

    method = models.CharField(
        max_length=10,
        choices=Method.choices
    )

    amount_money = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True
    )

    gold_weight_grams = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        null=True,
        blank=True
    )

    gold_purity = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    tracking_code = models.CharField(
        max_length=100,
        blank=True,
        default=''
    )

    notes = models.TextField(
        blank=True,
        default=''
    )

    idempotency_key = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_payments'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['shop', 'created_at']),
            models.Index(fields=['shop', 'party']),
            models.Index(fields=['shop', 'direction']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['shop', 'idempotency_key'],
                condition=Q(idempotency_key__isnull=False),
                name='unique_payment_idempotency_per_shop'
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        method='MONEY',
                        amount_money__gt=0,
                        gold_weight_grams__isnull=True,
                        gold_purity__isnull=True
                    )
                    |
                    Q(
                        method='GOLD',
                        amount_money__isnull=True,
                        gold_weight_grams__gt=0,
                        gold_purity__gte=1,
                        gold_purity__lte=1000
                    )
                ),
                name='payment_amount_matches_method'
            ),
        ]

    def __str__(self):
        return f'{self.direction} - {self.party.full_name}'



class PartyLedgerEntry(models.Model):
    """
    دفتر حساب اشخاص.

    PAYMENT: پرداخت یا دریافت پول/طلا
    INVOICE: فاکتور نهایی‌شده
    REVERSAL: سند معکوس یک ردیف قبلی

    قرارداد علامت:
    مثبت = طرف حساب به مغازه بدهکار است.
    منفی = مغازه به طرف حساب بدهکار است.
    """

    class EntryType(models.TextChoices):
        PAYMENT = 'PAYMENT', 'Payment'
        INVOICE = 'INVOICE', 'Invoice'
        REVERSAL = 'REVERSAL', 'Reversal'

    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name='ledger_entries',
        null=True,
        blank=True,
    )

    invoice = models.ForeignKey(
        'invoices.Invoice',
        on_delete=models.PROTECT,
        related_name='ledger_entries',
        null=True,
        blank=True,
    )

    reversal_of = models.OneToOneField(
        'self',
        on_delete=models.PROTECT,
        related_name='reversal_entry',
        null=True,
        blank=True,
    )

    entry_type = models.CharField(
        max_length=10,
        choices=EntryType.choices,
        default=EntryType.PAYMENT,
    )

    # مشخص می‌کند این ردیف مربوط به کدام جزء است:
    # MONEY ، GOLD_750 ، GOLD_585 و ...
    component_key = models.CharField(
        max_length=20,
        default='MONEY',
    )

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='party_ledger_entries',
    )

    party = models.ForeignKey(
        'parties.Party',
        on_delete=models.PROTECT,
        related_name='ledger_entries',
    )

    # فیلدهای قدیمی برای سازگاری با اطلاعات قبلی
    direction = models.CharField(
        max_length=10,
        choices=Payment.Direction.choices,
        blank=True,
        default='',
    )

    method = models.CharField(
        max_length=10,
        choices=Payment.Method.choices,
        blank=True,
        default='',
    )

    amount_money = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
    )

    gold_weight_grams = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        null=True,
        blank=True,
    )

    gold_purity = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    # مانده‌های علامت‌دار
    money_delta = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    gold_weight_delta = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
    )

    description = models.CharField(
        max_length=255,
        blank=True,
        default='',
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

        indexes = [
            models.Index(
                fields=['shop', 'party', 'created_at'],
            ),
            models.Index(
                fields=['shop', 'entry_type'],
            ),
            models.Index(
                fields=['shop', 'party', 'gold_purity'],
            ),
        ]

        constraints = [
            # هر ردیف دقیقاً یک منبع دارد.
            models.CheckConstraint(
                condition=(
                    Q(
                        payment__isnull=False,
                        invoice__isnull=True,
                        reversal_of__isnull=True,
                    )
                    |
                    Q(
                        payment__isnull=True,
                        invoice__isnull=False,
                        reversal_of__isnull=True,
                    )
                    |
                    Q(
                        payment__isnull=True,
                        invoice__isnull=True,
                        reversal_of__isnull=False,
                    )
                ),
                name='ledger_exactly_one_source',
            ),

            # هر جزء از هر پرداخت فقط یک بار ثبت می‌شود.
            models.UniqueConstraint(
                fields=['payment', 'component_key'],
                condition=Q(payment__isnull=False),
                name='unique_ledger_payment_component',
            ),

            # هر جزء از هر فاکتور فقط یک بار ثبت می‌شود.
            models.UniqueConstraint(
                fields=['invoice', 'component_key'],
                condition=Q(invoice__isnull=False),
                name='unique_ledger_invoice_component',
            ),
        ]

    def __str__(self):
        return f'{self.party.full_name} - {self.entry_type} - {self.component_key}'
    