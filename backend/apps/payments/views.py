from decimal import Decimal

from django.db.models import Sum
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from apps.parties.models import Party
from .models import Payment, PartyLedgerEntry
from .serializers import (
    PaymentCreateSerializer,
    PaymentOutputSerializer,
    LedgerEntrySerializer
)
from .services import create_payment


class PaymentListCreateView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        queryset = Payment.objects.filter(
            shop_id=request.user.shop_id
        ).select_related('party', 'invoice')

        party_id = request.query_params.get('party_id')
        direction = request.query_params.get('direction')
        method = request.query_params.get('method')

        if party_id:
            queryset = queryset.filter(party_id=party_id)

        if direction:
            queryset = queryset.filter(direction=direction)

        if method:
            queryset = queryset.filter(method=method)

        page = max(int(request.query_params.get('page', 1)), 1)
        page_size = min(
            max(int(request.query_params.get('page_size', 20)), 1),
            100
        )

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
                'total_pages': (total + page_size - 1) // page_size
            }
        })

    def post(self, request):

        serializer = PaymentCreateSerializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)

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
            Payment.objects.select_related('party', 'invoice'),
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
        )

        money_received = entries.filter(
            method='MONEY',
            direction='RECEIVED'
        ).aggregate(total=Sum('amount_money'))['total'] or Decimal('0')

        money_paid = entries.filter(
            method='MONEY',
            direction='PAID'
        ).aggregate(total=Sum('amount_money'))['total'] or Decimal('0')

        gold_received = entries.filter(
            method='GOLD',
            direction='RECEIVED'
        ).aggregate(total=Sum('gold_weight_grams'))['total'] or Decimal('0')

        gold_paid = entries.filter(
            method='GOLD',
            direction='PAID'
        ).aggregate(total=Sum('gold_weight_grams'))['total'] or Decimal('0')

        gold_by_purity = []

        purities = (
            entries.filter(method='GOLD')
            .values_list('gold_purity', flat=True)
            .distinct()
        )

        for purity in purities:
            purity_entries = entries.filter(
                method='GOLD',
                gold_purity=purity
            )

            received = purity_entries.filter(
                direction='RECEIVED'
            ).aggregate(total=Sum('gold_weight_grams'))['total'] or Decimal('0')

            paid = purity_entries.filter(
                direction='PAID'
            ).aggregate(total=Sum('gold_weight_grams'))['total'] or Decimal('0')

            gold_by_purity.append({
                'purity': purity,
                'received_grams': str(received),
                'paid_grams': str(paid),
                'net_received_grams': str(received - paid)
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
                    'net_received': str(money_received - money_paid)
                },
                'gold': {
                    'received_grams': str(gold_received),
                    'paid_grams': str(gold_paid),
                    'by_purity': gold_by_purity
                },
                'entries': LedgerEntrySerializer(
                    entries[:100],
                    many=True
                ).data
            }
        })