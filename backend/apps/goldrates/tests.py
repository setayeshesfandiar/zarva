from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.shops.models import Shop


class PricingSettingsPermissionTests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='Pricing permission shop')
        self.owner = User.objects.create_user(
            username='pricing_owner',
            password='TestPass123!',
            full_name='Shop owner',
            shop=self.shop,
            role='OWNER',
        )
        self.staff = User.objects.create_user(
            username='pricing_staff',
            password='TestPass123!',
            full_name='Shop staff',
            shop=self.shop,
            role='STAFF',
        )

    def test_owner_can_update_pricing_settings(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            '/api/v1/pricing/settings/',
            {'default_wage_percent': '12.50'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.shop.refresh_from_db()
        self.assertEqual(
            self.shop.default_wage_percent,
            Decimal('12.50'),
        )

    def test_staff_cannot_update_pricing_settings(self):
        original_wage = self.shop.default_wage_percent
        self.client.force_authenticate(user=self.staff)
        response = self.client.patch(
            '/api/v1/pricing/settings/',
            {'default_wage_percent': '12.50'},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.default_wage_percent, original_wage)

    def test_staff_can_create_gold_rate_for_own_shop(self):
        self.client.force_authenticate(user=self.staff)
        response = self.client.post(
            '/api/v1/gold-rates/',
            {
                'rate_per_gram': '7250000.00',
                'karat': 18,
                'notes': 'ثبت نرخ توسط کارمند',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        from apps.goldrates.models import GoldRate
        rate = GoldRate.objects.get(pk=response.data['data']['id'])
        self.assertEqual(rate.shop_id, self.shop.id)
        self.assertEqual(rate.created_by_id, self.staff.id)
        self.assertEqual(rate.rate_per_gram, Decimal('7250000.00'))

    def test_staff_can_list_only_gold_rates_from_own_shop(self):
        from apps.goldrates.models import GoldRate

        GoldRate.objects.create(
            shop=self.shop,
            rate_per_gram=Decimal('7200000.00'),
            karat=18,
            created_by=self.owner,
        )
        other_shop = Shop.objects.create(name='Other gold rate shop')
        other_owner = User.objects.create_user(
            username='other_gold_rate_owner',
            password='TestPass123!',
            full_name='Other owner',
            shop=other_shop,
            role='OWNER',
        )
        GoldRate.objects.create(
            shop=other_shop,
            rate_per_gram=Decimal('7300000.00'),
            karat=18,
            created_by=other_owner,
        )

        self.client.force_authenticate(user=self.staff)
        response = self.client.get('/api/v1/gold-rates/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['pagination']['total_items'], 1)
        self.assertEqual(
            response.data['data'][0]['rate_per_gram'],
            '7200000.00',
        )

