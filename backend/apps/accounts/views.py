from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import TokenError

from .serializers import LoginSerializer
from apps.shops.models import ShopMembership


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


def get_user_membership(user):
    memberships = ShopMembership.objects.filter(
        user=user,
        is_active=True,
        shop__is_active=True
    ).select_related('shop')

    primary = memberships.filter(is_primary=True).first()

    if primary:
        return primary

    if memberships.count() == 1:
        return memberships.first()

    return None


def user_data(user, membership):
    return {
        'id': user.id,
        'username': user.username,
        'full_name': user.full_name,
        'role': membership.role if membership else None,
        'shop_id': membership.shop_id if membership else None,
    }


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

        membership = get_user_membership(user)

        if membership is None:
            return error_response(
                'SHOP_MEMBERSHIP_REQUIRED',
                'کاربر عضویت فعال در طلافروشی ندارد یا طلافروشی مشخص نیست.',
                status.HTTP_403_FORBIDDEN
            )

        refresh = RefreshToken.for_user(user)

        return success_response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': user_data(user, membership)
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
        membership = get_user_membership(request.user)

        return success_response(
            user_data(request.user, membership)
        )