from django.db import models


class Party(models.Model):

    class Role(models.TextChoices):
        CUSTOMER = 'CUSTOMER', 'Customer'
        SUPPLIER = 'SUPPLIER', 'Supplier'
        OTHER = 'OTHER', 'Other'

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='parties',
    )

    full_name = models.CharField(max_length=150)

    phone = models.CharField(
        max_length=20,
        blank=True,
        null=True,
    )

    national_id = models.CharField(
        max_length=20,
        blank=True,
        null=True,
    )

    roles = models.JSONField(default=list)

    notes = models.TextField(
        blank=True,
        default='',
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['shop', 'full_name']),
            models.Index(fields=['shop', 'phone']),
            models.Index(fields=['shop', 'national_id']),
        ]

    def __str__(self):
        return self.full_name