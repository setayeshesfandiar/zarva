from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from .models import Invoice, InvoiceItem
from apps.goldrates.models import GoldRate
from apps.inventory.models import InventoryItem, InventoryMovement

from django.db import models, transaction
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

    # تبدیل عیار نرخ ثبت‌شده به مقیاس هزار
    rate_purity = rate_karat * Decimal('1000') / Decimal('24')

    # قیمت پایه متناسب با عیار محصول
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

    # فرمول اولیه قابل تنظیم: مالیات درصدی از اجرت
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
        raise ValueError('فاکتور باید حداقل یک ردیف داشته باشد.')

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


@transaction.atomic
def finalize_invoice(invoice_id, user):
    invoice = (
        Invoice.objects
        .select_for_update()
        .get(id=invoice_id, shop_id=user.shop_id)
    )

    if invoice.status != Invoice.Status.DRAFT:
        raise ValueError('فقط فاکتور پیش‌نویس قابل نهایی‌سازی است.')

    items = list(
        invoice.items.select_related('product').order_by('product_id')
    )

    if not items:
        raise ValueError('فاکتور فاقد ردیف است.')

    # قفل محصولات برای جلوگیری از فروش هم‌زمان موجودی یکسان
    product_ids = sorted({item.product_id for item in items})

    products = {
        product.id: product
        for product in InventoryItem.objects
        .select_for_update()
        .filter(id__in=product_ids, shop_id=invoice.shop_id)
    }

    if len(products) != len(product_ids):
        raise ValueError('یکی از محصولات متعلق به فروشگاه نیست.')

    # بررسی موجودی قبل از ثبت گردش‌ها
    if invoice.invoice_type == Invoice.InvoiceType.SALE:
        for item in items:
            product = products[item.product_id]

            current_quantity = (
                InventoryMovement.objects
                .filter(product=product)
                .aggregate(total=models.Sum('quantity_change'))['total']
                or 0
            )

            if current_quantity < item.quantity:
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

    invoice.status = Invoice.Status.FINALIZED
    invoice.finalized_at = timezone.now()
    invoice.save(update_fields=['status', 'finalized_at', 'updated_at'])

    return invoice


@transaction.atomic
def reverse_invoice(invoice_id, user, reason):
    invoice = (
        Invoice.objects
        .select_for_update()
        .get(id=invoice_id, shop_id=user.shop_id)
    )

    if invoice.status != Invoice.Status.FINALIZED:
        raise ValueError('فقط فاکتور نهایی‌شده قابل ابطال است.')

    items = list(
        invoice.items.select_related('product').order_by('product_id')
    )

    product_ids = sorted({item.product_id for item in items})

    products = {
        product.id: product
        for product in InventoryItem.objects
        .select_for_update()
        .filter(id__in=product_ids, shop_id=invoice.shop_id)
    }

    # ابطال فروش یعنی بازگشت کالا؛ ابطال خرید یعنی خروج کالای خریداری‌شده
    for item in items:
        product = products[item.product_id]

        if invoice.invoice_type == Invoice.InvoiceType.SALE:
            quantity_change = item.quantity
            weight_change = item.weight_grams
        else:
            quantity_change = -item.quantity
            weight_change = -item.weight_grams

        current_quantity = (
            InventoryMovement.objects
            .filter(product=product)
            .aggregate(total=models.Sum('quantity_change'))['total']
            or 0
        )

        if current_quantity + quantity_change < 0:
            raise ValueError(
                f'برای ابطال، موجودی محصول «{product.name}» کافی نیست.'
            )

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