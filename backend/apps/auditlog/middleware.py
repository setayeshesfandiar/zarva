from rest_framework.exceptions import AuthenticationFailed, PermissionDenied

from apps.accounts.authentication import DeviceJWTAuthentication
from .context import set_audit_context, reset_audit_context


class AuditContextMiddleware:
    """Expose the authenticated actor and request metadata to model signals."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if not getattr(user, 'is_authenticated', False):
            try:
                result = DeviceJWTAuthentication().authenticate(request)
                user = result[0] if result else None
            except (AuthenticationFailed, PermissionDenied):
                user = None

        forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
        client_ip = forwarded_for.split(',')[-1].strip() if forwarded_for else request.META.get('REMOTE_ADDR', '')

        token = set_audit_context({
            'actor_id': user.pk if user and user.is_authenticated else None,
            'shop_id': getattr(user, 'shop_id', None) if user and user.is_authenticated else None,
            'method': request.method,
            'path': request.path[:500],
            'ip_address': client_ip[:45],
        })
        try:
            return self.get_response(request)
        finally:
            reset_audit_context(token)
