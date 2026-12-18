
from decimal import Decimal

from django.conf import settings
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)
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

    invoice_date = models.DateField(
        default=timezone.localdate,
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    corrects_invoice = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        related_name='correction_invoices',
        null=True,
        blank=True,
    )

    correction_reason = models.TextField(blank=True, default='')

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
            models.Index(fields=['shop', 'invoice_date']),
        ]

    def __str__(self):
        return f'{self.invoice_number} - {self.invoice_type}'


class InvoiceItem(models.Model):

    class Category(models.TextChoices):
        NEW_GOLD = 'NEW_GOLD', 'New Gold'
        USED_GOLD = 'USED_GOLD', 'Used Gold'
        BROKEN_GOLD = 'BROKEN_GOLD', 'Broken Gold'
        BULLION = 'BULLION', 'Bullion'
        MELTED_GOLD = 'MELTED_GOLD', 'Melted Gold'
        COIN = 'COIN', 'Coin'
        OTHER = 'OTHER', 'Other'

    class OwnershipType(models.TextChoices):
        SHOP_OWNED = 'SHOP_OWNED', 'Shop Owned'
        CONSIGNED = 'CONSIGNED', 'Consigned'

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name='items',
    )

    # در خرید، محصول هنگام نهایی‌سازی ساخته می‌شود.
    # در فروش، محصول باید از قبل انتخاب شده باشد.
    product = models.ForeignKey(
        'inventory.InventoryItem',
        on_delete=models.PROTECT,
        related_name='invoice_items',
        null=True,
        blank=True,
    )

    # اطلاعاتی که برای ساخت محصول خرید لازم هستند.
    item_name = models.CharField(
        max_length=150,
        blank=True,
        default='',
    )

    category = models.CharField(
        max_length=30,
        choices=Category.choices,
        default=Category.NEW_GOLD,
    )

    ownership_type = models.CharField(
        max_length=20,
        choices=OwnershipType.choices,
        default=OwnershipType.SHOP_OWNED,
    )

    owner_party = models.ForeignKey(
        'parties.Party',
        on_delete=models.PROTECT,
        related_name='consigned_invoice_items',
        null=True,
        blank=True,
    )

    description = models.TextField(
        blank=True,
        default='',
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )

    weight_grams = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        validators=[
            MinValueValidator(Decimal('0.001')),
        ],
    )

    purity = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(1000),
        ],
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

    calculation_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        product_name = (
            self.product.name
            if self.product_id
            else self.item_name or 'New purchase item'
        )
        return f'{self.invoice.invoice_number} - {product_name}'
