
from rest_framework.test import APITestCase
from rest_framework import status

from apps.accounts.models import User, TrustedDevice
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

        self.assertEqual(
            TrustedDevice.objects.filter(
                user=user,
                is_active=True
            ).count(),
            1
        )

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
                'device_id': 'login-test-device',
                'device_name': 'Test Browser',
            },
            format='json'
        )

        self.assertEqual(
            login_response.status_code,
            status.HTTP_200_OK
        )

        self.assertIn('access', login_response.data['data'])
        self.assertIn('refresh', login_response.data['data'])


class DeviceManagementAPITests(APITestCase):
    login_url = '/api/v1/auth/login/'
    devices_url = '/api/v1/auth/devices/'
    me_url = '/api/v1/auth/me/'
    refresh_url = '/api/v1/auth/refresh/'
    logout_all_url = '/api/v1/auth/devices/logout-all/'
    change_password_url = '/api/v1/auth/change-password/'

    password = 'Qx!7mP#vL9sR2@kT'

    def setUp(self):
        self.shop = Shop.objects.create(
            name='Device Test Shop',
            owner_name='Device Test Owner',
            phone='09120000000',
            address='Tehran',
        )

        self.user = User.objects.create_user(
            username='device_test_owner',
            password=self.password,
            full_name='Device Test Owner',
            shop=self.shop,
            role='OWNER',
        )

    def login_device(self, device_id, device_name):
        response = self.client.post(
            self.login_url,
            {
                'username': self.user.username,
                'password': self.password,
                'device_id': device_id,
                'device_name': device_name,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        return response.data['data']

    def authenticate_access(self, access):
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {access}'
        )

    def test_two_devices_can_login_simultaneously(self):
        first = self.login_device('device-1', 'Chrome')
        second = self.login_device('device-2', 'Firefox')

        self.assertNotEqual(first['access'], second['access'])

        devices = TrustedDevice.objects.filter(
            user=self.user,
            is_active=True
        )

        self.assertEqual(devices.count(), 2)

    def test_device_list_returns_all_active_devices(self):
        self.login_device('device-1', 'Chrome')
        self.login_device('device-2', 'Firefox')

        response = self.client.post(
            self.login_url,
            {
                'username': self.user.username,
                'password': self.password,
                'device_id': 'device-3',
                'device_name': 'Edge',
            },
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        access = response.data['data']['access']
        self.authenticate_access(access)

        response = self.client.get(self.devices_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['data']), 3)

        names = {
            device['device_name']
            for device in response.data['data']
        }

        self.assertEqual(names, {'Chrome', 'Firefox', 'Edge'})

    def test_revoking_one_device_does_not_logout_other_device(self):
        first = self.login_device('device-1', 'Chrome')
        second = self.login_device('device-2', 'Firefox')

        first_device = TrustedDevice.objects.get(
            user=self.user,
            device_id='device-1',
            is_active=True
        )

        # دستگاه دوم، دستگاه اول را لغو می‌کند.
        self.authenticate_access(second['access'])

        response = self.client.delete(
            f'{self.devices_url}{first_device.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Access Token دستگاه اول باید دیگر معتبر نباشد.
        self.authenticate_access(first['access'])

        response = self.client.get(self.me_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        # دستگاه دوم باید همچنان معتبر باشد.
        self.authenticate_access(second['access'])

        response = self.client.get(self.me_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_logout_all_devices_invalidates_all_sessions(self):
        first = self.login_device('device-1', 'Chrome')
        second = self.login_device('device-2', 'Firefox')

        self.authenticate_access(first['access'])

        response = self.client.post(
            self.logout_all_url,
            {},
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            TrustedDevice.objects.filter(
                user=self.user,
                is_active=True
            ).count(),
            0
        )

        for token in [first['access'], second['access']]:
            self.authenticate_access(token)

            response = self.client.get(self.me_url)

            self.assertEqual(
                response.status_code,
                status.HTTP_401_UNAUTHORIZED
            )

    def test_refresh_token_rotation_rejects_old_token(self):
        tokens = self.login_device('device-1', 'Chrome')

        old_refresh = tokens['refresh']

        response = self.client.post(
            self.refresh_url,
            {'refresh': old_refresh},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        new_refresh = response.data['data']['refresh']

        self.assertNotEqual(old_refresh, new_refresh)

        # استفاده مجدد از Refresh Token قبلی باید رد شود.
        response = self.client.post(
            self.refresh_url,
            {'refresh': old_refresh},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        # Refresh Token جدید باید معتبر باشد.
        response = self.client.post(
            self.refresh_url,
            {'refresh': new_refresh},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

    def test_password_change_invalidates_old_sessions(self):
        tokens = self.login_device('device-1', 'Chrome')

        self.authenticate_access(tokens['access'])

        response = self.client.post(
            self.change_password_url,
            {
                'current_password': self.password,
                'new_password': 'NewStrongPassword!2026',
                'password_confirm': 'NewStrongPassword!2026',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        self.assertTrue(
            self.user.__class__.objects.get(
                pk=self.user.pk
            ).check_password('NewStrongPassword!2026')
        )

        # Access Token قدیمی دیگر معتبر نیست.
        self.authenticate_access(tokens['access'])

        response = self.client.get(self.me_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        # Refresh Token قدیمی نیز باید رد شود.
        response = self.client.post(
            self.refresh_url,
            {'refresh': tokens['refresh']},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
