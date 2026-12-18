
from rest_framework import serializers

from apps.parties.models import Party
from apps.invoices.models import Invoice
from .models import Payment, PartyLedgerEntry


class PaymentCreateSerializer(serializers.Serializer):

    party_id = serializers.IntegerField()

    invoice_id = serializers.IntegerField(
        required=False,
        allow_null=True
    )

    direction = serializers.ChoiceField(
        choices=Payment.Direction.choices
    )

    method = serializers.ChoiceField(
        choices=Payment.Method.choices
    )

    payment_method = serializers.ChoiceField(
        choices=Payment.PaymentMethod.choices,
        required=False,
        allow_null=True
    )

    amount_money = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        required=False,
        allow_null=True
    )

    gold_weight_grams = serializers.DecimalField(
        max_digits=12,
        decimal_places=3,
        required=False,
        allow_null=True
    )

    gold_purity = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=1000
    )

    tracking_code = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=100
    )

    notes = serializers.CharField(
        required=False,
        allow_blank=True
    )

    idempotency_key = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=False,
        max_length=100
    )

    def validate(self, attrs):

        method = attrs['method']
        payment_method = attrs.get('payment_method')

        if method == Payment.Method.MONEY:

            if payment_method is None:
                raise serializers.ValidationError({
                    'payment_method': 'روش پرداخت الزامی است.'
                })

            if attrs.get('amount_money') is None:
                raise serializers.ValidationError({
                    'amount_money': 'مبلغ پرداخت الزامی است.'
                })

            if attrs['amount_money'] <= 0:
                raise serializers.ValidationError({
                    'amount_money': 'مبلغ باید بیشتر از صفر باشد.'
                })

            if attrs.get('gold_weight_grams') is not None:
                raise serializers.ValidationError({
                    'gold_weight_grams': 'برای پرداخت نقدی وزن طلا وارد نکنید.'
                })

            if attrs.get('gold_purity') is not None:
                raise serializers.ValidationError({
                    'gold_purity': 'برای پرداخت نقدی عیار طلا وارد نکنید.'
                })

        elif method == Payment.Method.GOLD:

            if payment_method is not None:
                raise serializers.ValidationError({
                    'payment_method': 'برای پرداخت طلایی روش پرداخت پولی وارد نکنید.'
                })

            if attrs.get('gold_weight_grams') is None:
                raise serializers.ValidationError({
                    'gold_weight_grams': 'وزن طلا الزامی است.'
                })

            if attrs['gold_weight_grams'] <= 0:
                raise serializers.ValidationError({
                    'gold_weight_grams': 'وزن باید بیشتر از صفر باشد.'
                })

            if attrs.get('gold_purity') is None:
                raise serializers.ValidationError({
                    'gold_purity': 'عیار طلا الزامی است.'
                })

            if attrs.get('amount_money') is not None:
                raise serializers.ValidationError({
                    'amount_money': 'برای پرداخت طلایی مبلغ نقدی وارد نکنید.'
                })

        party = Party.objects.filter(
            id=attrs['party_id'],
            shop_id=self.context['request'].user.shop_id,
            is_active=True
        ).first()

        if not party:
            raise serializers.ValidationError({
                'party_id': 'طرف حساب پیدا نشد.'
            })

        attrs['party'] = party

        invoice_id = attrs.pop('invoice_id', None)

        if invoice_id:
            invoice = Invoice.objects.filter(
                id=invoice_id,
                shop_id=self.context['request'].user.shop_id,
                party=party,
                status='FINALIZED'
            ).first()

            if not invoice:
                raise serializers.ValidationError({
                    'invoice_id': 'فاکتور معتبر و نهایی‌شده پیدا نشد.'
                })

            attrs['invoice'] = invoice
        else:
            attrs['invoice'] = None

        attrs.pop('party_id')

        return attrs


class PaymentOutputSerializer(serializers.ModelSerializer):

    party_name = serializers.CharField(
        source='party.full_name',
        read_only=True
    )

    invoice_number = serializers.CharField(
        source='invoice.invoice_number',
        read_only=True,
        allow_null=True
    )

    class Meta:
        model = Payment
        fields = [
            'id',
            'party',
            'party_name',
            'invoice',
            'invoice_number',
            'direction',
            'method',
            'payment_method',
            'amount_money',
            'gold_weight_grams',
            'gold_purity',
            'tracking_code',
            'notes',
            'created_at',
        ]
        read_only_fields = fields


class LedgerEntrySerializer(serializers.ModelSerializer):

    invoice_number = serializers.SerializerMethodField()
    invoice_type = serializers.SerializerMethodField()

    def _source_invoice(self, obj):
        if obj.invoice_id:
            return obj.invoice
        original = getattr(obj, 'reversal_of', None)
        if original is None:
            return None
        if original.invoice_id:
            return original.invoice
        if original.payment_id and original.payment.invoice_id:
            return original.payment.invoice
        return None

    def get_invoice_number(self, obj):
        invoice = self._source_invoice(obj)
        return invoice.invoice_number if invoice else None

    def get_invoice_type(self, obj):
        invoice = self._source_invoice(obj)
        return invoice.invoice_type if invoice else None

    class Meta:
        model = PartyLedgerEntry
        fields = [
            'id',
            'payment',
            'invoice',
            'invoice_number',
            'invoice_type',
            'reversal_of',
            'entry_type',
            'component_key',
            'direction',
            'method',
            'amount_money',
            'gold_weight_grams',
            'gold_purity',
            'money_delta',
            'gold_weight_delta',
            'description',
            'created_at',
        ]
        read_only_fields = fields


class PaymentReverseSerializer(serializers.Serializer):
    reason = serializers.CharField(
        max_length=255,
        allow_blank=False,
        trim_whitespace=True
    )
