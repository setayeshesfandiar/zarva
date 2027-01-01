
from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase
from rest_framework import status

from apps.accounts.models import User, TrustedDevice
from apps.auditlog.models import AuditLog
from apps.shops.models import Shop


class RegisterAPITests(APITestCase):
    url = '/api/v1/auth/register/'

    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        response = self.client.get('/api/v1/auth/csrf/')
        self.client.defaults['HTTP_X_CSRFTOKEN'] = (
            response.data['data']['csrfToken']
        )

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

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)

        user = User.objects.get(username='register_test_owner')

        self.assertEqual(user.full_name, 'Test Owner')
        self.assertEqual(user.role, 'OWNER')
        self.assertIsNotNone(user.shop_id)

        self.assertEqual(user.shop.name, 'Test Gold Shop')
        self.assertEqual(user.shop.owner_name, 'Test Owner')
        self.assertTrue(user.shop.is_active)
        self.assertEqual(
            user.shop.license_status,
            Shop.LicenseStatus.PENDING,
        )

        self.assertTrue(
            user.check_password('Qx!7mP#vL9sR2@kT')
        )

        self.assertNotEqual(
            user.password,
            'Qx!7mP#vL9sR2@kT'
        )

        self.assertNotIn('access', response.data['data'])
        self.assertNotIn('refresh', response.data['data'])
        self.assertNotIn('zarva_access', response.cookies)
        self.assertNotIn('zarva_refresh', response.cookies)
        self.assertFalse(
            TrustedDevice.objects.filter(user=user, is_active=True).exists()
        )
        event = AuditLog.objects.get(
            entity_type='accounts.SecurityEvent',
            changes__event='registration_submitted',
        )
        self.assertEqual(event.actor, user)
        self.assertNotIn('access', event.changes)
        self.assertNotIn('refresh', event.changes)

    def test_registration_ignores_client_supplied_role_and_shop_id(self):
        other_shop = Shop.objects.create(name='Attacker Target Shop')
        payload = self.valid_payload()
        payload.update({
            'role': 'ADMIN',
            'shop': other_shop.pk,
            'shop_id': other_shop.pk,
        })

        response = self.client.post(
            self.url,
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        user = User.objects.get(username='register_test_owner')
        self.assertEqual(user.role, 'OWNER')
        self.assertNotEqual(user.shop_id, other_shop.pk)
        self.assertEqual(Shop.objects.count(), 2)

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

    def test_registration_rejects_username_case_insensitive_duplicate(self):
        User.objects.create_user(
            username='casecollision',
            password='ExistingPassword!2027',
            full_name='Existing User',
        )
        payload = self.valid_payload()
        payload['username'] = 'CaseCollision'
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.filter(username__iexact='casecollision').count(), 1)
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
            status.HTTP_202_ACCEPTED
        )

        pending_login = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'REGISTER_TEST_OWNER',
                'password': 'Qx!7mP#vL9sR2@kT',
                'device_id': 'login-test-device',
                'device_name': 'Test Browser',
            },
            format='json'
        )
        self.assertEqual(
            pending_login.status_code,
            status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            pending_login.data['error']['code'],
            'LICENSE_NOT_ACTIVE',
        )

        user = User.objects.get(username='register_test_owner')
        user.shop.license_status = Shop.LicenseStatus.ACTIVE
        user.shop.save(update_fields=['license_status'])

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

        self.assertNotIn('access', login_response.data['data'])
        self.assertNotIn('refresh', login_response.data['data'])
        self.assertIn('zarva_access', login_response.cookies)
        self.assertIn('zarva_refresh', login_response.cookies)


class DeviceManagementAPITests(APITestCase):
    login_url = '/api/v1/auth/login/'
    devices_url = '/api/v1/auth/devices/'
    me_url = '/api/v1/auth/me/'
    refresh_url = '/api/v1/auth/refresh/'
    logout_all_url = '/api/v1/auth/devices/logout-all/'
    change_password_url = '/api/v1/auth/change-password/'

    password = 'Qx!7mP#vL9sR2@kT'

    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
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

        response = self.client.get('/api/v1/auth/csrf/')
        self.client.defaults['HTTP_X_CSRFTOKEN'] = (
            response.data['data']['csrfToken']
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

        self.client.defaults['HTTP_X_CSRFTOKEN'] = response.cookies[
            'csrftoken'
        ].value
        return {
            'access': response.cookies['zarva_access'].value,
            'refresh': response.cookies['zarva_refresh'].value,
        }

    def authenticate_access(self, access):
        self.client.cookies['zarva_access'] = access
        csrf = self.client.cookies.get('csrftoken')
        if csrf:
            self.client.defaults['HTTP_X_CSRFTOKEN'] = csrf.value

    def test_two_devices_can_login_simultaneously(self):
        first = self.login_device('device-1', 'Chrome')
        second = self.login_device('device-2', 'Firefox')

        self.assertNotEqual(first['access'], second['access'])

        devices = TrustedDevice.objects.filter(
            user=self.user,
            is_active=True
        )

        self.assertEqual(devices.count(), 2)

    def test_access_token_rejected_for_inactive_shop(self):
        tokens = self.login_device('deactivation-device', 'Chrome')
        self.authenticate_access(tokens['access'])
        self.shop.is_active = False
        self.shop.save(update_fields=['is_active'])
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_access_token_is_rejected_when_shop_license_is_suspended(self):
        tokens = self.login_device('license-device', 'Chrome')
        self.authenticate_access(tokens['access'])

        self.shop.license_status = Shop.LicenseStatus.SUSPENDED
        self.shop.save(update_fields=['license_status'])

        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_staff_access_is_blocked_on_suspension_and_restored_on_reactivation(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])

        tokens = self.login_device('staff-license-device', 'Chrome')
        self.authenticate_access(tokens['access'])

        self.shop.license_status = Shop.LicenseStatus.SUSPENDED
        self.shop.save(update_fields=['license_status'])

        suspended_response = self.client.get(self.me_url)
        self.assertEqual(
            suspended_response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        self.shop.license_status = Shop.LicenseStatus.ACTIVE
        self.shop.save(update_fields=['license_status'])

        reactivated_response = self.client.get(self.me_url)
        self.assertEqual(
            reactivated_response.status_code,
            status.HTTP_200_OK,
            reactivated_response.data
        )

    def test_refresh_token_is_rejected_when_shop_license_is_suspended(self):
        tokens = self.login_device('license-refresh-device', 'Chrome')
        self.shop.license_status = Shop.LicenseStatus.SUSPENDED
        self.shop.save(update_fields=['license_status'])

        self.client.cookies['zarva_refresh'] = tokens['refresh']
        response = self.client.post(self.refresh_url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_device_list_returns_all_active_devices(self):
        self.login_device('device-1', 'Chrome')
        self.login_device('device-2', 'Firefox')

        third = self.login_device('device-3', 'Edge')
        self.authenticate_access(third['access'])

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
        event = AuditLog.objects.get(
            entity_type='accounts.SecurityEvent',
            changes__event='logout_all',
        )
        self.assertEqual(event.actor, self.user)
        self.assertEqual(event.changes['details']['revoked_session_count'], 2)

        for token in [first['access'], second['access']]:
            self.authenticate_access(token)

            response = self.client.get(self.me_url)

            self.assertEqual(
                response.status_code,
                status.HTTP_401_UNAUTHORIZED
            )

    def test_cookie_authenticated_mutations_require_csrf(self):
        self.login_device('csrf-device', 'Chrome')
        self.client.defaults.pop('HTTP_X_CSRFTOKEN', None)

        response = self.client.post(
            self.logout_all_url,
            {},
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        csrf = self.client.cookies['csrftoken'].value
        self.client.defaults['HTTP_X_CSRFTOKEN'] = csrf
        response = self.client.post(
            self.logout_all_url,
            {},
            format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_refresh_token_rotation_rejects_old_token(self):
        tokens = self.login_device('device-1', 'Chrome')

        old_refresh = tokens['refresh']

        self.client.cookies['zarva_refresh'] = old_refresh
        response = self.client.post(
            self.refresh_url,
            {},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
            response.data
        )

        new_refresh = response.cookies['zarva_refresh'].value

        self.assertNotEqual(old_refresh, new_refresh)
        self.client.defaults['HTTP_X_CSRFTOKEN'] = response.cookies[
            'csrftoken'
        ].value

        # استفاده مجدد از Refresh Token قبلی باید رد شود.
        self.client.cookies['zarva_refresh'] = old_refresh
        response = self.client.post(
            self.refresh_url,
            {},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        # Refresh Token جدید باید معتبر باشد.
        self.client.cookies['zarva_refresh'] = new_refresh
        response = self.client.post(
            self.refresh_url,
            {},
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

        security_event = AuditLog.objects.get(
            entity_type='accounts.SecurityEvent',
            changes__event='password_changed',
        )
        self.assertEqual(security_event.actor, self.user)
        self.assertNotIn('password', security_event.changes)

        # Access Token قدیمی دیگر معتبر نیست.
        self.authenticate_access(tokens['access'])

        response = self.client.get(self.me_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

        # Refresh Token قدیمی نیز باید رد شود.
        self.client.cookies['zarva_refresh'] = tokens['refresh']
        response = self.client.post(
            self.refresh_url,
            {},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )


class SecurityEventAuditTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        self.shop = Shop.objects.create(name='Security Event Shop')
        self.user = User.objects.create_user(
            username='security_event_owner',
            password='Qx!7mP#vL9sR2@kT',
            full_name='Security Event Owner',
            shop=self.shop,
            role='OWNER',
        )
        csrf_response = self.client.get('/api/v1/auth/csrf/')
        self.client.defaults['HTTP_X_CSRFTOKEN'] = csrf_response.data['data']['csrfToken']

    def test_login_event_is_recorded_without_credentials(self):
        response = self.client.post(
            '/api/v1/auth/login/',
            {'username': self.user.username, 'password': 'Qx!7mP#vL9sR2@kT', 'device_id': 'audit-login-device'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        event = AuditLog.objects.get(
            entity_type='accounts.SecurityEvent',
            changes__event='login_success',
        )
        self.assertEqual(event.actor, self.user)
        self.assertNotIn('password', event.changes)
        self.assertNotIn('access', event.changes)
        self.assertNotIn('refresh', event.changes)

    def test_failed_login_is_audited_without_raw_username(self):
        response = self.client.post(
            '/api/v1/auth/login/',
            {'username': 'unknown-account@example.test', 'password': 'wrong-password'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        event = AuditLog.objects.get(
            entity_type='accounts.SecurityEvent',
            changes__event='login_failed',
        )
        self.assertIsNone(event.actor_id)
        self.assertNotIn('username', event.changes)
        self.assertNotIn('password', event.changes)
        self.assertEqual(len(event.changes['username_hash']), 64)

    def test_replacing_same_device_session_is_audited(self):
        from apps.accounts.services import issue_device_tokens
        issue_device_tokens(self.user, 'same-device', 'Browser')
        issue_device_tokens(self.user, 'same-device', 'Browser')
        event = AuditLog.objects.get(
            entity_type='accounts.SecurityEvent',
            changes__event='session_replaced',
        )
        self.assertEqual(event.actor, self.user)
        self.assertEqual(event.changes['details']['replaced_session_count'], 1)


class StaffManagementAPITests(APITestCase):
    url = '/api/v1/auth/staff/'
    password = 'Qx!7mP#vL9sR2@kT'

    def setUp(self):
        self.shop = Shop.objects.create(
            name='Owner Shop',
            license_status=Shop.LicenseStatus.ACTIVE,
        )
        self.owner = User.objects.create_user(
            username='staff_owner',
            password=self.password,
            full_name='Shop Owner',
            shop=self.shop,
            role='OWNER',
        )
        self.client.force_authenticate(self.owner)

    def valid_payload(self):
        return {
            'username': 'new_staff_member',
            'password': 'StaffStrong!Password2026',
            'password_confirm': 'StaffStrong!Password2026',
            'full_name': 'New Staff',
        }

    def test_owner_can_create_staff_in_own_shop(self):
        response = self.client.post(
            self.url,
            self.valid_payload(),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        staff = User.objects.get(username='new_staff_member')
        self.assertEqual(staff.role, 'STAFF')
        self.assertEqual(staff.shop_id, self.shop.id)
        self.assertTrue(staff.is_active)
        self.assertTrue(staff.check_password('StaffStrong!Password2026'))

    def test_owner_can_list_only_own_staff(self):
        own_staff = User.objects.create_user(
            username='own_staff',
            password=self.password,
            full_name='Own Staff',
            shop=self.shop,
            role='STAFF',
        )
        other_shop = Shop.objects.create(name='Other Shop')
        User.objects.create_user(
            username='other_shop_staff',
            password=self.password,
            full_name='Other Staff',
            shop=other_shop,
            role='STAFF',
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item['id'] for item in response.data['data']], [own_staff.id])

    def test_staff_cannot_create_or_list_staff(self):
        staff = User.objects.create_user(
            username='staff_cannot_manage',
            password=self.password,
            full_name='Staff User',
            shop=self.shop,
            role='STAFF',
        )
        self.client.force_authenticate(staff)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.post(self.url, self.valid_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(User.objects.filter(username='new_staff_member').exists())

    def test_owner_cannot_manage_staff_from_another_shop(self):
        other_shop = Shop.objects.create(name='Other Shop')
        other_staff = User.objects.create_user(
            username='other_staff_member',
            password=self.password,
            full_name='Other Staff',
            shop=other_shop,
            role='STAFF',
        )
        response = self.client.patch(
            f'{self.url}{other_staff.id}/',
            {'is_active': False},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        other_staff.refresh_from_db()
        self.assertTrue(other_staff.is_active)

    def test_owner_can_deactivate_and_reactivate_staff(self):
        staff = User.objects.create_user(
            username='toggle_staff_member',
            password=self.password,
            full_name='Toggle Staff',
            shop=self.shop,
            role='STAFF',
        )
        response = self.client.patch(
            f'{self.url}{staff.id}/',
            {'is_active': False},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        staff.refresh_from_db()
        self.assertFalse(staff.is_active)

        response = self.client.patch(
            f'{self.url}{staff.id}/',
            {'is_active': True},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        staff.refresh_from_db()
        self.assertTrue(staff.is_active)

    def test_staff_creation_rejects_username_case_insensitive_duplicate(self):
        User.objects.create_user(
            username='existing_staff_name',
            password=self.password,
            full_name='Existing User',
        )
        payload = self.valid_payload()
        payload['username'] = 'Existing_Staff_Name'
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.filter(username__iexact='existing_staff_name').count(), 1)

    def test_staff_creation_rejects_duplicate_global_username(self):
        User.objects.create_user(
            username='new_staff_member',
            password=self.password,
            full_name='Existing User',
        )
        response = self.client.post(
            self.url,
            self.valid_payload(),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            User.objects.filter(username='new_staff_member').count(),
            1,
        )



class AuthenticationThrottleAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        csrf_response = self.client.get('/api/v1/auth/csrf/')
        self.client.defaults['HTTP_X_CSRFTOKEN'] = (
            csrf_response.data['data']['csrfToken']
        )

    def assert_endpoint_is_throttled(self, url, payload, allowed_requests):
        response = None
        for _ in range(allowed_requests + 1):
            response = self.client.post(url, payload, format='json')

        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

    def test_login_endpoint_enforces_scoped_rate_limit(self):
        self.assert_endpoint_is_throttled(
            '/api/v1/auth/login/',
            {
                'username': 'throttle-test-user',
                'password': 'WrongPassword!2026',
                'device_id': 'throttle-test-device',
                'device_name': 'Test Browser',
            },
            allowed_requests=5,
        )

    def test_registration_endpoint_enforces_scoped_rate_limit(self):
        self.assert_endpoint_is_throttled(
            '/api/v1/auth/register/',
            {},
            allowed_requests=3,
        )

    def test_refresh_endpoint_enforces_scoped_rate_limit(self):
        self.assert_endpoint_is_throttled(
            '/api/v1/auth/refresh/',
            {},
            allowed_requests=30,
        )


    def test_login_is_throttled_per_username_across_different_client_ips(self):
        response = None
        for index in range(6):
            response = self.client.post(
                '/api/v1/auth/login/',
                {'username': 'victim@example.test', 'password': 'wrong-password'},
                format='json',
                REMOTE_ADDR=f'192.0.2.{index + 1}',
            )
        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
            response.data,
        )
