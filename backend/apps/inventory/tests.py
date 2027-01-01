
from decimal import Decimal

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, skipUnlessDBFeature
from rest_framework.test import APIClient


from django.test import TestCase
from django.core.exceptions import ValidationError

from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.shops.models import Shop
from apps.parties.models import Party
from apps.closing.models import DailyClosing
from django.utils import timezone
from apps.inventory.models import InventoryItem, InventoryMovement


class InventoryAPITests(APITestCase):

    def setUp(self):
        self.shop = Shop.objects.create(name='فروشگاه تست زروا')
        self.other_shop = Shop.objects.create(name='فروشگاه دوم')

        self.user = User.objects.create_user(
            username='inventory_test',
            password='TestPass123!',
            full_name='کاربر تست',
            shop=self.shop
        )

        self.other_user = User.objects.create_user(
            username='other_inventory_test',
            password='TestPass123!',
            full_name='کاربر فروشگاه دوم',
            shop=self.other_shop
        )

        self.party = Party.objects.create(
            shop=self.shop,
            full_name='مشتری تست',
            roles=['CUSTOMER']
        )

        self.other_party = Party.objects.create(
            shop=self.other_shop,
            full_name='مشتری فروشگاه دوم',
            roles=['CUSTOMER']
        )

        self.client.force_authenticate(user=self.user)

        self.products_url = '/api/v1/products/'
        self.summary_url = '/api/v1/inventory/summary/'
        self.movements_url = '/api/v1/inventory/movements/'
        self.adjustments_url = '/api/v1/inventory/adjustments/'
        self.opening_balances_url = (
            '/api/v1/inventory/opening-balances/'
        )

    def create_product(
        self,
        name='انگشتر تست',
        ownership_type='SHOP_OWNED',
        owner_party=None,
        purity=750,
        category='NEW_GOLD'
    ):
        return InventoryItem.objects.create(
            shop=self.shop,
            name=name,
            category=category,
            purity=purity,
            weight_grams=Decimal('2.500'),
            quantity=1,
            ownership_type=ownership_type,
            owner_party=owner_party
        )

    def create_movement(
        self,
        product,
        quantity=1,
        weight=Decimal('2.500'),
        movement_type='OPENING_BALANCE'
    ):
        return InventoryMovement.objects.create(
            shop=self.shop,
            product=product,
            movement_type=movement_type,
            quantity_change=quantity,
            weight_change_grams=weight,
            created_by=self.user
        )

    def test_inventory_movement_rejects_product_from_another_shop(self):
        other_product = InventoryItem.objects.create(
            shop=self.other_shop,
            name='محصول فروشگاه دیگر',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('2.000'),
            quantity=1,
        )

        with self.assertRaises(ValidationError):
            InventoryMovement.objects.create(
                shop=self.shop,
                product=other_product,
                movement_type='ADJUSTMENT',
                quantity_change=1,
                weight_change_grams=Decimal('2.000'),
                created_by=self.user,
            )

    def test_inventory_movement_rejects_party_from_another_shop(self):
        product = self.create_product()

        with self.assertRaises(ValidationError):
            InventoryMovement.objects.create(
                shop=self.shop,
                product=product,
                movement_type='ADJUSTMENT',
                quantity_change=1,
                weight_change_grams=Decimal('2.000'),
                party=self.other_party,
                created_by=self.user,
            )

    def test_create_shop_owned_product(self):
        response = self.client.post(
            self.products_url,
            {
                'name': 'گردنبند تست',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '3.500',
                'ownership_type': 'SHOP_OWNED',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertTrue(
            InventoryItem.objects.filter(
                shop=self.shop,
                name='گردنبند تست',
                ownership_type='SHOP_OWNED',
                owner_party__isnull=True
            ).exists()
        )

    def test_create_consigned_product_with_valid_owner(self):
        response = self.client.post(
            self.products_url,
            {
                'name': 'النگوی امانی',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '4.000',
                'ownership_type': 'CONSIGNED',
                'owner_party': self.party.id,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        product = InventoryItem.objects.get(
            name='النگوی امانی',
            shop=self.shop
        )

        self.assertEqual(product.ownership_type, 'CONSIGNED')
        self.assertEqual(product.owner_party, self.party)

    def test_consigned_product_requires_owner(self):
        response = self.client.post(
            self.products_url,
            {
                'name': 'طلای امانی بدون مالک',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '2.000',
                'ownership_type': 'CONSIGNED',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            InventoryItem.objects.filter(
                name='طلای امانی بدون مالک'
            ).exists()
        )

    def test_product_cannot_use_owner_from_another_shop(self):
        response = self.client.post(
            self.products_url,
            {
                'name': 'طلای امانی نامعتبر',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '2.000',
                'ownership_type': 'CONSIGNED',
                'owner_party': self.other_party.id,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_product_with_movements_cannot_change_purity(self):
        product = self.create_product()
        self.create_movement(product)

        response = self.client.patch(
            f'{self.products_url}{product.id}/',
            {'purity': 916},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT
        )

        product.refresh_from_db()
        self.assertEqual(product.purity, 750)

    def test_product_with_movements_cannot_change_ownership(self):
        product = self.create_product()
        self.create_movement(product)

        response = self.client.patch(
            f'{self.products_url}{product.id}/',
            {
                'ownership_type': 'CONSIGNED',
                'owner_party': self.party.id,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT
        )

        product.refresh_from_db()
        self.assertEqual(product.ownership_type, 'SHOP_OWNED')
        self.assertIsNone(product.owner_party)

    def test_product_without_movements_can_be_edited(self):
        product = self.create_product()

        response = self.client.patch(
            f'{self.products_url}{product.id}/',
            {'name': 'نام ویرایش‌شده'},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        product.refresh_from_db()
        self.assertEqual(product.name, 'نام ویرایش‌شده')

    def test_product_from_another_shop_is_not_accessible(self):
        other_product = InventoryItem.objects.create(
            shop=self.other_shop,
            name='محصول فروشگاه دوم',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('2.000'),
            quantity=1
        )

        response = self.client.get(
            f'{self.products_url}{other_product.id}/'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_inventory_adjustment_is_rejected_after_day_is_closed(self):
        product = self.create_product()
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=timezone.localdate(),
            closed_by=self.user,
        )

        response = self.client.post(
            self.adjustments_url,
            {
                'product_id': product.id,
                'quantity_change': 1,
                'weight_change_grams': '1.000',
                'reason': 'نباید بعد از بستن روز ثبت شود',
            },
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertFalse(InventoryMovement.objects.filter(
            product=product, movement_type='ADJUSTMENT'
        ).exists())

    def test_staff_cannot_create_inventory_adjustment(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])
        product = self.create_product()

        response = self.client.post(
            self.adjustments_url,
            {
                'product_id': product.id,
                'quantity_change': 1,
                'weight_change_grams': '1.250',
                'reason': 'اصلاح موجودی توسط کارمند',
            },
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')
        self.assertFalse(InventoryMovement.objects.filter(product=product, movement_type='ADJUSTMENT').exists())

    def test_inventory_adjustment_rejects_inconsistent_quantity_and_weight_signs(self):
        product = self.create_product()
        response = self.client.post(
            self.adjustments_url,
            {
                'product_id': product.id,
                'quantity_change': -1,
                'weight_change_grams': '1.000',
                'reason': 'علامت ناسازگار',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(InventoryMovement.objects.filter(
            product=product, movement_type='ADJUSTMENT'
        ).exists())

    def test_inventory_adjustment_creates_movement(self):
        product = self.create_product()

        response = self.client.post(
            self.adjustments_url,
            {
                'product_id': product.id,
                'quantity_change': 2,
                'weight_change_grams': '5.000',
                'reason': 'اصلاح موجودی تست',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        movement = InventoryMovement.objects.get(
            product=product,
            movement_type='ADJUSTMENT'
        )

        self.assertEqual(movement.quantity_change, 2)
        self.assertEqual(
            movement.weight_change_grams,
            Decimal('5.000')
        )
        self.assertEqual(movement.created_by, self.user)

    def test_inventory_adjustment_cannot_make_stock_negative(self):
        product = self.create_product()
        self.create_movement(
            product,
            quantity=1,
            weight=Decimal('2.500')
        )

        response = self.client.post(
            self.adjustments_url,
            {
                'product_id': product.id,
                'quantity_change': -2,
                'weight_change_grams': '-3.000',
                'reason': 'کاهش نامعتبر موجودی',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_409_CONFLICT
        )

        self.assertEqual(
            InventoryMovement.objects.filter(
                product=product,
                movement_type='ADJUSTMENT'
            ).count(),
            0
        )

    def test_inventory_summary_includes_owned_and_consigned_weights(self):
        owned_product = self.create_product(
            name='طلای متعلق به مغازه'
        )

        consigned_product = self.create_product(
            name='طلای امانی',
            ownership_type='CONSIGNED',
            owner_party=self.party
        )

        self.create_movement(
            owned_product,
            quantity=2,
            weight=Decimal('5.000')
        )

        self.create_movement(
            consigned_product,
            quantity=3,
            weight=Decimal('7.500')
        )

        response = self.client.get(self.summary_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        data = response.data['data']

        self.assertEqual(data['shop_owned_items'], 2)
        self.assertEqual(data['consigned_items'], 3)
        self.assertEqual(data['total_items'], 5)

        self.assertEqual(
            Decimal(data['total_shop_owned_weight_grams']),
            Decimal('5.000')
        )

        self.assertEqual(
            Decimal(data['total_consigned_weight_grams']),
            Decimal('7.500')
        )

        self.assertEqual(
            Decimal(data['total_weight_grams']),
            Decimal('12.500')
        )

    def test_inventory_summary_excludes_other_shop_movements(self):
        own_product = self.create_product(name='موجودی فروشگاه خودم')
        self.create_movement(
            own_product,
            quantity=2,
            weight=Decimal('4.000')
        )

        other_product = InventoryItem.objects.create(
            shop=self.other_shop,
            name='موجودی فروشگاه دیگر',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('9.000'),
            quantity=5,
        )
        InventoryMovement.objects.create(
            shop=self.other_shop,
            product=other_product,
            movement_type='OPENING_BALANCE',
            quantity_change=5,
            weight_change_grams=Decimal('45.000'),
            created_by=self.other_user,
        )

        response = self.client.get(self.summary_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data['data']
        self.assertEqual(data['total_items'], 2)
        self.assertEqual(
            Decimal(data['total_weight_grams']),
            Decimal('4.000')
        )

    def test_product_list_only_returns_current_shop_products(self):
        self.create_product(name='محصول فروشگاه اول')

        InventoryItem.objects.create(
            shop=self.other_shop,
            name='محصول فروشگاه دوم',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('3.000'),
            quantity=1
        )

        response = self.client.get(self.products_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        names = [
            item['name']
            for item in response.data['data']
        ]

        self.assertIn('محصول فروشگاه اول', names)
        self.assertNotIn('محصول فروشگاه دوم', names)

    def test_other_shop_cannot_edit_product(self):
        other_product = InventoryItem.objects.create(
            shop=self.other_shop,
            name='کالای فروشگاه دوم',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('2.000'),
            quantity=1
        )

        response = self.client.patch(
            f'{self.products_url}{other_product.id}/',
            {'name': 'تغییر غیرمجاز'},
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        other_product.refresh_from_db()
        self.assertEqual(other_product.name, 'کالای فروشگاه دوم')

    def test_other_shop_cannot_adjust_product_stock(self):
        product = self.create_product()

        self.client.force_authenticate(user=self.other_user)

        response = self.client.post(
            self.adjustments_url,
            {
                'product_id': product.id,
                'quantity_change': 1,
                'weight_change_grams': '1.000',
                'reason': 'تست دسترسی بین فروشگاه‌ها',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertFalse(
            InventoryMovement.objects.filter(
                product=product,
                movement_type='ADJUSTMENT'
            ).exists()
        )

    def test_other_shop_cannot_view_inventory_movements(self):
        product = self.create_product()
        self.create_movement(product)

        self.client.force_authenticate(user=self.other_user)

        response = self.client.get(self.movements_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )
        self.assertEqual(response.data['data'], [])

    # --------------------------------------------------
    # Opening Balance Tests
    # --------------------------------------------------

    def test_opening_balance_is_rejected_after_day_is_closed(self):
        DailyClosing.objects.create(
            shop=self.shop,
            closing_date=timezone.localdate(),
            closed_by=self.user,
        )

        response = self.client.post(
            self.opening_balances_url,
            {
                'name': 'موجودی بعد از بستن روز',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '5.000',
                'quantity': 1,
                'ownership_type': 'SHOP_OWNED',
            },
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertFalse(InventoryItem.objects.filter(
            shop=self.shop, name='موجودی بعد از بستن روز'
        ).exists())
        self.assertFalse(InventoryMovement.objects.filter(
            shop=self.shop, movement_type='OPENING_BALANCE'
        ).exists())

    def test_create_shop_owned_opening_balance(self):
        response = self.client.post(
            self.opening_balances_url,
            {
                'name': 'موجودی اولیه انگشتر',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '5.000',
                'quantity': 2,
                'ownership_type': 'SHOP_OWNED',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        product = InventoryItem.objects.get(
            shop=self.shop,
            name='موجودی اولیه انگشتر'
        )

        movement = InventoryMovement.objects.get(
            product=product
        )

        self.assertEqual(
            movement.movement_type,
            'OPENING_BALANCE'
        )
        self.assertEqual(movement.quantity_change, 2)
        self.assertEqual(
            movement.weight_change_grams,
            Decimal('10.000')
        )
        self.assertIsNone(movement.party)
        self.assertEqual(movement.created_by, self.user)

        self.assertEqual(
            response.data['data']['product']['available_quantity'],
            2
        )

        self.assertEqual(
            Decimal(
                response.data['data']['product']['available_weight_grams']
            ),
            Decimal('10.000')
        )

    def test_create_consigned_opening_balance(self):
        response = self.client.post(
            self.opening_balances_url,
            {
                'name': 'طلای امانی اولیه',
                'category': 'USED_GOLD',
                'purity': 750,
                'weight_grams': '3.000',
                'quantity': 2,
                'ownership_type': 'CONSIGNED',
                'owner_party': self.party.id,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        product = InventoryItem.objects.get(
            shop=self.shop,
            name='طلای امانی اولیه'
        )

        movement = InventoryMovement.objects.get(
            product=product
        )

        self.assertEqual(product.owner_party, self.party)
        self.assertEqual(movement.party, self.party)
        self.assertEqual(movement.quantity_change, 2)
        self.assertEqual(
            movement.weight_change_grams,
            Decimal('6.000')
        )

    def test_opening_balance_rejects_consigned_product_without_owner(self):
        response = self.client.post(
            self.opening_balances_url,
            {
                'name': 'طلای امانی بدون مالک',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '2.000',
                'quantity': 1,
                'ownership_type': 'CONSIGNED',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            InventoryItem.objects.filter(
                shop=self.shop,
                name='طلای امانی بدون مالک'
            ).exists()
        )

    def test_opening_balance_rejects_owner_from_another_shop(self):
        response = self.client.post(
            self.opening_balances_url,
            {
                'name': 'طلای امانی نامعتبر',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '2.000',
                'quantity': 1,
                'ownership_type': 'CONSIGNED',
                'owner_party': self.other_party.id,
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            InventoryItem.objects.filter(
                shop=self.shop,
                name='طلای امانی نامعتبر'
            ).exists()
        )

    def test_opening_balance_rejects_zero_quantity(self):
        response = self.client.post(
            self.opening_balances_url,
            {
                'name': 'موجودی نامعتبر',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '2.000',
                'quantity': 0,
                'ownership_type': 'SHOP_OWNED',
            },
            format='json'
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            InventoryItem.objects.filter(
                shop=self.shop,
                name='موجودی نامعتبر'
            ).exists()
        )


    def test_staff_cannot_edit_product_master_data(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])
        product = self.create_product()

        response = self.client.patch(
            f'{self.products_url}{product.id}/',
            {'name': 'تغییر غیرمجاز'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')
        product.refresh_from_db()
        self.assertNotEqual(product.name, 'تغییر غیرمجاز')

    def test_staff_cannot_create_opening_balance(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])

        response = self.client.post(
            self.opening_balances_url,
            {
                'name': 'موجودی اولیه غیرمجاز',
                'category': 'NEW_GOLD',
                'purity': 750,
                'weight_grams': '5.000',
                'quantity': 1,
                'ownership_type': 'SHOP_OWNED',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data['error']['code'], 'OWNER_REQUIRED')
        self.assertFalse(InventoryItem.objects.filter(shop=self.shop, name='موجودی اولیه غیرمجاز').exists())


class ProductIdentifierAndQrAPITests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='Product identifier shop')
        self.other_shop = Shop.objects.create(name='Other shop')
        self.user = User.objects.create_user(
            username='product_identifier_test',
            password='TestPass123!',
            full_name='Test user',
            shop=self.shop,
        )
        self.client.force_authenticate(user=self.user)

    def test_product_gets_unique_code_and_qr_id(self):
        payload = {
            'name': 'Test melted gold',
            'category': 'MELTED_GOLD',
            'purity': 750,
            'weight_grams': '1.250',
            'ownership_type': 'SHOP_OWNED',
        }
        first = self.client.post('/api/v1/products/', payload, format='json')
        second = self.client.post('/api/v1/products/', payload, format='json')

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertRegex(first.data['data']['product_code'], r'^ZR-\d{4,}$')
        self.assertTrue(first.data['data']['qr_code_id'].startswith('QR-'))
        self.assertNotEqual(first.data['data']['product_code'], second.data['data']['product_code'])
        self.assertNotEqual(first.data['data']['qr_code_id'], second.data['data']['qr_code_id'])

    def test_qr_lookup_returns_product_for_current_shop(self):
        product = InventoryItem.objects.create(
            shop=self.shop,
            name='Test coin',
            category='COIN',
            purity=900,
            weight_grams=Decimal('8.000'),
        )
        response = self.client.get(f'/api/v1/qr/{product.qr_code_id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['id'], product.id)

    def test_qr_lookup_cannot_access_another_shop_product(self):
        product = InventoryItem.objects.create(
            shop=self.other_shop,
            name='Other shop coin',
            category='COIN',
            purity=900,
            weight_grams=Decimal('8.000'),
        )
        response = self.client.get(f'/api/v1/qr/{product.qr_code_id}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class InventoryMovementWriteProtectionTests(TestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='Movement protection shop')
        self.other_shop = Shop.objects.create(name='Other movement shop')
        self.user = User.objects.create_user(
            username='movement_protection_user',
            password='TestPass123!',
            full_name='Movement protection user',
            shop=self.shop,
        )
        self.other_user = User.objects.create_user(
            username='other_movement_protection_user',
            password='TestPass123!',
            full_name='Other movement protection user',
            shop=self.other_shop,
        )
        self.product = InventoryItem.objects.create(
            shop=self.shop,
            name='Protected product',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('2.000'),
        )
        self.other_product = InventoryItem.objects.create(
            shop=self.other_shop,
            name='Foreign product',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('2.000'),
        )

    def build_movement(self, product=None, shop=None):
        return InventoryMovement(
            shop=shop or self.shop,
            product=product or self.product,
            movement_type='ADJUSTMENT',
            quantity_change=1,
            weight_change_grams=Decimal('1.000'),
            created_by=self.user,
        )

    def test_bulk_create_rejects_cross_shop_product(self):
        with self.assertRaises(ValidationError):
            InventoryMovement.objects.bulk_create([
                self.build_movement(product=self.other_product)
            ])
        self.assertFalse(
            InventoryMovement.objects.filter(product=self.other_product).exists()
        )

    def test_bulk_create_accepts_consistent_movements(self):
        created = InventoryMovement.objects.bulk_create([
            self.build_movement(),
        ])
        self.assertEqual(len(created), 1)
        self.assertTrue(
            InventoryMovement.objects.filter(
                pk=created[0].pk,
                shop=self.shop,
                product=self.product,
            ).exists()
        )

    def test_bulk_create_rejects_creator_from_another_shop(self):
        movement = self.build_movement()
        movement.created_by = self.other_user
        with self.assertRaises(ValidationError):
            InventoryMovement.objects.bulk_create([movement])
        self.assertFalse(
            InventoryMovement.objects.filter(
                product=self.product,
                created_by=self.other_user,
            ).exists()
        )

    def test_queryset_update_is_blocked(self):
        movement = InventoryMovement.objects.create(
            shop=self.shop,
            product=self.product,
            movement_type='ADJUSTMENT',
            quantity_change=1,
            weight_change_grams=Decimal('1.000'),
            created_by=self.user,
        )
        with self.assertRaises(ValidationError):
            InventoryMovement.objects.filter(pk=movement.pk).update(
                shop=self.other_shop
            )

    def test_bulk_update_is_blocked(self):
        movement = InventoryMovement.objects.create(
            shop=self.shop,
            product=self.product,
            movement_type='ADJUSTMENT',
            quantity_change=1,
            weight_change_grams=Decimal('1.000'),
            created_by=self.user,
        )
        movement.reason = 'tampered'
        with self.assertRaises(ValidationError):
            InventoryMovement.objects.bulk_update([movement], ['reason'])

    def test_existing_movement_cannot_be_saved_or_deleted(self):
        movement = InventoryMovement.objects.create(
            shop=self.shop,
            product=self.product,
            movement_type='ADJUSTMENT',
            quantity_change=1,
            weight_change_grams=Decimal('1.000'),
            created_by=self.user,
        )
        movement.reason = 'tampered'
        with self.assertRaises(ValidationError):
            movement.save()
        with self.assertRaises(ValidationError):
            movement.delete()



@skipUnlessDBFeature('has_select_for_update')
class ConcurrentInventoryAdjustmentTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.shop = Shop.objects.create(name='فروشگاه اصلاح موجودی هم‌زمان')
        self.user = User.objects.create_user(
            username='concurrent_inventory_owner',
            password='TestPass123!',
            full_name='مالک تست',
            shop=self.shop,
            role='OWNER',
        )
        self.product = InventoryItem.objects.create(
            shop=self.shop,
            name='محصول با موجودی محدود',
            category='NEW_GOLD',
            purity=750,
            weight_grams=Decimal('2.500'),
            quantity=1,
        )
        InventoryMovement.objects.create(
            shop=self.shop,
            product=self.product,
            movement_type='OPENING_BALANCE',
            quantity_change=1,
            weight_change_grams=Decimal('2.500'),
            created_by=self.user,
        )

    def _adjust(self, barrier):
        close_old_connections()
        try:
            user = User.objects.get(pk=self.user.pk)
            client = APIClient()
            client.force_authenticate(user=user)
            barrier.wait(timeout=10)
            response = client.post(
                '/api/v1/inventory/adjustments/',
                {
                    'product_id': self.product.pk,
                    'quantity_change': -1,
                    'weight_change_grams': '-2.500',
                    'reason': 'تست اصلاح هم‌زمان',
                },
                format='json',
            )
            return response.status_code
        finally:
            connection.close()

    def test_concurrent_adjustments_cannot_make_stock_negative(self):
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(self._adjust, barrier)
                for _ in range(2)
            ]
            results = sorted(future.result(timeout=30) for future in futures)

        self.assertEqual(
            results,
            [status.HTTP_201_CREATED, status.HTTP_409_CONFLICT],
        )
        self.assertEqual(
            InventoryMovement.objects.filter(
                shop=self.shop,
                product=self.product,
                movement_type='ADJUSTMENT',
            ).count(),
            1,
        )
