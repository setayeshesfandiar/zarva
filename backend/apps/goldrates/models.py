
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone


class GoldRate(models.Model):
    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='gold_rates',
    )

    rate_per_gram = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Price per gram in Toman',
    )

    karat = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
    )

    effective_at = models.DateTimeField(default=timezone.now)

    notes = models.CharField(
        max_length=500,
        blank=True,
        default='',
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_gold_rates',
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-effective_at', '-id']
        indexes = [
            models.Index(fields=['shop', '-effective_at']),
        ]

    def __str__(self):
        return f'{self.rate_per_gram} Toman - {self.karat} - {self.shop_id}'
