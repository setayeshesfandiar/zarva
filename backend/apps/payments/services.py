from decimal import Decimal

from django.db import transaction
from django.core.exceptions import ValidationError

from apps.parties.models import Party
from apps.invoices.models import Invoice
from .models import Payment, PartyLedgerEntry


@transaction.atomic
def create_payment(*, user, validated_data):

    shop_id = user.shop_id

    if not shop_id:
        raise ValidationError('کاربر به فروشگاه متصل نیست.')

    party = (
        Party.objects
        .select_for_update()
        .filter(
            id=validated_data['party'].id,
            shop_id=shop_id,
            is_active=True
        )
        .first()
    )

    if not party:
        raise ValidationError('طرف حساب معتبر نیست.')

    invoice = validated_data.get('invoice')

    if invoice:
        invoice = (
            Invoice.objects
            .select_for_update()
            .filter(
                id=invoice.id,
                shop_id=shop_id,
                party=party,
                status='FINALIZED'
            )
            .first()
        )

        if not invoice:
            raise ValidationError(
                'فاکتور باید نهایی شده و متعلق به همین طرف حساب باشد.'
            )

    idempotency_key = validated_data.get('idempotency_key')

    if idempotency_key:
        existing = Payment.objects.filter(
            shop_id=shop_id,
            idempotency_key=idempotency_key
        ).first()

        if existing:
            return existing, False

    payment = Payment.objects.create(
        shop_id=shop_id,
        party=party,
        invoice=invoice,
        direction=validated_data['direction'],
        method=validated_data['method'],
        amount_money=validated_data.get('amount_money'),
        gold_weight_grams=validated_data.get('gold_weight_grams'),
        gold_purity=validated_data.get('gold_purity'),
        tracking_code=validated_data.get('tracking_code', ''),
        notes=validated_data.get('notes', ''),
        idempotency_key=idempotency_key,
        created_by=user
    )

    money_delta = Decimal('0')
    gold_weight_delta = Decimal('0')
    component_key = 'MONEY'

    if payment.method == Payment.Method.MONEY:
        amount = payment.amount_money or Decimal('0')

        if payment.direction == Payment.Direction.RECEIVED:
            money_delta = -amount
        else:
            money_delta = amount

        component_key = 'MONEY'

    elif payment.method == Payment.Method.GOLD:
        weight = payment.gold_weight_grams or Decimal('0')

        if payment.direction == Payment.Direction.RECEIVED:
            gold_weight_delta = -weight
        else:
            gold_weight_delta = weight

        component_key = f'GOLD_{payment.gold_purity}'

    PartyLedgerEntry.objects.create(
        payment=payment,
        shop_id=shop_id,
        party=party,
        entry_type='PAYMENT',
        component_key=component_key,
        direction=payment.direction,
        method=payment.method,
        amount_money=payment.amount_money,
        gold_weight_grams=payment.gold_weight_grams,
        gold_purity=payment.gold_purity,
        money_delta=money_delta,
        gold_weight_delta=gold_weight_delta,
        description=payment.notes or payment.tracking_code
    )

    return payment, True
@transaction.atomic
def reverse_payment(*, payment_id, user, reason):
    shop_id = user.shop_id

    if not shop_id:
        raise ValidationError('کاربر به فروشگاه متصل نیست.')

    # قفل پرداخت برای جلوگیری از برگشت هم‌زمان
    payment = (
        Payment.objects
        .select_for_update()
        .filter(
            id=payment_id,
            shop_id=shop_id
        )
        .first()
    )

    if not payment:
        raise ValidationError('پرداخت موردنظر پیدا نشد.')

    # پیدا کردن سند اصلی پرداخت
    original_entry = (
        PartyLedgerEntry.objects
        .select_for_update()
        .filter(
            payment=payment,
            entry_type=PartyLedgerEntry.EntryType.PAYMENT
        )
        .first()
    )

    if not original_entry:
        raise ValidationError('سند حسابداری پرداخت پیدا نشد.')

    # جلوگیری از برگشت دوباره
    if PartyLedgerEntry.objects.filter(
        reversal_of=original_entry
    ).exists():
        raise ValidationError('این پرداخت قبلاً برگشت خورده است.')

    # ایجاد سند معکوس
    reversal_entry = PartyLedgerEntry.objects.create(
        payment=None,
        invoice=None,
        reversal_of=original_entry,
        entry_type=PartyLedgerEntry.EntryType.REVERSAL,
        component_key=original_entry.component_key,
        shop=original_entry.shop,
        party=original_entry.party,
        direction='',
        method=original_entry.method,
        amount_money=original_entry.amount_money,
        gold_weight_grams=original_entry.gold_weight_grams,
        gold_purity=original_entry.gold_purity,
        money_delta=-original_entry.money_delta,
        gold_weight_delta=-original_entry.gold_weight_delta,
        description=f'برگشت پرداخت {payment.id}: {reason}',
    )

    return reversal_entry