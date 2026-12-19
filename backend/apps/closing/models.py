from django.conf import settings
from django.db import models


class DailyClosing(models.Model):
    shop = models.ForeignKey('shops.Shop', on_delete=models.PROTECT, related_name='daily_closings')
    closing_date = models.DateField()
    summary = models.JSONField(default=dict)
    notes = models.TextField(blank=True, default='')
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='daily_closings')
    closed_at = models.DateTimeField(auto_now_add=True)
    reopened_at = models.DateTimeField(null=True, blank=True)
    reopened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='reopened_daily_closings')
    reopen_reason = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-closing_date', '-id']
        constraints = [
            models.UniqueConstraint(fields=['shop', 'closing_date'], name='unique_daily_closing_per_shop_date')
        ]

    @property
    def is_closed(self):
        return self.reopened_at is None

    @classmethod
    def is_date_closed(cls, shop_id, day):
        return cls.objects.filter(
            shop_id=shop_id,
            closing_date=day,
            reopened_at__isnull=True,
        ).exists()
