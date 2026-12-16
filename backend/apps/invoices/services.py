
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db import models, transaction
from django.utils import timezone

from .models import Invoice
from apps.inventory.models import InventoryItem, InventoryMovement
from apps.payments.models import Payment, PartyLedgerEntry


TWO_PLACES = Decimal('0.01')
THREE_PLACES = Decimal('0.001')


def money(value):
    return Decimal(value).quantize(
        TWO_PLACES,
        rounding=ROUND_HALF_UP,
    )


def calculate_line(
    invoice_type,
    weight_grams,
    purity,
    rate_per_gram,
    rate_karat,
    wage_percent,
    profit_percent,
    tax_percent,
):
    weight = Decimal(str(weight_grams))
    purity = Decimal(str(purity))
    rate = Decimal(str(rate_per_gram))
    rate_karat = Decimal(str(rate_karat))

    rate_purity = rate_karat * Decimal('1000') / Decimal('24')

    base_amount = money(
        weight * rate * purity / rate_purity
    )

    if invoice_type == Invoice.InvoiceType.PURCHASE:
        wage_amount = Decimal('0.00')
        profit_amount = Decimal('0.00')
        tax_amount = Decimal('0.00')

        return {
            'base_amount': base_amount,
            'wage_amount': wage_amount,
            'profit_amount': profit_amount,
            'tax_amount': tax_amount,
            'total_amount': base_amount,
        }

    wage_amount = money(
        base_amount * Decimal(str(wage_percent)) / Decimal('100')
    )

    profit_amount = money(
        base_amount * Decimal(str(profit_percent)) / Decimal('100')
    )

    tax_amount = money(
        wage_amount * Decimal(str(tax_percent)) / Decimal('100')
    )

    total_amount = money(
        base_amount + wage_amount + profit_amount + tax_amount
    )

    return {
        'base_amount': base_amount,
        'wage_amount': wage_amount,
        'profit_amount': profit_amount,
        'tax_amount': tax_amount,
        'total_amount': total_amount,
    }


def recalculate_invoice(invoice):
    items = list(invoice.items.all())

    if not items:
        raise ValueError(
            'فاکتور باید حداقل یک ردیف داشته باشد.'
        )

    subtotal = Decimal('0')
    wage_total = Decimal('0')
    profit_total = Decimal('0')
    tax_total = Decimal('0')
    total_amount = Decimal('0')

    for item in items:
        subtotal += item.base_amount
        wage_total += item.wage_amount
        profit_total += item.profit_amount
        tax_total += item.tax_amount
        total_amount += item.total_amount

    invoice.subtotal = money(subtotal)
    invoice.wage_total = money(wage_total)
    invoice.profit_total = money(profit_total)
    invoice.tax_total = money(tax_total)
    invoice.total_amount = money(total_amount)

    invoice.save(update_fields=[
        'subtotal',
        'wage_total',
        'profit_total',
        'tax_total',
        'total_amount',
        'updated_at',
    ])

    return invoice


def aggregate_item_quantities(items):
    """
    مجموع تعداد هر محصول را محاسبه می‌کند.
    برای جلوگیری از خطا در فاکتورهایی که یک محصول
    در چند ردیف تکرار شده است.
    """
    quantities = defaultdict(int)

    for item in items:
        quantities[item.product_id] += item.quantity

    return quantities


def create_invoice_ledger_entries(invoice):
    """
    ثبت بدهکاری و بستانکاری فاکتور در دفتر حساب طرف حساب.

    مثبت = طرف حساب به مغازه بدهکار است.
    منفی = مغازه به طرف حساب بدهکار است.

    وزن هر ردیف، وزن کل همان ردیف است؛
    بنابراین در quantity ضرب نمی‌شود.
    """
    if invoice.party is None:
        return

    if invoice.ledger_entries.exists():
        raise ValueError(
            'برای این فاکتور قبلاً سند حسابداری ثبت شده است.'
        )

    if invoice.invoice_type == Invoice.InvoiceType.SALE:
        sign = Decimal('1')
    else:
        sign = Decimal('-1')

    money_delta = money(
        Decimal(str(invoice.total_amount)) * sign
    )

    PartyLedgerEntry.objects.create(
        payment=None,
        invoice=invoice,
        reversal_of=None,
        entry_type=PartyLedgerEntry.EntryType.INVOICE,
        component_key='MONEY',
        shop=invoice.shop,
        party=invoice.party,
        direction='',
        method=Payment.Method.MONEY,
        amount_money=abs(money_delta),
        gold_weight_grams=None,
        gold_purity=None,
        money_delta=money_delta,
        gold_weight_delta=Decimal('0.000'),
        description=f'ثبت فاکتور {invoice.invoice_number}',
    )

    weights_by_purity = defaultdict(
        lambda: Decimal('0.000')
    )

    for item in invoice.items.all():
        weights_by_purity[item.purity] += Decimal(
            str(item.weight_grams)
        )

    for purity, total_weight in weights_by_purity.items():
        gold_delta = total_weight.quantize(
            THREE_PLACES,
            rounding=ROUND_HALF_UP,
        ) * sign

        PartyLedgerEntry.objects.create(
            payment=None,
            invoice=invoice,
            reversal_of=None,
            entry_type=PartyLedgerEntry.EntryType.INVOICE,
            component_key=f'GOLD_{purity}',
            shop=invoice.shop,
            party=invoice.party,
            direction='',
            method=Payment.Method.GOLD,
            amount_money=None,
            gold_weight_grams=abs(gold_delta),
            gold_purity=purity,
            money_delta=Decimal('0.00'),
            gold_weight_delta=gold_delta,
            description=(
                f'ثبت وزن طلای فاکتور {invoice.invoice_number}'
                f' - عیار {purity}'
            ),
        )


def reverse_invoice_ledger_entries(invoice):
    """
    ایجاد سندهای معکوس برای تمام سندهای حسابداری فاکتور.
    سند اصلی حذف یا ویرایش نمی‌شود.
    """
    if invoice.party is None:
        return

    original_entries = list(
        invoice.ledger_entries.filter(
            entry_type=PartyLedgerEntry.EntryType.INVOICE
        ).order_by('id')
    )

    if not original_entries:
        raise ValueError(
            'برای این فاکتور سند حسابداری پیدا نشد؛ '
            'ابطال آن نیازمند بررسی سوابق است.'
        )

    for entry in original_entries:
        if hasattr(entry, 'reversal_entry'):
            raise ValueError(
                'برای یکی از سندهای این فاکتور قبلاً سند معکوس ثبت شده است.'
            )

        PartyLedgerEntry.objects.create(
            payment=None,
            invoice=None,
            reversal_of=entry,
            entry_type=PartyLedgerEntry.EntryType.REVERSAL,
            component_key=entry.component_key,
            shop=entry.shop,
            party=entry.party,
            direction='',
            method=entry.method,
            amount_money=entry.amount_money,
            gold_weight_grams=entry.gold_weight_grams,
            gold_purity=entry.gold_purity,
            money_delta=-entry.money_delta,
            gold_weight_delta=-entry.gold_weight_delta,
            description=f'ابطال فاکتور {invoice.invoice_number}',
        )


@transaction.atomic
def finalize_invoice(invoice_id, user):
    invoice = (
        Invoice.objects
        .select_for_update()
        .get(id=invoice_id, shop_id=user.shop_id)
    )

    if invoice.status != Invoice.Status.DRAFT:
        raise ValueError(
            'فقط فاکتور پیش‌نویس قابل نهایی‌سازی است.'
        )

    items = list(
        invoice.items.select_related('product').order_by('product_id')
    )

    if not items:
        raise ValueError('فاکتور فاقد ردیف است.')

    product_ids = sorted({
        item.product_id for item in items
    })

    products = {
        product.id: product
        for product in InventoryItem.objects
        .select_for_update()
        .filter(
            id__in=product_ids,
            shop_id=invoice.shop_id
        )
    }

    if len(products) != len(product_ids):
        raise ValueError(
            'یکی از محصولات متعلق به فروشگاه نیست.'
        )

    quantities_by_product = aggregate_item_quantities(items)

    if invoice.invoice_type == Invoice.InvoiceType.SALE:
        for product_id, required_quantity in quantities_by_product.items():
            product = products[product_id]

            current_quantity = (
                InventoryMovement.objects
                .filter(product=product)
                .aggregate(
                    total=models.Sum('quantity_change')
                )['total'] or 0
            )

            if current_quantity < required_quantity:
                raise ValueError(
                    f'موجودی محصول «{product.name}» کافی نیست.'
                )

    for item in items:
        product = products[item.product_id]

        if invoice.invoice_type == Invoice.InvoiceType.PURCHASE:
            quantity_change = item.quantity
            weight_change = item.weight_grams
            movement_type = InventoryMovement.MovementType.PURCHASE
        else:
            quantity_change = -item.quantity
            weight_change = -item.weight_grams
            movement_type = InventoryMovement.MovementType.SALE

        InventoryMovement.objects.create(
            shop=invoice.shop,
            product=product,
            movement_type=movement_type,
            quantity_change=quantity_change,
            weight_change_grams=weight_change,
            reason=f'Invoice {invoice.invoice_number}',
            party=invoice.party,
            source_type='INVOICE',
            source_id=invoice.id,
            created_by=user,
        )

    create_invoice_ledger_entries(invoice)

    invoice.status = Invoice.Status.FINALIZED
    invoice.finalized_at = timezone.now()

    invoice.save(update_fields=[
        'status',
        'finalized_at',
        'updated_at',
    ])

    return invoice


@transaction.atomic
def reverse_invoice(invoice_id, user, reason):
    invoice = (
        Invoice.objects
        .select_for_update()
        .get(id=invoice_id, shop_id=user.shop_id)
    )

    if invoice.status != Invoice.Status.FINALIZED:
        raise ValueError(
            'فقط فاکتور نهایی‌شده قابل ابطال است.'
        )

    # بررسی پرداخت‌های متصل به فاکتور
    # قفل پرداخت‌ها برای جلوگیری از عملیات هم‌زمان
    linked_payments = list(
        Payment.objects
        .select_for_update()
        .filter(invoice=invoice)
        .order_by('id')
    )

    for payment in linked_payments:

        # دریافت و قفل اسناد اصلی پرداخت
        payment_entries = list(
            PartyLedgerEntry.objects
            .select_for_update()
            .filter(
                payment=payment,
                entry_type=PartyLedgerEntry.EntryType.PAYMENT
            )
            .order_by('id')
        )

        if not payment_entries:
            raise ValueError(
                f'برای پرداخت شماره {payment.id} سند حسابداری پیدا نشد.'
            )

        # بررسی برگشت هر سند بدون JOIN قفل‌شونده
        for entry in payment_entries:
            is_reversed = PartyLedgerEntry.objects.filter(
                reversal_of=entry
            ).exists()

            if not is_reversed:
                raise ValueError(
                    'این فاکتور پرداخت برگشت‌نخورده دارد. '
                    'ابتدا تمام پرداخت‌های آن را برگشت بزنید.'
                )

    items = list(
        invoice.items.select_related('product').order_by('product_id')
    )

    product_ids = sorted({
        item.product_id for item in items
    })

    products = {
        product.id: product
        for product in InventoryItem.objects
        .select_for_update()
        .filter(
            id__in=product_ids,
            shop_id=invoice.shop_id
        )
    }

    if len(products) != len(product_ids):
        raise ValueError(
            'یکی از محصولات فاکتور دیگر متعلق به این فروشگاه نیست.'
        )

    quantities_by_product = aggregate_item_quantities(items)

    # بررسی موجودی تجمیعی پیش از ابطال
    for product_id, total_quantity in quantities_by_product.items():
        product = products[product_id]

        if invoice.invoice_type == Invoice.InvoiceType.SALE:
            quantity_change = total_quantity
        else:
            quantity_change = -total_quantity

        current_quantity = (
            InventoryMovement.objects
            .filter(product=product)
            .aggregate(
                total=models.Sum('quantity_change')
            )['total'] or 0
        )

        if current_quantity + quantity_change < 0:
            raise ValueError(
                f'برای ابطال، موجودی محصول «{product.name}» کافی نیست.'
            )

    # ثبت گردش معکوس انبار
    for item in items:
        product = products[item.product_id]

        if invoice.invoice_type == Invoice.InvoiceType.SALE:
            quantity_change = item.quantity
            weight_change = item.weight_grams
        else:
            quantity_change = -item.quantity
            weight_change = -item.weight_grams

        InventoryMovement.objects.create(
            shop=invoice.shop,
            product=product,
            movement_type=InventoryMovement.MovementType.REVERSAL,
            quantity_change=quantity_change,
            weight_change_grams=weight_change,
            reason=f'Reversal of {invoice.invoice_number}: {reason}',
            party=invoice.party,
            source_type='INVOICE_REVERSAL',
            source_id=invoice.id,
            created_by=user,
        )

    # برگرداندن اثر فاکتور در دفتر حساب
    reverse_invoice_ledger_entries(invoice)

    invoice.status = Invoice.Status.REVERSED
    invoice.reversed_at = timezone.now()
    invoice.notes = (
        f'{invoice.notes}\nReversal reason: {reason}'.strip()
    )

    invoice.save(update_fields=[
        'status',
        'reversed_at',
        'notes',
        'updated_at',
    ])

    return invoice
