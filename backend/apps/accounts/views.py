
import uuid

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status

from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from .models import TrustedDevice
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    RefreshTokenSerializer,
)
from .services import issue_device_tokens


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
    tokens = issue_device_tokens(
        user=user,
        device_id=device_id,
        device_name=device_name,
    )
    return {
        **tokens,
        'user': user_data(user),
    }


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)

        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'اطلاعات ثبت‌نام معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )
        data = serializer.validated_data.copy()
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

         

        result = device_tokens_response(
            user,
            data.get('device_id') or default_device_id(),
            data.get('device_name') or 'دستگاه فعلی',
        )

        return success_response(result, status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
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
            return error_response(
                'INVALID_CREDENTIALS',
                'نام کاربری یا رمز عبور اشتباه است.',
                status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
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

        result = device_tokens_response(
            user,
            data.get('device_id') or default_device_id(),
            data.get('device_name') or 'دستگاه فعلی',
        )

        return success_response(result)


class RefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RefreshTokenSerializer(data=request.data)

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

                if not user.shop_id or not user.shop.is_active:
                    raise TokenError('Inactive shop')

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

            return success_response(result)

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

        return success_response({
            'message': 'با موفقیت از این دستگاه خارج شدید.'
        })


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

        return success_response({
            'message': 'دستگاه با موفقیت از حساب خارج شد.'
        })


class LogoutAllDevicesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        TrustedDevice.objects.filter(
            user=request.user,
            is_active=True,
        ).update(
            is_active=False,
            revoked_at=timezone.now(),
        )

        return success_response({
            'message': 'تمام دستگاه‌ها از حساب خارج شدند.'
        })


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

        return success_response({
            'message': 'رمز عبور تغییر کرد. برای ادامه دوباره وارد شوید.'
        })
