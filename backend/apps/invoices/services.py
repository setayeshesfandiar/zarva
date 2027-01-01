
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db import models, transaction
from django.utils import timezone

from apps.shops.models import Shop
from apps.inventory.models import InventoryItem, InventoryMovement
from apps.payments.models import Payment, PartyLedgerEntry

from .models import Invoice
from apps.closing.models import DailyClosing



TWO_PLACES = Decimal("0.01")
THREE_PLACES = Decimal("0.001")


def money(value):
    return Decimal(str(value)).quantize(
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

    rate_purity = rate_karat * Decimal("1000") / Decimal("24")

    if rate_purity <= 0:
        raise ValueError("عیار مبنای قیمت معتبر نیست.")

    base_amount = money(
        weight * rate * purity / rate_purity
    )

    if invoice_type == Invoice.InvoiceType.PURCHASE:
        return {
            "base_amount": base_amount,
            "wage_amount": Decimal("0.00"),
            "profit_amount": Decimal("0.00"),
            "tax_amount": Decimal("0.00"),
            "total_amount": base_amount,
        }

    wage_amount = money(
        base_amount * Decimal(str(wage_percent)) / Decimal("100")
    )

    profit_base = base_amount + wage_amount
    profit_amount = money(
        profit_base * Decimal(str(profit_percent)) / Decimal("100")
    )

    tax_base = wage_amount + profit_amount
    tax_amount = money(
        tax_base * Decimal(str(tax_percent)) / Decimal("100")
    )

    total_amount = money(
        base_amount + wage_amount + profit_amount + tax_amount
    )

    return {
        "base_amount": base_amount,
        "wage_amount": wage_amount,
        "profit_amount": profit_amount,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
    }


def recalculate_invoice(invoice):
    items = list(invoice.items.all())

    if not items:
        raise ValueError("فاکتور باید حداقل یک ردیف داشته باشد.")

    subtotal = sum(
        (item.base_amount for item in items),
        Decimal("0.00"),
    )
    wage_total = sum(
        (item.wage_amount for item in items),
        Decimal("0.00"),
    )
    profit_total = sum(
        (item.profit_amount for item in items),
        Decimal("0.00"),
    )
    tax_total = sum(
        (item.tax_amount for item in items),
        Decimal("0.00"),
    )
    total_amount = sum(
        (item.total_amount for item in items),
        Decimal("0.00"),
    )

    invoice.subtotal = money(subtotal)
    invoice.wage_total = money(wage_total)
    invoice.profit_total = money(profit_total)
    invoice.tax_total = money(tax_total)
    invoice.total_amount = money(total_amount)

    invoice.save(update_fields=[
        "subtotal",
        "wage_total",
        "profit_total",
        "tax_total",
        "total_amount",
        "updated_at",
    ])

    return invoice


def aggregate_item_quantities(items):
    quantities = defaultdict(int)

    for item in items:
        if item.product_id:
            quantities[item.product_id] += item.quantity

    return quantities


def aggregate_item_weights(items):
    weights = defaultdict(lambda: Decimal("0.000"))

    for item in items:
        if item.product_id:
            weights[item.product_id] += Decimal(
                str(item.weight_grams)
            )

    return weights


def get_product_stock(product, shop_id):
    stock = InventoryMovement.objects.filter(
        product=product,
        shop_id=shop_id,
    ).aggregate(
        quantity=models.Sum("quantity_change"),
        weight=models.Sum("weight_change_grams"),
    )

    return (
        stock["quantity"] or 0,
        stock["weight"] or Decimal("0.000"),
    )


def _get_locked_shop(shop_id):
    shop = (
        Shop.objects
        .select_for_update()
        .filter(id=shop_id)
        .first()
    )

    if not shop:
        raise ValueError("فروشگاه معتبر نیست.")

    return shop


def _validate_invoice_party(invoice):
    if invoice.party_id and invoice.party.shop_id != invoice.shop_id:
        raise ValueError("طرف حساب متعلق به این فروشگاه نیست.")


def create_invoice_ledger_entries(invoice):
    if invoice.party is None:
        return

    if invoice.ledger_entries.exists():
        raise ValueError(
            "برای این فاکتور قبلاً سند حسابداری ثبت شده است."
        )

    # فروش: مشتری به مغازه بدهکار است.
    # خرید: مغازه به فروشنده بدهکار است.
    sign = (
        Decimal("1")
        if invoice.invoice_type == Invoice.InvoiceType.SALE
        else Decimal("-1")
    )

    money_delta = money(
        Decimal(str(invoice.total_amount)) * sign
    )

    # در خرید و فروش عادی فقط بدهی پولی ثبت می‌شود.
    # وزن معامله در ردیف فاکتور و گردش انبار نگهداری می‌شود.
    PartyLedgerEntry.objects.create(
        invoice=invoice,
        entry_type=PartyLedgerEntry.EntryType.INVOICE,
        component_key="MONEY",
        shop=invoice.shop,
        party=invoice.party,
        method=Payment.Method.MONEY,
        amount_money=abs(money_delta),
        money_delta=money_delta,
        gold_weight_delta=Decimal("0.000"),
        description=f"ثبت فاکتور {invoice.invoice_number}",
    )


def reverse_invoice_ledger_entries(invoice):
    if invoice.party is None:
        return

    original_entries = list(
        invoice.ledger_entries.filter(
            entry_type=PartyLedgerEntry.EntryType.INVOICE
        ).order_by("id")
    )

    if not original_entries:
        raise ValueError(
            "سند حسابداری این فاکتور پیدا نشد؛ "
            "برای ابطال باید سوابق بررسی شوند."
        )

    for entry in original_entries:
        if PartyLedgerEntry.objects.filter(
            reversal_of=entry
        ).exists():
            raise ValueError(
                "یکی از سندهای این فاکتور قبلاً معکوس شده است."
            )

        PartyLedgerEntry.objects.create(
            reversal_of=entry,
            entry_type=PartyLedgerEntry.EntryType.REVERSAL,
            component_key=entry.component_key,
            shop=entry.shop,
            party=entry.party,
            method=entry.method,
            amount_money=entry.amount_money,
            gold_weight_grams=entry.gold_weight_grams,
            gold_purity=entry.gold_purity,
            money_delta=-entry.money_delta,
            gold_weight_delta=-entry.gold_weight_delta,
            description=f"ابطال فاکتور {invoice.invoice_number}",
        )


def _create_purchase_product(invoice, item):
    if item.product_id:
        product = item.product

        if product.shop_id != invoice.shop_id:
            raise ValueError(
                "محصول متعلق به این فروشگاه نیست."
            )

        if not product.is_active:
            raise ValueError(
                f"محصول «{product.name}» غیرفعال است."
            )

        if product.purity != item.purity:
            raise ValueError(
                f"عیار محصول «{product.name}» با عیار ردیف خرید یکسان نیست."
            )

        if product.ownership_type != item.ownership_type:
            raise ValueError(
                f"نوع مالکیت محصول «{product.name}» با ردیف خرید یکسان نیست."
            )

        return product

    if item.ownership_type == InventoryItem.OwnershipType.CONSIGNED:
        if not item.owner_party_id:
            raise ValueError(
                "برای کالای امانی، مالک کالا باید مشخص شود."
            )

        if item.owner_party.shop_id != invoice.shop_id:
            raise ValueError(
                "مالک کالای امانی متعلق به این فروشگاه نیست."
            )

    elif item.owner_party_id:
        raise ValueError(
            "برای کالای متعلق به مغازه نباید مالک امانی ثبت شود."
        )

    product_name = str(item.item_name or "").strip()

    if not product_name:
        raise ValueError(
            "نام کالا برای ساخت محصول انبار الزامی است."
        )

    product = InventoryItem.objects.create(
        shop=invoice.shop,
        name=product_name,
        category=item.category,
        purity=item.purity,
        # Product.weight_grams is per-piece weight; invoice/movement weight is total.
        weight_grams=(Decimal(str(item.weight_grams)) / Decimal(item.quantity)).quantize(THREE_PLACES, rounding=ROUND_HALF_UP),
        quantity=item.quantity,
        ownership_type=item.ownership_type,
        owner_party=item.owner_party,
        description=item.description,
    )

    item.product = product
    item.save(update_fields=["product"])

    return product


def _lock_invoice_products(invoice, items):
    product_ids = sorted({
        item.product_id
        for item in items
        if item.product_id
    })

    products = {
        product.id: product
        for product in (
            InventoryItem.objects
            .select_for_update()
            .filter(
                id__in=product_ids,
                shop_id=invoice.shop_id,
            )
            .order_by("id")
        )
    }

    if len(products) != len(product_ids):
        raise ValueError(
            "یکی از محصولات فاکتور متعلق به این فروشگاه نیست."
        )

    return products


def _create_invoice_movements(invoice, items, products, user):
    for item in items:
        product = products.get(item.product_id)

        if product is None:
            raise ValueError(
                "محصول یکی از ردیف‌های فاکتور پیدا نشد."
            )

        if product.shop_id != invoice.shop_id:
            raise ValueError(
                "محصول متعلق به این فروشگاه نیست."
            )

        if not product.is_active:
            raise ValueError(
                f"محصول «{product.name}» غیرفعال است."
            )

        if product.purity != item.purity:
            raise ValueError(
                f"عیار ردیف فاکتور برای محصول «{product.name}» "
                "با عیار فعلی محصول یکسان نیست."
            )

        if invoice.invoice_type == Invoice.InvoiceType.SALE:
            if (
                product.ownership_type
                == InventoryItem.OwnershipType.CONSIGNED
            ):
                raise ValueError(
                    f"فروش کالای امانی «{product.name}» "
                    "تا زمان تسویه با مالک مجاز نیست."
                )

            quantity_change = -item.quantity
            weight_change = -item.weight_grams
            movement_type = InventoryMovement.MovementType.SALE

        else:
            quantity_change = item.quantity
            weight_change = item.weight_grams
            movement_type = InventoryMovement.MovementType.PURCHASE

        InventoryMovement.objects.create(
            shop=invoice.shop,
            product=product,
            movement_type=movement_type,
            quantity_change=quantity_change,
            weight_change_grams=weight_change,
            reason=f"Invoice {invoice.invoice_number}",
            party=invoice.party,
            source_type="INVOICE",
            source_id=invoice.id,
            created_by=user,
        )


@transaction.atomic
def finalize_invoice(invoice_id, user):
    if not user.shop_id:
        raise ValueError("کاربر به فروشگاه متصل نیست.")

    _get_locked_shop(user.shop_id)

    invoice = (
        Invoice.objects
        .select_for_update(of=("self",))
        .select_related("shop", "party")
        .filter(
            id=invoice_id,
            shop_id=user.shop_id,
        )
        .first()
    )

    if not invoice:
        raise Invoice.DoesNotExist("فاکتور موردنظر پیدا نشد.")

    if invoice.status != Invoice.Status.DRAFT:
        raise ValueError(
            "فقط فاکتور پیش‌نویس قابل نهایی‌سازی است."
        )

    if DailyClosing.is_date_closed(invoice.shop_id, invoice.invoice_date):
     raise ValueError("این روز بسته شده است و امکان نهایی‌سازی فاکتور وجود ندارد.")


    _validate_invoice_party(invoice)

    items = list(
        invoice.items.select_related(
            "product",
            "owner_party",
        ).order_by("id")
    )

    if not items:
        raise ValueError("فاکتور فاقد ردیف است.")

    if invoice.invoice_type == Invoice.InvoiceType.PURCHASE:
        for item in items:
            _create_purchase_product(invoice, item)

    elif any(not item.product_id for item in items):
        raise ValueError(
            "تمام ردیف‌های فاکتور فروش باید محصول انبار داشته باشند."
        )

    products = _lock_invoice_products(invoice, items)

    if invoice.invoice_type == Invoice.InvoiceType.SALE:
        quantities = aggregate_item_quantities(items)
        weights = aggregate_item_weights(items)

        for product_id, required_quantity in quantities.items():
            product = products[product_id]

            current_quantity, current_weight = get_product_stock(
                product,
                invoice.shop_id,
            )

            required_weight = weights[product_id]

            if current_quantity < required_quantity:
                raise ValueError(
                    f"موجودی تعدادی محصول «{product.name}» کافی نیست. "
                    f"موجودی: {current_quantity}، "
                    f"موردنیاز: {required_quantity}"
                )

            if current_weight < required_weight:
                raise ValueError(
                    f"وزن موجودی محصول «{product.name}» کافی نیست. "
                    f"موجودی: {current_weight} گرم، "
                    f"موردنیاز: {required_weight} گرم"
                )

    _create_invoice_movements(
        invoice,
        items,
        products,
        user,
    )

    create_invoice_ledger_entries(invoice)

    invoice.status = Invoice.Status.FINALIZED
    invoice.finalized_at = timezone.now()

    invoice.save(update_fields=[
        "status",
        "finalized_at",
        "updated_at",
    ])

    return invoice


@transaction.atomic
def reverse_invoice(invoice_id, user, reason):
    if not user.shop_id:
        raise ValueError("کاربر به فروشگاه متصل نیست.")

    reason = str(reason or "").strip()

    if not reason:
        raise ValueError("علت ابطال فاکتور الزامی است.")

    _get_locked_shop(user.shop_id)

    invoice = (
        Invoice.objects
        .select_for_update(of=("self",))
        .select_related("shop", "party")
        .filter(
            id=invoice_id,
            shop_id=user.shop_id,
        )
        .first()
    )

    if not invoice:
        raise Invoice.DoesNotExist("فاکتور موردنظر پیدا نشد.")

    # Reversal affects the original invoice's accounting day, not necessarily today.
    if DailyClosing.is_date_closed(invoice.shop_id, invoice.invoice_date):
        raise ValueError("برای ابطال یا مرجوعی ابتدا باید روز مربوط به فاکتور را بازگشایی کنید.")

    if invoice.status != Invoice.Status.FINALIZED:
        raise ValueError(
            "فقط فاکتور نهایی‌شده قابل ابطال است."
        )

    linked_payments = list(
        Payment.objects
        .select_for_update()
        .filter(
            invoice=invoice,
            shop_id=invoice.shop_id,
        ).order_by("id")
    )

    for payment in linked_payments:
        payment_entries = list(
            PartyLedgerEntry.objects
            .select_for_update()
            .filter(
                payment=payment,
                entry_type=PartyLedgerEntry.EntryType.PAYMENT,
            ).order_by("id")
        )

        if not payment_entries:
            raise ValueError(
                f"سند حسابداری پرداخت شماره {payment.id} پیدا نشد."
            )

        for entry in payment_entries:
            if not PartyLedgerEntry.objects.filter(
                reversal_of=entry
            ).exists():
                raise ValueError(
                    "این فاکتور پرداخت برگشت‌نخورده دارد. "
                    "ابتدا تمام پرداخت‌های مرتبط را برگشت بزنید."
                )

    items = list(
        invoice.items.select_related("product").order_by("id")
    )

    if not items or any(not item.product_id for item in items):
        raise ValueError(
            "اطلاعات محصولات فاکتور کامل نیست و امکان ابطال وجود ندارد."
        )

    products = _lock_invoice_products(invoice, items)

    quantities = aggregate_item_quantities(items)
    weights = aggregate_item_weights(items)

    if invoice.invoice_type == Invoice.InvoiceType.PURCHASE:
        for product_id, total_quantity in quantities.items():
            product = products[product_id]

            current_quantity, current_weight = get_product_stock(
                product,
                invoice.shop_id,
            )

            total_weight = weights[product_id]

            if current_quantity - total_quantity < 0:
                raise ValueError(
                    f"موجودی محصول «{product.name}» برای ابطال خرید کافی نیست."
                )

            if current_weight - total_weight < 0:
                raise ValueError(
                    f"وزن موجودی محصول «{product.name}» برای ابطال خرید کافی نیست."
                )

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
            reason=f"Reversal of {invoice.invoice_number}: {reason}",
            party=invoice.party,
            source_type="INVOICE_REVERSAL",
            source_id=invoice.id,
            created_by=user,
        )

    reverse_invoice_ledger_entries(invoice)

    invoice.status = Invoice.Status.REVERSED
    invoice.reversed_at = timezone.now()
    invoice.notes = (
        f"{invoice.notes}\nعلت ابطال: {reason}".strip()
    )

    invoice.save(update_fields=[
        "status",
        "reversed_at",
        "notes",
        "updated_at",
    ])

    return invoice


def get_invoice_settlement(invoice):
    zero_money = Decimal("0.00")
    zero_weight = Decimal("0.000")

    entries = (
        PartyLedgerEntry.objects
        .filter(
            payment__invoice=invoice,
            entry_type=PartyLedgerEntry.EntryType.PAYMENT,
            reversal_entry__isnull=True,
        )
        .values(
            "direction",
            "method",
            "gold_purity",
            "amount_money",
            "gold_weight_grams",
        )
    )

    received_money = zero_money
    paid_money = zero_money

    received_gold = defaultdict(lambda: zero_weight)
    paid_gold = defaultdict(lambda: zero_weight)

    for entry in entries:
        if entry["method"] == Payment.Method.MONEY:
            amount = entry["amount_money"] or zero_money

            if entry["direction"] == Payment.Direction.RECEIVED:
                received_money += amount
            elif entry["direction"] == Payment.Direction.PAID:
                paid_money += amount

        elif entry["method"] == Payment.Method.GOLD:
            purity = entry["gold_purity"]
            weight = entry["gold_weight_grams"] or zero_weight

            if entry["direction"] == Payment.Direction.RECEIVED:
                received_gold[purity] += weight
            elif entry["direction"] == Payment.Direction.PAID:
                paid_gold[purity] += weight

    if invoice.invoice_type == Invoice.InvoiceType.SALE:
        settled_money = received_money - paid_money
    else:
        settled_money = paid_money - received_money

    total_amount = Decimal(str(invoice.total_amount))

    remaining_money = max(
        total_amount - settled_money,
        zero_money,
    )

    overpaid_money = max(
        settled_money - total_amount,
        zero_money,
    )

    if settled_money <= zero_money:
        settlement_status = "UNPAID"
    elif settled_money < total_amount:
        settlement_status = "PARTIAL"
    else:
        settlement_status = "PAID"

    return {
        "currency": "TOMAN",
        "total_amount": total_amount,
        "received_money": received_money,
        "paid_money": paid_money,
        "settled_money": settled_money,
        "remaining_money": remaining_money,
        "overpaid_money": overpaid_money,
        "settlement_status": settlement_status,
        "gold": {
            "received": [
                {
                    "purity": purity,
                    "weight_grams": weight.quantize(THREE_PLACES),
                }
                for purity, weight in sorted(received_gold.items())
            ],
            "paid": [
                {
                    "purity": purity,
                    "weight_grams": weight.quantize(THREE_PLACES),
                }
                for purity, weight in sorted(paid_gold.items())
            ],
        },
    }
