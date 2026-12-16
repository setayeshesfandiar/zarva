from django.test import TestCase
from decimal import Decimal

# Create your tests here.

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.shops.models import Shop
from apps.parties.models import Party
from apps.payments.models import Payment, PartyLedgerEntry
from apps.payments.services import create_payment, reverse_payment


class PaymentServiceTests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.shop = Shop.objects.create(
            name='ÙØ±ÙˆØ´Ú¯Ø§Ù‡ ØªØ³Øª Ù¾Ø±Ø¯Ø§Ø®Øª Ø²Ø±ÙˆØ§',
            default_karat=18,
        )

        self.user = User.objects.create_user(
            username='payment_test_user',
            password='test-password-123',
            full_name='Ú©Ø§Ø±Ø¨Ø± ØªØ³Øª Ù¾Ø±Ø¯Ø§Ø®Øª',
            shop=self.shop,
            role='OWNER',
        )

        self.party = Party.objects.create(
            shop=self.shop,
            full_name='Ù…Ø´ØªØ±ÛŒ ØªØ³Øª Ù¾Ø±Ø¯Ø§Ø®Øª',
            roles=['CUSTOMER'],
        )

    def make_payment(self, **overrides):
        data = {
            'party': self.party,
            'direction': Payment.Direction.RECEIVED,
            'method': Payment.Method.MONEY,
            'amount_money': Decimal('1000000.00'),
            'gold_weight_grams': None,
            'gold_purity': None,
            'idempotency_key': None,
        }
        data.update(overrides)

        return create_payment(
            user=self.user,
            validated_data=data,
        )

    def test_received_money_reduces_party_balance(self):
        payment, created = self.make_payment()

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertTrue(created)
        self.assertEqual(entry.money_delta, -1000000)
        self.assertEqual(entry.gold_weight_delta, 0)

    def test_paid_money_increases_party_balance(self):
        payment, created = self.make_payment(
            direction=Payment.Direction.PAID,
        )

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertTrue(created)
        self.assertEqual(entry.money_delta, 1000000)
        self.assertEqual(entry.gold_weight_delta, 0)

    def test_received_gold_reduces_gold_balance(self):
        payment, created = self.make_payment(
            method=Payment.Method.GOLD,
            amount_money=None,
            gold_weight_grams=Decimal('2.500'),
            gold_purity=750,
        )

        entry = PartyLedgerEntry.objects.get(payment=payment)

        self.assertTrue(created)
        self.assertEqual(entry.component_key, 'GOLD_750')
        self.assertEqual(entry.gold_weight_delta, -2.500)
        self.assertEqual(entry.gold_purity, 750)

    def test_duplicate_idempotency_key_does_not_create_payment(self):
        data = {
            'idempotency_key': 'payment-test-key-001',
        }

        first_payment, first_created = self.make_payment(**data)
        second_payment, second_created = self.make_payment(**data)

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first_payment.id, second_payment.id)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(PartyLedgerEntry.objects.count(), 1)

    def test_reverse_payment_creates_compensating_entry(self):
        payment, created = self.make_payment()

        original = PartyLedgerEntry.objects.get(payment=payment)

        reversal = reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason='ØªØ³Øª Ø¨Ø±Ú¯Ø´Øª Ù¾Ø±Ø¯Ø§Ø®Øª',
        )

        self.assertEqual(reversal.entry_type, 'REVERSAL')
        self.assertEqual(reversal.reversal_of_id, original.id)
        self.assertEqual(reversal.money_delta, 1000000)
        self.assertEqual(reversal.gold_weight_delta, 0)

        original.refresh_from_db()
        self.assertEqual(original.money_delta, -1000000)

    def test_payment_cannot_be_reversed_twice(self):
        payment, created = self.make_payment()

        reverse_payment(
            payment_id=payment.id,
            user=self.user,
            reason='ØªØ³Øª Ø¨Ø±Ú¯Ø´Øª Ø§ÙˆÙ„',
        )

        with self.assertRaises(ValidationError):
            reverse_payment(
                payment_id=payment.id,
                user=self.user,
                reason='ØªØ³Øª Ø¨Ø±Ú¯Ø´Øª Ø¯ÙˆÙ…',
            )

        self.assertEqual(
            PartyLedgerEntry.objects.filter(
                entry_type='REVERSAL'
            ).count(),
            1,
        )

    def test_payment_from_another_shop_cannot_be_reversed(self):
        payment, created = self.make_payment()

        other_shop = Shop.objects.create(
            name='ÙØ±ÙˆØ´Ú¯Ø§Ù‡ Ø¯ÙˆÙ… ØªØ³Øª',
        )

        User = get_user_model()

        other_user = User.objects.create_user(
            username='other_shop_test_user',
            password='test-password-123',
            full_name='Ú©Ø§Ø±Ø¨Ø± ÙØ±ÙˆØ´Ú¯Ø§Ù‡ Ø¯ÙˆÙ…',
            shop=other_shop,
            role='OWNER',
        )

        with self.assertRaises(ValidationError):
            reverse_payment(
                payment_id=payment.id,
                user=other_user,
                reason='ØªØ³Øª Ø¬Ø¯Ø§Ø³Ø§Ø²ÛŒ ÙØ±ÙˆØ´Ú¯Ø§Ù‡',
            )

        self.assertFalse(
            PartyLedgerEntry.objects.filter(
                entry_type='REVERSAL'
            ).exists()
        )



