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
            'product_code',
            'qr_code_id',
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
            'product_code',
            'qr_code_id',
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

    quantity_change = serializers.IntegerField(min_value=-100000, max_value=100000)

    weight_change_grams = serializers.DecimalField(
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('-100000'),
        max_value=Decimal('100000'),
    )

    reason = serializers.CharField(
        allow_blank=False,
        trim_whitespace=True
    )

    def validate(self, attrs):
        quantity_change = attrs['quantity_change']
        weight_change = attrs['weight_change_grams']

        if quantity_change == 0 and weight_change == 0:
            raise serializers.ValidationError(
                'اصلاح موجودی باید حداقل تعداد یا وزن را تغییر دهد.'
            )
        if quantity_change > 0 and weight_change <= 0:
            raise serializers.ValidationError({
                'weight_change_grams': 'با افزایش تعداد، وزن نیز باید افزایش یابد.'
            })
        if quantity_change < 0 and weight_change >= 0:
            raise serializers.ValidationError({
                'weight_change_grams': 'با کاهش تعداد، وزن نیز باید کاهش یابد.'
            })
        return attrs

    def validate_reason(self, value):
        if not value.strip():
            raise serializers.ValidationError(
                'دلیل اصلاح موجودی الزامی است.'
            )
        return value.strip()
class InventoryOpeningBalanceSerializer(serializers.Serializer):

    name = serializers.CharField(max_length=150, trim_whitespace=True)

    category = serializers.ChoiceField(
        choices=InventoryItem.Category.choices
    )

    purity = serializers.IntegerField(min_value=1, max_value=1000)

    weight_grams = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        min_value=Decimal('0.001'),
        max_value=Decimal('100000'),
    )

    quantity = serializers.IntegerField(min_value=1, max_value=100000)

    ownership_type = serializers.ChoiceField(
        choices=InventoryItem.OwnershipType.choices,
        default=InventoryItem.OwnershipType.SHOP_OWNED
    )

    owner_party = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True
    )

    description = serializers.CharField(
        required=False,
        allow_blank=True,
        default=''
    )

    def validate(self, attrs):
        request = self.context['request']
        ownership_type = attrs['ownership_type']
        owner_party_id = attrs.get('owner_party')

        if ownership_type == InventoryItem.OwnershipType.CONSIGNED:
            if not owner_party_id:
                raise serializers.ValidationError({
                    'owner_party': 'برای کالای امانی، مالک باید مشخص شود.'
                })

            try:
                owner_party = Party.objects.get(
                    id=owner_party_id,
                    shop_id=request.user.shop_id
                )
            except Party.DoesNotExist:
                raise serializers.ValidationError({
                    'owner_party': 'شخص موردنظر در فروشگاه شما وجود ندارد.'
                })

            attrs['owner_party'] = owner_party

        elif owner_party_id:
            raise serializers.ValidationError({
                'owner_party': 'برای کالای متعلق به فروشگاه، مالک امانی مجاز نیست.'
            })

        else:
            attrs['owner_party'] = None

        return attrs