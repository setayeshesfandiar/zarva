import uuid
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.goldrates.models import GoldRate
from apps.inventory.models import InventoryItem
from apps.parties.models import Party

from .models import Invoice, InvoiceItem
from .services import calculate_line, recalculate_invoice


class InvoiceItemInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)
    weight_grams = serializers.DecimalField(
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('0.001'),
    )
    purity = serializers.IntegerField(min_value=1, max_value=1000)


class InvoiceCreateSerializer(serializers.Serializer):
    invoice_type = serializers.ChoiceField(
        choices=Invoice.InvoiceType.choices
    )
    party_id = serializers.IntegerField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)
    items = InvoiceItemInputSerializer(many=True, allow_empty=False)

    def validate(self, attrs):
        user = self.context['request'].user
        shop_id = user.shop_id

        if not shop_id:
            raise serializers.ValidationError(
                'کاربر به فروشگاه متصل نیست.'
            )

        product_ids = [item['product_id'] for item in attrs['items']]

        products = InventoryItem.objects.filter(
            id__in=product_ids,
            shop_id=shop_id,
            is_active=True,
        )

        product_map = {product.id: product for product in products}

        if len(product_map) != len(set(product_ids)):
            raise serializers.ValidationError(
                'یک یا چند محصول نامعتبر یا غیرفعال است.'
            )

        for item in attrs['items']:
            product = product_map[item['product_id']]

            if item['purity'] != product.purity:
                raise serializers.ValidationError(
                    f'عیار واردشده برای محصول «{product.name}» '
                    'با عیار ثبت‌شده محصول یکسان نیست.'
                )

        party_id = attrs.get('party_id')

        if party_id is not None and not Party.objects.filter(
            id=party_id,
            shop_id=shop_id,
            is_active=True,
        ).exists():
            raise serializers.ValidationError(
                'طرف حساب انتخاب‌شده معتبر نیست.'
            )

        attrs['_products'] = product_map
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        request = self.context['request']
        user = request.user
        shop = user.shop

        items_data = validated_data.pop('items')
        products = validated_data.pop('_products')

        party_id = validated_data.pop('party_id', None)
        invoice_type = validated_data.pop('invoice_type')
        notes = validated_data.pop('notes', '')

        gold_rate = GoldRate.objects.filter(
            shop=shop,
            effective_at__lte=timezone.now(),
        ).order_by('-effective_at', '-id').first()

        if gold_rate is None:
            raise serializers.ValidationError(
                'ابتدا باید نرخ طلا برای فروشگاه ثبت شود.'
            )

        invoice_number = (
            f'ZV-{timezone.now():%y%m%d}-'
            f'{uuid.uuid4().hex[:8].upper()}'
        )

        invoice = Invoice.objects.create(
            shop=shop,
            invoice_number=invoice_number,
            invoice_type=invoice_type,
            party_id=party_id,
            gold_rate=gold_rate,
            rate_snapshot={
                'gold_rate_id': gold_rate.id,
                'rate_per_gram': str(gold_rate.rate_per_gram),
                'karat': gold_rate.karat,
                'effective_at': gold_rate.effective_at.isoformat(),
            },
            pricing_snapshot={
                'default_karat': shop.default_karat,
                'default_wage_percent': str(shop.default_wage_percent),
                'default_profit_percent': str(shop.default_profit_percent),
                'default_tax_percent': str(shop.default_tax_percent),
            },
            notes=notes,
            created_by=user,
        )

        for item_data in items_data:
            product = products[item_data['product_id']]

            weight = item_data['weight_grams']
            purity = item_data['purity']

            wage_percent = (
                shop.default_wage_percent
                if invoice_type == Invoice.InvoiceType.SALE
                else Decimal('0')
            )
            profit_percent = (
                shop.default_profit_percent
                if invoice_type == Invoice.InvoiceType.SALE
                else Decimal('0')
            )
            tax_percent = (
                shop.default_tax_percent
                if invoice_type == Invoice.InvoiceType.SALE
                else Decimal('0')
            )

            amounts = calculate_line(
                invoice_type=invoice_type,
                weight_grams=weight,
                purity=purity,
                rate_per_gram=gold_rate.rate_per_gram,
                rate_karat=gold_rate.karat,
                wage_percent=wage_percent,
                profit_percent=profit_percent,
                tax_percent=tax_percent,
            )

            InvoiceItem.objects.create(
                invoice=invoice,
                product=product,
                quantity=item_data['quantity'],
                weight_grams=weight,
                purity=purity,
                rate_per_gram=gold_rate.rate_per_gram,
                base_amount=amounts['base_amount'],
                wage_percent=wage_percent,
                wage_amount=amounts['wage_amount'],
                profit_percent=profit_percent,
                profit_amount=amounts['profit_amount'],
                tax_percent=tax_percent,
                tax_amount=amounts['tax_amount'],
                total_amount=amounts['total_amount'],
                calculation_snapshot={
                    'rate_per_gram': str(gold_rate.rate_per_gram),
                    'rate_karat': gold_rate.karat,
                    'product_purity': purity,
                    'weight_grams': str(weight),
                    'wage_percent': str(wage_percent),
                    'profit_percent': str(profit_percent),
                    'tax_percent': str(tax_percent),
                },
            )

        recalculate_invoice(invoice)
        return invoice


class InvoiceItemOutputSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='product.name',
        read_only=True,
    )

    class Meta:
        model = InvoiceItem
        fields = [
            'id',
            'product',
            'product_name',
            'quantity',
            'weight_grams',
            'purity',
            'rate_per_gram',
            'base_amount',
            'wage_percent',
            'wage_amount',
            'profit_percent',
            'profit_amount',
            'tax_percent',
            'tax_amount',
            'total_amount',
            'calculation_snapshot',
        ]


class InvoiceOutputSerializer(serializers.ModelSerializer):
    items = InvoiceItemOutputSerializer(many=True, read_only=True)
    party_name = serializers.CharField(
        source='party.full_name',
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Invoice
        fields = [
            'id',
            'invoice_number',
            'invoice_type',
            'status',
            'party',
            'party_name',
            'gold_rate',
            'rate_snapshot',
            'pricing_snapshot',
            'items',
            'subtotal',
            'wage_total',
            'profit_total',
            'tax_total',
            'total_amount',
            'notes',
            'finalized_at',
            'reversed_at',
            'created_at',
        ]