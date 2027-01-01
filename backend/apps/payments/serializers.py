
from rest_framework import serializers
from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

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

        if attrs.get('direction') == Payment.Direction.RECEIVED and payment_method == Payment.PaymentMethod.BANK_TRANSFER:
            raise serializers.ValidationError({'payment_method': 'واریز بانکی باید از بخش ثبت واریزی و پس از تأیید مالک ثبت شود.'})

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

    bank_card_bank_name = serializers.CharField(source='bank_card.bank_name', read_only=True, allow_null=True)
    bank_card_masked_number = serializers.CharField(source='bank_card.masked_number', read_only=True, allow_null=True)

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
            'bank_card',
            'bank_card_bank_name',
            'bank_card_masked_number',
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


from .models import BankCard, DepositSubmission


class BankCardSerializer(serializers.ModelSerializer):
    masked_number = serializers.CharField(read_only=True)
    card_number = serializers.CharField(required=False, write_only=True)

    class Meta:
        model = BankCard
        fields = ['id', 'bank_name', 'cardholder_name', 'card_number', 'masked_number', 'is_default', 'is_active', 'created_at']
        read_only_fields = ['id', 'masked_number', 'created_at']


    def validate_card_number(self, value):
        normalized = str(value).translate(str.maketrans(
            '۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789'
        ))
        digits = ''.join(ch for ch in normalized if ch.isdigit())
        if len(digits) != 16:
            raise serializers.ValidationError('شماره کارت باید ۱۶ رقم باشد.')

        checksum = 0
        for index, char in enumerate(reversed(digits)):
            digit = int(char)
            if index % 2 == 1:
                digit *= 2
                if digit > 9:
                    digit -= 9
            checksum += digit
        if checksum % 10:
            raise serializers.ValidationError('شماره کارت معتبر نیست.')

        request = self.context['request']
        duplicates = BankCard.objects.filter(
            shop_id=request.user.shop_id,
            card_number=digits,
        )
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError('این شماره کارت قبلاً ثبت شده است.')
        return digits

    def validate(self, attrs):
        request = self.context['request']
        if request.user.role != 'OWNER':
            raise serializers.ValidationError('فقط مالک فروشگاه می‌تواند کارت‌ها را مدیریت کند.')
        if self.instance is None and not attrs.get('card_number'):
            raise serializers.ValidationError({'card_number': 'شماره کارت الزامی است.'})
        return attrs


class DepositSubmissionCreateSerializer(serializers.Serializer):
    party_id = serializers.IntegerField()
    bank_card_id = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=1)
    tracking_code = serializers.CharField(required=False, allow_blank=True, max_length=100)
    notes = serializers.CharField(required=False, allow_blank=True)
    receipt_image = serializers.ImageField(required=False, allow_null=True)

    def validate_receipt_image(self, value):
        if not value:
            return value
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('حجم تصویر فیش نباید بیشتر از ۵ مگابایت باشد.')

        try:
            value.seek(0)
            with Image.open(value) as source:
                image_format = source.format
                if image_format not in {'JPEG', 'PNG', 'WEBP'}:
                    raise serializers.ValidationError('فقط تصویر JPEG، PNG یا WebP پذیرفته می‌شود.')
                source.verify()

            value.seek(0)
            with Image.open(value) as source:
                source.load()
                image = ImageOps.exif_transpose(source)
                if image_format == 'JPEG':
                    image = image.convert('RGB')
                    extension = 'jpg'
                elif image_format == 'PNG':
                    if image.mode not in ('RGB', 'RGBA'):
                        image = image.convert('RGBA' if 'A' in image.getbands() else 'RGB')
                    extension = 'png'
                else:
                    image = image.convert('RGBA' if 'A' in image.getbands() else 'RGB')
                    extension = 'webp'

                output = BytesIO()
                image.save(output, format=image_format, **({'quality': 90, 'method': 6} if image_format == 'WEBP' else {'quality': 90, 'optimize': True} if image_format == 'JPEG' else {'optimize': True}))
                return ContentFile(output.getvalue(), name=f'{uuid4().hex}.{extension}')
        except serializers.ValidationError:
            raise
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
            raise serializers.ValidationError('فایل تصویر معتبر یا قابل پردازش نیست.')

    def validate(self, attrs):
        from apps.parties.models import Party
        shop_id = self.context['request'].user.shop_id
        party = Party.objects.filter(pk=attrs['party_id'], shop_id=shop_id, is_active=True).first()
        card = BankCard.objects.filter(pk=attrs['bank_card_id'], shop_id=shop_id, is_active=True).first()
        if not party:
            raise serializers.ValidationError({'party_id': 'طرف حساب معتبر نیست.'})
        if not card:
            raise serializers.ValidationError({'bank_card_id': 'کارت فعال این فروشگاه پیدا نشد.'})
        attrs['party'] = party
        attrs['bank_card'] = card
        return attrs


class DepositSubmissionOutputSerializer(serializers.ModelSerializer):
    party_name = serializers.CharField(source='party.full_name', read_only=True)
    bank_name = serializers.CharField(source='bank_card.bank_name', read_only=True)
    cardholder_name = serializers.CharField(source='bank_card.cardholder_name', read_only=True)
    masked_card_number = serializers.CharField(source='bank_card.masked_number', read_only=True)
    submitted_by_name = serializers.CharField(source='submitted_by.full_name', read_only=True)
    receipt_image_url = serializers.SerializerMethodField()

    class Meta:
        model = DepositSubmission
        fields = ['id', 'party', 'party_name', 'bank_card', 'bank_name', 'cardholder_name', 'masked_card_number', 'amount', 'tracking_code', 'notes', 'receipt_image_url', 'status', 'submitted_by', 'submitted_by_name', 'reviewed_by', 'reviewed_at', 'rejection_reason', 'payment', 'created_at']
        read_only_fields = fields

    def get_receipt_image_url(self, obj):
        if not obj.receipt_image:
            return None
        request = self.context.get('request')
        if not request:
            return None
        return request.build_absolute_uri(f'/api/v1/deposit-submissions/{obj.pk}/receipt/')
