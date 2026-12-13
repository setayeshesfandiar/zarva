
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import TokenError

from .serializers import LoginSerializer, RegisterSerializer


User = get_user_model()


def success_response(data):
    return Response({'data': data})


def error_response(code, message, status_code):
    return Response(
        {
            'error': {
                'code': code,
                'message': message,
                'details': {}
            }
        },
        status=status_code
    )


def user_data(user):
    return {
        'id': user.id,
        'username': user.username,
        'full_name': user.full_name,
        'role': user.role,
        'shop_id': user.shop_id,
    }


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {
                    'error': {
                        'code': 'INVALID_INPUT',
                        'message': 'اطلاعات ثبت‌نام معتبر نیست.',
                        'details': serializer.errors
                    }
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = serializer.save()

        except IntegrityError:
            username = serializer.validated_data['username']

            if User.objects.filter(username=username).exists():
                return Response(
                    {
                        'error': {
                            'code': 'INVALID_INPUT',
                            'message': 'اطلاعات ثبت‌نام معتبر نیست.',
                            'details': {
                                'username': [
                                    'این نام کاربری قبلاً ثبت شده است.'
                                ]
                            }
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            raise

        refresh = RefreshToken.for_user(user)

        return Response(
            {
                'data': {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'user': user_data(user)
                }
            },
            status=status.HTTP_201_CREATED
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)

        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'اطلاعات ورودی معتبر نیست.',
                status.HTTP_400_BAD_REQUEST
            )

        user = authenticate(
            request,
            username=serializer.validated_data['username'],
            password=serializer.validated_data['password']
        )

        if user is None:
            return error_response(
                'INVALID_CREDENTIALS',
                'نام کاربری یا رمز عبور اشتباه است.',
                status.HTTP_401_UNAUTHORIZED
            )

        if not user.is_active:
            return error_response(
                'USER_INACTIVE',
                'حساب کاربری غیرفعال است.',
                status.HTTP_403_FORBIDDEN
            )

        if not user.shop_id or not user.shop.is_active:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه فعال متصل نیست.',
                status.HTTP_403_FORBIDDEN
            )

        refresh = RefreshToken.for_user(user)

        return success_response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': user_data(user)
        })


class RefreshView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = TokenRefreshSerializer(data=request.data)

        if not serializer.is_valid():
            return error_response(
                'INVALID_REFRESH_TOKEN',
                'توکن تمدید معتبر نیست.',
                status.HTTP_401_UNAUTHORIZED
            )

        return success_response(serializer.validated_data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return error_response(
                'REFRESH_TOKEN_REQUIRED',
                'توکن تمدید ارسال نشده است.',
                status.HTTP_400_BAD_REQUEST
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()

        except TokenError:
            return error_response(
                'INVALID_REFRESH_TOKEN',
                'توکن تمدید معتبر نیست.',
                status.HTTP_400_BAD_REQUEST
            )

        return success_response({
            'message': 'با موفقیت خارج شدید.'
        })


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return success_response(user_data(request.user))
