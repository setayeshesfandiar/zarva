
import uuid

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.middleware.csrf import get_token
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.cache import patch_vary_headers

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle

from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from .authentication import enforce_csrf
from .models import TrustedDevice
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    RefreshTokenSerializer,
    StaffCreateSerializer,
)
from .services import issue_device_tokens, record_security_event, record_failed_login_event
from .throttles import UsernameRateThrottle


User = get_user_model()


def success_response(data, status_code=status.HTTP_200_OK):
    return Response({'data': data}, status=status_code)


def error_response(code, message, status_code, details=None):
    return Response(
        {
            'error': {
                'code': code,
                'message': message,
                'details': details or {},
            }
        },
        status=status_code,
    )


def user_data(user):
    return {
        'id': user.id,
        'username': user.username,
        'full_name': user.full_name,
        'role': user.role,
        'shop_id': user.shop_id,
    }


def default_device_id():
    return str(uuid.uuid4())


def device_tokens_response(user, device_id, device_name):
    return issue_device_tokens(
        user=user,
        device_id=device_id,
        device_name=device_name,
    )


def set_csrf_cookie(request, response):
    token = get_token(request)
    response.set_cookie(
        settings.CSRF_COOKIE_NAME,
        token,
        max_age=settings.CSRF_COOKIE_AGE,
        httponly=False,
        secure=settings.CSRF_COOKIE_SECURE,
        samesite=settings.CSRF_COOKIE_SAMESITE,
        path=settings.CSRF_COOKIE_PATH,
        domain=settings.CSRF_COOKIE_DOMAIN,
    )
    response['Cache-Control'] = 'no-store'
    response['Pragma'] = 'no-cache'
    patch_vary_headers(response, ('Cookie',))
    return token


def set_auth_cookies(request, response, tokens):
    response.set_cookie(
        settings.AUTH_ACCESS_COOKIE,
        tokens['access'],
        max_age=int(api_settings.ACCESS_TOKEN_LIFETIME.total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path='/api/v1/',
        domain=settings.AUTH_COOKIE_DOMAIN,
    )
    response.set_cookie(
        settings.AUTH_REFRESH_COOKIE,
        tokens['refresh'],
        max_age=int(api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path='/api/v1/auth/',
        domain=settings.AUTH_COOKIE_DOMAIN,
    )
    set_csrf_cookie(request, response)
    return response


def auth_success_response(request, user, tokens, status_code=status.HTTP_200_OK):
    response = success_response(user_data(user), status_code)
    return set_auth_cookies(request, response, tokens)


def clear_auth_cookies(response):
    response.delete_cookie(
        settings.AUTH_ACCESS_COOKIE,
        path='/api/v1/',
        domain=settings.AUTH_COOKIE_DOMAIN,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    response.delete_cookie(
        settings.AUTH_REFRESH_COOKIE,
        path='/api/v1/auth/',
        domain=settings.AUTH_COOKIE_DOMAIN,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    return response


class CsrfTokenView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        response = success_response({'csrfToken': ''})
        response.data['data']['csrfToken'] = set_csrf_cookie(request, response)
        return response


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'register'

    def post(self, request):
        enforce_csrf(request)
        serializer = RegisterSerializer(data=request.data)

        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'اطلاعات ثبت‌نام معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )
        try:
            user = serializer.save()

        except IntegrityError:
            username = serializer.validated_data['username']

            if User.objects.filter(username=username).exists():
                return error_response(
                    'INVALID_INPUT',
                    'اطلاعات ثبت‌نام معتبر نیست.',
                    status.HTTP_400_BAD_REQUEST,
                    {
                        'username': [
                            'این نام کاربری قبلاً ثبت شده است.'
                        ]
                    },
                )
            raise

        record_security_event(user, 'registration_submitted')

        return success_response(
            {
                'message': 'درخواست ثبت‌نام ثبت شد و پس از بررسی مدیر زروا اطلاع‌رسانی می‌شود.',
                'status': user.shop.license_status,
                'username': user.username,
            },
            status.HTTP_202_ACCEPTED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle, UsernameRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        enforce_csrf(request)
        serializer = LoginSerializer(data=request.data)

        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'اطلاعات ورودی معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )

        data = serializer.validated_data

        user = authenticate(
            request,
            username=data['username'],
            password=data['password'],
        )

        if user is None:
            record_failed_login_event(data.get('username', ''))
            return error_response(
                'INVALID_CREDENTIALS',
                'نام کاربری یا رمز عبور اشتباه است.',
                status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
            record_security_event(user, 'login_blocked_inactive_user')
            return error_response(
                'USER_INACTIVE',
                'حساب کاربری غیرفعال است.',
                status.HTTP_403_FORBIDDEN,
            )

        if not user.shop_id or not user.shop.is_active:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه فعال متصل نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        if user.shop.license_status != user.shop.LicenseStatus.ACTIVE:
            record_security_event(user, 'login_blocked_inactive_license')
            return error_response(
                'LICENSE_NOT_ACTIVE',
                'مجوز این فروشگاه هنوز توسط مدیر زروا فعال نشده است.',
                status.HTTP_403_FORBIDDEN,
                {'license_status': user.shop.license_status},
            )

        result = device_tokens_response(
            user,
            data.get('device_id') or default_device_id(),
            data.get('device_name') or 'دستگاه فعلی',
        )

        record_security_event(user, 'login_success', session_id=RefreshToken(result['refresh']).get('sid'))

        return auth_success_response(request, user, result)


class RefreshView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'refresh'

    def post(self, request):
        enforce_csrf(request)
        payload = {
            'refresh': request.COOKIES.get(settings.AUTH_REFRESH_COOKIE, '')
        }
        serializer = RefreshTokenSerializer(data=payload)

        if not serializer.is_valid():
            return error_response(
                'INVALID_REFRESH_TOKEN',
                'توکن تمدید معتبر نیست.',
                status.HTTP_401_UNAUTHORIZED,
                serializer.errors,
            )

        raw_token = serializer.validated_data['refresh']

        try:
            with transaction.atomic():
                old_refresh = RefreshToken(raw_token)

                user_id = old_refresh.get(api_settings.USER_ID_CLAIM)
                session_id = old_refresh.get('sid')
                token_version = old_refresh.get('ver')

                if not user_id or not session_id or token_version is None:
                    raise TokenError('Missing session claims')

                user = User.objects.select_for_update().get(
                    **{api_settings.USER_ID_FIELD: user_id}
                )

                if not user.is_active:
                    raise TokenError('Inactive user')

                if int(token_version) != user.token_version:
                    raise TokenError('Token version mismatch')

                device = TrustedDevice.objects.select_for_update().get(
                    user=user,
                    session_id=session_id,
                    is_active=True,
                )

                if old_refresh['jti'] != device.refresh_jti:
                    raise TokenError('Refresh token already rotated')

                if (
                    not user.shop_id
                    or not user.shop.is_active
                    or user.shop.license_status != user.shop.LicenseStatus.ACTIVE
                ):
                    raise TokenError('Inactive shop license')

                # توکن قبلی دیگر قابل استفاده نخواهد بود.
                old_refresh.blacklist()

                new_refresh = RefreshToken.for_user(user)
                new_refresh['sid'] = str(device.session_id)
                new_refresh['ver'] = user.token_version

                device.refresh_jti = new_refresh['jti']
                device.last_used_at = timezone.now()
                device.save(update_fields=[
                    'refresh_jti',
                    'last_used_at',
                ])

                result = {
                    'access': str(new_refresh.access_token),
                    'refresh': str(new_refresh),
                }

            response = success_response({'message': 'نشست تمدید شد.'})
            return set_auth_cookies(request, response, result)

        except (
            TokenError,
            User.DoesNotExist,
            TrustedDevice.DoesNotExist,
            ValueError,
            TypeError,
        ):
            return error_response(
                'INVALID_REFRESH_TOKEN',
                'توکن تمدید معتبر نیست یا نشست آن منقضی شده است.',
                status.HTTP_401_UNAUTHORIZED,
            )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        session_id = request.auth.get('sid')

        device = TrustedDevice.objects.filter(
            user=request.user,
            session_id=session_id,
            is_active=True,
        ).first()

        if not device:
            return error_response(
                'SESSION_NOT_FOUND',
                'نشست فعالی برای خروج پیدا نشد.',
                status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            device.is_active = False
            device.revoked_at = timezone.now()
            device.save(update_fields=['is_active', 'revoked_at'])

        record_security_event(request.user, 'logout', session_id=device.session_id)
        response = success_response({
            'message': 'با موفقیت از این دستگاه خارج شدید.'
        })
        return clear_auth_cookies(response)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return success_response(user_data(request.user))


class DeviceListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        current_session = str(request.auth.get('sid'))

        devices = TrustedDevice.objects.filter(
            user=request.user,
            is_active=True,
        )

        result = [
            {
                'id': device.id,
                'device_id': device.device_id,
                'device_name': device.device_name,
                'created_at': device.created_at,
                'last_used_at': device.last_used_at,
                'current': str(device.session_id) == current_session,
            }
            for device in devices
        ]

        return success_response(result)


class DeviceRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, device_pk):
        device = TrustedDevice.objects.filter(
            pk=device_pk,
            user=request.user,
            is_active=True,
        ).first()

        if not device:
            return error_response(
                'DEVICE_NOT_FOUND',
                'دستگاه فعال پیدا نشد.',
                status.HTTP_404_NOT_FOUND,
            )

        device.is_active = False
        device.revoked_at = timezone.now()
        device.save(update_fields=['is_active', 'revoked_at'])

        record_security_event(request.user, 'device_revoked', session_id=device.session_id)
        response = success_response({
            'message': 'دستگاه با موفقیت از حساب خارج شد.'
        })
        if str(request.auth.get('sid')) == str(device.session_id):
            return clear_auth_cookies(response)
        return response


class LogoutAllDevicesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        revoked_count = TrustedDevice.objects.filter(user=request.user, is_active=True).count()
        TrustedDevice.objects.filter(
            user=request.user,
            is_active=True,
        ).update(
            is_active=False,
            revoked_at=timezone.now(),
        )
        record_security_event(request.user, 'logout_all', details={'revoked_session_count': revoked_count})

        response = success_response({
            'message': 'تمام دستگاه‌ها از حساب خارج شدند.'
        })
        return clear_auth_cookies(response)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')
        password_confirm = request.data.get('password_confirm')

        if not all([current_password, new_password, password_confirm]):
            return error_response(
                'INVALID_INPUT',
                'تمام فیلدهای رمز عبور الزامی هستند.',
                status.HTTP_400_BAD_REQUEST,
            )

        user = request.user

        if not user.check_password(current_password):
            return error_response(
                'INVALID_CURRENT_PASSWORD',
                'رمز عبور فعلی صحیح نیست.',
                status.HTTP_400_BAD_REQUEST,
            )

        if new_password != password_confirm:
            return error_response(
                'PASSWORD_MISMATCH',
                'تکرار رمز عبور جدید مطابقت ندارد.',
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            return error_response(
                'INVALID_PASSWORD',
                'رمز عبور جدید قابل قبول نیست.',
                status.HTTP_400_BAD_REQUEST,
                {'new_password': list(exc.messages)},
            )

        user.set_password(new_password)
        user.save(update_fields=['password'])
        record_security_event(user, 'password_changed')

        response = success_response({
            'message': 'رمز عبور تغییر کرد. برای ادامه دوباره وارد شوید.'
        })
        return clear_auth_cookies(response)


class StaffListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def _owner_shop(self, request):
        if request.user.role != 'OWNER' or not request.user.shop_id:
            return None
        return request.user.shop

    def get(self, request):
        shop = self._owner_shop(request)
        if shop is None:
            return error_response(
                'OWNER_REQUIRED',
                'فقط صاحب فروشگاه می‌تواند کارکنان را مدیریت کند.',
                status.HTTP_403_FORBIDDEN,
            )

        staff = User.objects.filter(
            shop=shop,
            role='STAFF',
        ).order_by('id')
        return success_response([
            {
                'id': user.id,
                'username': user.username,
                'full_name': user.full_name,
                'is_active': user.is_active,
                'date_joined': user.date_joined,
            }
            for user in staff
        ])

    def post(self, request):
        shop = self._owner_shop(request)
        if shop is None:
            return error_response(
                'OWNER_REQUIRED',
                'فقط صاحب فروشگاه می‌تواند حساب کارمند ایجاد کند.',
                status.HTTP_403_FORBIDDEN,
            )

        if shop.license_status != shop.LicenseStatus.ACTIVE or not shop.is_active:
            return error_response(
                'LICENSE_NOT_ACTIVE',
                'برای مدیریت کارکنان، مجوز فروشگاه باید فعال باشد.',
                status.HTTP_403_FORBIDDEN,
            )

        serializer = StaffCreateSerializer(
            data=request.data,
            context={'shop': shop},
        )
        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'اطلاعات حساب کارمند معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )

        try:
            staff_user = serializer.save()
        except IntegrityError:
            return error_response(
                'INVALID_INPUT',
                'این نام کاربری قبلاً ثبت شده است.',
                status.HTTP_400_BAD_REQUEST,
                {'username': ['این نام کاربری قبلاً ثبت شده است.']},
            )

        record_security_event(
            request.user,
            'staff_account_created',
            details={'staff_user_id': staff_user.id},
        )
        return success_response(
            {
                'id': staff_user.id,
                'username': staff_user.username,
                'full_name': staff_user.full_name,
                'role': staff_user.role,
                'is_active': staff_user.is_active,
            },
            status.HTTP_201_CREATED,
        )


class StaffDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, staff_pk):
        if request.user.role != 'OWNER' or not request.user.shop_id:
            return error_response(
                'OWNER_REQUIRED',
                'فقط صاحب فروشگاه می‌تواند حساب کارکنان را مدیریت کند.',
                status.HTTP_403_FORBIDDEN,
            )

        staff_user = User.objects.filter(
            pk=staff_pk,
            shop_id=request.user.shop_id,
            role='STAFF',
        ).first()
        if staff_user is None:
            return error_response(
                'STAFF_NOT_FOUND',
                'کارمند موردنظر در فروشگاه شما پیدا نشد.',
                status.HTTP_404_NOT_FOUND,
            )

        is_active = request.data.get('is_active')
        if not isinstance(is_active, bool):
            return error_response(
                'INVALID_INPUT',
                'وضعیت فعال بودن باید مشخص شود.',
                status.HTTP_400_BAD_REQUEST,
                {'is_active': ['مقدار باید true یا false باشد.']},
            )

        if staff_user.is_active != is_active:
            staff_user.is_active = is_active
            staff_user.save(update_fields=['is_active'])
            if not is_active:
                TrustedDevice.objects.filter(
                    user=staff_user,
                    is_active=True,
                ).update(
                    is_active=False,
                    revoked_at=timezone.now(),
                )
            record_security_event(
                request.user,
                'staff_account_activated' if is_active else 'staff_account_deactivated',
                details={'staff_user_id': staff_user.id},
            )

        return success_response({
            'id': staff_user.id,
            'username': staff_user.username,
            'full_name': staff_user.full_name,
            'role': staff_user.role,
            'is_active': staff_user.is_active,
        })
