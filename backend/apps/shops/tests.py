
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

    def test_non_owner_cannot_patch_shop_details_or_pricing_settings(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])
        response = self.client.patch(
            '/api/v1/shop/',
            {
                'name': 'نباید تغییر کند',
                'default_karat': 21,
                'default_wage_percent': '7.50',
                'default_profit_percent': '8.00',
                'default_tax_percent': '5.00',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, 'زروا')
        self.assertEqual(self.shop.default_karat, 18)
        self.assertEqual(str(self.shop.default_wage_percent), '0.00')
        self.assertEqual(str(self.shop.default_profit_percent), '0.00')
        self.assertEqual(str(self.shop.default_tax_percent), '3.00')

    def test_patch_shop_details(self):
        response = self.client.patch(
            '/api/v1/shop/', {'name': 'زروا جدید', 'phone': '09120000000'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.name, 'زروا جدید')


from django.contrib import admin
from django.test import RequestFactory, TestCase
from apps.auditlog.models import AuditLog
from .admin import ShopAdmin


class PlatformLicenseAdminTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.platform_admin = User.objects.create_user(
            username='zarva_platform_admin',
            password='PlatformAdmin!2026',
            full_name='مدیر اصلی زروا',
        )
        self.platform_admin.is_staff = True
        self.platform_admin.is_superuser = True
        self.platform_admin.save(update_fields=['is_staff', 'is_superuser'])
        self.shop = Shop.objects.create(
            name='درخواست مجوز',
            license_status=Shop.LicenseStatus.PENDING,
        )
        self.model_admin = ShopAdmin(Shop, admin.site)
        self.model_admin.message_user = lambda *args, **kwargs: None

    def request(self):
        request = self.factory.post('/admin/shops/shop/')
        request.user = self.platform_admin
        return request

    def test_platform_admin_approves_permanent_license_and_audits_it(self):
        self.model_admin.approve_permanent_license(
            self.request(), Shop.objects.filter(pk=self.shop.pk),
        )
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.license_status, Shop.LicenseStatus.ACTIVE)
        self.assertTrue(self.shop.is_active)
        self.assertIsNotNone(self.shop.license_approved_at)
        self.assertEqual(self.shop.license_approved_by, self.platform_admin.username)
        event = AuditLog.objects.get(entity_type='shops.License', entity_id=str(self.shop.pk))
        self.assertEqual(event.actor, self.platform_admin)
        self.assertEqual(event.changes['event'], 'license_approved')
        self.assertEqual(event.changes['previous_status'], Shop.LicenseStatus.PENDING)

    def test_platform_admin_can_suspend_then_reactivate_license(self):
        self.shop.license_status = Shop.LicenseStatus.ACTIVE
        self.shop.save(update_fields=['license_status'])
        self.model_admin.suspend_license(
            self.request(), Shop.objects.filter(pk=self.shop.pk),
        )
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.license_status, Shop.LicenseStatus.SUSPENDED)

        self.model_admin.approve_permanent_license(
            self.request(), Shop.objects.filter(pk=self.shop.pk),
        )
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.license_status, Shop.LicenseStatus.ACTIVE)
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type='shops.License',
                entity_id=str(self.shop.pk),
            ).count(),
            2,
        )

    def test_rejecting_license_is_audited(self):
        self.model_admin.reject_license(
            self.request(), Shop.objects.filter(pk=self.shop.pk),
        )
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.license_status, Shop.LicenseStatus.REJECTED)
        self.assertTrue(AuditLog.objects.filter(
            entity_type='shops.License',
            entity_id=str(self.shop.pk),
            changes__event='license_rejected',
            actor=self.platform_admin,
        ).exists())


class PlatformAdminPermissionTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.owner = User.objects.create_user(
            username='ordinary_shop_owner',
            password='OwnerStrong!2026',
            full_name='مالک فروشگاه',
            shop=Shop.objects.create(
                name='فروشگاه مالک',
                license_status=Shop.LicenseStatus.PENDING,
            ),
            role='OWNER',
        )
        self.shop = self.owner.shop
        self.model_admin = ShopAdmin(Shop, admin.site)
        self.model_admin.message_user = lambda *args, **kwargs: None

    def test_shop_admin_is_hidden_from_non_superusers(self):
        request = self.factory.get('/admin/shops/shop/')
        request.user = self.owner

        self.assertFalse(self.model_admin.has_module_permission(request))
        self.assertFalse(self.model_admin.has_view_permission(request))
        self.assertFalse(self.model_admin.has_add_permission(request))
        self.assertFalse(self.model_admin.has_change_permission(request))
        self.assertFalse(self.model_admin.has_delete_permission(request))

    def test_non_superuser_cannot_approve_license_through_admin_action(self):
        request = self.factory.post('/admin/shops/shop/')
        request.user = self.owner

        self.model_admin.approve_permanent_license(
            request, Shop.objects.filter(pk=self.shop.pk),
        )

        self.shop.refresh_from_db()
        self.assertEqual(self.shop.license_status, Shop.LicenseStatus.PENDING)
        self.assertIsNone(self.shop.license_approved_at)
        self.assertFalse(
            AuditLog.objects.filter(
                entity_type='shops.License',
                entity_id=str(self.shop.pk),
            ).exists()
        )


class PlatformShopAdminSafetyTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.platform_admin = User.objects.create_user(
            username='platform_shop_admin',
            password='PlatformStrong!2026',
            full_name='Platform Admin',
            is_staff=True,
            is_superuser=True,
        )
        self.model_admin = ShopAdmin(Shop, admin.site)

    def test_platform_admin_can_review_but_cannot_create_or_delete_shops(self):
        request = self.factory.get('/admin/shops/shop/')
        request.user = self.platform_admin

        self.assertTrue(self.model_admin.has_module_permission(request))
        self.assertTrue(self.model_admin.has_view_permission(request))
        self.assertTrue(self.model_admin.has_change_permission(request))
        self.assertFalse(self.model_admin.has_add_permission(request))
        self.assertFalse(self.model_admin.has_delete_permission(request))
