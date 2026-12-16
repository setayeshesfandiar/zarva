from decimal import Decimal

from django.test import SimpleTestCase

from apps.invoices.models import Invoice
from apps.invoices.services import calculate_line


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
        self.assertEqual(result['profit_amount'], Decimal('2975000.00'))
        self.assertEqual(result['tax_amount'], Decimal('127500.00'))
        self.assertEqual(result['total_amount'], Decimal('49852500.00'))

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

    def test_sale_tax_is_calculated_on_wage_only(self):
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
            result['wage_amount'] * Decimal('3') / Decimal('100')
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

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase

from apps.shops.models import Shop
from apps.parties.models import Party
from apps.inventory.models import InventoryItem, InventoryMovement
from apps.invoices.models import Invoice, InvoiceItem
from apps.invoices.services import finalize_invoice
from apps.payments.models import PartyLedgerEntry


class InvoiceFinalizeIntegrationTests(TestCase):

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
            weight_grams= '5.000',
            quantity=1,
            ownership_type=InventoryItem.OwnershipType.SHOP_OWNED,
        )

    def create_invoice(self, opening_quantity=1):
        if opening_quantity:
            InventoryMovement.objects.create(
                shop=self.shop,
                product=self.product,
                movement_type=InventoryMovement.MovementType.OPENING_BALANCE,
                quantity_change=opening_quantity,
                weight_change_grams='5.000',
                created_by=self.user,
            )

        invoice = Invoice.objects.create(
            shop=self.shop,
            invoice_number='TEST-INVOICE-001',
            invoice_type=Invoice.InvoiceType.SALE,
            party=self.party,
            created_by=self.user,
            subtotal='42500000.00',
            wage_total='4250000.00',
            profit_total='2975000.00',
            tax_total='127500.00',
            total_amount='49852500.00',
        )

        InvoiceItem.objects.create(
            invoice=invoice,
            product=self.product,
            quantity=1,
            weight_grams='5.000',
            purity=750,
            rate_per_gram='8500000.00',
            base_amount='42500000.00',
            wage_percent='10.00',
            wage_amount='4250000.00',
            profit_percent='7.00',
            profit_amount='2975000.00',
            tax_percent='3.00',
            tax_amount='127500.00',
            total_amount='49852500.00',
        )

        return invoice

    def test_finalize_sale_updates_inventory_and_ledger(self):
        invoice = self.create_invoice()

        finalized = finalize_invoice(invoice.id, self.user)

        self.assertEqual(finalized.status, Invoice.Status.FINALIZED)
        self.assertIsNotNone(finalized.finalized_at)

        movements = InventoryMovement.objects.filter(
            product=self.product
        )

        total_quantity = movements.aggregate(
            total=Sum('quantity_change')
        )['total']

        total_weight = movements.aggregate(
            total=Sum('weight_change_grams')
        )['total']

        self.assertEqual(total_quantity, 0)
        self.assertEqual(total_weight, 0)

        sale_movement = movements.get(
            source_type='INVOICE',
            source_id=invoice.id,
        )

        self.assertEqual(sale_movement.quantity_change, -1)
        self.assertEqual(sale_movement.weight_change_grams, -5)

        ledger = PartyLedgerEntry.objects.filter(invoice=invoice)

        self.assertEqual(ledger.count(), 2)

        money_entry = ledger.get(component_key='MONEY')
        gold_entry = ledger.get(component_key='GOLD_750')

        self.assertEqual(money_entry.money_delta, 49852500)
        self.assertEqual(gold_entry.gold_weight_delta, 5)

    def test_finalize_fails_when_stock_is_insufficient(self):
        invoice = self.create_invoice(opening_quantity=0)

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
