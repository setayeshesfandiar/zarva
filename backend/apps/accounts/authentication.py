
from uuid import UUID

from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import TrustedDevice


class DeviceJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)

        if result is None:
            return None

        user, token = result

        session_id = token.get('sid')
        token_version = token.get('ver')

        if not session_id or token_version is None:
            raise AuthenticationFailed('نشست معتبر نیست.')

        try:
            session_id = UUID(str(session_id))
            token_version = int(token_version)
        except (ValueError, TypeError):
            raise AuthenticationFailed('اطلاعات نشست معتبر نیست.')

        if token_version != user.token_version:
            raise AuthenticationFailed(
                'رمز عبور تغییر کرده است. دوباره وارد شوید.'
            )

        device_exists = TrustedDevice.objects.filter(
            user=user,
            session_id=session_id,
            is_active=True,
        ).exists()

        if not device_exists:
            raise AuthenticationFailed(
                'این دستگاه از حساب خارج شده است.'
            )

        return user, token
