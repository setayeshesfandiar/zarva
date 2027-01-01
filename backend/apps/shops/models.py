from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class Shop(models.Model):
    class LicenseStatus(models.TextChoices):
        PENDING = 'PENDING', 'در انتظار تأیید'
        ACTIVE = 'ACTIVE', 'فعال'
        REJECTED = 'REJECTED', 'رد شده'
        SUSPENDED = 'SUSPENDED', 'مسدود'

    name = models.CharField(max_length=150)
    owner_name = models.CharField(max_length=150, blank=True, default='')
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)

    default_karat = models.PositiveIntegerField(
        default=18,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(1000),
        ],
    )

    default_wage_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    default_profit_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
    )

    # مقدار اولیه پیشنهادی است و از طریق API قابل تغییر است.
    default_tax_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=3,
    )

    is_active = models.BooleanField(default=True)
    license_status = models.CharField(
        max_length=12,
        choices=LicenseStatus.choices,
        default=LicenseStatus.ACTIVE,
        db_index=True,
    )
    license_approved_at = models.DateTimeField(null=True, blank=True)
    license_approved_by = models.CharField(max_length=150, blank=True, default='')
    license_admin_note = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
