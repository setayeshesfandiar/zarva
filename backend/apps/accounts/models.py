
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    full_name = models.CharField(max_length=150)

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='users',
        null=True,
        blank=True,
    )

    role = models.CharField(
        max_length=30,
        default='OWNER',
    )

    device_token = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    def __str__(self):
        return self.username
