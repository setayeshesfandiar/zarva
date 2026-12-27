
from decimal import Decimal

from django.utils.dateparse import parse_date
from django.shortcuts import get_object_or_404
from django.db.models import Exists, OuterRef, Sum

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from apps.parties.models import Party

from .models import Payment, PartyLedgerEntry
from .serializers import (
    PaymentCreateSerializer,
    PaymentOutputSerializer,
    LedgerEntrySerializer,
    PaymentReverseSerializer
)

from .services import create_payment, reverse_payment
from django.utils import timezone
from apps.closing.models import DailyClosing


class PaymentListCreateView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        queryset = Payment.objects.filter(
            shop_id=request.user.shop_id
        ).select_related(
            'party',
            'invoice'
        ).order_by('-created_at', '-id')

        party_id = request.query_params.get('party_id')
        direction = request.query_params.get('direction')
        method = request.query_params.get('method')

        if party_id:
         try:
             parsed_party_id = int(party_id)
             if parsed_party_id <= 0:
                 raise ValueError
         except ValueError:
             return Response({
                 'error': {
                     'code': 'INVALID_PARTY_ID',
                     'message': 'شناسه طرف حساب معتبر نیست.',
                     'details': {'party_id': ['باید عدد صحیح مثبت باشد.']}
                 }
             }, status=status.HTTP_400_BAD_REQUEST)
         queryset = queryset.filter(party_id=parsed_party_id)


        if direction:
            queryset = queryset.filter(direction=direction)

        if method:
            queryset = queryset.filter(method=method)

        # فیلتر تاریخ شروع و پایان
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        parsed_date_from = None
        parsed_date_to = None

        if date_from:
            parsed_date_from = parse_date(date_from)

            if parsed_date_from is None:
                return Response({
                    'error': {
                        'code': 'INVALID_DATE_FROM',
                        'message': 'فرمت تاریخ شروع نامعتبر است. فرمت صحیح YYYY-MM-DD است.',
                        'details': {}
                    }
                }, status=status.HTTP_400_BAD_REQUEST)

            queryset = queryset.filter(
                created_at__date__gte=parsed_date_from
            )

        if date_to:
            parsed_date_to = parse_date(date_to)

            if parsed_date_to is None:
                return Response({
                    'error': {
                        'code': 'INVALID_DATE_TO',
                        'message': 'فرمت تاریخ پایان نامعتبر است. فرمت صحیح YYYY-MM-DD است.',
                        'details': {}
                    }
                }, status=status.HTTP_400_BAD_REQUEST)

            queryset = queryset.filter(
                created_at__date__lte=parsed_date_to
            )

        if (
            parsed_date_from
            and parsed_date_to
            and parsed_date_from > parsed_date_to
        ):
            return Response({
                'error': {
                    'code': 'INVALID_DATE_RANGE',
                    'message': 'تاریخ شروع نمی‌تواند بعد از تاریخ پایان باشد.',
                    'details': {}
                }
            }, status=status.HTTP_400_BAD_REQUEST)

        # صفحه‌بندی
        try:
            page = max(
                int(request.query_params.get('page', 1)),
                1
            )

            page_size = min(
                max(
                    int(request.query_params.get('page_size', 20)),
                    1
                ),
                100
            )

        except ValueError:
            return Response({
                'error': {
                    'code': 'INVALID_PAGINATION',
                    'message': 'شماره صفحه یا اندازه صفحه نامعتبر است.',
                    'details': {}
                }
            }, status=status.HTTP_400_BAD_REQUEST)

        total = queryset.count()

        start = (page - 1) * page_size

        results = queryset[start:start + page_size]


        return Response({
            'data': PaymentOutputSerializer(
                results,
                many=True
            ).data,
            'pagination': {
                'page': page,
                'page_size': page_size,
                'total_items': total,
                'total_pages': (
                    (total + page_size - 1) // page_size
                )
            }
        })

    def post(self, request):

        if request.user.shop_id and DailyClosing.is_date_closed(request.user.shop_id, timezone.localdate()):
                 return Response({
                     'error': {
                         'code': 'DAY_CLOSED',
                         'message': 'این روز بسته شده است و امکان ثبت پرداخت جدید وجود ندارد.',
                         'details': {}
                     }
                 }, status=status.HTTP_409_CONFLICT)

        # پشتیبانی از Idempotency-Key در هدر و بدنه
        request_data = request.data.copy()

        header_key = request.headers.get('Idempotency-Key')
        body_key = request_data.get('idempotency_key')

        if header_key:
            header_key = header_key.strip()

            if not header_key:
                return Response({
                    'error': {
                        'code': 'INVALID_IDEMPOTENCY_KEY',
                        'message': 'هدر Idempotency-Key نمی‌تواند خالی باشد.',
                        'details': {}
                    }
                }, status=status.HTTP_400_BAD_REQUEST)

            if body_key and body_key.strip() != header_key:
                return Response({
                    'error': {
                        'code': 'IDEMPOTENCY_KEY_MISMATCH',
                        'message': 'مقدار Idempotency-Key در هدر و بدنه یکسان نیست.',
                        'details': {}
                    }
                }, status=status.HTTP_400_BAD_REQUEST)

            request_data['idempotency_key'] = header_key

        serializer = PaymentCreateSerializer(
            data=request_data,
            context={'request': request}
        )

        if not serializer.is_valid():
            return Response({
                'error': {
                    'code': 'INVALID_PAYMENT',
                    'message': 'اطلاعات پرداخت معتبر نیست.',
                    'details': serializer.errors,
                }
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            payment, created = create_payment(
                user=request.user,
                validated_data=serializer.validated_data
            )

        except Exception as exc:
            from django.core.exceptions import ValidationError

            if isinstance(exc, ValidationError):
                return Response({
                    'error': {
                        'code': 'PAYMENT_VALIDATION_ERROR',
                        'message': str(exc),
                        'details': {}
                    }
                }, status=status.HTTP_400_BAD_REQUEST)

            raise

        return Response({
            'data': PaymentOutputSerializer(payment).data,
            'created': created
        }, status=(
            status.HTTP_201_CREATED
            if created else status.HTTP_200_OK
        ))


class PaymentDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, payment_id):

        payment = get_object_or_404(
            Payment.objects.select_related(
                'party',
                'invoice'
            ),
            id=payment_id,
            shop_id=request.user.shop_id
        )

        return Response({
            'data': PaymentOutputSerializer(payment).data
        })


class PartyStatementView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, party_id):

        party = get_object_or_404(
            Party,
            id=party_id,
            shop_id=request.user.shop_id
        )

        entries = PartyLedgerEntry.objects.filter(
            shop_id=request.user.shop_id,
            party=party
        ).order_by('-created_at', '-id')

        # مانده واقعی پولی
        money_balance = (
            entries.aggregate(
                total=Sum('money_delta')
            )['total']
            or Decimal('0')
        )

        # شناسایی سندهای پرداختی که برگشت خورده‌اند
        reversed_entries = PartyLedgerEntry.objects.filter(
            reversal_of=OuterRef('pk')
        )

        # فقط پرداخت‌هایی که هنوز برگشت نخورده‌اند
        payment_entries = (
            entries
            .filter(entry_type='PAYMENT')
            .annotate(
                is_reversed=Exists(reversed_entries)
            )
            .filter(is_reversed=False)
        )

        # آمار دریافتی و پرداختی پولی
        money_received = (
            payment_entries.filter(
                method='MONEY',
                direction='RECEIVED'
            ).aggregate(
                total=Sum('amount_money')
            )['total']
            or Decimal('0')
        )

        money_paid = (
            payment_entries.filter(
                method='MONEY',
                direction='PAID'
            ).aggregate(
                total=Sum('amount_money')
            )['total']
            or Decimal('0')
        )

        # مانده طلا فقط در gold_by_purity گزارش می‌شود؛ عیارها قابل جمع نیستند.
        gold_received = (
            payment_entries.filter(
                method='GOLD',
                direction='RECEIVED'
            ).aggregate(
                total=Sum('gold_weight_grams')
            )['total']
            or Decimal('0')
        )

        gold_paid = (
            payment_entries.filter(
                method='GOLD',
                direction='PAID'
            ).aggregate(
                total=Sum('gold_weight_grams')
            )['total']
            or Decimal('0')
        )

        # استخراج تمام عیارهای موجود در دفتر حساب
        purities = entries.filter(
            gold_weight_delta__gt=0
        ).values_list('gold_purity', flat=True)

        negative_purities = entries.filter(
            gold_weight_delta__lt=0
        ).values_list('gold_purity', flat=True)

        all_purities = sorted(
            set(
                p for p in list(purities) + list(negative_purities)
                if p is not None
            )
        )

        gold_by_purity = []

        for purity in all_purities:

            purity_entries = entries.filter(
                gold_purity=purity
            )

            balance = (
                purity_entries.aggregate(
                    total=Sum('gold_weight_delta')
                )['total']
                or Decimal('0')
            )

            received = (
                payment_entries.filter(
                    method='GOLD',
                    gold_purity=purity,
                    direction='RECEIVED'
                ).aggregate(
                    total=Sum('gold_weight_grams')
                )['total']
                or Decimal('0')
            )

            paid = (
                payment_entries.filter(
                    method='GOLD',
                    gold_purity=purity,
                    direction='PAID'
                ).aggregate(
                    total=Sum('gold_weight_grams')
                )['total']
                or Decimal('0')
            )

            gold_by_purity.append({
                'purity': purity,
                'received_grams': str(received),
                'paid_grams': str(paid),
                'net_received_grams': str(received - paid),
                'balance_grams': str(balance),
                'balance_direction': (
                    'PARTY_OWES_SHOP' if balance > 0
                    else 'SHOP_OWES_PARTY' if balance < 0
                    else 'SETTLED'
                )
            })

        return Response({
            'data': {
                'party': {
                    'id': party.id,
                    'full_name': party.full_name,
                    'phone': party.phone
                },
                'money': {
                    'received': str(money_received),
                    'paid': str(money_paid),
                    'net_received': str(
                        money_received - money_paid
                    ),
                    'balance': str(money_balance)
                },
                'gold': {
                    'by_purity': gold_by_purity
                },
                'entries': LedgerEntrySerializer(
                    entries[:100],
                    many=True
                ).data
            }
        })


class PaymentReverseView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, payment_id):

        payment = get_object_or_404(
            Payment,
            id=payment_id,
            shop_id=request.user.shop_id
        )

        serializer = PaymentReverseSerializer(
            data=request.data
        )

        if not serializer.is_valid():
            return Response({
                'error': {
                    'code': 'INVALID_PAYMENT_REVERSAL',
                    'message': 'اطلاعات برگشت پرداخت معتبر نیست.',
                    'details': serializer.errors,
                }
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            reversal_entry = reverse_payment(
                payment_id=payment.id,
                user=request.user,
                reason=serializer.validated_data['reason']
            )

        except Exception as exc:
            from django.core.exceptions import ValidationError

            if isinstance(exc, ValidationError):
                message = (
                    exc.messages
                    if hasattr(exc, 'messages')
                    else str(exc)
                )

                return Response({
                    'error': {
                        'code': 'PAYMENT_REVERSAL_FAILED',
                        'message': message,
                        'details': {}
                    }
                }, status=status.HTTP_400_BAD_REQUEST)

            raise

        return Response({
            'data': {
                'payment_id': payment.id,
                'reversal_entry': LedgerEntrySerializer(
                    reversal_entry
                ).data
            }
        }, status=status.HTTP_200_OK)
