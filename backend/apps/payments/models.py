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
    دفتر گردش اشخاص.

    این جدول سابقه پرداخت‌ها را نگه می‌دارد.
    برای هر پرداخت دقیقاً یک ردیف ساخته می‌شود.
    """

    payment = models.OneToOneField(
        Payment,
        on_delete=models.PROTECT,
        related_name='ledger_entry'
    )

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='party_ledger_entries'
    )

    party = models.ForeignKey(
        'parties.Party',
        on_delete=models.PROTECT,
        related_name='ledger_entries'
    )

    direction = models.CharField(
        max_length=10,
        choices=Payment.Direction.choices
    )

    method = models.CharField(
        max_length=10,
        choices=Payment.Method.choices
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

    description = models.CharField(
        max_length=255,
        blank=True,
        default=''
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['shop', 'party', 'created_at']),
            models.Index(fields=['shop', 'method']),
        ]

    def __str__(self):
        return f'{self.party.full_name} - {self.direction}'