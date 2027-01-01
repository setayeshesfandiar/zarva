
from django.db import transaction
from django.utils import timezone
import uuid
import hashlib

from apps.auditlog.context import get_audit_context
from apps.auditlog.models import AuditLog

from rest_framework_simplejwt.tokens import RefreshToken

from .models import TrustedDevice, User


@transaction.atomic
def issue_device_tokens(user, device_id, device_name):
    user = User.objects.select_for_update().get(pk=user.pk)

    # اگر همین دستگاه قبلاً نشست فعال داشته، نشست قبلی بسته می‌شود.
    replaced_count = TrustedDevice.objects.filter(
        user=user, device_id=device_id, is_active=True
    ).count()
    TrustedDevice.objects.filter(
        user=user,
        device_id=device_id,
        is_active=True,
    ).update(
        is_active=False,
        revoked_at=timezone.now(),
    )

    if replaced_count:
        record_security_event(
            user, 'session_replaced',
            details={'replaced_session_count': replaced_count},
        )

    device = TrustedDevice.objects.create(
        user=user,
        device_id=device_id,
        device_name=device_name or 'دستگاه ناشناس',
    )

    refresh = RefreshToken.for_user(user)
    refresh['sid'] = str(device.session_id)
    refresh['ver'] = user.token_version

    device.refresh_jti = refresh['jti']
    device.save(update_fields=['refresh_jti'])

    return {
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }


def record_security_event(user, event, session_id=None, details=None):
    """Write a sanitized account-security event; never store credentials or tokens."""
    context = get_audit_context()
    AuditLog.objects.create(
        shop_id=getattr(user, 'shop_id', None),
        actor=user,
        action=AuditLog.Action.CREATE,
        entity_type='accounts.SecurityEvent',
        entity_id=str(uuid.uuid4()),
        changes={
            'event': event,
            'session_id': str(session_id) if session_id else None,
            'details': details or {},
        },
        request_method=context.get('method', ''),
        request_path=context.get('path', ''),
        ip_address=context.get('ip_address') or None,
    )


def record_failed_login_event(username):
    """Record failed authentication without storing the submitted username or password."""
    context = get_audit_context()
    normalized = str(username or "").strip().casefold()
    username_hash = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    AuditLog.objects.create(
        shop_id=None,
        actor=None,
        action=AuditLog.Action.CREATE,
        entity_type="accounts.SecurityEvent",
        entity_id=str(uuid.uuid4()),
        changes={
            "event": "login_failed",
            "username_hash": username_hash,
        },
        request_method=context.get("method", ""),
        request_path=context.get("path", ""),
        ip_address=context.get("ip_address") or None,
    )
