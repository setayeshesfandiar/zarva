
from decimal import Decimal

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, skipUnlessDBFeature

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from apps.shops.models import Shop
from apps.goldrates.models import GoldRate
from apps.parties.models import Party
from apps.inventory.models import InventoryItem, InventoryMovement
from apps.invoices.models import Invoice, InvoiceItem
from apps.invoices.services import (
    calculate_line,
    finalize_invoice,
    reverse_invoice,
    get_invoice_settlement,
)
from apps.payments.models import Payment, PartyLedgerEntry
from apps.payments.services import create_payment, reverse_payment
from apps.closing.models import DailyClosing
from apps.invoices.serializers import InvoiceCreateSerializer


# =========================================================
# Calculation Tests
# =========================================================

class CalculateLineTests(SimpleTestCase):

    def test_sale_calculation(self):
        result = calculate_line(
            invoice_type=Invoice.InvoiceType.SALE,
            weight_grams='5.000',
            purity=750,
            rate_per_gram='8500000',
            rate_karat=18,
            wage_percent=10,
            profit_percent=7,
            tax_percent=3,
        )

        self.assertEqual(result['base_amount'], Decimal('42500000.00'))
        self.assertEqual(result['wage_amount'], Decimal('4250000.00'))
        self.assertEqual(result['profit_amount'], Decimal('3272500.00'))
        self.assertEqual(result['tax_amount'], Decimal('225675.00'))
        self.assertEqual(result['total_amount'], Decimal('50248175.00'))

    def test_purchase_has_no_wage_profit_or_tax(self):
        result = calculate_line(
            invoice_type=Invoice.InvoiceType.PURCHASE,
            weight_grams='5.000',
            purity=750,
            rate_per_gram='8500000',
            rate_karat=18,
            wage_percent=10,
            profit_percent=7,
            tax_percent=3,
        )

        self.assertEqual(result['base_amount'], Decimal('42500000.00'))
        self.assertEqual(result['wage_amount'], Decimal('0.00'))
        self.assertEqual(result['profit_amount'], Decimal('0.00'))
        self.assertEqual(result['tax_amount'], Decimal('0.00'))
        self.assertEqual(result['total_amount'], Decimal('42500000.00'))

    def test_sale_tax_is_calculated_on_wage_and_profit(self):
        result = calculate_line(
            invoice_type=Invoice.InvoiceType.SALE,
            weight_grams='5.000',
            purity=750,
            rate_per_gram='8500000',
            rate_karat=18,
            wage_percent=10,
            profit_percent=7,
            tax_percent=3,
        )

        expected_tax = (
            (result['wage_amount'] + result['profit_amount']) * Decimal('3') / Decimal('100')
        ).quantize(Decimal('0.01'))

        self.assertEqual(result['tax_amount'], expected_tax)

    def test_decimal_rounding(self):
        result = calculate_line(
            invoice_type=Invoice.InvoiceType.SALE,
            weight_grams='0.001',
            purity=750,
            rate_per_gram='1000',
            rate_karat=18,
            wage_percent=0,
            profit_percent=0,
            tax_percent=0,
        )

        self.assertEqual(result['base_amount'], Decimal('1.00'))
        self.assertEqual(result['total_amount'], Decimal('1.00'))


# =========================================================
# Shared Integration Test Setup
# =========================================================

class InvoiceTestBase(TestCase):

    def setUp(self):
        User = get_user_model()

        self.shop = Shop.objects.create(
            name='فروشگاه تست زروا',
            default_karat=18,
        )

        self.user = User.objects.create_user(
            username='invoice_test_user',
            password='test-password-123',
            full_name='کاربر تست',
            shop=self.shop,
            role='OWNER',
        )

        self.party = Party.objects.create(
            shop=self.shop,
            full_name='مشتری تست',
            roles=['CUSTOMER'],
        )

        self.product = InventoryItem.objects.create(
            shop=self.shop,
            name='انگشتر تست',
            category=InventoryItem.Category.NEW_GOLD,
            purity=750,
            weight_grams='5.000',
            quantity=1,
            ownership_type=InventoryItem.OwnershipType.SHOP_OWNED,
        )

    def create_invoice(
        self,
        invoice_type=Invoice.InvoiceType.SALE,
        opening_quantity=1,
        opening_weight='5.000',
        invoice_number='TEST-INVOICE-001',
    ):
        if (
            opening_quantity
            or Decimal(str(opening_weight)) != Decimal('0')
        ):
            InventoryMovement.objects.create(
                shop=self.shop,
                product=self.product,
                movement_type=InventoryMovement.MovementType.OPENING_BALANCE,
                quantity_change=opening_quantity,
                weight_change_grams=opening_weight,
                created_by=self.user,
            )

        is_sale = invoice_type == Invoice.InvoiceType.SALE

        invoice = Invoice.objects.create(
            shop=self.shop,
            invoice_number=invoice_number,
            invoice_type=invoice_type,
            party=self.party,
            created_by=self.user,
            subtotal='42500000.00',
            wage_total='4250000.00' if is_sale else '0.00',
            profit_total='3272500.00' if is_sale else '0.00',
            tax_total='225675.00' if is_sale else '0.00',
            total_amount='50248175.00' if is_sale else '42500000.00',
        )

        InvoiceItem.objects.create(
            invoice=invoice,
            product=self.product,
            quantity=1,
            weight_grams='5.000',
            purity=750,
            rate_per_gram='8500000.00',
            base_amount='42500000.00',
            wage_percent='10.00' if is_sale else '0.00',
            wage_amount='4250000.00' if is_sale else '0.00',
            profit_percent='7.00' if is_sale else '0.00',
            profit_amount='3272500.00' if is_sale else '0.00',
            tax_percent='3.00' if is_sale else '0.00',
            tax_amount='225675.00' if is_sale else '0.00',
            total_amount='50248175.00' if is_sale else '42500000.00',
        )

        return invoice

    def inventory_totals(self):
        movements = InventoryMovement.objects.filter(
            product=self.product
        )

        totals = movements.aggregate(
            quantity=Sum('quantity_change'),
            weight=Sum('weight_change_grams'),
        )

        return (
            totals['quantity'] or 0,
            totals['weight'] or Decimal('0.000'),
        )


# =========================================================
# Invoice Finalization Tests
# =========================================================

class InvoiceFinalizeIntegrationTests(InvoiceTestBase):

    def test_finalize_is_rejected_after_invoice_day_is_closed(self):
        invoice = self.create_invoice()
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=invoice.invoice_date,
            closed_by=self.user,
        )

        with self.assertRaises(ValueError):
            finalize_invoice(invoice.id, self.user)

        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.DRAFT)
        self.assertFalse(InventoryMovement.objects.filter(
            source_type='INVOICE', source_id=invoice.id
        ).exists())

    def test_finalize_sale_updates_inventory_and_money_ledger_only(self):
        invoice = self.create_invoice()

        finalized = finalize_invoice(invoice.id, self.user)

        self.assertEqual(finalized.status, Invoice.Status.FINALIZED)
        self.assertIsNotNone(finalized.finalized_at)

        total_quantity, total_weight = self.inventory_totals()

        self.assertEqual(total_quantity, 0)
        self.assertEqual(total_weight, Decimal('0.000'))

        sale_movement = InventoryMovement.objects.get(
            source_type='INVOICE',
            source_id=invoice.id,
        )

        self.assertEqual(sale_movement.quantity_change, -1)
        self.assertEqual(
            sale_movement.weight_change_grams,
            Decimal('-5.000'),
        )

        ledger = PartyLedgerEntry.objects.filter(invoice=invoice)

        self.assertEqual(ledger.count(), 1)

        money_entry = ledger.get(component_key='MONEY')

        self.assertEqual(
            money_entry.money_delta,
            Decimal('50248175.00'),
        )

        self.assertEqual(
            money_entry.gold_weight_delta,
            Decimal('0.000'),
        )

        self.assertFalse(
            ledger.exclude(component_key='MONEY').exists()
        )

    def test_finalize_purchase_creates_money_ledger_without_gold_debt(self):
        invoice = self.create_invoice(
            invoice_type=Invoice.InvoiceType.PURCHASE,
            opening_quantity=0,
            opening_weight='0.000',
        )

        finalized = finalize_invoice(invoice.id, self.user)

        self.assertEqual(finalized.status, Invoice.Status.FINALIZED)

        total_quantity, total_weight = self.inventory_totals()

        self.assertEqual(total_quantity, 1)
        self.assertEqual(total_weight, Decimal('5.000'))

        ledger = PartyLedgerEntry.objects.filter(invoice=invoice)

        self.assertEqual(ledger.count(), 1)

        money_entry = ledger.get(component_key='MONEY')

        self.assertEqual(
            money_entry.money_delta,
            Decimal('-42500000.00'),
        )

        self.assertEqual(
            money_entry.gold_weight_delta,
            Decimal('0.000'),
        )

        self.assertFalse(
            ledger.exclude(component_key='MONEY').exists()
        )

    def test_finalize_fails_when_stock_is_insufficient(self):
        invoice = self.create_invoice(
            opening_quantity=0,
            opening_weight='0.000',
        )

        with self.assertRaises(ValueError):
            finalize_invoice(invoice.id, self.user)

        invoice.refresh_from_db()

        self.assertEqual(invoice.status, Invoice.Status.DRAFT)

        self.assertFalse(
            InventoryMovement.objects.filter(
                source_type='INVOICE',
                source_id=invoice.id,
            ).exists()
        )

        self.assertFalse(
            PartyLedgerEntry.objects.filter(invoice=invoice).exists()
        )

    def test_finalize_fails_when_weight_is_insufficient(self):
        invoice = self.create_invoice(
            opening_quantity=1,
            opening_weight='4.000',
        )

        with self.assertRaises(ValueError):
            finalize_invoice(invoice.id, self.user)

        invoice.refresh_from_db()

        self.assertEqual(invoice.status, Invoice.Status.DRAFT)

        self.assertFalse(
            InventoryMovement.objects.filter(
                source_type='INVOICE',
                source_id=invoice.id,
            ).exists()
        )

    def test_finalize_fails_for_consigned_product(self):
        self.product.ownership_type = InventoryItem.OwnershipType.CONSIGNED
        self.product.owner_party = self.party
        self.product.save()

        invoice = self.create_invoice()

        with self.assertRaises(ValueError):
            finalize_invoice(invoice.id, self.user)

        invoice.refresh_from_db()

        self.assertEqual(invoice.status, Invoice.Status.DRAFT)

        self.assertFalse(
            InventoryMovement.objects.filter(
                source_type='INVOICE',
                source_id=invoice.id,
            ).exists()
        )

    def test_invoice_cannot_be_finalized_twice(self):
        invoice = self.create_invoice()

        finalize_invoice(invoice.id, self.user)

        movement_count_before = InventoryMovement.objects.filter(
            source_type='INVOICE',
            source_id=invoice.id,
        ).count()

        ledger_count_before = PartyLedgerEntry.objects.filter(
            invoice=invoice
        ).count()

        with self.assertRaises(ValueError):
            finalize_invoice(invoice.id, self.user)

        self.assertEqual(
            InventoryMovement.objects.filter(
                source_type='INVOICE',
                source_id=invoice.id,
            ).count(),
            movement_count_before,
        )

        self.assertEqual(
            PartyLedgerEntry.objects.filter(invoice=invoice).count(),
            ledger_count_before,
        )


# =========================================================
# Invoice Reversal Tests
# =========================================================

class InvoiceReverseIntegrationTests(InvoiceTestBase):

    def test_serializer_cannot_create_invoice_for_closed_day(self):
        closed_day = timezone.localdate() - timedelta(days=1)
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=closed_day,
            closed_by=self.user,
        )
        serializer = InvoiceCreateSerializer(
            context={'request': type('Request', (), {'user': self.user})()}
        )

        with self.assertRaises(Exception) as exc:
            serializer.create({
                'invoice_type': Invoice.InvoiceType.PURCHASE,
                'invoice_date': closed_day,
                'items': [],
            })

        self.assertIn('این روز بسته شده', str(exc.exception))
        self.assertFalse(Invoice.objects.filter(invoice_date=closed_day).exists())

    def test_reverse_is_rejected_after_day_is_closed(self):
        invoice = self.create_invoice()
        invoice.status = Invoice.Status.FINALIZED
        invoice.save(update_fields=['status'])
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=timezone.localdate(),
            closed_by=self.user,
        )

        with self.assertRaises(ValueError):
            reverse_invoice(invoice.id, self.user, 'ابطال آزمایشی')

        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.FINALIZED)
        self.assertFalse(InventoryMovement.objects.filter(
            source_type='INVOICE_REVERSAL', source_id=invoice.id
        ).exists())

    def test_reverse_is_rejected_when_original_invoice_day_is_closed(self):
        invoice = self.create_invoice()
        invoice.status = Invoice.Status.FINALIZED
        invoice.invoice_date = timezone.localdate() - timedelta(days=1)
        invoice.save(update_fields=['status', 'invoice_date'])
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=invoice.invoice_date,
            closed_by=self.user,
        )

        with self.assertRaises(ValueError):
            reverse_invoice(invoice.id, self.user, 'ابطال فاکتور روز بسته‌شده')

        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.FINALIZED)
        self.assertFalse(InventoryMovement.objects.filter(
            source_type='INVOICE_REVERSAL', source_id=invoice.id
        ).exists())

    def test_reverse_sale_restores_inventory_and_ledger(self):
        invoice = self.create_invoice()

        finalize_invoice(invoice.id, self.user)

        reversed_invoice = reverse_invoice(
            invoice.id,
            self.user,
            reason='تست برگشت فروش',
        )

        self.assertEqual(
            reversed_invoice.status,
            Invoice.Status.REVERSED,
        )

        self.assertIsNotNone(reversed_invoice.reversed_at)

        total_quantity, total_weight = self.inventory_totals()

        self.assertEqual(total_quantity, 1)
        self.assertEqual(total_weight, Decimal('5.000'))

        reversal_movement = InventoryMovement.objects.get(
            source_type='INVOICE_REVERSAL',
            source_id=invoice.id,
        )

        self.assertEqual(reversal_movement.quantity_change, 1)
        self.assertEqual(
            reversal_movement.weight_change_grams,
            Decimal('5.000'),
        )

        original_entries = PartyLedgerEntry.objects.filter(
            invoice=invoice,
            entry_type=PartyLedgerEntry.EntryType.INVOICE,
        )

        self.assertEqual(original_entries.count(), 1)

        for entry in original_entries:
            reversal = PartyLedgerEntry.objects.get(
                reversal_of=entry
            )

            self.assertEqual(
                reversal.entry_type,
                PartyLedgerEntry.EntryType.REVERSAL,
            )

            self.assertEqual(
                reversal.money_delta,
                -entry.money_delta,
            )

            self.assertEqual(
                reversal.gold_weight_delta,
                -entry.gold_weight_delta,
            )

    def test_reverse_sale_cannot_be_done_twice(self):
        invoice = self.create_invoice()

        finalize_invoice(invoice.id, self.user)

        reverse_invoice(
            invoice.id,
            self.user,
            reason='تست برگشت فروش',
        )

        movement_count = InventoryMovement.objects.filter(
            source_type='INVOICE_REVERSAL',
            source_id=invoice.id,
        ).count()

        with self.assertRaises(ValueError):
            reverse_invoice(
                invoice.id,
                self.user,
                reason='برگشت دوباره',
            )

        self.assertEqual(
            InventoryMovement.objects.filter(
                source_type='INVOICE_REVERSAL',
                source_id=invoice.id,
            ).count(),
            movement_count,
        )

    def test_reverse_purchase_removes_inventory(self):
        invoice = self.create_invoice(
            invoice_type=Invoice.InvoiceType.PURCHASE,
            opening_quantity=0,
            opening_weight='0.000',
        )

        finalize_invoice(invoice.id, self.user)

        total_quantity, total_weight = self.inventory_totals()

        self.assertEqual(total_quantity, 1)
        self.assertEqual(total_weight, Decimal('5.000'))

        reversed_invoice = reverse_invoice(
            invoice.id,
            self.user,
            reason='تست برگشت خرید',
        )

        self.assertEqual(
            reversed_invoice.status,
            Invoice.Status.REVERSED,
        )

        total_quantity, total_weight = self.inventory_totals()

        self.assertEqual(total_quantity, 0)
        self.assertEqual(total_weight, Decimal('0.000'))

    def test_reverse_purchase_fails_when_stock_was_consumed(self):
        invoice = self.create_invoice(
            invoice_type=Invoice.InvoiceType.PURCHASE,
            opening_quantity=0,
            opening_weight='0.000',
        )

        finalize_invoice(invoice.id, self.user)

        InventoryMovement.objects.create(
            shop=self.shop,
            product=self.product,
            movement_type=InventoryMovement.MovementType.SALE,
            quantity_change=-1,
            weight_change_grams='-5.000',
            created_by=self.user,
        )

        with self.assertRaises(ValueError):
            reverse_invoice(
                invoice.id,
                self.user,
                reason='تست عدم موجودی',
            )

        invoice.refresh_from_db()

        self.assertEqual(invoice.status, Invoice.Status.FINALIZED)


# =========================================================
# Invoice Settlement Integration Tests
# =========================================================

class InvoiceSettlementIntegrationTests(InvoiceTestBase):

    def create_linked_payment(
        self,
        invoice,
        direction=Payment.Direction.RECEIVED,
        method=Payment.Method.MONEY,
        amount_money=Decimal('1000000.00'),
        gold_weight_grams=None,
        gold_purity=None,
    ):
        payment, created = create_payment(
            user=self.user,
            validated_data={
                'party': self.party,
                'invoice': invoice,
                'direction': direction,
                'method': method,
                'amount_money': amount_money,
                'gold_weight_grams': gold_weight_grams,
                'gold_purity': gold_purity,
                'tracking_code': '',
                'notes': '',
                'idempotency_key': None,
            },
        )

        self.assertTrue(created)
        return payment

    def test_purchase_sale_payment_and_reversal_complete_lifecycle(self):
        purchase = self.create_invoice(
            invoice_type=Invoice.InvoiceType.PURCHASE,
            opening_quantity=0,
            opening_weight='0.000',
            invoice_number='LIFECYCLE-PURCHASE-001',
        )
        finalize_invoice(purchase.id, self.user)

        quantity_after_purchase, weight_after_purchase = self.inventory_totals()
        self.assertEqual(quantity_after_purchase, 1)
        self.assertEqual(weight_after_purchase, Decimal('5.000'))

        sale = self.create_invoice(
            invoice_type=Invoice.InvoiceType.SALE,
            opening_quantity=0,
            opening_weight='0.000',
            invoice_number='LIFECYCLE-SALE-001',
        )
        finalize_invoice(sale.id, self.user)

        quantity_after_sale, weight_after_sale = self.inventory_totals()
        self.assertEqual(quantity_after_sale, 0)
        self.assertEqual(weight_after_sale, Decimal('0.000'))

        payment = self.create_linked_payment(
            sale,
            amount_money=Decimal('50248175.00'),
        )
        self.assertEqual(
            get_invoice_settlement(sale)['settlement_status'],
            'PAID',
        )

        reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason='برگشت پرداخت در تست چرخه کامل',
        )
        self.assertEqual(
            get_invoice_settlement(sale)['settlement_status'],
            'UNPAID',
        )

        reversed_sale = reverse_invoice(
            sale.id,
            self.user,
            reason='ابطال فروش در تست چرخه کامل',
        )
        self.assertEqual(reversed_sale.status, Invoice.Status.REVERSED)

        final_quantity, final_weight = self.inventory_totals()
        self.assertEqual(final_quantity, 1)
        self.assertEqual(final_weight, Decimal('5.000'))

        self.assertEqual(
            PartyLedgerEntry.objects.filter(
                reversal_of__invoice=sale,
                reversal_of__entry_type=PartyLedgerEntry.EntryType.INVOICE,
                entry_type=PartyLedgerEntry.EntryType.REVERSAL,
            ).count(),
            1,
        )
        self.assertEqual(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=payment,
                reversal_of__entry_type=PartyLedgerEntry.EntryType.PAYMENT,
                entry_type=PartyLedgerEntry.EntryType.REVERSAL,
            ).count(),
            1,
        )

    def test_partial_money_payment_updates_settlement(self):
        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        self.create_linked_payment(
            invoice,
            amount_money=Decimal('4000000.00'),
        )

        settlement = get_invoice_settlement(invoice)

        self.assertEqual(
            settlement['received_money'],
            Decimal('4000000.00'),
        )

        self.assertEqual(
            settlement['settled_money'],
            Decimal('4000000.00'),
        )

        self.assertEqual(
            settlement['remaining_money'],
            Decimal('46248175.00'),
        )

        self.assertEqual(
            settlement['settlement_status'],
            'PARTIAL',
        )

    def test_full_money_payment_marks_invoice_as_paid(self):
        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        self.create_linked_payment(
            invoice,
            amount_money=Decimal('50248175.00'),
        )

        settlement = get_invoice_settlement(invoice)

        self.assertEqual(
            settlement['settled_money'],
            Decimal('50248175.00'),
        )

        self.assertEqual(
            settlement['remaining_money'],
            Decimal('0.00'),
        )

        self.assertEqual(
            settlement['settlement_status'],
            'PAID',
        )

    def test_reversed_payment_is_excluded_from_settlement(self):
        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        payment = self.create_linked_payment(
            invoice,
            amount_money=Decimal('4000000.00'),
        )

        settlement_before = get_invoice_settlement(invoice)

        self.assertEqual(
            settlement_before['settlement_status'],
            'PARTIAL',
        )

        reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason='تست برگشت پرداخت',
        )

        settlement_after = get_invoice_settlement(invoice)

        self.assertEqual(
            settlement_after['received_money'],
            Decimal('0.00'),
        )

        self.assertEqual(
            settlement_after['settled_money'],
            Decimal('0.00'),
        )

        self.assertEqual(
            settlement_after['remaining_money'],
            Decimal('50248175.00'),
        )

        self.assertEqual(
            settlement_after['settlement_status'],
            'UNPAID',
        )

    def test_gold_payment_does_not_change_money_settlement(self):
        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        self.create_linked_payment(
            invoice,
            method=Payment.Method.GOLD,
            amount_money=None,
            gold_weight_grams=Decimal('2.000'),
            gold_purity=750,
        )

        settlement = get_invoice_settlement(invoice)

        self.assertEqual(
            settlement['settled_money'],
            Decimal('0.00'),
        )

        self.assertEqual(
            settlement['remaining_money'],
            Decimal('50248175.00'),
        )

        self.assertEqual(
            settlement['settlement_status'],
            'UNPAID',
        )

        self.assertEqual(
            settlement['gold']['received'],
            [
                {
                    'purity': 750,
                    'weight_grams': Decimal('2.000'),
                }
            ],
        )

        self.assertEqual(
            settlement['gold']['paid'],
            [],
        )

    def test_invoice_cannot_be_reversed_before_linked_payment(self):
        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        payment = self.create_linked_payment(
            invoice,
            amount_money=Decimal('4000000.00'),
        )

        with self.assertRaises(ValueError):
            reverse_invoice(
                invoice.id,
                self.user,
                reason='تست جلوگیری از ابطال',
            )

        invoice.refresh_from_db()

        self.assertEqual(
            invoice.status,
            Invoice.Status.FINALIZED,
        )

        reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason='برگشت پرداخت برای ابطال فاکتور',
        )

        reversed_invoice = reverse_invoice(
            invoice.id,
            self.user,
            reason='ابطال پس از برگشت پرداخت',
        )

        self.assertEqual(
            reversed_invoice.status,
            Invoice.Status.REVERSED,
        )

    
    def test_payment_without_invoice_does_not_change_invoice_settlement(self):
        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        settlement_before = get_invoice_settlement(invoice)

        payment, created = create_payment(
            user=self.user,
            validated_data={
                'party': self.party,
                'invoice': None,
                'direction': Payment.Direction.RECEIVED,
                'method': Payment.Method.MONEY,
                'amount_money': Decimal('10000000.00'),
                'gold_weight_grams': None,
                'gold_purity': None,
                'tracking_code': '',
                'notes': 'پرداخت بدون فاکتور',
                'idempotency_key': None,
            },
        )

        self.assertTrue(created)
        self.assertIsNone(payment.invoice_id)

        settlement_after = get_invoice_settlement(invoice)

        self.assertEqual(
            settlement_after['settled_money'],
            settlement_before['settled_money'],
        )
        self.assertEqual(
            settlement_after['remaining_money'],
            settlement_before['remaining_money'],
        )
        self.assertEqual(
            settlement_after['settlement_status'],
            settlement_before['settlement_status'],
        )

        self.assertTrue(
            PartyLedgerEntry.objects.filter(
                payment=payment,
                entry_type=PartyLedgerEntry.EntryType.PAYMENT,
            ).exists()
        )

# =========================================================
# Multi-Shop API Isolation Tests
# =========================================================

class InvoiceAPICrossShopIsolationTests(InvoiceTestBase):

    def setUp(self):
        super().setUp()

        User = get_user_model()

        self.other_shop = Shop.objects.create(
            name='فروشگاه دوم تست',
            default_karat=18,
        )

        self.other_user = User.objects.create_user(
            username='invoice_other_shop_user',
            password='test-password-456',
            full_name='کاربر فروشگاه دوم',
            shop=self.other_shop,
            role='OWNER',
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.other_user)

        self.invoice = self.create_invoice()

        self.invoice_url = (
            f'/api/v1/invoices/{self.invoice.id}/'
        )

    def test_other_shop_cannot_view_invoice(self):
        response = self.client.get(self.invoice_url)

        self.assertEqual(response.status_code, 404)

    def test_other_shop_cannot_finalize_invoice(self):
        response = self.client.post(
            f'{self.invoice_url}finalize/'
        )

        self.assertEqual(response.status_code, 404)

        self.invoice.refresh_from_db()

        self.assertEqual(
            self.invoice.status,
            Invoice.Status.DRAFT,
        )

        self.assertFalse(
            InventoryMovement.objects.filter(
                source_id=self.invoice.id,
                source_type='INVOICE',
            ).exists()
        )

    def test_other_shop_cannot_reverse_invoice(self):
        finalize_invoice(self.invoice.id, self.user)

        response = self.client.post(
            f'{self.invoice_url}reverse/',
            {'reason': 'تست دسترسی بین فروشگاه‌ها'},
            format='json',
        )

        self.assertEqual(response.status_code, 404)

        self.invoice.refresh_from_db()

        self.assertEqual(
            self.invoice.status,
            Invoice.Status.FINALIZED,
        )

    def test_other_shop_cannot_return_invoice(self):
        finalize_invoice(self.invoice.id, self.user)
        movement_count = InventoryMovement.objects.filter(
            source_id=self.invoice.id,
            source_type='INVOICE_REVERSAL',
        ).count()

        response = self.client.post(
            f'{self.invoice_url}return/',
            {'reason': 'تلاش برای مرجوعی بین فروشگاه‌ها'},
            format='json',
        )

        self.assertEqual(response.status_code, 404)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.FINALIZED)
        self.assertEqual(
            InventoryMovement.objects.filter(
                source_id=self.invoice.id,
                source_type='INVOICE_REVERSAL',
            ).count(),
            movement_count,
        )

    def test_other_shop_cannot_correct_invoice(self):
        finalize_invoice(self.invoice.id, self.user)

        response = self.client.post(
            f'{self.invoice_url}correction/',
            {},
            format='json',
        )

        self.assertEqual(response.status_code, 404)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.FINALIZED)
        self.assertFalse(
            Invoice.objects.filter(corrects_invoice=self.invoice).exists()
        )


class InvoicePreviewAPITests(InvoiceTestBase):

    def setUp(self):
        super().setUp()
        self.shop.default_wage_percent = Decimal('10')
        self.shop.default_profit_percent = Decimal('7')
        self.shop.default_tax_percent = Decimal('10')
        self.shop.save()
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        GoldRate.objects.create(
            shop=self.shop,
            rate_per_gram=Decimal('8500000'),
            karat=18,
            created_by=self.user,
        )

    def test_invoice_preview_rejects_future_invoice_date(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'SALE',
                'invoice_date': '2099-01-01',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '5.000',
                }],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('invoice_date', response.data['error']['details'])

    def test_invoice_preview_rejects_weight_that_could_overflow_money_fields(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'SALE',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '100001.000',
                }],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('items', response.data['error']['details'])

    def test_purchase_product_stores_per_piece_weight(self):
        response = self.client.post(
            '/api/v1/invoices/',
            {
                'invoice_type': 'PURCHASE',
                'party_id': self.party.id,
                'items': [{
                    'item_name': 'قطعات خریداری‌شده',
                    'category': 'MELTED_GOLD',
                    'purity': 750,
                    'quantity': 2,
                    'weight_grams': '5.000',
                }],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        invoice = Invoice.objects.get(pk=response.data['data']['id'])
        finalize_invoice(invoice.id, self.user)
        item = InvoiceItem.objects.get(invoice=invoice)
        self.assertEqual(item.product.quantity, 2)
        self.assertEqual(item.product.weight_grams, Decimal('2.500'))

    def test_sale_preview_uses_shop_formula_without_writing(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'SALE',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '5.000',
                }],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            response.data['data']['totals']['total_amount'],
            '50774750.00',
        )
        self.assertEqual(Invoice.objects.count(), 0)
        self.assertEqual(InventoryMovement.objects.count(), 0)

    def test_purchase_preview_has_no_wage_profit_or_tax(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'PURCHASE',
                'party_id': self.party.id,
                'items': [{
                    'item_name': 'طلای خریداری‌شده',
                    'category': 'MELTED_GOLD',
                    'purity': 750,
                    'quantity': 1,
                    'weight_grams': '5.000',
                }],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)
        totals = response.data['data']['totals']
        self.assertEqual(totals['wage_total'], '0.00')
        self.assertEqual(totals['profit_total'], '0.00')
        self.assertEqual(totals['tax_total'], '0.00')
        self.assertEqual(totals['total_amount'], '42500000.00')

    def test_purchase_custom_price_is_persisted_in_invoice_snapshot(self):
        response = self.client.post(
            '/api/v1/invoices/',
            {
                'invoice_type': 'PURCHASE',
                'party_id': self.party.id,
                'items': [{
                    'item_name': 'طلای خرید توافقی',
                    'category': 'MELTED_GOLD',
                    'purity': 750,
                    'quantity': 1,
                    'weight_grams': '5.000',
                    'purchase_price_per_gram': '8000000.00',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.data)
        item = response.data['data']['items'][0]
        self.assertEqual(item['purchase_price_per_gram'], '8000000.00')
        self.assertEqual(item['base_amount'], '40000000.00')
        self.assertEqual(item['total_amount'], '40000000.00')

        invoice = Invoice.objects.get(id=response.data['data']['id'])
        stored_item = invoice.items.get()
        self.assertEqual(
            stored_item.calculation_snapshot['purchase_price_per_gram'],
            '8000000.00',
        )

    def test_preview_requires_gold_rate(self):
        GoldRate.objects.all().delete()
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'SALE',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '1.000',
                }],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['error']['code'], 'GOLD_RATE_NOT_FOUND')

    def test_sale_preview_uses_per_item_wage_override(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'SALE',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '5.000',
                    'wage_percent': '7.00',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        item = response.data['data']['items'][0]
        self.assertEqual(item['wage_percent'], '7.00')
        self.assertEqual(item['wage_amount'], '2975000.00')
        self.assertEqual(response.data['data']['totals']['total_amount'], '49274075.00')

    def test_create_sale_persists_per_item_wage_override(self):
        response = self.client.post(
            '/api/v1/invoices/',
            {
                'invoice_type': 'SALE',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '5.000',
                    'wage_percent': '7.00',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.data)
        item = InvoiceItem.objects.get(invoice_id=response.data['data']['id'])
        self.assertEqual(item.wage_percent, Decimal('7.00'))
        self.assertEqual(item.wage_amount, Decimal('2975000.00'))

    def test_purchase_preview_uses_manual_price_per_gram(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'PURCHASE',
                'party_id': self.party.id,
                'items': [{
                    'item_name': 'طلای خریداری‌شده',
                    'category': 'MELTED_GOLD',
                    'purity': 750,
                    'quantity': 1,
                    'weight_grams': '5.000',
                    'purchase_price_per_gram': '8000000.00',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        item = response.data['data']['items'][0]
        self.assertEqual(item['purchase_price_per_gram'], '8000000.00')
        self.assertEqual(item['base_amount'], '40000000.00')
        self.assertEqual(response.data['data']['totals']['total_amount'], '40000000.00')

    def test_create_purchase_persists_manual_price_per_gram(self):
        response = self.client.post(
            '/api/v1/invoices/',
            {
                'invoice_type': 'PURCHASE',
                'party_id': self.party.id,
                'items': [{
                    'item_name': 'طلای خریداری‌شده',
                    'category': 'MELTED_GOLD',
                    'purity': 750,
                    'quantity': 1,
                    'weight_grams': '5.000',
                    'purchase_price_per_gram': '8000000.00',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.data)
        item = InvoiceItem.objects.get(invoice_id=response.data['data']['id'])
        self.assertEqual(item.base_amount, Decimal('40000000.00'))
        self.assertEqual(item.total_amount, Decimal('40000000.00'))
        self.assertEqual(
            item.calculation_snapshot['purchase_price_per_gram'],
            '8000000.00',
        )

    def test_sale_rejects_manual_purchase_price(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'SALE',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '5.000',
                    'purchase_price_per_gram': '8000000.00',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            'purchase_price_per_gram',
            response.data['error']['details']['items'][0],
        )

    def test_purchase_rejects_wage_percent_input(self):
        response = self.client.post(
            '/api/v1/invoices/preview/',
            {
                'invoice_type': 'PURCHASE',
                'party_id': self.party.id,
                'items': [{
                    'item_name': 'طلای خریداری‌شده',
                    'category': 'MELTED_GOLD',
                    'purity': 750,
                    'quantity': 1,
                    'weight_grams': '5.000',
                    'wage_percent': '7.00',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('wage_percent', response.data['error']['details']['items'][0])


    def test_staff_can_create_and_finalize_invoice_for_own_shop(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])

        InventoryMovement.objects.create(
            shop=self.shop,
            product=self.product,
            movement_type=InventoryMovement.MovementType.OPENING_BALANCE,
            quantity_change=1,
            weight_change_grams='5.000',
            created_by=self.user,
        )

        response = self.client.post(
            '/api/v1/invoices/',
            {
                'invoice_type': 'SALE',
                'party_id': self.party.id,
                'items': [{
                    'product_id': self.product.id,
                    'quantity': 1,
                    'weight_grams': '5.000',
                }],
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.data)
        invoice_id = response.data['data']['id']

        finalize_response = self.client.post(
            f'/api/v1/invoices/{invoice_id}/finalize/',
            {},
            format='json',
        )

        self.assertEqual(finalize_response.status_code, 200, finalize_response.data)
        invoice = Invoice.objects.get(pk=invoice_id, shop=self.shop)
        self.assertEqual(invoice.status, Invoice.Status.FINALIZED)
        self.assertEqual(invoice.created_by_id, self.user.id)

    def test_staff_cannot_reverse_finalized_invoice(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])

        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        response = self.client.post(
            f'/api/v1/invoices/{invoice.id}/reverse/',
            {'reason': 'ابطال فاکتور توسط کارمند'},
            format='json',
        )

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')

        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.FINALIZED)
        self.assertFalse(InventoryMovement.objects.filter(shop=self.shop, source_type='INVOICE_REVERSAL', source_id=invoice.id).exists())

    def test_staff_cannot_return_finalized_invoice(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])

        invoice = self.create_invoice()
        finalize_invoice(invoice.id, self.user)

        response = self.client.post(
            f'/api/v1/invoices/{invoice.id}/return/',
            {'reason': 'مرجوعی توسط کارمند'},
            format='json',
        )

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')

        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.FINALIZED)
        self.assertFalse(InventoryMovement.objects.filter(shop=self.shop, source_type='INVOICE_REVERSAL', source_id=invoice.id).exists())

    def test_staff_cannot_correct_finalized_invoice(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])

        original = self.create_invoice()
        finalize_invoice(original.id, self.user)

        response = self.client.post(
            f'/api/v1/invoices/{original.id}/correction/',
            {
                'reason': 'اصلاح فاکتور توسط کارمند',
                'replacement': {
                    'invoice_type': 'SALE',
                    'party_id': self.party.id,
                    'items': [{
                        'product_id': self.product.id,
                        'quantity': 1,
                        'weight_grams': '5.000',
                    }],
                },
            },
            format='json',
        )

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')

        original.refresh_from_db()
        self.assertEqual(original.status, Invoice.Status.FINALIZED)
        self.assertFalse(Invoice.objects.filter(corrects_invoice=original).exists())



@skipUnlessDBFeature('has_select_for_update')
class ConcurrentInvoiceFinalizationTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        User = get_user_model()
        self.shop = Shop.objects.create(
            name='فروشگاه نهایی‌سازی هم‌زمان',
            default_karat=18,
        )
        self.user = User.objects.create_user(
            username='concurrent_invoice_owner',
            password='TestPassword123!',
            full_name='مالک تست',
            shop=self.shop,
            role='OWNER',
        )
        self.party = Party.objects.create(
            shop=self.shop,
            full_name='مشتری تست',
            roles=['CUSTOMER'],
        )
        self.product = InventoryItem.objects.create(
            shop=self.shop,
            name='انگشتر موجودی‌دار',
            category=InventoryItem.Category.NEW_GOLD,
            purity=750,
            weight_grams='5.000',
            quantity=1,
            ownership_type=InventoryItem.OwnershipType.SHOP_OWNED,
        )
        InventoryMovement.objects.create(
            shop=self.shop,
            product=self.product,
            movement_type=InventoryMovement.MovementType.OPENING_BALANCE,
            quantity_change=1,
            weight_change_grams='5.000',
            created_by=self.user,
        )
        self.invoice = Invoice.objects.create(
            shop=self.shop,
            invoice_number='CONCURRENT-FINALIZE-001',
            invoice_type=Invoice.InvoiceType.SALE,
            party=self.party,
            created_by=self.user,
            subtotal='42500000.00',
            wage_total='4250000.00',
            profit_total='3272500.00',
            tax_total='225675.00',
            total_amount='50248175.00',
        )
        InvoiceItem.objects.create(
            invoice=self.invoice,
            product=self.product,
            quantity=1,
            weight_grams='5.000',
            purity=750,
            rate_per_gram='8500000.00',
            base_amount='42500000.00',
            wage_percent='10.00',
            wage_amount='4250000.00',
            profit_percent='7.00',
            profit_amount='3272500.00',
            tax_percent='3.00',
            tax_amount='225675.00',
            total_amount='50248175.00',
        )

    def _finalize(self, barrier):
        close_old_connections()
        try:
            user = get_user_model().objects.get(pk=self.user.pk)
            barrier.wait(timeout=10)
            try:
                finalize_invoice(self.invoice.pk, user)
                return 'success'
            except ValueError:
                return 'conflict'
        finally:
            connection.close()

    def test_concurrent_finalize_has_exactly_one_accounting_effect(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self._finalize, barrier)
                for _ in range(2)
            ]
            results = sorted(future.result(timeout=30) for future in futures)

        self.assertEqual(results, ['conflict', 'success'])
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.FINALIZED)
        self.assertEqual(
            InventoryMovement.objects.filter(
                source_type='INVOICE',
                source_id=self.invoice.pk,
            ).count(),
            1,
        )
        self.assertEqual(
            PartyLedgerEntry.objects.filter(invoice=self.invoice).count(),
            1,
        )
