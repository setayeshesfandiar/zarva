from django.conf import settings
from django.db import models
from django.db.models import Q


class Shop(models.Model):
    name = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class ShopMembership(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='shop_memberships'
    )

    shop = models.ForeignKey(
        Shop,
        on_delete=models.CASCADE,
        related_name='memberships'
    )

    role = models.CharField(
        max_length=30,
        default='OWNER'
    )

    is_active = models.BooleanField(default=True)
    is_primary = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'shop'],
                name='unique_user_shop_membership'
            ),
            models.UniqueConstraint(
                fields=['user'],
                condition=Q(is_primary=True),
                name='one_primary_shop_per_user'
            ),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.shop.name}'