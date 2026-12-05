from decimal import Decimal

from django.db.models import Sum
from rest_framework import serializers

from .models import InventoryItem, InventoryMovement
from apps.parties.models import Party


class ProductSerializer(serializers.ModelSerializer):

    available_quantity = serializers.SerializerMethodField()
    available_weight_grams = serializers.SerializerMethodField()

    class Meta:
        model = InventoryItem

        fields = [
            'id',
            'name',
            'category',
            'purity',
            'weight_grams',
            'quantity',
            'ownership_type',
            'owner_party',
            'available_quantity',
            'available_weight_grams',
            'description',
            'is_active',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'available_quantity',
            'available_weight_grams',
            'is_active',
            'created_at',
            'updated_at',
        ]

    def get_available_quantity(self, obj):
        result = obj.movements.aggregate(
            total=Sum('quantity_change')
        )
        return result['total'] or 0

    def get_available_weight_grams(self, obj):
        result = obj.movements.aggregate(
            total=Sum('weight_change_grams')
        )
        return result['total'] or Decimal('0.000')

    def validate(self, attrs):
        ownership_type = attrs.get(
            'ownership_type',
            getattr(self.instance, 'ownership_type', 'SHOP_OWNED')
        )

        owner_party = attrs.get(
            'owner_party',
            getattr(self.instance, 'owner_party', None)
        )

        request = self.context.get('request')

        if ownership_type == 'CONSIGNED' and not owner_party:
            raise serializers.ValidationError({
                'owner_party': 'برای کالای امانی، مالک باید مشخص شود.'
            })

        if ownership_type == 'SHOP_OWNED' and owner_party:
            raise serializers.ValidationError({
                'owner_party': 'برای کالای متعلق به فروشگاه، مالک امانی مجاز نیست.'
            })

        if owner_party and request:
            if owner_party.shop_id != request.user.shop_id:
                raise serializers.ValidationError({
                    'owner_party': 'این شخص متعلق به فروشگاه شما نیست.'
                })

        return attrs


class InventoryMovementSerializer(serializers.ModelSerializer):

    product_name = serializers.CharField(
        source='product.name',
        read_only=True
    )

    class Meta:
        model = InventoryMovement

        fields = [
            'id',
            'product',
            'product_name',
            'movement_type',
            'quantity_change',
            'weight_change_grams',
            'reason',
            'party',
            'source_type',
            'source_id',
            'created_at',
        ]

        read_only_fields = fields


class InventoryAdjustmentSerializer(serializers.Serializer):

    product_id = serializers.IntegerField(min_value=1)

    quantity_change = serializers.IntegerField()

    weight_change_grams = serializers.DecimalField(
        max_digits=14,
        decimal_places=3
    )

    reason = serializers.CharField(
        allow_blank=False,
        trim_whitespace=True
    )

    def validate_reason(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                'دلیل اصلاح موجودی الزامی است.'
            )
        return value.strip()