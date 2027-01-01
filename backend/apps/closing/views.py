from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.invoices.models import Invoice
from apps.inventory.models import InventoryItem, InventoryMovement
from apps.payments.models import Payment, PartyLedgerEntry
from apps.shops.models import Shop

from .models import DailyClosing


def error(code, message, status_code=400, details=None):
    return Response({'error': {'code': code, 'message': message, 'details': details or {}}}, status=status_code)


def owner_required(request):
    if request.user.role != 'OWNER':
        return error('OWNER_REQUIRED', 'فقط مالک فروشگاه اجازه انجام این عملیات را دارد.', 403)
    return None


def daily_summary(shop_id, day):
    invoices = Invoice.objects.filter(shop_id=shop_id, invoice_date=day, status='FINALIZED')
    payments = Payment.objects.filter(shop_id=shop_id, created_at__date=day)
    payment_ledger = PartyLedgerEntry.objects.filter(
        shop_id=shop_id,
        created_at__date=day,
        entry_type__in=[
            PartyLedgerEntry.EntryType.PAYMENT,
            PartyLedgerEntry.EntryType.REVERSAL,
        ],
        method=Payment.Method.MONEY,
    )
    money_received_delta = (
        payment_ledger.filter(direction=Payment.Direction.RECEIVED)
        .aggregate(v=Sum('money_delta'))['v'] or Decimal('0')
    )
    money_paid_delta = (
        payment_ledger.filter(direction=Payment.Direction.PAID)
        .aggregate(v=Sum('money_delta'))['v'] or Decimal('0')
    )
    movements = InventoryMovement.objects.filter(shop_id=shop_id, created_at__date=day)
    return {
        'invoices': {
            'count': invoices.count(),
            'sales_count': invoices.filter(invoice_type='SALE').count(),
            'purchase_count': invoices.filter(invoice_type='PURCHASE').count(),
            'sales_total': str(invoices.filter(invoice_type='SALE').aggregate(v=Sum('total_amount'))['v'] or Decimal('0')),
            'purchase_total': str(invoices.filter(invoice_type='PURCHASE').aggregate(v=Sum('total_amount'))['v'] or Decimal('0')),
        },
        'payments': {
            'count': payments.count(),
            # Net cash movement includes payment reversals recorded in the ledger.
            'money_received': str((-money_received_delta).quantize(Decimal('0.01'))),
            'money_paid': str(money_paid_delta.quantize(Decimal('0.01'))),
        },
        'inventory_movements': {
            'count': movements.count(),
            'quantity_delta': movements.aggregate(v=Sum('quantity_change'))['v'] or 0,
            'weight_delta_grams': str(movements.aggregate(v=Sum('weight_change_grams'))['v'] or Decimal('0')),
        },
    }


class DailyClosingView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop_id = request.user.shop_id
        if not shop_id:
            return error('SHOP_REQUIRED', 'کاربر به فروشگاه متصل نیست.', 403)
        day = timezone.localdate()
        closing = DailyClosing.objects.filter(shop_id=shop_id, closing_date=day).first()
        return Response({'data': {
            'date': day.isoformat(),
            'is_closed': bool(closing and closing.is_closed),
            'closing': ({
                'id': closing.id, 'summary': closing.summary,
                'notes': closing.notes, 'closed_at': closing.closed_at,
                'reopened_at': closing.reopened_at,
                'reopen_reason': closing.reopen_reason,
            } if closing else None),
            'preview': daily_summary(shop_id, day) if not closing or not closing.is_closed else None,
        }})

    @transaction.atomic
    def post(self, request):
        denied = owner_required(request)
        if denied:
            return denied
        shop_id = request.user.shop_id
        if not shop_id:
            return error('SHOP_REQUIRED', 'کاربر به فروشگاه متصل نیست.', 403)
        Shop.objects.select_for_update().get(pk=shop_id)
        day = timezone.localdate()
        existing = DailyClosing.objects.select_for_update().filter(shop_id=shop_id, closing_date=day).first()
        if existing and existing.is_closed:
            return error('DAY_ALREADY_CLOSED', 'این روز قبلاً بسته شده است.', 409, {'closing_id': existing.id})
        summary = daily_summary(shop_id, day)
        if existing:
            existing.summary = summary
            existing.notes = request.data.get('notes', '')
            existing.closed_by = request.user
            existing.closed_at = timezone.now()
            existing.reopened_at = None
            existing.reopened_by = None
            existing.reopen_reason = ''
            existing.save()
            closing = existing
        else:
            closing = DailyClosing.objects.create(
                shop_id=shop_id, closing_date=day, summary=summary,
                notes=request.data.get('notes', ''), closed_by=request.user,
            )
        return Response({'data': {'id': closing.id, 'date': day.isoformat(), 'summary': closing.summary, 'closed_at': closing.closed_at}}, status=status.HTTP_201_CREATED)


class DailyReopenView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        denied = owner_required(request)
        if denied:
            return denied
        if not request.user.shop_id:
            return error('SHOP_REQUIRED', 'کاربر به فروشگاه متصل نیست.', 403)

        # Keep the same lock order as closing and all stock/payment/invoice writes:
        # lock the tenant row first, then the daily-closing row. This serializes
        # reopening against concurrent writes and avoids lock-order deadlocks.
        shop = Shop.objects.select_for_update().filter(pk=request.user.shop_id).first()
        if shop is None:
            return error('SHOP_REQUIRED', 'فروشگاه معتبر نیست.', 403)

        day = timezone.localdate()
        closing = DailyClosing.objects.select_for_update().filter(shop_id=shop.pk, closing_date=day).first()
        if not closing or not closing.is_closed:
            return error('DAY_NOT_CLOSED', 'برای امروز بستن روز فعالی وجود ندارد.', 404)
        reason = str(request.data.get('reason', '')).strip()
        if not reason:
            return error('REOPEN_REASON_REQUIRED', 'ذکر دلیل بازگشایی روز الزامی است.', 400, {'reason': ['این فیلد الزامی است.']})
        closing.reopened_at = timezone.now()
        closing.reopened_by = request.user
        closing.reopen_reason = reason
        closing.save(update_fields=['reopened_at', 'reopened_by', 'reopen_reason'])
        return Response({'data': {'id': closing.id, 'is_closed': False, 'reopened_at': closing.reopened_at}})


class ReportsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop_id = request.user.shop_id
        if not shop_id:
            return error('SHOP_REQUIRED', 'کاربر به فروشگاه متصل نیست.', 403)
        today = timezone.localdate()
        raw_from = request.query_params.get('date_from', today.replace(day=1).isoformat())
        raw_to = request.query_params.get('date_to', today.isoformat())
        date_from = parse_date(raw_from)
        date_to = parse_date(raw_to)
        if date_from is None or date_to is None or date_from > date_to:
            return error('INVALID_DATE_RANGE', 'بازه تاریخ معتبر نیست.', 400, {
                'date_from': ['فرمت صحیح YYYY-MM-DD است.'],
                'date_to': ['فرمت صحیح YYYY-MM-DD است.'],
            })
        sales = Invoice.objects.filter(shop_id=shop_id, status='FINALIZED', invoice_type='SALE', invoice_date__range=[date_from, date_to])
        purchases = Invoice.objects.filter(shop_id=shop_id, status='FINALIZED', invoice_type='PURCHASE', invoice_date__range=[date_from, date_to])
        payments = Payment.objects.filter(shop_id=shop_id, created_at__date__range=[date_from, date_to])
        payment_ledger = PartyLedgerEntry.objects.filter(
            shop_id=shop_id,
            created_at__date__range=[date_from, date_to],
            entry_type__in=[
                PartyLedgerEntry.EntryType.PAYMENT,
                PartyLedgerEntry.EntryType.REVERSAL,
            ],
            method=Payment.Method.MONEY,
        )
        money_received_delta = (
            payment_ledger.filter(direction=Payment.Direction.RECEIVED)
            .aggregate(v=Sum('money_delta'))['v'] or Decimal('0')
        )
        money_paid_delta = (
            payment_ledger.filter(direction=Payment.Direction.PAID)
            .aggregate(v=Sum('money_delta'))['v'] or Decimal('0')
        )
        movements = InventoryMovement.objects.filter(
            shop_id=shop_id,
            created_at__date__range=[date_from, date_to],
        )
        inventory = InventoryItem.objects.filter(shop_id=shop_id, is_active=True)
        closed_dates = list(
            DailyClosing.objects.filter(
                shop_id=shop_id,
                closing_date__range=[date_from, date_to],
                reopened_at__isnull=True,
            ).order_by('closing_date').values_list('closing_date', flat=True)
        )
        return Response({'data': {
            'period': {'date_from': date_from.isoformat(), 'date_to': date_to.isoformat()},
            'closed_dates': [day.isoformat() for day in closed_dates],
            'sales': {'count': sales.count(), 'total': str(sales.aggregate(v=Sum('total_amount'))['v'] or Decimal('0'))},
            'purchases': {'count': purchases.count(), 'total': str(purchases.aggregate(v=Sum('total_amount'))['v'] or Decimal('0'))},
            'payments': {
                'count': payments.count(),
                'money_received': str((-money_received_delta).quantize(Decimal('0.01'))),
                'money_paid': str(money_paid_delta.quantize(Decimal('0.01'))),
            },
            'inventory': {'active_products': inventory.count(), 'by_category': list(inventory.values('category').annotate(count=Count('id')).order_by('category'))},
            'inventory_movements': {
                'count': movements.count(),
                'quantity_delta': movements.aggregate(v=Sum('quantity_change'))['v'] or 0,
                'weight_delta_grams': str(
                    movements.aggregate(v=Sum('weight_change_grams'))['v']
                    or Decimal('0')
                ),
            },
        }})
