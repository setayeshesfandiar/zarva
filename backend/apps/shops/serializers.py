from rest_framework import serializers

from .models import Shop


class ShopSerializer(serializers.ModelSerializer):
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
