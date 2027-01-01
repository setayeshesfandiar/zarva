from decimal import Decimal

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, skipUnlessDBFeature


from django.test import TestCase
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.models import User
from apps.shops.models import Shop
from apps.parties.models import Party
from apps.closing.models import DailyClosing

from .models import Payment, PartyLedgerEntry
from .services import create_payment, reverse_payment


class PaymentServiceTests(TestCase):

    def setUp(self):
        self.shop = Shop.objects.create(
            name="فروشگاه تست",
        )

        self.user = User.objects.create_user(
            username="payment_test_user",
            password="TestPassword123!",
            shop=self.shop,
        )

        self.party = Party.objects.create(
            shop=self.shop,
            full_name="مشتری تست",
            roles=["CUSTOMER"],
        )

    def make_payment(self, **overrides):
        data = {
            "party": self.party,
            "direction": Payment.Direction.RECEIVED,
            "method": Payment.Method.MONEY,
            "amount_money": Decimal("1000000.00"),
            "gold_weight_grams": None,
            "gold_purity": None,
            "payment_method": None,
            "tracking_code": "",
            "notes": "",
            "invoice": None,
            "idempotency_key": None,
        }

        data.update(overrides)

        return create_payment(
            user=self.user,
            validated_data=data,
        )

    def test_payment_creation_is_rejected_after_day_is_closed(self):
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=timezone.localdate(),
            closed_by=self.user,
        )

        with self.assertRaises(ValidationError):
            self.make_payment()

        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(PartyLedgerEntry.objects.count(), 0)

    def test_payment_reversal_is_rejected_after_day_is_closed(self):
        payment, created = self.make_payment()
        self.assertTrue(created)
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=timezone.localdate(),
            closed_by=self.user,
        )

        with self.assertRaises(ValidationError):
            reverse_payment(
                payment_id=payment.id,
                user=self.user,
                reason='برگشت آزمایشی',
            )

        self.assertFalse(PartyLedgerEntry.objects.filter(
            reversal_of__payment=payment
        ).exists())

    def test_payment_reversal_is_rejected_when_original_payment_day_is_closed(self):
        from datetime import timedelta

        payment, created = self.make_payment()
        self.assertTrue(created)

        original_date = timezone.localdate() - timedelta(days=2)
        Payment.objects.filter(pk=payment.pk).update(
            created_at=timezone.make_aware(
                timezone.datetime.combine(
                    original_date,
                    timezone.datetime.min.time(),
                )
            )
        )
        payment.refresh_from_db()

        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=original_date,
            closed_by=self.user,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "روز ثبت پرداخت",
        ):
            reverse_payment(
                payment_id=payment.id,
                user=self.user,
                reason="برگشت پرداخت روز تاریخی",
            )

        self.assertFalse(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=payment
            ).exists()
        )

    def test_payment_reversal_is_allowed_when_original_day_is_open_even_if_another_day_is_closed(self):
        from datetime import timedelta

        payment, created = self.make_payment()
        self.assertTrue(created)

        original_date = timezone.localdate() - timedelta(days=2)
        Payment.objects.filter(pk=payment.pk).update(
            created_at=timezone.make_aware(
                timezone.datetime.combine(
                    original_date,
                    timezone.datetime.min.time(),
                )
            )
        )
        payment.refresh_from_db()

        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=timezone.localdate(),
            closed_by=self.user,
        )

        reversal = reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason="برگشت پرداخت روز باز",
        )

        self.assertEqual(reversal.reversal_of.payment_id, payment.id)

    def test_received_money_reduces_party_balance(self):
        payment, created = self.make_payment()

        self.assertTrue(created)

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertEqual(
            entry.money_delta,
            Decimal("-1000000.00"),
        )
        self.assertEqual(entry.component_key, "MONEY")

    def test_paid_money_increases_party_balance(self):
        payment, created = self.make_payment(
            direction=Payment.Direction.PAID,
        )

        self.assertTrue(created)

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertEqual(
            entry.money_delta,
            Decimal("1000000.00"),
        )

    def test_received_gold_reduces_gold_balance(self):
        payment, created = self.make_payment(
            method=Payment.Method.GOLD,
            amount_money=None,
            gold_weight_grams=Decimal("2.500"),
            gold_purity=750,
        )

        self.assertTrue(created)

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertEqual(
            entry.gold_weight_delta,
            Decimal("-2.500"),
        )
        self.assertEqual(entry.component_key, "GOLD_750")

    def test_paid_gold_increases_gold_balance(self):
        payment, created = self.make_payment(
            direction=Payment.Direction.PAID,
            method=Payment.Method.GOLD,
            amount_money=None,
            gold_weight_grams=Decimal("1.250"),
            gold_purity=750,
        )

        self.assertTrue(created)

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertEqual(
            entry.gold_weight_delta,
            Decimal("1.250"),
        )

    def test_same_idempotency_key_same_payload_returns_existing_payment(self):
        first_payment, first_created = self.make_payment(
            idempotency_key="payment-idempotency-001",
        )

        second_payment, second_created = self.make_payment(
            idempotency_key="payment-idempotency-001",
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first_payment.id, second_payment.id)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(PartyLedgerEntry.objects.count(), 1)

    def test_same_idempotency_key_with_different_amount_fails(self):
        self.make_payment(
            idempotency_key="payment-conflict-001",
        )

        with self.assertRaises(ValidationError):
            self.make_payment(
                idempotency_key="payment-conflict-001",
                amount_money=Decimal("2000000.00"),
            )

        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(PartyLedgerEntry.objects.count(), 1)

    def test_same_idempotency_key_with_different_party_fails(self):
        another_party = Party.objects.create(
            shop=self.shop,
            full_name="مشتری دوم",
            roles=["CUSTOMER"],
        )

        self.make_payment(
            idempotency_key="payment-conflict-party-001",
        )

        with self.assertRaises(ValidationError):
            self.make_payment(
                idempotency_key="payment-conflict-party-001",
                party=another_party,
            )

        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(PartyLedgerEntry.objects.count(), 1)

    def test_same_idempotency_key_with_different_method_fails(self):
        self.make_payment(
            idempotency_key="payment-conflict-method-001",
        )

        with self.assertRaises(ValidationError):
            self.make_payment(
                idempotency_key="payment-conflict-method-001",
                method=Payment.Method.GOLD,
                amount_money=None,
                gold_weight_grams=Decimal("2.500"),
                gold_purity=750,
            )

        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(PartyLedgerEntry.objects.count(), 1)

    def test_reverse_payment_creates_compensating_entry(self):
        payment, created = self.make_payment()

        original_entry = PartyLedgerEntry.objects.get(
            payment=payment,
        )

        reversal_entry = reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason="اشتباه در ثبت پرداخت",
        )

        self.assertEqual(
            reversal_entry.reversal_of_id,
            original_entry.id,
        )
        self.assertEqual(
            reversal_entry.money_delta,
            -original_entry.money_delta,
        )
        self.assertEqual(
            reversal_entry.gold_weight_delta,
            -original_entry.gold_weight_delta,
        )
        self.assertEqual(
            reversal_entry.entry_type,
            PartyLedgerEntry.EntryType.REVERSAL,
        )

    def test_cannot_reverse_payment_twice(self):
        payment, created = self.make_payment()

        reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason="برگشت اول",
        )

        with self.assertRaises(ValidationError):
            reverse_payment(
                payment_id=payment.id,
                user=self.user,
                reason="برگشت دوم",
            )

        self.assertEqual(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=payment,
            ).count(),
            1,
        )

    def test_reverse_payment_requires_reason(self):
        payment, created = self.make_payment()

        with self.assertRaises(ValidationError):
            reverse_payment(
                payment_id=payment.id,
                user=self.user,
                reason="   ",
            )

        self.assertFalse(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=payment,
            ).exists()
        )

    def test_another_shop_cannot_reverse_payment(self):
        payment, created = self.make_payment()

        another_shop = Shop.objects.create(
            name="فروشگاه دوم",
        )

        another_user = User.objects.create_user(
            username="another_payment_user",
            password="TestPassword123!",
            shop=another_shop,
        )

        with self.assertRaises(ValidationError):
            reverse_payment(
                payment_id=payment.id,
                user=another_user,
                reason="تلاش برای برگشت پرداخت فروشگاه دیگر",
            )

        self.assertFalse(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=payment,
            ).exists()
        )

    def test_invalid_money_payment_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_payment(
                amount_money=None,
            )

        self.assertEqual(Payment.objects.count(), 0)

    def test_invalid_gold_purity_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_payment(
                method=Payment.Method.GOLD,
                amount_money=None,
                gold_weight_grams=Decimal("2.500"),
                gold_purity=0,
            )

        self.assertEqual(Payment.objects.count(), 0)

    # Tests for payment_method

    def test_money_payment_defaults_to_cash_for_internal_calls(self):
        payment, created = self.make_payment()

        self.assertTrue(created)
        self.assertEqual(
            payment.payment_method,
            Payment.PaymentMethod.CASH,
        )

    def test_all_money_payment_methods_are_saved(self):
        for index, payment_method in enumerate(
            Payment.PaymentMethod.values
        ):
            with self.subTest(payment_method=payment_method):
                payment, created = self.make_payment(
                    payment_method=payment_method,
                    idempotency_key=f"payment-method-{index}",
                )

                self.assertTrue(created)
                self.assertEqual(
                    payment.payment_method,
                    payment_method,
                )

    def test_gold_payment_does_not_have_payment_method(self):
        payment, created = self.make_payment(
            method=Payment.Method.GOLD,
            payment_method=None,
            amount_money=None,
            gold_weight_grams=Decimal("2.500"),
            gold_purity=750,
        )

        self.assertTrue(created)
        self.assertIsNone(payment.payment_method)

    def test_gold_payment_with_money_payment_method_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_payment(
                method=Payment.Method.GOLD,
                payment_method=Payment.PaymentMethod.CASH,
                amount_money=None,
                gold_weight_grams=Decimal("2.500"),
                gold_purity=750,
            )

        self.assertEqual(Payment.objects.count(), 0)

    def test_idempotency_key_with_different_payment_method_fails(self):
        self.make_payment(
            idempotency_key="payment-method-conflict-001",
            payment_method=Payment.PaymentMethod.CASH,
        )

        with self.assertRaises(ValidationError):
            self.make_payment(
                idempotency_key="payment-method-conflict-001",
                payment_method=Payment.PaymentMethod.CARD,
            )

        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(PartyLedgerEntry.objects.count(), 1)

    def test_payment_without_invoice_updates_party_ledger(self):
        payment, created = self.make_payment(
            invoice=None,
            direction=Payment.Direction.RECEIVED,
            amount_money=Decimal("2500000.00"),
        )

        self.assertTrue(created)
        self.assertIsNone(payment.invoice)

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertIsNone(entry.invoice)
        self.assertEqual(
            entry.money_delta,
            Decimal("-2500000.00"),
        )


class PaymentAPICrossShopIsolationTests(TestCase):

    def setUp(self):
        from rest_framework.test import APIClient

        self.shop1 = Shop.objects.create(name="فروشگاه اول")
        self.user1 = User.objects.create_user(
            username="payment_shop1",
            password="TestPassword123!",
            shop=self.shop1,
        )
        self.party1 = Party.objects.create(
            shop=self.shop1,
            full_name="مشتری فروشگاه اول",
            roles=["CUSTOMER"],
        )

        self.payment, _ = create_payment(
            user=self.user1,
            validated_data={
                "party": self.party1,
                "direction": Payment.Direction.RECEIVED,
                "method": Payment.Method.MONEY,
                "amount_money": Decimal("1000000.00"),
                "gold_weight_grams": None,
                "gold_purity": None,
                "tracking_code": "",
                "notes": "",
                "invoice": None,
                "idempotency_key": None,
            },
        )

        self.shop2 = Shop.objects.create(name="فروشگاه دوم")
        self.user2 = User.objects.create_user(
            username="payment_shop2",
            password="TestPassword123!",
            shop=self.shop2,
        )
        self.party2 = Party.objects.create(
            shop=self.shop2,
            full_name="مشتری فروشگاه دوم",
            roles=["CUSTOMER"],
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user2)

    def test_other_shop_cannot_view_payment(self):
        response = self.client.get(
            f"/api/v1/payments/{self.payment.id}/"
        )
        self.assertEqual(response.status_code, 404)

    def test_other_shop_cannot_view_party_statement(self):
        response = self.client.get(
            f"/api/v1/parties/{self.party1.id}/statement/"
        )
        self.assertEqual(response.status_code, 404)

    def test_other_shop_cannot_reverse_payment(self):
        response = self.client.post(
            f"/api/v1/payments/{self.payment.id}/reverse/",
            {"reason": "Cross-shop isolation test"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

        self.assertFalse(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=self.payment
            ).exists()
        )

    def test_cannot_create_payment_for_other_shop_party(self):
        response = self.client.post(
            "/api/v1/payments/",
            {
                "party_id": self.party1.id,
                "direction": "RECEIVED",
                "method": "MONEY",
                "amount_money": "500000.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Payment.objects.count(), 1)

class PaymentHTTPAPITests(TestCase):

    def setUp(self):
        from rest_framework.test import APIClient

        self.shop = Shop.objects.create(name="فروشگاه تست API")

        self.user = User.objects.create_user(
            username="payment_http_api_user",
            password="TestPassword123!",
            shop=self.shop,
        )

        self.party = Party.objects.create(
            shop=self.shop,
            full_name="مشتری تست API",
            roles=["CUSTOMER"],
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.url = "/api/v1/payments/"

    def money_payload(self, **overrides):
        data = {
            "party_id": self.party.id,
            "direction": "RECEIVED",
            "method": "MONEY",
            "payment_method": "CASH",
            "amount_money": "1000000.00",
            "tracking_code": "",
            "notes": "",
        }
        data.update(overrides)
        return data

    def create_money_payment(self, **overrides):
        response = self.client.post(
            self.url,
            self.money_payload(**overrides),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        return response

    def test_money_payment_requires_payment_method(self):
        payload = self.money_payload()
        payload.pop("payment_method")

        response = self.client.post(
            self.url,
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Payment.objects.count(), 0)

    def test_gold_payment_rejects_payment_method(self):
        payload = {
            "party_id": self.party.id,
            "direction": "RECEIVED",
            "method": "GOLD",
            "payment_method": "CASH",
            "gold_weight_grams": "2.500",
            "gold_purity": 750,
        }

        response = self.client.post(
            self.url,
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Payment.objects.count(), 0)

    def test_date_from_filter(self):
        from django.utils import timezone

        self.create_money_payment()

        today = timezone.localdate().isoformat()

        response = self.client.get(
            self.url,
            {"date_from": today},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["data"]), 1)

    def test_date_to_filter(self):
        from datetime import timedelta
        from django.utils import timezone

        self.create_money_payment()

        yesterday = (
            timezone.localdate() - timedelta(days=1)
        ).isoformat()

        response = self.client.get(
            self.url,
            {"date_to": yesterday},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["data"]), 0)

    def test_invalid_date_from_is_rejected(self):
        response = self.client.get(
            self.url,
            {"date_from": "invalid-date"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["error"]["code"],
            "INVALID_DATE_FROM",
        )

    def test_invalid_date_to_is_rejected(self):
        response = self.client.get(
            self.url,
            {"date_to": "invalid-date"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["error"]["code"],
            "INVALID_DATE_TO",
        )

    def test_reversed_date_range_is_rejected(self):
        response = self.client.get(
            self.url,
            {
                "date_from": "2026-12-20",
                "date_to": "2026-12-10",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["error"]["code"],
            "INVALID_DATE_RANGE",
        )

    def test_page_size_and_newest_first_order(self):
        first = self.create_money_payment(
            idempotency_key="http-order-001",
        )
        second = self.create_money_payment(
            idempotency_key="http-order-002",
        )
        third = self.create_money_payment(
            idempotency_key="http-order-003",
        )

        response = self.client.get(
            self.url,
            {"page": 1, "page_size": 2},
        )

        self.assertEqual(response.status_code, 200)

        data = response.data["data"]
        pagination = response.data["pagination"]

        self.assertEqual(len(data), 2)
        self.assertEqual(pagination["page"], 1)
        self.assertEqual(pagination["page_size"], 2)
        self.assertEqual(pagination["total_items"], 3)
        self.assertEqual(pagination["total_pages"], 2)

        expected_ids = [
            third.data["data"]["id"],
            second.data["data"]["id"],
        ]

        self.assertEqual(
            [item["id"] for item in data],
            expected_ids,
        )

    def test_idempotency_key_in_header(self):
        key = "http-header-idempotency-001"
        payload = self.money_payload()

        first = self.client.post(
            self.url,
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

        self.assertEqual(first.status_code, 201)

        second = self.client.post(
            self.url,
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            first.data["data"]["id"],
            second.data["data"]["id"],
        )
        self.assertEqual(Payment.objects.count(), 1)

    def test_idempotency_key_in_body(self):
        key = "http-body-idempotency-001"
        payload = self.money_payload(
            idempotency_key=key,
        )

        first = self.client.post(
            self.url,
            payload,
            format="json",
        )

        self.assertEqual(first.status_code, 201)

        second = self.client.post(
            self.url,
            payload,
            format="json",
        )

        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            first.data["data"]["id"],
            second.data["data"]["id"],
        )
        self.assertEqual(Payment.objects.count(), 1)

    def test_matching_header_and_body_idempotency_keys_are_accepted(self):
        key = "http-matching-idempotency-001"

        response = self.client.post(
            self.url,
            self.money_payload(idempotency_key=key),
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Payment.objects.count(), 1)

    def test_mismatching_header_and_body_keys_are_rejected(self):
        response = self.client.post(
            self.url,
            self.money_payload(
                idempotency_key="body-key-001",
            ),
            format="json",
            HTTP_IDEMPOTENCY_KEY="header-key-001",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["error"]["code"],
            "IDEMPOTENCY_KEY_MISMATCH",
        )
        self.assertEqual(Payment.objects.count(), 0)


    def test_validation_errors_use_standard_error_envelope(self):
        payload = self.money_payload()
        payload.pop('payment_method')
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.data['error']), {'code', 'message', 'details'})
        self.assertEqual(response.data['error']['code'], 'INVALID_PAYMENT')
        self.assertIn('payment_method', response.data['error']['details'])

class PartyStatementAPITests(TestCase):

    def setUp(self):
        from rest_framework.test import APIClient

        self.shop = Shop.objects.create(
            name="فروشگاه تست صورت حساب",
        )

        self.user = User.objects.create_user(
            username="party_statement_test_user",
            password="TestPassword123!",
            shop=self.shop,
        )

        self.party = Party.objects.create(
            shop=self.shop,
            full_name="مشتری صورت حساب",
            phone="09120000000",
            roles=["CUSTOMER"],
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.url = (
            f"/api/v1/parties/{self.party.id}/statement/"
        )

    def create_opening_balance(
        self,
        money_delta=Decimal("0"),
        gold_weight_delta=Decimal("0"),
        gold_purity=None,
    ):
        from .models import PartyOpeningBalance

        opening = PartyOpeningBalance.objects.create(
            shop=self.shop,
            party=self.party,
            idempotency_key="statement-opening-001",
            created_by=self.user,
        )

        if money_delta != 0:
            PartyLedgerEntry.objects.create(
                opening_balance=opening,
                entry_type=PartyLedgerEntry.EntryType.OPENING,
                component_key="MONEY",
                shop=self.shop,
                party=self.party,
                money_delta=money_delta,
                description="مانده افتتاحیه پولی",
            )

        if gold_weight_delta != 0:
            PartyLedgerEntry.objects.create(
                opening_balance=opening,
                entry_type=PartyLedgerEntry.EntryType.OPENING,
                component_key=f"GOLD_{gold_purity}",
                shop=self.shop,
                party=self.party,
                gold_purity=gold_purity,
                gold_weight_delta=gold_weight_delta,
                description="مانده افتتاحیه طلا",
            )

        return opening

    def create_money_payment(self, amount="1000000.00"):
        return create_payment(
            user=self.user,
            validated_data={
                "party": self.party,
                "direction": Payment.Direction.RECEIVED,
                "method": Payment.Method.MONEY,
                "payment_method": Payment.PaymentMethod.CASH,
                "amount_money": Decimal(amount),
                "gold_weight_grams": None,
                "gold_purity": None,
                "tracking_code": "",
                "notes": "",
                "invoice": None,
                "idempotency_key": None,
            },
        )

    def test_statement_response_schema(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.data["data"]

        self.assertEqual(
            set(data.keys()),
            {"party", "money", "gold", "entries", "pagination"},
        )

        self.assertEqual(
            set(data["party"].keys()),
            {"id", "full_name", "phone"},
        )

        self.assertEqual(
            set(data["money"].keys()),
            {"received", "paid", "net_received", "balance"},
        )

        self.assertEqual(
            set(data["gold"].keys()),
            {"by_purity"},
        )

        self.assertIsInstance(data["entries"], list)

    def test_statement_supports_pages_beyond_the_first_page(self):
        self.create_money_payment("1000000.00")
        self.create_money_payment("2000000.00")

        first = self.client.get(self.url + "?page=1&page_size=1")
        second = self.client.get(self.url + "?page=2&page_size=1")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(len(first.data["data"]["entries"]), 1)
        self.assertEqual(len(second.data["data"]["entries"]), 1)
        self.assertEqual(second.data["data"]["pagination"]["total_items"], 2)
        self.assertEqual(second.data["data"]["pagination"]["total_pages"], 2)

    def test_opening_money_balance_is_included_but_not_payment_stats(self):
        self.create_opening_balance(
            money_delta=Decimal("5000000.00"),
        )

        self.create_money_payment("1000000.00")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        money = response.data["data"]["money"]

        self.assertEqual(
            money["received"],
            "1000000.00",
        )

        self.assertEqual(
            money["paid"],
            "0",
        )

        self.assertEqual(
            money["net_received"],
            "1000000.00",
        )

        self.assertEqual(
            money["balance"],
            "4000000.00",
        )

    def test_gold_balance_is_separated_by_purity(self):
        from .services import create_payment

        self.create_opening_balance(
            gold_weight_delta=Decimal("3.000"),
            gold_purity=750,
        )

        create_payment(
            user=self.user,
            validated_data={
                "party": self.party,
                "direction": Payment.Direction.RECEIVED,
                "method": Payment.Method.GOLD,
                "payment_method": None,
                "amount_money": None,
                "gold_weight_grams": Decimal("1.000"),
                "gold_purity": 750,
                "tracking_code": "",
                "notes": "",
                "invoice": None,
                "idempotency_key": None,
            },
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        gold = response.data["data"]["gold"]

        self.assertEqual(len(gold["by_purity"]), 1)

        purity_data = gold["by_purity"][0]

        self.assertEqual(purity_data["purity"], 750)

        self.assertEqual(
            purity_data["received_grams"],
            "1.000",
        )

        self.assertEqual(
            purity_data["paid_grams"],
            "0",
        )

        self.assertEqual(
            purity_data["net_received_grams"],
            "1.000",
        )

        self.assertEqual(
            purity_data["balance_grams"],
            "2.000",
        )
        self.assertEqual(
            purity_data["balance_direction"],
            "PARTY_OWES_SHOP",
        )

    def test_reversed_payment_is_excluded_from_payment_statistics(self):
        payment, created = self.create_money_payment(
            "2000000.00",
        )

        self.assertTrue(created)

        reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason="برگشت پرداخت آزمایشی",
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        money = response.data["data"]["money"]

        self.assertEqual(money["received"], "0")
        self.assertEqual(money["paid"], "0")
        self.assertEqual(money["net_received"], "0")
        self.assertEqual(Decimal(money["balance"]), Decimal("0"))

    def test_statement_entries_are_newest_first_and_limited_to_100(self):
        from .models import PartyOpeningBalance

        # فقط یک مانده افتتاحیه برای هر شخص در هر فروشگاه مجاز است.
        opening = PartyOpeningBalance.objects.create(
            shop=self.shop,
            party=self.party,
            idempotency_key="statement-limit-opening",
            created_by=self.user,
        )

        # برای آزمایش سقف ۱۰۰ رکورد، چندین سند دفترکل به همان افتتاحیه متصل می‌شوند.
        for index in range(105):
            PartyLedgerEntry.objects.create(
                entry_type=PartyLedgerEntry.EntryType.OPENING,
                opening_balance=opening,
                component_key=f"TEST_{index}",
                shop=self.shop,
                party=self.party,
                money_delta=Decimal("1.00"),
                description=f"Entry {index}",
            )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        entries = response.data["data"]["entries"]
        self.assertEqual(len(entries), 100)

        entry_ids = [entry["id"] for entry in entries]
        self.assertEqual(entry_ids, sorted(entry_ids, reverse=True))


class StaffPaymentReversalAPITests(TestCase):

    def setUp(self):
        from rest_framework.test import APIClient

        self.shop = Shop.objects.create(name="فروشگاه تست برگشت پرداخت STAFF")
        self.user = User.objects.create_user(
            username="staff_payment_reversal_user",
            password="TestPassword123!",
            shop=self.shop,
            role="STAFF",
        )
        self.party = Party.objects.create(
            shop=self.shop,
            full_name="مشتری تست برگشت پرداخت",
            roles=["CUSTOMER"],
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_staff_cannot_reverse_payment(self):
        payment, created = create_payment(
            user=self.user,
            validated_data={
                "party": self.party,
                "direction": Payment.Direction.RECEIVED,
                "method": Payment.Method.MONEY,
                "payment_method": Payment.PaymentMethod.CASH,
                "amount_money": Decimal("1250000.00"),
                "gold_weight_grams": None,
                "gold_purity": None,
                "tracking_code": "",
                "notes": "",
                "invoice": None,
                "idempotency_key": None,
            },
        )
        self.assertTrue(created)

        response = self.client.post(
            f"/api/v1/payments/{payment.id}/reverse/",
            {"reason": "برگشت پرداخت توسط کارمند"},
            format="json",
        )

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')
        self.assertFalse(PartyLedgerEntry.objects.filter(reversal_of__payment=payment, shop=self.shop).exists())


class PaymentAPICrossShopIsolationTests(TestCase):

    def setUp(self):
        from rest_framework.test import APIClient

        self.shop = Shop.objects.create(name="فروشگاه اصلی پرداخت")
        self.other_shop = Shop.objects.create(name="فروشگاه دیگر پرداخت")
        self.user = User.objects.create_user(
            username="payment_isolation_owner",
            password="TestPassword123!",
            shop=self.shop,
            role="OWNER",
        )
        self.other_user = User.objects.create_user(
            username="payment_isolation_other_owner",
            password="TestPassword123!",
            shop=self.other_shop,
            role="OWNER",
        )
        self.party = Party.objects.create(
            shop=self.shop,
            full_name="مشتری فروشگاه اصلی",
            roles=["CUSTOMER"],
        )
        self.payment, created = create_payment(
            user=self.user,
            validated_data={
                "party": self.party,
                "direction": Payment.Direction.RECEIVED,
                "method": Payment.Method.MONEY,
                "payment_method": Payment.PaymentMethod.CASH,
                "amount_money": Decimal("1750000.00"),
                "gold_weight_grams": None,
                "gold_purity": None,
                "tracking_code": "",
                "notes": "",
                "invoice": None,
                "idempotency_key": None,
            },
        )
        self.assertTrue(created)
        self.client = APIClient()
        self.client.force_authenticate(user=self.other_user)

    def test_other_shop_cannot_view_payment(self):
        response = self.client.get(
            f"/api/v1/payments/{self.payment.id}/"
        )

        self.assertEqual(response.status_code, 404)

    def test_other_shop_cannot_reverse_payment(self):
        response = self.client.post(
            f"/api/v1/payments/{self.payment.id}/reverse/",
            {"reason": "تلاش برای برگشت پرداخت فروشگاه دیگر"},
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=self.payment,
                shop=self.shop,
            ).exists()
        )
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.shop_id, self.shop.id)




@skipUnlessDBFeature('has_select_for_update')
class ConcurrentPaymentIdempotencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.shop = Shop.objects.create(name='فروشگاه پرداخت هم‌زمان')
        self.user = User.objects.create_user(
            username='concurrent_payment_owner',
            password='TestPassword123!',
            shop=self.shop,
        )
        self.party = Party.objects.create(
            shop=self.shop,
            full_name='مشتری تست هم‌زمان',
            roles=['CUSTOMER'],
        )

    def _create_payment(self, barrier):
        close_old_connections()
        try:
            user = User.objects.get(pk=self.user.pk)
            party = Party.objects.get(pk=self.party.pk)
            barrier.wait(timeout=10)
            payment, created = create_payment(
                user=user,
                validated_data={
                    'party': party,
                    'direction': Payment.Direction.RECEIVED,
                    'method': Payment.Method.MONEY,
                    'amount_money': Decimal('1000000.00'),
                    'gold_weight_grams': None,
                    'gold_purity': None,
                    'payment_method': Payment.PaymentMethod.CASH,
                    'tracking_code': '',
                    'notes': '',
                    'invoice': None,
                    'idempotency_key': 'concurrent-payment-idempotency',
                },
            )
            return payment.pk, created
        finally:
            connection.close()

    def _reverse_payment(self, payment_id, barrier):
        close_old_connections()
        try:
            user = User.objects.get(pk=self.user.pk)
            barrier.wait(timeout=10)
            try:
                reverse_payment(
                    payment_id=payment_id,
                    user=user,
                    reason='برگشت هم‌زمان آزمایشی',
                )
                return 'success'
            except ValidationError:
                return 'conflict'
        finally:
            connection.close()

    def test_concurrent_payment_reversal_creates_one_reversal_entry(self):
        payment, created = create_payment(
            user=self.user,
            validated_data={
                'party': self.party,
                'direction': Payment.Direction.RECEIVED,
                'method': Payment.Method.MONEY,
                'amount_money': Decimal('1000000.00'),
                'gold_weight_grams': None,
                'gold_purity': None,
                'payment_method': Payment.PaymentMethod.CASH,
                'tracking_code': '',
                'notes': '',
                'invoice': None,
                'idempotency_key': 'payment-to-reverse-concurrently',
            },
        )
        self.assertTrue(created)

        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self._reverse_payment, payment.pk, barrier)
                for _ in range(2)
            ]
            results = sorted(future.result(timeout=30) for future in futures)

        self.assertEqual(results, ['conflict', 'success'])
        self.assertEqual(
            PartyLedgerEntry.objects.filter(
                reversal_of__payment=payment,
            ).count(),
            1,
        )

    def test_concurrent_same_idempotency_key_creates_one_payment(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self._create_payment, barrier)
                for _ in range(2)
            ]
            results = [future.result(timeout=30) for future in futures]

        self.assertEqual(len({payment_id for payment_id, _ in results}), 1)
        self.assertEqual(sorted(created for _, created in results), [False, True])
        self.assertEqual(Payment.objects.filter(shop=self.shop).count(), 1)
        self.assertEqual(
            PartyLedgerEntry.objects.filter(shop=self.shop).count(),
            1,
        )


class DepositApprovalApiTests(TestCase):
    def setUp(self):
        from rest_framework.test import APIClient
        self.client = APIClient()
        self.shop = Shop.objects.create(name="فروشگاه واریزی")
        self.owner = User.objects.create_user(username="deposit_owner", password="TestPassword123!", shop=self.shop, role="OWNER", full_name="مالک")
        self.staff = User.objects.create_user(username="deposit_staff", password="TestPassword123!", shop=self.shop, role="STAFF", full_name="کارمند")
        self.party = Party.objects.create(shop=self.shop, full_name="مشتری واریزی", roles=["CUSTOMER"])
        from .models import BankCard, DepositSubmission
        self.card = BankCard.objects.create(shop=self.shop, bank_name="ملت", cardholder_name="مالک", card_number="4111111111111111", created_by=self.owner)
        self.DepositSubmission = DepositSubmission

    def submit(self):
        self.client.force_authenticate(self.staff)
        return self.client.post("/api/v1/deposit-submissions/", {
            "party_id": self.party.id,
            "bank_card_id": self.card.id,
            "amount": "2500000",
            "tracking_code": "TRACK-001",
            "notes": "واریز آزمایشی",
        }, format="multipart")

    def test_staff_deposit_waits_for_owner_and_does_not_change_ledger(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201)
        submission = self.DepositSubmission.objects.get()
        self.assertEqual(submission.status, self.DepositSubmission.Status.PENDING)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(PartyLedgerEntry.objects.count(), 0)

    def test_only_owner_can_approve_and_approval_creates_payment(self):
        response = self.submit()
        submission_id = response.data["data"]["id"]
        denied = self.client.post(f"/api/v1/deposit-submissions/{submission_id}/review/", {"action": "approve"}, format="json")
        self.assertEqual(denied.status_code, 403)
        self.client.force_authenticate(self.owner)
        approved = self.client.post(f"/api/v1/deposit-submissions/{submission_id}/review/", {"action": "approve"}, format="json")
        self.assertEqual(approved.status_code, 200)
        submission = self.DepositSubmission.objects.get(pk=submission_id)
        self.assertEqual(submission.status, self.DepositSubmission.Status.APPROVED)
        self.assertEqual(Payment.objects.count(), 1)
        payment = Payment.objects.get()
        self.assertEqual(payment.bank_card_id, self.card.id)
        self.assertEqual(payment.payment_method, Payment.PaymentMethod.BANK_TRANSFER)
        self.assertEqual(PartyLedgerEntry.objects.filter(payment=payment).count(), 1)

    def test_rejection_does_not_create_payment_and_requires_reason(self):
        response = self.submit()
        submission_id = response.data["data"]["id"]
        self.client.force_authenticate(self.owner)
        invalid = self.client.post(f"/api/v1/deposit-submissions/{submission_id}/review/", {"action": "reject"}, format="json")
        self.assertEqual(invalid.status_code, 400)
        rejected = self.client.post(f"/api/v1/deposit-submissions/{submission_id}/review/", {"action": "reject", "reason": "فیش نامعتبر"}, format="json")
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(self.DepositSubmission.objects.get(pk=submission_id).status, self.DepositSubmission.Status.REJECTED)
        self.assertEqual(Payment.objects.count(), 0)

    def test_deposit_submission_and_review_are_audited(self):
        from apps.auditlog.models import AuditLog

        response = self.submit()
        submission_id = response.data["data"]["id"]
        self.client.force_authenticate(self.owner)
        approved = self.client.post(
            f"/api/v1/deposit-submissions/{submission_id}/review/",
            {"action": "approve"},
            format="json",
        )
        self.assertEqual(approved.status_code, 200)

        events = AuditLog.objects.filter(
            entity_type="payments.DepositSubmission",
            entity_id=str(submission_id),
        )
        self.assertTrue(events.filter(action=AuditLog.Action.CREATE).exists())
        approval = events.filter(action=AuditLog.Action.UPDATE).latest("created_at")
        self.assertEqual(approval.changes["status"]["after"], "APPROVED")
        created = events.filter(action=AuditLog.Action.CREATE).latest("created_at")
        self.assertEqual(created.changes["after"]["bank_card_id"], self.card.id)

    def test_bank_card_audit_never_stores_full_card_number(self):
        from apps.auditlog.models import AuditLog

        response = self.client.post("/api/v1/bank-cards/", {
            "bank_name": "ملت",
            "cardholder_name": "مالک",
            "card_number": "4012888888881881",
            "is_default": True,
        }, format="json")
        self.assertEqual(response.status_code, 403)  # STAFF cannot create cards.

        self.client.force_authenticate(self.owner)
        response = self.client.post("/api/v1/bank-cards/", {
            "bank_name": "ملت",
            "cardholder_name": "مالک",
            "card_number": "4012888888881881",
            "is_default": True,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        event = AuditLog.objects.filter(
            entity_type="payments.BankCard",
            entity_id=str(response.data["data"]["id"]),
            action=AuditLog.Action.CREATE,
        ).latest("created_at")
        self.assertEqual(event.changes["after"]["card_last4"], "1881")
        self.assertNotIn("card_number", event.changes["after"])

    def test_duplicate_bank_card_number_is_rejected(self):
        from .models import BankCard
        self.client.force_authenticate(self.owner)
        response = self.client.post("/api/v1/bank-cards/", {
            "bank_name": "بانک دیگر",
            "cardholder_name": "مالک",
            "card_number": "4111111111111111",
            "is_default": False,
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(BankCard.objects.filter(shop=self.shop).count(), 1)

    def test_invalid_luhn_card_number_is_rejected(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post("/api/v1/bank-cards/", {
            "bank_name": "ملت",
            "cardholder_name": "مالک",
            "card_number": "6037991234567891",
            "is_default": False,
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_receipt_is_reencoded_with_a_generated_safe_filename(self):
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        image_bytes = BytesIO()
        Image.new("RGB", (8, 8), "white").save(image_bytes, format="PNG")
        upload = SimpleUploadedFile(
            "receipt.php.png",
            image_bytes.getvalue(),
            content_type="image/png",
        )
        self.client.force_authenticate(self.staff)
        response = self.client.post(
            "/api/v1/deposit-submissions/",
            {
                "party_id": self.party.id,
                "bank_card_id": self.card.id,
                "amount": "2500000",
                "receipt_image": upload,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        submission = self.DepositSubmission.objects.get()
        self.assertNotIn("receipt.php", submission.receipt_image.name)
        self.assertTrue(submission.receipt_image.name.endswith(".png"))
        with Image.open(submission.receipt_image.path) as saved:
            self.assertEqual(saved.format, "PNG")

    def test_unsupported_receipt_image_format_is_rejected(self):
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        image_bytes = BytesIO()
        Image.new("RGB", (8, 8), "white").save(image_bytes, format="GIF")
        upload = SimpleUploadedFile(
            "receipt.gif",
            image_bytes.getvalue(),
            content_type="image/gif",
        )
        self.client.force_authenticate(self.staff)
        response = self.client.post(
            "/api/v1/deposit-submissions/",
            {
                "party_id": self.party.id,
                "bank_card_id": self.card.id,
                "amount": "2500000",
                "receipt_image": upload,
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("receipt_image", response.data["error"]["details"])

    def test_staff_cannot_manage_bank_cards(self):
        self.client.force_authenticate(self.staff)
        response = self.client.post("/api/v1/bank-cards/", {
            "bank_name": "ملی", "cardholder_name": "کارمند",
            "card_number": "6037991234567890", "is_default": False,
        }, format="json")
        self.assertEqual(response.status_code, 403)
