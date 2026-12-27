import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError


class InventoryItem(models.Model):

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

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='inventory_items'
    )

    name = models.CharField(max_length=150)

    product_code = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        editable=False,
    )

    category = models.CharField(
        max_length=30,
        choices=Category.choices,
        default=Category.NEW_GOLD
    )

    purity = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(1000)
        ]
    )

    weight_grams = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(0)]
    )

    # مشخصات تعداد در هر رکورد؛ موجودی واقعی از گردش‌ها محاسبه می‌شود.
    quantity = models.PositiveIntegerField(default=1)

    ownership_type = models.CharField(
        max_length=20,
        choices=OwnershipType.choices,
        default=OwnershipType.SHOP_OWNED
    )

    owner_party = models.ForeignKey(
        'parties.Party',
        on_delete=models.PROTECT,
        related_name='consigned_items',
        null=True,
        blank=True
    )

    description = models.TextField(blank=True, default='')

    qr_code_id = models.CharField(
        max_length=60,
        unique=True,
        null=True,
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = InventoryMovementQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['shop', 'category']),
            models.Index(fields=['shop', 'is_active']),
            models.Index(fields=['shop', 'ownership_type']),
        ]

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            update_fields = []
            if not self.product_code:
                self.product_code = f'ZR-{self.pk:04d}'
                update_fields.append('product_code')
            if not self.qr_code_id:
                self.qr_code_id = f'QR-{uuid.uuid4().hex.upper()}'
                update_fields.append('qr_code_id')
            if update_fields:
                super().save(update_fields=update_fields)

    def __str__(self):
        return self.name


class InventoryMovementQuerySet(models.QuerySet):
    def bulk_create(self, objs, *args, **kwargs):
        objects = list(objs)
        for obj in objects:
            obj.validate_shop_consistency()
        return super().bulk_create(objects, *args, **kwargs)

    def bulk_update(self, objs, fields, *args, **kwargs):
        raise ValidationError(
            'گردش موجودی قابل ویرایش گروهی نیست؛ برای اصلاح، گردش معکوس ثبت کنید.'
        )

    def update(self, **kwargs):
        raise ValidationError(
            'گردش موجودی غیرقابل‌تغییر است؛ برای اصلاح، گردش معکوس ثبت کنید.'
        )

    def delete(self):
        raise ValidationError(
            'گردش موجودی قابل حذف نیست؛ برای اصلاح، گردش معکوس ثبت کنید.'
        )


class InventoryMovement(models.Model):

    class MovementType(models.TextChoices):
        OPENING_BALANCE = 'OPENING_BALANCE', 'Opening Balance'
        PURCHASE = 'PURCHASE', 'Purchase'
        SALE = 'SALE', 'Sale'
        RETURN = 'RETURN', 'Return'
        EXCHANGE = 'EXCHANGE', 'Exchange'
        ADJUSTMENT = 'ADJUSTMENT', 'Adjustment'
        REVERSAL = 'REVERSAL', 'Reversal'

    shop = models.ForeignKey(
        'shops.Shop',
        on_delete=models.PROTECT,
        related_name='inventory_movements'
    )

    product = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        related_name='movements'
    )

    movement_type = models.CharField(
        max_length=30,
        choices=MovementType.choices
    )

    # مقادیر مثبت ورود و مقادیر منفی خروج هستند.
    quantity_change = models.IntegerField()

    weight_change_grams = models.DecimalField(
        max_digits=14,
        decimal_places=3
    )

    reason = models.TextField(blank=True, default='')

    party = models.ForeignKey(
        'parties.Party',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='inventory_movements'
    )

    source_type = models.CharField(
        max_length=30,
        blank=True,
        default=''
    )

    source_id = models.PositiveBigIntegerField(
        null=True,
        blank=True
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='inventory_movements'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['shop', 'created_at']),
            models.Index(fields=['shop', 'movement_type']),
            models.Index(fields=['product', 'created_at']),
        ]

    def validate_shop_consistency(self):
        product_shop_id = InventoryItem.objects.filter(
            pk=self.product_id
        ).values_list('shop_id', flat=True).first()
        if product_shop_id != self.shop_id:
            raise ValidationError({
                'product': 'محصول و گردش موجودی باید متعلق به یک فروشگاه باشند.'
            })

        if self.party_id:
            from apps.parties.models import Party

            party_shop_id = Party.objects.filter(
                pk=self.party_id
            ).values_list('shop_id', flat=True).first()
            if party_shop_id != self.shop_id:
                raise ValidationError({
                    'party': 'شخص و گردش موجودی باید متعلق به یک فروشگاه باشند.'
                })

        user_model = get_user_model()
        creator_shop_id = user_model.objects.filter(
            pk=self.created_by_id
        ).values_list('shop_id', flat=True).first()
        if creator_shop_id != self.shop_id:
            raise ValidationError({
                'created_by': 'ثبت‌کننده و گردش موجودی باید متعلق به یک فروشگاه باشند.'
            })

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                'گردش موجودی غیرقابل‌تغییر است؛ برای اصلاح، گردش معکوس ثبت کنید.'
            )
        self.validate_shop_consistency()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            'گردش موجودی قابل حذف نیست؛ برای اصلاح، گردش معکوس ثبت کنید.'
        )

    def __str__(self):
        return f'{self.product.name} - {self.movement_type}'