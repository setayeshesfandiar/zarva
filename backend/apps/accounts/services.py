
from django.db import transaction
from django.utils import timezone

from rest_framework_simplejwt.tokens import RefreshToken

from .models import TrustedDevice, User


@transaction.atomic
def issue_device_tokens(user, device_id, device_name):
    user = User.objects.select_for_update().get(pk=user.pk)

    # اگر همین دستگاه قبلاً نشست فعال داشته، نشست قبلی بسته می‌شود.
    TrustedDevice.objects.filter(
        user=user,
        device_id=device_id,
        is_active=True,
    ).update(
        is_active=False,
        revoked_at=timezone.now(),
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
