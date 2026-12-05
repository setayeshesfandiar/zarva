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

    PartyLedgerEntry.objects.create(
        payment=payment,
        shop_id=shop_id,
        party=party,
        direction=payment.direction,
        method=payment.method,
        amount_money=payment.amount_money,
        gold_weight_grams=payment.gold_weight_grams,
        gold_purity=payment.gold_purity,
        description=payment.notes or payment.tracking_code
    )

    return payment, True