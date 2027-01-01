from rest_framework import serializers

from .models import GoldRate


class GoldRateSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(
        source='created_by.full_name',
        read_only=True,
    )

    class Meta:
        model = GoldRate
        fields = [
            'id',
            'rate_per_gram',
            'karat',
            'effective_at',
            'notes',
            'created_by_name',
            'created_at',
        ]
        read_only_fields = [
            'id',
            'created_by_name',
            'created_at',
        ]

    def validate_rate_per_gram(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'نرخ هر گرم طلا باید بیشتر از صفر باشد.'
            )
        if value > 100000000:
            raise serializers.ValidationError('نرخ هر گرم از سقف مجاز بیشتر است.')
        return value

    def validate_karat(self, value):
        if value != 18:
           raise serializers.ValidationError(
            'نرخ پایه زروا باید بر اساس طلای ۱۸ عیار ثبت شود.'
        )
        return value


class PricingSettingsSerializer(serializers.Serializer):
    default_karat = serializers.IntegerField(min_value=1, max_value=1000)
    default_wage_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=0,
        max_value=100,
    )
    default_profit_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=0,
        max_value=100,
    )
    default_tax_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=0,
        max_value=100,
    )

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)

        instance.save()
        return instance

    def create(self, validated_data):
        raise NotImplementedError