from decimal import Decimal
from rest_framework import serializers

from .models import Shop


class ShopSerializer(serializers.ModelSerializer):
    default_karat = serializers.IntegerField(
        min_value=1,
        max_value=1000,
        required=False,
    )
    default_wage_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal('0'),
        max_value=Decimal('100'),
        required=False,
    )
    default_profit_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal('0'),
        max_value=Decimal('100'),
        required=False,
    )
    default_tax_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal('0'),
        max_value=Decimal('100'),
        required=False,
    )

    class Meta:
        model = Shop
        fields = [
            'id', 'name', 'owner_name', 'phone', 'address',
            'default_karat', 'default_wage_percent',
            'default_profit_percent', 'default_tax_percent',
        ]
        read_only_fields = ['id']

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('نام فروشگاه الزامی است.')
        return value
