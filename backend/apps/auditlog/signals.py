import json

from django.apps import apps
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver

from .context import get_audit_context
from .models import AuditLog


AUDITED_FIELDS = {
    # Track privilege and tenant membership changes without ever snapshotting passwords.
    'accounts.User': ('username', 'full_name', 'role', 'shop_id', 'is_active'),
    'shops.Shop': ('name', 'default_karat', 'default_wage_percent', 'default_profit_percent', 'default_tax_percent', 'is_active'),
    'parties.Party': ('full_name', 'roles', 'is_active'),
    'inventory.InventoryItem': ('product_code', 'category', 'purity', 'weight_grams', 'quantity', 'ownership_type', 'owner_party_id', 'is_active'),
    'inventory.InventoryMovement': ('product_id', 'movement_type', 'quantity_change', 'weight_change_grams', 'party_id', 'source_type', 'source_id'),
    'goldrates.GoldRate': ('rate_per_gram', 'karat', 'effective_at'),
    'invoices.Invoice': ('invoice_number', 'invoice_type', 'invoice_date', 'status', 'party_id', 'total_amount', 'corrects_invoice_id'),
    'invoices.InvoiceItem': ('invoice_id', 'product_id', 'quantity', 'weight_grams', 'purity', 'total_amount'),
    'payments.Payment': ('party_id', 'invoice_id', 'direction', 'method', 'payment_method', 'amount_money', 'gold_weight_grams', 'gold_purity'),
    # Never persist full card numbers or uploaded receipt paths in audit snapshots.
    'payments.BankCard': ('bank_name', 'cardholder_name', 'is_default', 'is_active'),
    'payments.DepositSubmission': ('party_id', 'bank_card_id', 'amount', 'status', 'submitted_by_id', 'reviewed_by_id', 'reviewed_at', 'rejection_reason', 'payment_id'),
    'payments.PartyOpeningBalance': ('party_id',),
    'closing.DailyClosing': ('closing_date', 'closed_by_id', 'reopened_by_id', 'reopen_reason'),
}


def _safe(value):
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder))


def _snapshot(instance):
    fields = AUDITED_FIELDS.get(instance._meta.label)
    if not fields:
        return {}
    snapshot = {field: getattr(instance, field, None) for field in fields}
    if instance._meta.label == 'payments.BankCard':
        digits = ''.join(ch for ch in instance.card_number if ch.isdigit())
        snapshot['card_last4'] = digits[-4:]
    return _safe(snapshot)


def _shop_id(instance):
    if instance._meta.label == 'shops.Shop':
        return instance.pk
    shop_id = getattr(instance, 'shop_id', None)
    if shop_id:
        return shop_id
    if instance._meta.label == 'invoices.InvoiceItem':
        Invoice = apps.get_model('invoices', 'Invoice')
        return Invoice.objects.filter(pk=instance.invoice_id).values_list('shop_id', flat=True).first()
    return None


def _write_log(instance, action, changes):
    context = get_audit_context()
    # Attribute request-driven changes to the actor's tenant, not a new tenant
    # value being written onto the entity. Shop records remain scoped to themselves.
    if instance._meta.label == 'shops.Shop':
        # The Shop row has already been deleted by post_delete. Its audit
        # record must not point at the now-missing foreign-key target.
        shop_id = None if action == AuditLog.Action.DELETE else instance.pk
    else:
        shop_id = context.get('shop_id') or _shop_id(instance)
    actor_id = context.get('actor_id')
    ip = context.get('ip_address') or None
    AuditLog.objects.create(
        shop_id=shop_id,
        actor_id=actor_id,
        action=action,
        entity_type=instance._meta.label,
        entity_id=str(instance.pk),
        changes=_safe(changes),
        request_method=context.get('method', ''),
        request_path=context.get('path', ''),
        ip_address=ip,
    )


@receiver(pre_save)
def capture_previous_values(sender, instance, raw=False, **kwargs):
    if raw or sender._meta.label not in AUDITED_FIELDS or not instance.pk:
        return
    fields = AUDITED_FIELDS[sender._meta.label]
    instance._audit_previous = sender.objects.filter(pk=instance.pk).values(*fields).first() or {}


@receiver(post_save)
def record_saved_model(sender, instance, created, raw=False, **kwargs):
    if raw or sender._meta.label not in AUDITED_FIELDS:
        return
    after = _snapshot(instance)
    if created:
        changes = {'after': after}
        action = AuditLog.Action.CREATE
    else:
        before = _safe(getattr(instance, '_audit_previous', {}))
        delta = {
            key: {'before': before.get(key), 'after': after.get(key)}
            for key in after
            if before.get(key) != after.get(key)
        }
        if not delta:
            return
        changes = delta
        action = AuditLog.Action.UPDATE
    _write_log(instance, action, changes)


@receiver(post_delete)
def record_deleted_model(sender, instance, **kwargs):
    if sender._meta.label not in AUDITED_FIELDS:
        return
    _write_log(instance, AuditLog.Action.DELETE, {'before': _snapshot(instance)})
