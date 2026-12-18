
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from .models import Shop


class ShopDetailAPITests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='زروا', owner_name='مالک')
        self.user = User.objects.create_user(
            username='shop_api_test', password='TestPass123!',
            full_name='مالک', shop=self.shop,
        )
        self.client.force_authenticate(user=self.user)

    def test_get_shop_details(self):
        response = self.client.get('/api/v1/shop/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['name'], 'زروا')

    def test_non_owner_cannot_patch_shop_details(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])
        response = self.client.patch(
            '/api/v1/shop/', {'name': 'نباید تغییر کند'}, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, 'زروا')

    def test_patch_shop_details(self):
        response = self.client.patch(
            '/api/v1/shop/', {'name': 'زروا جدید', 'phone': '09120000000'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, 'زروا جدید')
