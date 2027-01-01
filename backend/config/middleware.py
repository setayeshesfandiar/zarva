import ipaddress

from django.conf import settings
from django.http import HttpResponseForbidden


class AdminIPRestrictionMiddleware:
    """Deny Django admin access outside an explicitly trusted admin network."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.DEBUG and request.path_info.startswith("/admin/"):
            allowed = getattr(settings, "DJANGO_ADMIN_ALLOWED_IPS", [])
            forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
            client_ip = (
                forwarded.split(",")[-1].strip()
                if forwarded
                else request.META.get("REMOTE_ADDR", "")
            )
            try:
                address = ipaddress.ip_address(client_ip)
                permitted = any(
                    address in ipaddress.ip_network(network, strict=False)
                    for network in allowed
                )
            except ValueError:
                permitted = False

            # Fail closed: no allowlist means the public admin endpoint is closed.
            if not permitted:
                return HttpResponseForbidden("Admin access is restricted.")

        return self.get_response(request)
