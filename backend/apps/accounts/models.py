
from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
import uuid


class User(AbstractUser):
    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower('username'),
                name='accounts_user_username_ci_uniq',
            ),
        ]

    full_name = models.CharField(max_length=150)

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='users',
        null=True,
        blank=True,
    )

    role = models.CharField(max_length=30, default='OWNER')

    # با تغییر رمز، نسخه توکن افزایش می‌یابد و توکن‌های قبلی باطل می‌شوند.
    token_version = models.PositiveIntegerField(default=1)

    # برای سازگاری با کدهای قدیمی نگه داشته شده است.
    device_token = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    def save(self, *args, **kwargs):
        if self.username:
            self.username = self.username.strip().lower()
        password_changed = False

        if self.pk:
            old_password = (
                User.objects.filter(pk=self.pk)
                .values_list('password', flat=True)
                .first()
            )

            update_fields = kwargs.get('update_fields')
            password_will_be_saved = (
                update_fields is None or 'password' in update_fields
            )

            if (
                old_password is not None
                and old_password != self.password
                and password_will_be_saved
            ):
                password_changed = True
                self.token_version += 1

                if update_fields is not None:
                    kwargs['update_fields'] = set(update_fields) | {
                        'token_version'
                    }

        with transaction.atomic():
            super().save(*args, **kwargs)

            if password_changed:
                TrustedDevice.objects.filter(
                    user=self,
                    is_active=True,
                ).update(
                    is_active=False,
                    revoked_at=timezone.now(),
                )

    def __str__(self):
        return self.username


class TrustedDevice(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='trusted_devices',
    )

    # شناسه‌ای که کلاینت برای دستگاه تولید می‌کند؛ راز امنیتی نیست.
    device_id = models.CharField(max_length=128)
    device_name = models.CharField(max_length=150, default='دستگاه ناشناس')

    # شناسه نشست را سرور تولید می‌کند.
    session_id = models.UUIDField(default=uuid.uuid4, unique=True)

    # JTI آخرین Refresh Token معتبر این نشست
    refresh_jti = models.CharField(max_length=255, blank=True)

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-last_used_at', '-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'device_id'],
                condition=Q(is_active=True),
                name='unique_active_user_device',
            ),
        ]
        indexes = [
            models.Index(
                fields=['user', 'is_active'],
                name='trusted_user_active_idx',
            ),
            models.Index(
                fields=['user', 'device_id'],
                name='trusted_user_device_idx',
            ),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.device_name}'
