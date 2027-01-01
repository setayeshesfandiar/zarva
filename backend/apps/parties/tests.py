
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status

from apps.shops.models import Shop
from .models import Party


class PartyAPICrossShopIsolationTests(APITestCase):

    def setUp(self):
        User = get_user_model()

        self.shop1 = Shop.objects.create(
            name='فروشگاه اول تست',
            default_karat=18,
        )
        self.shop2 = Shop.objects.create(
            name='فروشگاه دوم تست',
            default_karat=18,
        )

        self.user1 = User.objects.create_user(
            username='party_shop1_user',
            password='test-password-123',
            full_name='کاربر اول',
            shop=self.shop1,
            role='OWNER',
        )
        self.user2 = User.objects.create_user(
            username='party_shop2_user',
            password='test-password-456',
            full_name='کاربر دوم',
            shop=self.shop2,
            role='OWNER',
        )

        self.party1 = Party.objects.create(
            shop=self.shop1,
            full_name='مشتری فروشگاه اول',
            phone='09120000001',
            roles=['CUSTOMER'],
        )

        self.party2 = Party.objects.create(
            shop=self.shop2,
            full_name='مشتری فروشگاه دوم',
            phone='09120000002',
            roles=['CUSTOMER'],
        )

        self.list_url = '/api/v1/parties/'
        self.client.force_authenticate(user=self.user1)

    def test_list_only_returns_current_shop_parties(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [
            item['id'] for item in response.data['data']
        ]

        self.assertIn(self.party1.id, returned_ids)
        self.assertNotIn(self.party2.id, returned_ids)

    def test_other_shop_party_cannot_be_viewed(self):
        response = self.client.get(
            f'{self.list_url}{self.party2.id}/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_other_shop_party_cannot_be_edited(self):
        response = self.client.patch(
            f'{self.list_url}{self.party2.id}/',
            {'full_name': 'تغییر غیرمجاز'},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.party2.refresh_from_db()
        self.assertEqual(
            self.party2.full_name,
            'مشتری فروشگاه دوم',
        )

    def test_other_shop_party_cannot_be_replaced_with_put(self):
        response = self.client.put(
            f'{self.list_url}{self.party2.id}/',
            {
                'full_name': 'جایگزینی غیرمجاز',
                'phone': '09129999999',
                'roles': ['SUPPLIER'],
            },
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.party2.refresh_from_db()
        self.assertEqual(self.party2.full_name, 'مشتری فروشگاه دوم')
        self.assertEqual(self.party2.phone, '09120000002')
        self.assertEqual(self.party2.roles, ['CUSTOMER'])

    def test_create_party_uses_authenticated_user_shop(self):
        response = self.client.post(
            self.list_url,
            {
                'full_name': 'مشتری جدید',
                'phone': '09120000003',
                'roles': ['CUSTOMER'],
                'shop': self.shop2.id,
            },
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        party = Party.objects.get(id=response.data['data']['id'])

        self.assertEqual(party.shop_id, self.shop1.id)

    def test_inactive_party_is_not_in_list(self):
        inactive_party = Party.objects.create(
            shop=self.shop1,
            full_name='مشتری غیرفعال',
            roles=['CUSTOMER'],
            is_active=False,
        )

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [
            item['id'] for item in response.data['data']
        ]

        self.assertNotIn(inactive_party.id, returned_ids)
    
    def test_filter_by_customer_role(self):
        supplier = Party.objects.create(
            shop=self.shop1,
            full_name='تامین کننده تست',
            roles=['SUPPLIER'],
        )

        response = self.client.get(
            self.list_url,
            {'role': 'CUSTOMER'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [
            item['id'] for item in response.data['data']
        ]

        self.assertIn(self.party1.id, returned_ids)
        self.assertNotIn(supplier.id, returned_ids)

    def test_search_by_name(self):
        response = self.client.get(
            self.list_url,
            {'search': 'مشتری فروشگاه اول'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [
            item['id'] for item in response.data['data']
        ]

        self.assertIn(self.party1.id, returned_ids)
        self.assertNotIn(self.party2.id, returned_ids)

    def test_search_by_phone(self):
        response = self.client.get(
            self.list_url,
            {'search': '09120000001'},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        returned_ids = [
            item['id'] for item in response.data['data']
        ]

        self.assertIn(self.party1.id, returned_ids)

    def test_page_size_is_supported(self):
        for index in range(5):
            Party.objects.create(
                shop=self.shop1,
                full_name=f'مشتری صفحه بندی {index}',
                roles=['CUSTOMER'],
            )

        response = self.client.get(
            self.list_url,
            {'page_size': 2},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['data']), 2)
        self.assertEqual(response.data['pagination']['page_size'], 2)

    def test_invalid_role_is_rejected(self):
        response = self.client.get(
            self.list_url,
            {'role': 'INVALID_ROLE'},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_own_party_detail_is_available(self):
        response = self.client.get(
            f'{self.list_url}{self.party1.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['id'], self.party1.id)

    def test_party_can_be_created(self):
        response = self.client.post(
            self.list_url,
            {
                'full_name': 'مشتری جدید تست',
                'roles': ['CUSTOMER'],
            },
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

    def test_party_can_be_updated_with_patch(self):
        response = self.client.patch(
            f'{self.list_url}{self.party1.id}/',
            {'full_name': 'نام ویرایش شده'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.party1.refresh_from_db()
        self.assertEqual(self.party1.full_name, 'نام ویرایش شده')


class StaffPartyEditPermissionTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.shop = Shop.objects.create(name='فروشگاه تست مجوز ویرایش')
        self.staff = User.objects.create_user(
            username='party_edit_staff',
            password='TestPass123!',
            full_name='کارمند',
            shop=self.shop,
            role='STAFF',
        )
        self.party = Party.objects.create(
            shop=self.shop,
            full_name='نام اولیه',
            phone='09120000000',
            roles=['CUSTOMER'],
        )
        self.client.force_authenticate(user=self.staff)

    def test_staff_cannot_patch_party(self):
        response = self.client.patch(
            f'/api/v1/parties/{self.party.id}/',
            {'full_name': 'تغییر غیرمجاز'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')
        self.party.refresh_from_db()
        self.assertEqual(self.party.full_name, 'نام اولیه')

    def test_staff_cannot_replace_party(self):
        response = self.client.put(
            f'/api/v1/parties/{self.party.id}/',
            {
                'full_name': 'جایگزینی غیرمجاز',
                'phone': '09129999999',
                'roles': ['SUPPLIER'],
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')
        self.party.refresh_from_db()
        self.assertEqual(self.party.full_name, 'نام اولیه')
        self.assertEqual(self.party.phone, '09120000000')
