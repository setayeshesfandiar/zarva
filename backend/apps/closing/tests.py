
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.shops.models import Shop
from .models import DailyClosing


class ClosingAndReportsAPITests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='فروشگاه بستن روز')
        self.user = User.objects.create_user(
            username='closing_api_test', password='TestPass123!',
            full_name='مالک', shop=self.shop,
        )
        self.client.force_authenticate(user=self.user)

    def test_close_day_and_prevent_duplicate_close(self):
        first = self.client.post('/api/v1/day-closing/', {}, format='json')
        second = self.client.post('/api/v1/day-closing/', {}, format='json')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(DailyClosing.objects.filter(shop=self.shop).count(), 1)

    def test_reopen_day(self):
        self.client.post('/api/v1/day-closing/', {}, format='json')
        response = self.client.post('/api/v1/day-closing/reopen/', {'reason': 'اصلاح فاکتور'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        closing = DailyClosing.objects.get(shop=self.shop)
        self.assertEqual(closing.reopen_reason, 'اصلاح فاکتور')
        status_response = self.client.get('/api/v1/day-closing/')
        self.assertEqual(status_response.data['data']['closing']['reopen_reason'], 'اصلاح فاکتور')

    def test_reopen_locks_shop_before_daily_closing(self):
        self.client.post('/api/v1/day-closing/', {}, format='json')

        with CaptureQueriesContext(connection) as captured:
            response = self.client.post(
                '/api/v1/day-closing/reopen/',
                {'reason': 'بررسی ترتیب قفل‌ها'},
                format='json',
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # PostgreSQL is the production database and is the only backend where
        # SELECT FOR UPDATE is observable in generated SQL.
        if connection.vendor == 'postgresql':
            statements = [
                query['sql'].upper()
                for query in captured.captured_queries
            ]
            shop_lock = next(
                index for index, sql in enumerate(statements)
                if 'FROM "SHOPS_SHOP"' in sql and 'FOR UPDATE' in sql
            )
            closing_lock = next(
                index for index, sql in enumerate(statements)
                if 'FROM "CLOSING_DAILYCLOSING"' in sql and 'FOR UPDATE' in sql
            )
            self.assertLess(shop_lock, closing_lock)

    def test_reopen_day_requires_reason(self):
        self.client.post('/api/v1/day-closing/', {}, format='json')
        response = self.client.post('/api/v1/day-closing/reopen/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(DailyClosing.objects.get(shop=self.shop).is_closed)

    def test_non_owner_cannot_close_or_reopen_day(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])
        close_response = self.client.post('/api/v1/day-closing/', {}, format='json')
        reopen_response = self.client.post('/api/v1/day-closing/reopen/', {}, format='json')
        self.assertEqual(close_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(reopen_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(DailyClosing.objects.filter(shop=self.shop).exists())

    def test_reports_endpoint(self):
        response = self.client.get('/api/v1/reports/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('sales', response.data['data'])
        self.assertIn('payments', response.data['data'])
        self.assertIn('inventory_movements', response.data['data'])
        self.assertIn('weight_delta_grams', response.data['data']['inventory_movements'])
        self.assertIn('closed_dates', response.data['data'])

    def test_daily_preview_and_reports_use_same_finalized_invoice_totals(self):
        from apps.invoices.models import Invoice

        today = timezone.localdate()
        Invoice.objects.create(
            shop=self.shop,
            invoice_number='REPORT-SALE-FINAL',
            invoice_type=Invoice.InvoiceType.SALE,
            invoice_date=today,
            status=Invoice.Status.FINALIZED,
            total_amount='125000.00',
            created_by=self.user,
        )
        Invoice.objects.create(
            shop=self.shop,
            invoice_number='REPORT-PURCHASE-FINAL',
            invoice_type=Invoice.InvoiceType.PURCHASE,
            invoice_date=today,
            status=Invoice.Status.FINALIZED,
            total_amount='40000.00',
            created_by=self.user,
        )
        Invoice.objects.create(
            shop=self.shop,
            invoice_number='REPORT-SALE-REVERSED',
            invoice_type=Invoice.InvoiceType.SALE,
            invoice_date=today,
            status=Invoice.Status.REVERSED,
            total_amount='900000.00',
            created_by=self.user,
        )

        report = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )
        closing_status = self.client.get('/api/v1/day-closing/')

        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(closing_status.status_code, status.HTTP_200_OK)
        preview = closing_status.data['data']['preview']
        self.assertEqual(report.data['data']['sales']['count'], preview['invoices']['sales_count'])
        self.assertEqual(report.data['data']['sales']['total'], preview['invoices']['sales_total'])
        self.assertEqual(report.data['data']['purchases']['count'], preview['invoices']['purchase_count'])
        self.assertEqual(report.data['data']['purchases']['total'], preview['invoices']['purchase_total'])
        self.assertEqual(report.data['data']['sales']['count'], 1)
        self.assertEqual(report.data['data']['purchases']['count'], 1)
        self.assertEqual(report.data['data']['sales']['total'], '125000.00')
        self.assertEqual(report.data['data']['purchases']['total'], '40000.00')

    def test_reports_only_list_closings_that_remain_closed(self):
        today = timezone.localdate()
        closing = DailyClosing.objects.create(
            shop=self.shop,
            closing_date=today,
            summary={},
            closed_by=self.user,
        )

        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['closed_dates'], [today.isoformat()])

        closing.reopened_at = timezone.now()
        closing.save(update_fields=['reopened_at'])
        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['closed_dates'], [])

    def test_daily_closing_status_does_not_expose_another_shop(self):
        other_shop = Shop.objects.create(name='فروشگاه دیگر')
        other_owner = User.objects.create_user(
            username='other_closing_owner',
            password='TestPass123!',
            full_name='مالک دوم',
            shop=other_shop,
        )
        DailyClosing.objects.create(
            shop=other_shop,
            closing_date=timezone.localdate(),
            summary={'secret': 'other shop data'},
            closed_by=other_owner,
        )

        response = self.client.get('/api/v1/day-closing/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['data']['is_closed'])
        self.assertIsNone(response.data['data']['closing'])

    def test_reports_do_not_expose_another_shop_closed_dates(self):
        other_shop = Shop.objects.create(name='فروشگاه گزارش دیگر')
        other_owner = User.objects.create_user(
            username='other_reports_owner',
            password='TestPass123!',
            full_name='مالک گزارش دوم',
            shop=other_shop,
        )
        today = timezone.localdate()
        DailyClosing.objects.create(
            shop=other_shop,
            closing_date=today,
            summary={'secret': 'other shop data'},
            closed_by=other_owner,
        )

        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['closed_dates'], [])

    def test_reports_aggregate_totals_are_isolated_by_shop(self):
        from apps.invoices.models import Invoice
        from apps.inventory.models import InventoryItem, InventoryMovement
        from apps.parties.models import Party
        from apps.payments.models import Payment

        other_shop = Shop.objects.create(name='فروشگاه دوم برای گزارش تجمیعی')
        other_owner = User.objects.create_user(
            username='other_aggregate_owner',
            password='TestPass123!',
            full_name='مالک دوم',
            shop=other_shop,
        )
        today = timezone.localdate()

        Invoice.objects.create(
            shop=self.shop,
            invoice_number='OWN-SALE-001',
            invoice_type='SALE',
            invoice_date=today,
            status='FINALIZED',
            total_amount='100.00',
            created_by=self.user,
        )
        Invoice.objects.create(
            shop=other_shop,
            invoice_number='OTHER-SALE-001',
            invoice_type='SALE',
            invoice_date=today,
            status='FINALIZED',
            total_amount='900.00',
            created_by=other_owner,
        )

        own_party = Party.objects.create(
            shop=self.shop,
            full_name='مشتری خودی',
            roles=['CUSTOMER'],
        )
        other_party = Party.objects.create(
            shop=other_shop,
            full_name='مشتری فروشگاه دوم',
            roles=['CUSTOMER'],
        )
        from apps.payments.models import PartyLedgerEntry

        own_payment = Payment.objects.create(
            shop=self.shop,
            party=own_party,
            direction='RECEIVED',
            method='MONEY',
            amount_money='50.00',
            created_by=self.user,
        )
        PartyLedgerEntry.objects.create(
            shop=self.shop,
            party=own_party,
            payment=own_payment,
            entry_type=PartyLedgerEntry.EntryType.PAYMENT,
            component_key='MONEY',
            direction='RECEIVED',
            method='MONEY',
            amount_money='50.00',
            money_delta='-50.00',
        )
        other_payment = Payment.objects.create(
            shop=other_shop,
            party=other_party,
            direction='RECEIVED',
            method='MONEY',
            amount_money='500.00',
            created_by=other_owner,
        )
        PartyLedgerEntry.objects.create(
            shop=other_shop,
            party=other_party,
            payment=other_payment,
            entry_type=PartyLedgerEntry.EntryType.PAYMENT,
            component_key='MONEY',
            direction='RECEIVED',
            method='MONEY',
            amount_money='500.00',
            money_delta='-500.00',
        )

        own_product = InventoryItem.objects.create(
            shop=self.shop,
            name='محصول خودی',
            purity=750,
            weight_grams='1.250',
        )
        other_product = InventoryItem.objects.create(
            shop=other_shop,
            name='محصول فروشگاه دوم',
            purity=750,
            weight_grams='9.000',
        )
        InventoryMovement.objects.create(
            shop=self.shop,
            product=own_product,
            movement_type='ADJUSTMENT',
            quantity_change=2,
            weight_change_grams='1.250',
            created_by=self.user,
        )
        InventoryMovement.objects.create(
            shop=other_shop,
            product=other_product,
            movement_type='ADJUSTMENT',
            quantity_change=9,
            weight_change_grams='9.000',
            created_by=other_owner,
        )

        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(data['sales'], {'count': 1, 'total': '100.00'})
        self.assertEqual(data['payments']['count'], 1)
        self.assertEqual(data['payments']['money_received'], '50.00')
        self.assertEqual(data['inventory_movements']['count'], 1)
        self.assertEqual(data['inventory_movements']['quantity_delta'], 2)
        self.assertEqual(data['inventory_movements']['weight_delta_grams'], '1.250')
        self.assertEqual(data['inventory']['active_products'], 1)
        self.assertEqual(
            sum(row['count'] for row in data['inventory']['by_category']),
            1,
        )


    def _create_received_payment_with_reversal(self, amount='50.00'):
        from apps.parties.models import Party
        from apps.payments.models import Payment, PartyLedgerEntry

        party = Party.objects.create(
            shop=self.shop,
            full_name='مشتری برگشت پرداخت',
            roles=['CUSTOMER'],
        )
        payment = Payment.objects.create(
            shop=self.shop,
            party=party,
            direction=Payment.Direction.RECEIVED,
            method=Payment.Method.MONEY,
            amount_money=amount,
            created_by=self.user,
        )
        original = PartyLedgerEntry.objects.create(
            shop=self.shop,
            party=party,
            payment=payment,
            entry_type=PartyLedgerEntry.EntryType.PAYMENT,
            component_key='MONEY',
            direction=Payment.Direction.RECEIVED,
            method=Payment.Method.MONEY,
            amount_money=amount,
            money_delta='-' + amount,
        )
        PartyLedgerEntry.objects.create(
            shop=self.shop,
            party=party,
            entry_type=PartyLedgerEntry.EntryType.REVERSAL,
            component_key='MONEY',
            direction=Payment.Direction.RECEIVED,
            method=Payment.Method.MONEY,
            amount_money=amount,
            money_delta=amount,
            reversal_of=original,
            description='برگشت آزمایشی پرداخت',
        )

    def test_reports_net_out_reversed_payments(self):
        today = timezone.localdate()
        self._create_received_payment_with_reversal()

        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['payments']['count'], 1)
        self.assertEqual(
            response.data['data']['payments']['money_received'],
            '0.00',
        )

    def test_daily_closing_summary_net_out_reversed_payments(self):
        self._create_received_payment_with_reversal()

        response = self.client.post(
            '/api/v1/day-closing/',
            {},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            response.data['data']['summary']['payments']['money_received'],
            '0.00',
        )


    def test_reports_and_daily_closing_net_out_reversed_paid_payments(self):
        from apps.parties.models import Party
        from apps.payments.models import Payment
        from apps.payments.services import create_payment, reverse_payment

        party = Party.objects.create(
            shop=self.shop,
            full_name='تأمین‌کننده پرداخت برگشتی',
            roles=['SUPPLIER'],
        )
        payment, created = create_payment(
            user=self.user,
            validated_data={
                'party': party,
                'invoice': None,
                'direction': Payment.Direction.PAID,
                'method': Payment.Method.MONEY,
                'amount_money': Decimal('750.00'),
                'gold_weight_grams': None,
                'gold_purity': None,
                'tracking_code': '',
                'notes': 'پرداخت آزمایشی',
                'idempotency_key': None,
            },
        )
        self.assertTrue(created)
        reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason='برگشت پرداخت آزمایشی',
        )

        today = timezone.localdate()
        report = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )
        closing = self.client.post('/api/v1/day-closing/', {}, format='json')

        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data['data']['payments']['count'], 1)
        self.assertEqual(report.data['data']['payments']['money_paid'], '0.00')
        self.assertEqual(closing.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            closing.data['data']['summary']['payments']['money_paid'],
            '0.00',
        )

    def test_reports_reject_invalid_or_reversed_date_ranges(self):
        from datetime import timedelta

        today = timezone.localdate()
        invalid = self.client.get('/api/v1/reports/?date_from=not-a-date')
        reversed_range = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={(today - timedelta(days=1)).isoformat()}'
        )

        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(invalid.data['error']['code'], 'INVALID_DATE_RANGE')
        self.assertEqual(reversed_range.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(reversed_range.data['error']['code'], 'INVALID_DATE_RANGE')


@skipUnlessDBFeature('has_select_for_update')
class ConcurrentDayClosingTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.shop = Shop.objects.create(name='فروشگاه تست بستن هم‌زمان')
        self.user = User.objects.create_user(
            username='concurrent_closing_owner',
            password='TestPass123!',
            full_name='مالک تست هم‌زمان',
            shop=self.shop,
            role='OWNER',
        )

    def _close_day(self, barrier):
        close_old_connections()
        try:
            user = User.objects.get(pk=self.user.pk)
            client = APIClient()
            client.force_authenticate(user=user)
            barrier.wait(timeout=10)
            response = client.post(
                '/api/v1/day-closing/',
                {},
                format='json',
            )
            return response.status_code
        finally:
            connection.close()

    def test_two_simultaneous_close_requests_create_one_closing(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self._close_day, barrier)
                for _ in range(2)
            ]
            results = sorted(future.result(timeout=30) for future in futures)

        self.assertEqual(
            results,
            [status.HTTP_201_CREATED, status.HTTP_409_CONFLICT],
        )
        self.assertEqual(
            DailyClosing.objects.filter(shop=self.shop).count(),
            1,
        )

