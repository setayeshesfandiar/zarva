
from rest_framework.test import APITestCase
from rest_framework import status

from apps.accounts.models import User
from apps.shops.models import Shop


class RegisterAPITests(APITestCase):
    url = '/api/v1/auth/register/'

    def valid_payload(self):
        return {
            'username': 'register_test_owner',
            'password': 'Qx!7mP#vL9sR2@kT',
            'password_confirm': 'Qx!7mP#vL9sR2@kT',
            'full_name': 'Test Owner',
            'shop_name': 'Test Gold Shop',
            'phone': '09120000000',
            'address': 'Tehran',
        }

    def test_successful_registration_creates_user_and_shop(self):
        response = self.client.post(
            self.url,
            self.valid_payload(),
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(username='register_test_owner')

        self.assertEqual(user.full_name, 'Test Owner')
        self.assertEqual(user.role, 'OWNER')
        self.assertIsNotNone(user.shop_id)

        self.assertEqual(user.shop.name, 'Test Gold Shop')
        self.assertEqual(user.shop.owner_name, 'Test Owner')
        self.assertTrue(user.shop.is_active)

        self.assertTrue(
            user.check_password('Qx!7mP#vL9sR2@kT')
        )

        self.assertNotEqual(
            user.password,
            'Qx!7mP#vL9sR2@kT'
        )

        self.assertIn('access', response.data['data'])
        self.assertIn('refresh', response.data['data'])

    def test_duplicate_username_is_rejected(self):
        User.objects.create_user(
            username='register_test_owner',
            password='ExistingPassword!2026',
            full_name='Existing Owner'
        )

        response = self.client.post(
            self.url,
            self.valid_payload(),
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Shop.objects.count(), 0)

    def test_password_confirmation_mismatch_is_rejected(self):
        payload = self.valid_payload()
        payload['password_confirm'] = 'DifferentPassword!2026'

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password_confirm', response.data['error']['details'])

        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Shop.objects.count(), 0)

    def test_weak_password_is_rejected(self):
        payload = self.valid_payload()
        payload['password'] = '123'
        payload['password_confirm'] = '123'

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data['error']['details'])

        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Shop.objects.count(), 0)

    def test_registered_user_can_login(self):
        register_response = self.client.post(
            self.url,
            self.valid_payload(),
            format='json'
        )

        self.assertEqual(
            register_response.status_code,
            status.HTTP_201_CREATED
        )

        login_response = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'register_test_owner',
                'password': 'Qx!7mP#vL9sR2@kT',
            },
            format='json'
        )

        self.assertEqual(
            login_response.status_code,
            status.HTTP_200_OK
        )

        self.assertIn('access', login_response.data['data'])
        self.assertIn('refresh', login_response.data['data'])
