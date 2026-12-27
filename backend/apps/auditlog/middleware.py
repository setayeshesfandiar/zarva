from django.utils.deprecation import MiddlewareMixin
from rest_framework.exceptions import AuthenticationFailed

from apps.accounts.authentication import DeviceJWTAuthentication
from .context import set_audit_context, reset_audit_context


class AuditContextMiddleware(MiddlewareMixin):
    """Expose the authenticated actor and request metadata to model signals."""

    def process_request(self, request):
        user = getattr(request, 'user', None)
        if not getattr(user, 'is_authenticated', False):
            try:
                result = DeviceJWTAuthentication().authenticate(request)
                user = result[0] if result else None
            except AuthenticationFailed:
                user = None

        request._audit_context_token = set_audit_context({
            'actor_id': user.pk if user and user.is_authenticated else None,
            'shop_id': getattr(user, 'shop_id', None) if user and user.is_authenticated else None,
            'method': request.method,
            'path': request.path[:500],
            'ip_address': request.META.get('REMOTE_ADDR', '')[:45],
        })

    def process_response(self, request, response):
        token = getattr(request, '_audit_context_token', None)
        if token is not None:
            reset_audit_context(token)
        return response

    def process_exception(self, request, exception):
        token = getattr(request, '_audit_context_token', None)
        if token is not None:
            reset_audit_context(token)
        return None
