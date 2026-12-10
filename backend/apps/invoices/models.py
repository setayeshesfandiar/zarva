
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Invoice(models.Model):

    class InvoiceType(models.TextChoices):
        PURCHASE = 'PURCHASE', 'Purchase'
        SALE = 'SALE', 'Sale'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        FINALIZED = 'FINALIZED', 'Finalized'
        REVERSED = 'REVERSED', 'Reversed'

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='invoices',
    )

    invoice_number = models.CharField(max_length=40)

    invoice_type = models.CharField(
        max_length=10,
        choices=InvoiceType.choices,
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    party = models.ForeignKey(
        'parties.Party',
        on_delete=models.PROTECT,
        related_name='invoices',
        null=True,
        blank=True,
    )

    gold_rate = models.ForeignKey(
        'goldrates.GoldRate',
        on_delete=models.PROTECT,
        related_name='invoices',
        null=True,
        blank=True,
    )

    rate_snapshot = models.JSONField(default=dict, blank=True)
    pricing_snapshot = models.JSONField(default=dict, blank=True)

    subtotal = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    wage_total = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    profit_total = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    tax_total = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    notes = models.TextField(blank=True, default='')

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_invoices',
    )

    finalized_at = models.DateTimeField(null=True, blank=True)
    reversed_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['shop', 'invoice_number'],
                name='unique_invoice_number_per_shop',
            ),
        ]
        indexes = [
            models.Index(fields=['shop', 'status']),
            models.Index(fields=['shop', 'invoice_type']),
            models.Index(fields=['shop', 'created_at']),
        ]

    def __str__(self):
        return f'{self.invoice_number} - {self.invoice_type}'


class InvoiceItem(models.Model):

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name='items',
    )

    product = models.ForeignKey(
        'inventory.InventoryItem',
        on_delete=models.PROTECT,
        related_name='invoice_items',
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )

    weight_grams = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        validators=[MinValueValidator(Decimal('0.001'))],
    )

    purity = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
    )

    rate_per_gram = models.DecimalField(
        max_digits=18,
        decimal_places=2,
    )

    base_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    wage_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    wage_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    profit_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    profit_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    tax_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    tax_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    total_amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    calculation_snapshot = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.invoice.invoice_number} - {self.product.name}'
