
from decimal import Decimal

from django.utils.dateparse import parse_date
from django.shortcuts import get_object_or_404
from django.db.models import Exists, OuterRef, Sum

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import transaction, IntegrityError
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from pathlib import Path
import mimetypes

from apps.parties.models import Party

from .models import Payment, PartyLedgerEntry, BankCard, DepositSubmission
from .serializers import (
    PaymentCreateSerializer,
    PaymentOutputSerializer,
    LedgerEntrySerializer,
    PaymentReverseSerializer,
    BankCardSerializer,
    DepositSubmissionCreateSerializer,
    DepositSubmissionOutputSerializer,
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
                        'message': 'ثبت پرداخت با وضعیت فعلی امکان‌پذیر نیست.',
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

        try:
            page = max(int(request.query_params.get('page', 1)), 1)
            page_size = min(max(int(request.query_params.get('page_size', 100)), 1), 100)
        except ValueError:
            return Response({
                'error': {
                    'code': 'INVALID_PAGINATION',
                    'message': 'شماره صفحه یا اندازه صفحه نامعتبر است.',
                    'details': {},
                }
            }, status=status.HTTP_400_BAD_REQUEST)

        total_entries = entries.count()
        start = (page - 1) * page_size
        page_entries = entries[start:start + page_size]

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
                    page_entries,
                    many=True
                ).data,
                'pagination': {
                    'page': page,
                    'page_size': page_size,
                    'total_items': total_entries,
                    'total_pages': (total_entries + page_size - 1) // page_size,
                }
            }
        })


class PaymentReverseView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, payment_id):
        if request.user.role != 'OWNER':
            return Response({'error': {'code': 'OWNER_REQUIRED', 'message': 'فقط مالک می‌تواند پرداخت را برگشت بزند.', 'details': {}}}, status=status.HTTP_403_FORBIDDEN)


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
                return Response({
                    'error': {
                        'code': 'PAYMENT_REVERSAL_FAILED',
                        'message': 'برگشت پرداخت با وضعیت فعلی امکان‌پذیر نیست.',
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



class BankCardListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cards = BankCard.objects.filter(shop_id=request.user.shop_id)
        if request.user.role != 'OWNER':
            cards = cards.filter(is_active=True)
        return Response({'data': BankCardSerializer(cards, many=True, context={'request': request}).data})

    def post(self, request):
        if request.user.role != 'OWNER':
            return Response({'error': 'فقط مالک می‌تواند کارت بانکی ثبت کند.'}, status=status.HTTP_403_FORBIDDEN)
        serializer = BankCardSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                if serializer.validated_data.get('is_default'):
                    for existing in BankCard.objects.select_for_update().filter(shop_id=request.user.shop_id, is_default=True):
                        existing.is_default = False
                        existing.save(update_fields=['is_default'])
                card = serializer.save(shop_id=request.user.shop_id, created_by=request.user)
        except IntegrityError:
            return Response({'error': {'code': 'DUPLICATE_BANK_CARD', 'message': 'این شماره کارت قبلاً برای فروشگاه ثبت شده است.', 'details': {}}}, status=status.HTTP_409_CONFLICT)
        return Response({'data': BankCardSerializer(card, context={'request': request}).data}, status=status.HTTP_201_CREATED)


class BankCardDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, card_id):
        if request.user.role != 'OWNER':
            return Response({'error': 'فقط مالک می‌تواند کارت‌ها را تغییر دهد.'}, status=status.HTTP_403_FORBIDDEN)
        card = get_object_or_404(BankCard, pk=card_id, shop_id=request.user.shop_id)
        serializer = BankCardSerializer(card, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                if serializer.validated_data.get('is_default'):
                    for existing in BankCard.objects.select_for_update().filter(shop_id=request.user.shop_id, is_default=True).exclude(pk=card.pk):
                        existing.is_default = False
                        existing.save(update_fields=['is_default'])
                card = serializer.save()
        except IntegrityError:
            return Response({'error': {'code': 'DUPLICATE_BANK_CARD', 'message': 'این شماره کارت قبلاً برای فروشگاه ثبت شده است.', 'details': {}}}, status=status.HTTP_409_CONFLICT)
        return Response({'data': BankCardSerializer(card, context={'request': request}).data})

    def delete(self, request, card_id):
        if request.user.role != 'OWNER':
            return Response({'error': 'فقط مالک می‌تواند کارت‌ها را غیرفعال کند.'}, status=status.HTTP_403_FORBIDDEN)
        card = get_object_or_404(BankCard, pk=card_id, shop_id=request.user.shop_id)
        if card.deposit_submissions.filter(status=DepositSubmission.Status.PENDING).exists():
            return Response({'error': 'این کارت درخواست واریزی در انتظار تأیید دارد.'}, status=status.HTTP_409_CONFLICT)
        card.is_active = False
        card.is_default = False
        card.save(update_fields=['is_active', 'is_default'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class DepositSubmissionListCreateView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        queryset = DepositSubmission.objects.filter(shop_id=request.user.shop_id).select_related('party', 'bank_card', 'submitted_by', 'reviewed_by')
        requested_status = request.query_params.get('status')
        if requested_status in DepositSubmission.Status.values:
            queryset = queryset.filter(status=requested_status)
        return Response({'data': DepositSubmissionOutputSerializer(queryset, many=True, context={'request': request}).data})

    def post(self, request):
        if request.user.shop_id is None:
            return Response({'error': 'کاربر به فروشگاه متصل نیست.'}, status=status.HTTP_400_BAD_REQUEST)
        if request.user.role not in ('OWNER', 'STAFF'):
            return Response({'error': 'دسترسی ثبت واریزی ندارید.'}, status=status.HTTP_403_FORBIDDEN)
        serializer = DepositSubmissionCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        submission = DepositSubmission.objects.create(
            shop_id=request.user.shop_id,
            party=data['party'],
            bank_card=data['bank_card'],
            amount=data['amount'],
            tracking_code=data.get('tracking_code', ''),
            notes=data.get('notes', ''),
            receipt_image=data.get('receipt_image'),
            submitted_by=request.user,
        )
        return Response({'data': DepositSubmissionOutputSerializer(submission, context={'request': request}).data}, status=status.HTTP_201_CREATED)


class DepositSubmissionReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, submission_id):
        if request.user.role != 'OWNER':
            return Response({'error': 'فقط مالک فروشگاه می‌تواند واریزی را تأیید یا رد کند.'}, status=status.HTTP_403_FORBIDDEN)
        action = request.data.get('action')
        reason = str(request.data.get('reason', '')).strip()
        if action not in ('approve', 'reject'):
            return Response({'error': 'عملیات باید approve یا reject باشد.'}, status=status.HTTP_400_BAD_REQUEST)
        if action == 'reject' and not reason:
            return Response({'error': 'علت رد واریزی الزامی است.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            submission = get_object_or_404(
                DepositSubmission.objects.select_for_update().select_related('party', 'bank_card'),
                pk=submission_id, shop_id=request.user.shop_id,
            )
            if submission.status != DepositSubmission.Status.PENDING:
                return Response({'error': 'این واریزی قبلاً بررسی شده است.'}, status=status.HTTP_409_CONFLICT)
            if action == 'approve':
                if not submission.bank_card.is_active:
                    return Response({'error': 'کارت مقصد غیرفعال شده است و امکان تأیید وجود ندارد.'}, status=status.HTTP_409_CONFLICT)
                try:
                    payment, created = create_payment(
                        user=request.user,
                        validated_data={
                            'party': submission.party,
                            'invoice': None,
                            'direction': Payment.Direction.RECEIVED,
                            'method': Payment.Method.MONEY,
                            'payment_method': Payment.PaymentMethod.BANK_TRANSFER,
                            'amount_money': submission.amount,
                            'gold_weight_grams': None,
                            'gold_purity': None,
                            'tracking_code': submission.tracking_code,
                            'notes': submission.notes,
                            'idempotency_key': f'deposit-approval-{submission.pk}',
                        },
                    )
                except ValidationError as exc:
                    return Response(
                        {'error': {'code': 'DEPOSIT_APPROVAL_FAILED', 'message': 'تأیید واریزی با وضعیت فعلی امکان‌پذیر نیست.', 'details': {}}},
                        status=status.HTTP_409_CONFLICT,
                    )
                payment.bank_card = submission.bank_card
                payment.save(update_fields=['bank_card'])
                submission.payment = payment
                submission.status = DepositSubmission.Status.APPROVED
            else:
                submission.status = DepositSubmission.Status.REJECTED
                submission.rejection_reason = reason
            submission.reviewed_by = request.user
            submission.reviewed_at = timezone.now()
            submission.save(update_fields=['payment', 'status', 'rejection_reason', 'reviewed_by', 'reviewed_at'])
        return Response({'data': DepositSubmissionOutputSerializer(submission, context={'request': request}).data})



class DepositReceiptView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, submission_id):
        submission = get_object_or_404(
            DepositSubmission.objects.select_related('shop'),
            pk=submission_id,
            shop_id=request.user.shop_id,
        )
        if not submission.receipt_image:
            raise Http404
        try:
            submission.receipt_image.open('rb')
        except (FileNotFoundError, OSError):
            raise Http404
        suffix = Path(submission.receipt_image.name).suffix
        content_type = mimetypes.guess_type(submission.receipt_image.name)[0] or 'application/octet-stream'
        return FileResponse(
            submission.receipt_image,
            as_attachment=False,
            filename=f'deposit-receipt-{submission.pk}{suffix}',
            content_type=content_type,
        )
