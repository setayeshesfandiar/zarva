from datetime import datetime

from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination

from .models import GoldRate
from .serializers import GoldRateSerializer, PricingSettingsSerializer


def error_response(code, message, status_code):
    return Response(
        {
            'error': {
                'code': code,
                'message': message,
                'details': {},
            }
        },
        status=status_code,
    )


def get_user_shop(request):
    if not request.user.shop_id:
        return None

    shop = request.user.shop

    if not shop.is_active:
        return None

    return shop


def settings_data(shop):
    return {
        'default_karat': shop.default_karat,
        'default_wage_percent': str(shop.default_wage_percent),
        'default_profit_percent': str(shop.default_profit_percent),
        'default_tax_percent': str(shop.default_tax_percent),
    }


class GoldRatePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class GoldRateListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop = get_user_shop(request)

        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه فعال برای کاربر پیدا نشد.',
                status.HTTP_403_FORBIDDEN,
            )

        queryset = GoldRate.objects.filter(shop=shop)

        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if date_from:
            parsed = parse_date(date_from)
            if parsed is None:
                return error_response(
                    'INVALID_DATE',
                    'فرمت date_from باید YYYY-MM-DD باشد.',
                    status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(effective_at__date__gte=parsed)

        if date_to:
            parsed = parse_date(date_to)
            if parsed is None:
                return error_response(
                    'INVALID_DATE',
                    'فرمت date_to باید YYYY-MM-DD باشد.',
                    status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(effective_at__date__lte=parsed)

        paginator = GoldRatePagination()
        page = paginator.paginate_queryset(queryset, request)

        serializer = GoldRateSerializer(page, many=True)

        return Response({
            'data': serializer.data,
            'pagination': {
                'page': paginator.page.number,
                'page_size': paginator.page_size,
                'total_items': paginator.page.paginator.count,
                'total_pages': paginator.page.paginator.num_pages,
            },
        })

    def post(self, request):
        if request.user.role != 'OWNER':
            return Response({'error': {'code': 'OWNER_REQUIRED', 'message': 'فقط مالک می‌تواند نرخ طلا را ثبت کند.', 'details': {}}}, status=status.HTTP_403_FORBIDDEN)

        shop = get_user_shop(request)

        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه فعال برای کاربر پیدا نشد.',
                status.HTTP_403_FORBIDDEN,
            )

        serializer = GoldRateSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {
                    'error': {
                        'code': 'INVALID_INPUT',
                        'message': 'اطلاعات نرخ طلا معتبر نیست.',
                        'details': serializer.errors,
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        gold_rate = serializer.save(
            shop=shop,
            created_by=request.user,
        )

        return Response(
            {'data': GoldRateSerializer(gold_rate).data},
            status=status.HTTP_201_CREATED,
        )


class LatestGoldRateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop = get_user_shop(request)

        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه فعال برای کاربر پیدا نشد.',
                status.HTTP_403_FORBIDDEN,
            )

        gold_rate = GoldRate.objects.filter(
            shop=shop
        ).order_by('-effective_at', '-id').first()

        if gold_rate is None:
            return error_response(
                'GOLD_RATE_NOT_FOUND',
                'هنوز نرخی برای این فروشگاه ثبت نشده است.',
                status.HTTP_404_NOT_FOUND,
            )

        return Response({
            'data': GoldRateSerializer(gold_rate).data
        })


class PricingSettingsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop = get_user_shop(request)

        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه فعال برای کاربر پیدا نشد.',
                status.HTTP_403_FORBIDDEN,
            )

        return Response({'data': settings_data(shop)})

    def patch(self, request):
        if request.user.role != 'OWNER':
            return error_response(
                'OWNER_REQUIRED',
                'فقط مالک فروشگاه اجازه تغییر تنظیمات قیمت‌گذاری را دارد.',
                status.HTTP_403_FORBIDDEN,
            )

        shop = get_user_shop(request)

        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه فعال برای کاربر پیدا نشد.',
                status.HTTP_403_FORBIDDEN,
            )

        serializer = PricingSettingsSerializer(
            shop,
            data=request.data,
            partial=True,
        )

        if not serializer.is_valid():
            return Response(
                {
                    'error': {
                        'code': 'INVALID_INPUT',
                        'message': 'تنظیمات قیمت‌گذاری معتبر نیست.',
                        'details': serializer.errors,
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer.save()

        return Response({'data': settings_data(shop)})