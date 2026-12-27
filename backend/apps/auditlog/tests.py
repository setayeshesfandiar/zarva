from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.shops.models import Shop
from .context import set_audit_context, reset_audit_context
from .models import AuditLog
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

    def test_staff_cannot_read_audit_logs(self):
        self.client.force_authenticate(self.staff)
        response = self.client.get('/api/v1/audit-logs/')
        self.assertEqual(response.status_code, 403)
