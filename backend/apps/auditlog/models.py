from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    class Action(models.TextChoices):
        CREATE = 'CREATE', 'Create'
        UPDATE = 'UPDATE', 'Update'
        DELETE = 'DELETE', 'Delete'

    shop = models.ForeignKey(
        'shops.Shop', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='audit_logs',
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='audit_logs',
    )
    action = models.CharField(max_length=10, choices=Action.choices)
    entity_type = models.CharField(max_length=80)
    entity_id = models.CharField(max_length=80)
    changes = models.JSONField(default=dict, blank=True)
    request_method = models.CharField(max_length=10, blank=True, default='')
    request_path = models.CharField(max_length=500, blank=True, default='')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['shop', 'created_at'], name='auditlog_shop_created_idx'),
            models.Index(fields=['shop', 'entity_type', 'entity_id'], name='auditlog_shop_entity_idx'),
            models.Index(fields=['shop', 'action'], name='auditlog_shop_action_idx'),
        ]

    def __str__(self):
        return f'{self.action} {self.entity_type}#{self.entity_id}'
