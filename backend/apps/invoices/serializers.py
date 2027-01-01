
import uuid
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.goldrates.models import GoldRate
from apps.inventory.models import InventoryItem
from apps.parties.models import Party
from apps.closing.models import DailyClosing

from .models import Invoice, InvoiceItem
from .services import (
    calculate_line,
    money,
    recalculate_invoice,
    get_invoice_settlement,
)


class InvoiceItemInputSerializer(serializers.Serializer):
    # در فروش اجباری می‌شود؛ در خرید نباید ارسال شود.
    product_id = serializers.IntegerField(
        min_value=1,
        required=False,
    )

    quantity = serializers.IntegerField(
        min_value=1,
        max_value=100000,
    )

    weight_grams = serializers.DecimalField(
        max_digits=14,
        decimal_places=3,
        min_value=Decimal('0.001'),
        max_value=Decimal('100000'),
    )

    # در فروش اختیاری است؛ در صورت عدم ارسال از تنظیم پیش‌فرض مغازه استفاده می‌شود.
    wage_percent = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal('0'),
        max_value=Decimal('100'),
        required=False,
    )

    # قیمت توافقی هر گرم فقط برای خرید؛ در صورت عدم ارسال، نرخ روز مبناست.
    purchase_price_per_gram = serializers.DecimalField(
        max_digits=16,
        decimal_places=2,
        min_value=Decimal('0.01'),
        max_value=Decimal('100000000'),
        required=False,
    )



    # در خرید اجباری است؛ در فروش از محصول خوانده می‌شود.
    purity = serializers.IntegerField(
        min_value=1,
        max_value=1000,
        required=False,
    )

    item_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=False,
    )

    category = serializers.ChoiceField(
        choices=InvoiceItem.Category.choices,
        required=False,
    )

    ownership_type = serializers.ChoiceField(
        choices=InvoiceItem.OwnershipType.choices,
        required=False,
    )

    owner_party_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
    )

    description = serializers.CharField(
        required=False,
        allow_blank=True,
    )


class InvoiceCreateSerializer(serializers.Serializer):
    invoice_type = serializers.ChoiceField(
        choices=Invoice.InvoiceType.choices,
    )

    invoice_date = serializers.DateField(
        required=False,
        default=timezone.localdate,
    )

    party_id = serializers.IntegerField(
        required=False,
        allow_null=True,
    )

    notes = serializers.CharField(
        required=False,
        allow_blank=True,
    )

    items = InvoiceItemInputSerializer(
        many=True,
        allow_empty=False,
        max_length=100,
    )

    def validate(self, attrs):
        user = self.context['request'].user
        shop_id = user.shop_id

        if not shop_id:
            raise serializers.ValidationError(
                'کاربر به فروشگاه متصل نیست.'
            )

        invoice_type = attrs['invoice_type']
        invoice_date = attrs.get('invoice_date', timezone.localdate())
        if invoice_date > timezone.localdate():
            raise serializers.ValidationError({
                'invoice_date': 'تاریخ فاکتور نمی‌تواند در آینده باشد.'
            })
        items = attrs['items']

        product_ids = [
            item['product_id']
            for item in items
            if item.get('product_id') is not None
        ]

        products = InventoryItem.objects.filter(
            id__in=product_ids,
            shop_id=shop_id,
            is_active=True,
        )

        product_map = {
            product.id: product
            for product in products
        }

        if len(product_map) != len(set(product_ids)):
            raise serializers.ValidationError({
                'items': 'یک یا چند محصول نامعتبر یا غیرفعال است.'
            })

        owner_party_ids = [
            item['owner_party_id']
            for item in items
            if item.get('owner_party_id') is not None
        ]

        owner_parties = Party.objects.filter(
            id__in=owner_party_ids,
            shop_id=shop_id,
            is_active=True,
        )

        owner_party_map = {
            party.id: party
            for party in owner_parties
        }

        if len(owner_party_map) != len(set(owner_party_ids)):
            raise serializers.ValidationError({
                'items': 'مالک انتخاب‌شده نامعتبر یا غیرفعال است.'
            })

        for index, item in enumerate(items):
            product_id = item.get('product_id')

            if (
                invoice_type == Invoice.InvoiceType.SALE
                and item.get('purchase_price_per_gram') is not None
            ):
                raise serializers.ValidationError({
                    'items': {
                        index: {
                            'purchase_price_per_gram': 'قیمت خرید دستی فقط در فاکتور خرید قابل ارسال است.'
                        }
                    }
                })

            if (
                invoice_type == Invoice.InvoiceType.PURCHASE
                and item.get('wage_percent') is not None
            ):
                raise serializers.ValidationError({
                    'items': {
                        index: {
                            'wage_percent': 'در فاکتور خرید، اجرت قابل ارسال نیست.'
                        }
                    }
                })

            if invoice_type == Invoice.InvoiceType.SALE:
                if product_id is None:
                    raise serializers.ValidationError({
                        'items': {
                            index: {
                                'product_id': 'انتخاب محصول برای فروش الزامی است.'
                            }
                        }
                    })

                if item.get('owner_party_id') is not None:
                    raise serializers.ValidationError({
                        'items': {
                            index: {
                                'owner_party_id': 'در ردیف فروش نباید مالک امانی تعیین شود.'
                            }
                        }
                    })

                product = product_map[product_id]

                if (
                    item.get('purity') is not None
                    and item['purity'] != product.purity
                ):
                    raise serializers.ValidationError({
                        'items': {
                            index: {
                                'purity': 'عیار واردشده با عیار محصول یکسان نیست.'
                            }
                        }
                    })

                item['_product'] = product
                item['_purity'] = product.purity

            else:
                if product_id is not None:
                    raise serializers.ValidationError({
                        'items': {
                            index: {
                                'product_id': 'در فاکتور خرید نباید محصول انبار انتخاب شود.'
                            }
                        }
                    })

                if not item.get('item_name'):
                    raise serializers.ValidationError({
                        'items': {
                            index: {
                                'item_name': 'نام کالا در خرید الزامی است.'
                            }
                        }
                    })

                if item.get('purity') is None:
                    raise serializers.ValidationError({
                        'items': {
                            index: {
                                'purity': 'عیار کالا در خرید الزامی است.'
                            }
                        }
                    })

                ownership_type = item.get(
                    'ownership_type',
                    InvoiceItem.OwnershipType.SHOP_OWNED,
                )

                owner_party_id = item.get('owner_party_id')

                if ownership_type == InvoiceItem.OwnershipType.CONSIGNED:
                    if owner_party_id is None:
                        raise serializers.ValidationError({
                            'items': {
                                index: {
                                    'owner_party_id': 'برای کالای امانی، مالک الزامی است.'
                                }
                            }
                        })

                    item['_owner_party'] = owner_party_map[owner_party_id]

                elif owner_party_id is not None:
                    raise serializers.ValidationError({
                        'items': {
                            index: {
                                'owner_party_id': 'برای کالای متعلق به فروشگاه، مالک جداگانه تعیین نکنید.'
                            }
                        }
                    })

                item['_ownership_type'] = ownership_type

        party_id = attrs.get('party_id')

        if party_id is not None:
            party_exists = Party.objects.filter(
                id=party_id,
                shop_id=shop_id,
                is_active=True,
            ).exists()

            if not party_exists:
                raise serializers.ValidationError({
                    'party_id': 'طرف حساب انتخاب‌شده نامعتبر یا غیرفعال است.'
                })

        attrs['_products'] = product_map
        attrs['_owner_parties'] = owner_party_map

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        request = self.context['request']
        user = request.user
        shop = user.shop

        items_data = validated_data.pop('items')
        validated_data.pop('_products', None)
        validated_data.pop('_owner_parties', None)

        party_id = validated_data.pop('party_id', None)
        invoice_type = validated_data.pop('invoice_type')
        invoice_date = validated_data.pop(
            'invoice_date',
            timezone.localdate(),
        )
        if DailyClosing.is_date_closed(shop.id, invoice_date):
            raise serializers.ValidationError(
                'این روز بسته شده است و امکان ثبت فاکتور وجود ندارد.'
            )
        notes = validated_data.pop('notes', '')

        gold_rate = GoldRate.objects.filter(
            shop=shop,
            effective_at__lte=timezone.now(),
        ).order_by(
            '-effective_at',
            '-id',
        ).first()

        if gold_rate is None:
            raise serializers.ValidationError(
                'ابتدا باید نرخ طلا برای فروشگاه ثبت شود.'
            )

        now = timezone.now()

        invoice_number = (
            f'ZV-{now:%y%m%d}-'
            f'{uuid.uuid4().hex[:8].upper()}'
        )

        invoice = Invoice.objects.create(
            shop=shop,
            invoice_number=invoice_number,
            invoice_type=invoice_type,
            invoice_date=invoice_date,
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
                'default_wage_percent': str(
                    shop.default_wage_percent
                ),
                'default_profit_percent': str(
                    shop.default_profit_percent
                ),
                'default_tax_percent': str(
                    shop.default_tax_percent
                ),
            },
            notes=notes,
            created_by=user,
        )

        for item_data in items_data:
            product = item_data.pop('_product', None)
            owner_party = item_data.pop('_owner_party', None)
            purity = item_data.pop('_purity', item_data.get('purity'))

            weight = item_data['weight_grams']

            if invoice_type == Invoice.InvoiceType.SALE:
                wage_percent = item_data.get(
                    'wage_percent',
                    shop.default_wage_percent,
                )
                profit_percent = shop.default_profit_percent
                tax_percent = shop.default_tax_percent

                item_name = product.name
                category = product.category
                ownership_type = product.ownership_type
                description = item_data.get(
                    'description',
                    product.description or '',
                )

            else:
                wage_percent = Decimal('0')
                profit_percent = Decimal('0')
                tax_percent = Decimal('0')

                item_name = item_data['item_name']
                category = item_data.get(
                    'category',
                    InvoiceItem.Category.NEW_GOLD,
                )
                ownership_type = item_data.get(
                    '_ownership_type',
                    InvoiceItem.OwnershipType.SHOP_OWNED,
                )
                description = item_data.get('description', '')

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

            purchase_price_per_gram = item_data.get('purchase_price_per_gram')
            if (
                invoice_type == Invoice.InvoiceType.PURCHASE
                and purchase_price_per_gram is not None
            ):
                amounts['base_amount'] = money(weight * purchase_price_per_gram)
                amounts['total_amount'] = amounts['base_amount']

            InvoiceItem.objects.create(
                invoice=invoice,
                product=product,
                item_name=item_name,
                category=category,
                ownership_type=ownership_type,
                owner_party=owner_party,
                description=description,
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
                    'calculation_version': 1,
                    'rate_per_gram': str(gold_rate.rate_per_gram),
                    'rate_karat': gold_rate.karat,
                    'product_purity': purity,
                    'weight_grams': str(weight),
                    'purchase_price_per_gram': (
                        str(purchase_price_per_gram)
                        if purchase_price_per_gram is not None else None
                    ),
                    'wage_percent': str(wage_percent),
                    'profit_percent': str(profit_percent),
                    'tax_percent': str(tax_percent),
                    'invoice_date': invoice_date.isoformat(),
                },
            )

        recalculate_invoice(invoice)

        return invoice


class InvoiceItemOutputSerializer(serializers.ModelSerializer):
    product_name = serializers.SerializerMethodField()
    purchase_price_per_gram = serializers.SerializerMethodField()

    def get_purchase_price_per_gram(self, obj):
        return obj.calculation_snapshot.get('purchase_price_per_gram')

    def get_product_name(self, obj):
        if obj.product_id:
            return obj.product.name

        return obj.item_name or None

    class Meta:
        model = InvoiceItem

        fields = [
            'id',
            'product',
            'product_name',
            'item_name',
            'category',
            'ownership_type',
            'owner_party',
            'description',
            'quantity',
            'weight_grams',
            'purity',
            'rate_per_gram',
            'purchase_price_per_gram',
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
    items = InvoiceItemOutputSerializer(
        many=True,
        read_only=True,
    )

    party_name = serializers.CharField(
        source='party.full_name',
        read_only=True,
        allow_null=True,
    )

    settlement = serializers.SerializerMethodField()
    paid_amount = serializers.SerializerMethodField()
    remaining_amount = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()

    def _get_settlement_data(self, obj):
        """
        اطلاعات تسویه را برای هر فاکتور فقط یک بار محاسبه می‌کند.
        فاکتورهای نهایی‌نشده settlement ندارند.
        """
        if not hasattr(self, '_settlement_cache'):
            self._settlement_cache = {}

        if obj.pk not in self._settlement_cache:
            if obj.status == Invoice.Status.FINALIZED:
                self._settlement_cache[obj.pk] = get_invoice_settlement(obj)
            else:
                self._settlement_cache[obj.pk] = None

        return self._settlement_cache[obj.pk]

    def get_settlement(self, obj):
        return self._get_settlement_data(obj)

    def get_paid_amount(self, obj):
        settlement = self._get_settlement_data(obj)

        if settlement is None:
            return None

        return settlement['settled_money']

    def get_remaining_amount(self, obj):
        settlement = self._get_settlement_data(obj)

        if settlement is None:
            return None

        return settlement['remaining_money']

    def get_payment_status(self, obj):
        settlement = self._get_settlement_data(obj)

        if settlement is None:
            return None

        return settlement['settlement_status']

    class Meta:
        model = Invoice

        fields = [
            'id',
            'invoice_number',
            'invoice_type',
            'corrects_invoice',
            'correction_reason',
            'invoice_date',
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
            'settlement',
            'paid_amount',
            'remaining_amount',
            'payment_status',
            'notes',
            'finalized_at',
            'reversed_at',
            'created_at',
        ]

