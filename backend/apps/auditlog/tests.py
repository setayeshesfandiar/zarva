from django.contrib import admin\nfrom django.http import HttpResponse
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.services import issue_device_tokens
from apps.auditlog.middleware import AuditContextMiddleware
from apps.shops.models import Shop
from .context import set_audit_context, reset_audit_context
from .models import AuditLog\nfrom .admin import AuditLogAdmin
from apps.parties.models import Party


class AuditLogSignalTests(TestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='Audit Test Shop')
        self.user = User.objects.create_user(username='audit-owner', password='StrongPass123!', shop=self.shop, role='OWNER')

    def test_party_create_and_update_are_recorded_without_sensitive_payload(self):
        token = set_audit_context({'actor_id': self.user.pk, 'shop_id': self.shop.pk, 'method': 'POST', 'path': '/api/v1/parties/', 'ip_address': '127.0.0.1'})
        try:
            party = Party.objects.create(shop=self.shop, full_name='Test Customer', phone='09120000000', roles=['CUSTOMER'])
            party.full_name = 'Updated Customer'
            party.save()
        finally:
            reset_audit_context(token)

        logs = list(AuditLog.objects.filter(shop=self.shop, entity_type='parties.Party').order_by('id'))
        self.assertEqual([item.action for item in logs], ['CREATE', 'UPDATE'])
        self.assertEqual(logs[0].actor, self.user)
        self.assertIn('full_name', logs[0].changes['after'])
        self.assertNotIn('phone', logs[0].changes['after'])
        self.assertEqual(logs[1].changes['full_name']['before'], 'Test Customer')
        self.assertEqual(logs[1].changes['full_name']['after'], 'Updated Customer')

    def test_party_delete_is_recorded(self):
        party = Party.objects.create(shop=self.shop, full_name='Delete Me', roles=['CUSTOMER'])
        party_id = party.pk
        party.delete()
        log = AuditLog.objects.get(shop=self.shop, entity_type='parties.Party', entity_id=str(party_id), action=AuditLog.Action.DELETE)
        self.assertEqual(log.action, AuditLog.Action.DELETE)
        self.assertEqual(log.changes['before']['full_name'], 'Delete Me')

    def test_bearer_token_context_records_actor_for_model_changes(self):
        tokens = issue_device_tokens(self.user, 'audit-test-device', 'Audit test')
        request = RequestFactory().post(
            '/api/v1/parties/',
            HTTP_AUTHORIZATION=f"Bearer {tokens['access']}",
        )

        def create_party(_request):
            Party.objects.create(shop=self.shop, full_name='JWT Customer', roles=['CUSTOMER'])
            return HttpResponse(status=201)

        response = AuditContextMiddleware(create_party)(request)
        self.assertEqual(response.status_code, 201)
        log = AuditLog.objects.get(shop=self.shop, entity_type='parties.Party', changes__after__full_name='JWT Customer')
        self.assertEqual(log.actor, self.user)
        self.assertEqual(log.request_method, 'POST')
        self.assertEqual(log.request_path, '/api/v1/parties/')


    def test_user_role_change_is_audited_without_password_data(self):
        token = set_audit_context({
            'actor_id': self.user.pk,
            'shop_id': self.shop.pk,
            'method': 'PATCH',
            'path': '/api/v1/users/2/',
            'ip_address': '127.0.0.1',
        })
        try:
            self.user.role = 'STAFF'
            self.user.set_password('AnotherStrongPass!2026')
            self.user.save()
        finally:
            reset_audit_context(token)

        log = AuditLog.objects.get(
            shop=self.shop,
            entity_type='accounts.User',
            entity_id=str(self.user.pk),
            action=AuditLog.Action.UPDATE,
        )
        self.assertEqual(log.changes['role']['before'], 'OWNER')
        self.assertEqual(log.changes['role']['after'], 'STAFF')
        self.assertNotIn('password', log.changes)


    def test_shop_delete_is_audited_without_dangling_shop_reference(self):
        shop = Shop.objects.create(name='Shop To Delete')
        shop_id = shop.pk

        shop.delete()

        log = AuditLog.objects.get(
            shop__isnull=True,
            entity_type='shops.Shop',
            entity_id=str(shop_id),
            action=AuditLog.Action.DELETE,
        )
        self.assertEqual(log.changes['before']['name'], 'Shop To Delete')

    def test_user_shop_transfer_is_audited_in_actor_shop(self):
        destination_shop = Shop.objects.create(name='Destination Shop')
        token = set_audit_context({
            'actor_id': self.user.pk,
            'shop_id': self.shop.pk,
            'method': 'PATCH',
            'path': '/api/v1/users/2/',
            'ip_address': '127.0.0.1',
        })
        try:
            self.user.shop = destination_shop
            self.user.save(update_fields=['shop'])
        finally:
            reset_audit_context(token)

        log = AuditLog.objects.get(
            entity_type='accounts.User',
            entity_id=str(self.user.pk),
            action=AuditLog.Action.UPDATE,
        )
        self.assertEqual(log.shop_id, self.shop.pk)
        self.assertEqual(log.changes['shop_id']['before'], self.shop.pk)
        self.assertEqual(log.changes['shop_id']['after'], destination_shop.pk)


class AuditLogApiTests(TestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='Owner Shop')
        self.owner = User.objects.create_user(username='owner-audit', password='StrongPass123!', shop=self.shop, role='OWNER')
        self.staff = User.objects.create_user(username='staff-audit', password='StrongPass123!', shop=self.shop, role='STAFF')
        self.other_shop = Shop.objects.create(name='Other Shop')
        self.other_owner = User.objects.create_user(username='other-owner-audit', password='StrongPass123!', shop=self.other_shop, role='OWNER')
        self.client = APIClient()

    def test_owner_can_read_only_own_shop_logs(self):
        AuditLog.objects.all().delete()
        AuditLog.objects.create(shop=self.shop, action='CREATE', entity_type='parties.Party', entity_id='1', changes={'after': {'full_name': 'A'}})
        AuditLog.objects.create(shop=self.other_shop, action='CREATE', entity_type='parties.Party', entity_id='2', changes={'after': {'full_name': 'B'}})
        self.client.force_authenticate(self.owner)
        response = self.client.get('/api/v1/audit-logs/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['pagination']['total_items'], 1)

    def test_unauthenticated_user_cannot_read_audit_logs(self):
        response = self.client.get('/api/v1/audit-logs/')
        self.assertEqual(response.status_code, 401)

    def test_owner_can_read_logs_with_real_bearer_token(self):
        AuditLog.objects.create(shop=self.shop, action='CREATE', entity_type='parties.Party', entity_id='token-1', changes={})
        tokens = issue_device_tokens(self.owner, 'owner-api-device', 'Owner API test')
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = self.client.get('/api/v1/audit-logs/')
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.data['pagination']['total_items'], 1)

    def test_invalid_action_filter_returns_400(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get('/api/v1/audit-logs/?action=INVALID')
        self.assertEqual(response.status_code, 400)

    def test_invalid_date_filter_returns_400(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get('/api/v1/audit-logs/?date_from=not-a-date')
        self.assertEqual(response.status_code, 400)

    def test_staff_cannot_read_audit_logs(self):
        self.client.force_authenticate(self.staff)
        response = self.client.get('/api/v1/audit-logs/')
        self.assertEqual(response.status_code, 403)


class PlatformAuditLogAdminPermissionTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.owner = User.objects.create_user(
            username='audit_admin_owner',
            password='OwnerStrong!2026',
            full_name='Shop Owner',
            shop=Shop.objects.create(name='Audit Admin Shop'),
            role='OWNER',
        )
        self.platform_admin = User.objects.create_user(
            username='audit_platform_admin',
            password='PlatformStrong!2026',
            full_name='Platform Admin',
            is_staff=True,
            is_superuser=True,
        )
        self.model_admin = AuditLogAdmin(AuditLog, admin.site)

    def test_only_superuser_can_view_audit_log_admin(self):
        request = self.factory.get('/admin/auditlog/auditlog/')
        request.user = self.owner
        self.assertFalse(self.model_admin.has_module_permission(request))
        self.assertFalse(self.model_admin.has_view_permission(request))

        request.user = self.platform_admin
        self.assertTrue(self.model_admin.has_module_permission(request))
        self.assertTrue(self.model_admin.has_view_permission(request))

    def test_audit_log_admin_never_allows_add_change_or_delete(self):
        request = self.factory.get('/admin/auditlog/auditlog/')
        request.user = self.platform_admin
        self.assertFalse(self.model_admin.has_add_permission(request))
        self.assertFalse(self.model_admin.has_change_permission(request))
        self.assertFalse(self.model_admin.has_delete_permission(request))
