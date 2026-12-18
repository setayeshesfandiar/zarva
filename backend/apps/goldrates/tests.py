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
