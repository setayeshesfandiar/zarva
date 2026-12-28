from uuid import UUID

from django.conf import settings
from django.middleware.csrf import CsrfViewMiddleware
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication


class _CSRFCheck(CsrfViewMiddleware):
    def _reject(self, request, reason):
        return reason


def enforce_csrf(request):
    request = getattr(request, '_request', request)
    check = _CSRFCheck(lambda req: None)
    check.process_request(request)
    reason = check.process_view(request, lambda req: None, (), {})
    if reason:
        raise PermissionDenied(f"CSRF validation failed: {reason}")


class DeviceJWTAuthentication(JWTAuthentication):
    """
    Accept JWTs from HttpOnly cookies (preferred) or Authorization headers
    (temporary compatibility for non-browser clients). Cookie-authenticated
    unsafe requests must pass Django's CSRF validation.
    """

    def authenticate(self, request):
        if request.path.endswith((
            "/auth/login/",
            "/auth/register/",
            "/auth/refresh/",
            "/auth/csrf/",
        )):
            return None

        raw_cookie_token = request.COOKIES.get(settings.AUTH_ACCESS_COOKIE)
        if raw_cookie_token:
            enforce_csrf(request)
            validated_token = self.get_validated_token(raw_cookie_token)
            user = self.get_user(validated_token)
            result = (user, validated_token)
        else:
            result = super().authenticate(request)

        if result is None:
            return None

        user, token = result

        # Deactivated or detached tenants must lose API access immediately,
        # including access tokens issued before the shop was disabled.
        if (
            not user.shop_id
            or not user.shop.is_active
            or user.shop.license_status != user.shop.LicenseStatus.ACTIVE
        ):
            raise AuthenticationFailed("مجوز فروشگاه فعال نیست.")

        session_id = token.get("sid")
        token_version = token.get("ver")

        if not session_id or token_version is None:
            raise AuthenticationFailed("نشست معتبر نیست.")

        try:
            session_id = UUID(str(session_id))
            token_version = int(token_version)
        except (ValueError, TypeError):
            raise AuthenticationFailed("اطلاعات نشست معتبر نیست.")

        if token_version != user.token_version:
            raise AuthenticationFailed(
                "رمز عبور تغییر کرده است. دوباره وارد شوید."
            )

        from .models import TrustedDevice

        device_exists = TrustedDevice.objects.filter(
            user=user,
            session_id=session_id,
            is_active=True,
        ).exists()

        if not device_exists:
            raise AuthenticationFailed(
                "این دستگاه از حساب خارج شده است."
            )

        return user, token
