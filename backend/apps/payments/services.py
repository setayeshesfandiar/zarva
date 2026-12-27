

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.shops.models import Shop
from apps.parties.models import Party
from apps.invoices.models import Invoice
from apps.closing.models import DailyClosing

from .models import Payment, PartyLedgerEntry


@transaction.atomic
def create_payment(*, user, validated_data):
    shop_id = user.shop_id

    if not shop_id:
        raise ValidationError("کاربر به فروشگاه متصل نیست.")

    # قفل فروشگاه برای جلوگیری از ثبت هم‌زمان کلید تکراری
    shop = (
        Shop.objects
        .select_for_update()
        .filter(id=shop_id)
        .first()
    )

    if not shop:
        raise ValidationError("فروشگاه معتبر نیست.")

    # Serialize payment creation with day closing: both operations lock Shop first.
    if DailyClosing.is_date_closed(shop_id, timezone.localdate()):
        raise ValidationError("این روز بسته شده است و امکان ثبت پرداخت جدید وجود ندارد.")

    party_data = validated_data["party"]
    party_id = party_data.id

    invoice_data = validated_data.get("invoice")
    invoice_id = invoice_data.id if invoice_data else None

    direction = validated_data["direction"]
    method = validated_data["method"]

    amount_money = validated_data.get("amount_money")
    gold_weight_grams = validated_data.get("gold_weight_grams")
    gold_purity = validated_data.get("gold_purity")

    payment_method = validated_data.get("payment_method")

    # سازگاری با فراخوانی‌های داخلی قدیمی:
    # در پرداخت پولی، اگر روش پرداخت ارسال نشده باشد CASH در نظر گرفته می‌شود.
    # Serializer همچنان برای درخواست‌های API این فیلد را اجباری می‌کند.
    if method == Payment.Method.MONEY and payment_method is None:
        payment_method = Payment.PaymentMethod.CASH

    tracking_code = validated_data.get("tracking_code", "")
    notes = validated_data.get("notes", "")

    idempotency_key = validated_data.get("idempotency_key")
    idempotency_key = (
        str(idempotency_key).strip()
        if idempotency_key
        else None
    )

    if not idempotency_key:
        idempotency_key = None

    # اعتبارسنجی اطلاعات پرداخت
    if method == Payment.Method.MONEY:
        if (
            payment_method not in Payment.PaymentMethod.values
            or amount_money is None
            or amount_money <= 0
            or gold_weight_grams is not None
            or gold_purity is not None
        ):
            raise ValidationError(
                "اطلاعات پرداخت پولی معتبر نیست."
            )

    elif method == Payment.Method.GOLD:
        if (
            payment_method is not None
            or amount_money is not None
            or gold_weight_grams is None
            or gold_weight_grams <= 0
            or gold_purity is None
            or not 1 <= gold_purity <= 1000
        ):
            raise ValidationError(
                "اطلاعات پرداخت طلایی معتبر نیست."
            )

    else:
        raise ValidationError("روش پرداخت معتبر نیست.")

    if direction not in (
        Payment.Direction.RECEIVED,
        Payment.Direction.PAID,
    ):
        raise ValidationError("جهت پرداخت معتبر نیست.")

    # بررسی کلید تکراری قبل از اعتبارسنجی مجدد فاکتور
    if idempotency_key:
        existing = Payment.objects.filter(
            shop_id=shop_id,
            idempotency_key=idempotency_key,
        ).first()

        if existing:
            same_payload = (
                existing.party_id == party_id
                and existing.invoice_id == invoice_id
                and existing.direction == direction
                and existing.method == method
                and existing.payment_method == payment_method
                and existing.amount_money == amount_money
                and existing.gold_weight_grams == gold_weight_grams
                and existing.gold_purity == gold_purity
                and existing.tracking_code == tracking_code
                and existing.notes == notes
            )

            if not same_payload:
                raise ValidationError(
                    "این کلید قبلاً با اطلاعات پرداخت متفاوت استفاده شده است."
                )

            return existing, False

    # اعتبارسنجی و قفل طرف حساب
    party = (
        Party.objects
        .select_for_update()
        .filter(
            id=party_id,
            shop_id=shop_id,
            is_active=True,
        )
        .first()
    )

    if not party:
        raise ValidationError("طرف حساب معتبر نیست.")

    # اعتبارسنجی و قفل فاکتور در صورت وجود
    invoice = None

    if invoice_id:
        invoice = (
            Invoice.objects
            .select_for_update()
            .filter(
                id=invoice_id,
                shop_id=shop_id,
                party=party,
                status="FINALIZED",
            )
            .first()
        )

        if not invoice:
            raise ValidationError(
                "فاکتور معتبر نیست یا هنوز نهایی نشده است."
            )

    # ثبت پرداخت
    payment = Payment.objects.create(
        shop=shop,
        party=party,
        invoice=invoice,
        direction=direction,
        method=method,
        payment_method=payment_method,
        amount_money=amount_money,
        gold_weight_grams=gold_weight_grams,
        gold_purity=gold_purity,
        tracking_code=tracking_code,
        notes=notes,
        idempotency_key=idempotency_key,
        created_by=user,
    )

    # قرارداد علامت دفتر حساب:
    # RECEIVED = کاهش بدهی طرف حساب
    # PAID = افزایش بدهی طرف حساب
    sign = (
        Decimal("-1")
        if direction == Payment.Direction.RECEIVED
        else Decimal("1")
    )

    money_delta = Decimal("0")
    gold_weight_delta = Decimal("0")

    if method == Payment.Method.MONEY:
        money_delta = sign * amount_money
        component_key = "MONEY"

    else:
        gold_weight_delta = sign * gold_weight_grams
        component_key = f"GOLD_{gold_purity}"

    # ثبت سند دفترکل
    PartyLedgerEntry.objects.create(
        shop=shop,
        party=party,
        payment=payment,
        invoice=None,
        entry_type=PartyLedgerEntry.EntryType.PAYMENT,
        component_key=component_key,
        direction=direction,
        method=method,
        amount_money=amount_money,
        gold_weight_grams=gold_weight_grams,
        gold_purity=gold_purity,
        money_delta=money_delta,
        gold_weight_delta=gold_weight_delta,
        description=f"ثبت پرداخت شماره {payment.id}",
    )

    return payment, True


@transaction.atomic
def reverse_payment(*, payment_id, user, reason):
    shop_id = user.shop_id

    if not shop_id:
        raise ValidationError("کاربر به فروشگاه متصل نیست.")

    reason = str(reason or "").strip()

    if not reason:
        raise ValidationError("علت برگشت پرداخت الزامی است.")

    # Serialize reversals with day closing; both operations lock Shop first.
    shop = Shop.objects.select_for_update().filter(pk=shop_id).first()
    if not shop:
        raise ValidationError("فروشگاه معتبر نیست.")

    # Lock the payment before checking its original accounting date.
    payment = (
        Payment.objects
        .select_for_update()
        .filter(
            id=payment_id,
            shop_id=shop_id,
        )
        .first()
    )

    if not payment:
        raise ValidationError("پرداخت موردنظر پیدا نشد.")

    payment_date = timezone.localtime(payment.created_at).date()
    if DailyClosing.is_date_closed(shop_id, payment_date):
        raise ValidationError(
            "برای برگشت پرداخت ابتدا باید روز ثبت پرداخت را بازگشایی کنید."
        )

    original_entry = (
        PartyLedgerEntry.objects
        .select_for_update()
        .filter(
            payment=payment,
            entry_type=PartyLedgerEntry.EntryType.PAYMENT,
        )
        .first()
    )

    if not original_entry:
        raise ValidationError(
            "سند دفترکل مربوط به این پرداخت پیدا نشد."
        )

    # جلوگیری از برگشت تکراری
    if PartyLedgerEntry.objects.filter(
        reversal_of=original_entry,
    ).exists():
        raise ValidationError(
            "این پرداخت قبلاً برگشت داده شده است."
        )

    reversal_entry = PartyLedgerEntry.objects.create(
        shop_id=shop_id,
        party=payment.party,
        payment=None,
        invoice=None,
        entry_type=PartyLedgerEntry.EntryType.REVERSAL,
        component_key=original_entry.component_key,
        direction=payment.direction,
        method=payment.method,
        amount_money=payment.amount_money,
        gold_weight_grams=payment.gold_weight_grams,
        gold_purity=payment.gold_purity,
        money_delta=-original_entry.money_delta,
        gold_weight_delta=-original_entry.gold_weight_delta,
        reversal_of=original_entry,
        description=f"برگشت پرداخت {payment.id}: {reason}",
    )

    return reversal_entry
