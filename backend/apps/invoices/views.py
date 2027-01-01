from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination

from apps.goldrates.models import GoldRate
from apps.shops.models import Shop

from .models import Invoice
from .serializers import (
    InvoiceCreateSerializer,
    InvoiceOutputSerializer,
)
from .services import (
    money,
    finalize_invoice,
    reverse_invoice,
    calculate_line,
)
from apps.closing.models import DailyClosing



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


def get_invoice_queryset():
    return (
        Invoice.objects
        .select_related(
            'party',
            'created_by',
            'gold_rate',
        )
        .prefetch_related(
            'items__product',
        )
    )


class InvoicePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100




class InvoicePreviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = InvoiceCreateSerializer(
            data=request.data,
            context={'request': request},
        )
        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'اطلاعات پیش‌نمایش فاکتور معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )

        shop = request.user.shop
        gold_rate = GoldRate.objects.filter(
            shop_id=request.user.shop_id,
            effective_at__lte=timezone.now(),
        ).order_by('-effective_at', '-id').first()
        if gold_rate is None:
            return error_response(
                'GOLD_RATE_NOT_FOUND',
                'ابتدا نرخ طلا را برای فروشگاه ثبت کنید.',
                status.HTTP_400_BAD_REQUEST,
            )

        invoice_type = serializer.validated_data['invoice_type']
        result_items = []
        totals = {
            'subtotal': Decimal('0.00'),
            'wage_total': Decimal('0.00'),
            'profit_total': Decimal('0.00'),
            'tax_total': Decimal('0.00'),
            'total_amount': Decimal('0.00'),
        }

        for item in serializer.validated_data['items']:
            purity = item.get('_purity', item.get('purity'))
            if invoice_type == Invoice.InvoiceType.SALE:
                wage_percent = item.get(
                    'wage_percent',
                    shop.default_wage_percent,
                )
                profit_percent = shop.default_profit_percent
                tax_percent = shop.default_tax_percent
            else:
                wage_percent = profit_percent = tax_percent = Decimal('0')

            amounts = calculate_line(
                invoice_type=invoice_type,
                weight_grams=item['weight_grams'],
                purity=purity,
                rate_per_gram=gold_rate.rate_per_gram,
                rate_karat=gold_rate.karat,
                wage_percent=wage_percent,
                profit_percent=profit_percent,
                tax_percent=tax_percent,
            )
            purchase_price_per_gram = item.get('purchase_price_per_gram')
            if (
                invoice_type == Invoice.InvoiceType.PURCHASE
                and purchase_price_per_gram is not None
            ):
                amounts['base_amount'] = money(
                    item['weight_grams'] * purchase_price_per_gram
                )
                amounts['total_amount'] = amounts['base_amount']

            for key, value in (
                ('subtotal', 'base_amount'),
                ('wage_total', 'wage_amount'),
                ('profit_total', 'profit_amount'),
                ('tax_total', 'tax_amount'),
                ('total_amount', 'total_amount'),
            ):
                totals[key] += amounts[value]

            result_items.append({
                'product_id': item.get('product_id'),
                'item_name': (
                    item['_product'].name
                    if item.get('_product') else item.get('item_name')
                ),
                'quantity': item['quantity'],
                'weight_grams': str(item['weight_grams']),
                'purity': purity,
                'rate_per_gram': str(gold_rate.rate_per_gram),
                'purchase_price_per_gram': (
                    str(purchase_price_per_gram)
                    if purchase_price_per_gram is not None else None
                ),
                'wage_percent': str(wage_percent),
                'profit_percent': str(profit_percent),
                'tax_percent': str(tax_percent),
                **{key: str(value) for key, value in amounts.items()},
            })

        return Response({
            'data': {
                'invoice_type': invoice_type,
                'gold_rate': {
                    'id': gold_rate.id,
                    'rate_per_gram': str(gold_rate.rate_per_gram),
                    'karat': gold_rate.karat,
                    'effective_at': gold_rate.effective_at,
                },
                'pricing': {
                    'default_karat': shop.default_karat,
                    'wage_percent': str(shop.default_wage_percent),
                    'profit_percent': str(shop.default_profit_percent),
                    'tax_percent': str(shop.default_tax_percent),
                },
                'items': result_items,
                'totals': {key: str(value) for key, value in totals.items()},
            }
        })


class InvoiceListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop_id = request.user.shop_id

        if not shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        queryset = get_invoice_queryset().filter(
            shop_id=shop_id,
        ).order_by('-created_at', '-id')

        invoice_type = request.query_params.get('invoice_type')
        invoice_status = request.query_params.get('status')
        search = request.query_params.get('search')

        if invoice_type:
            queryset = queryset.filter(
                invoice_type=invoice_type.upper(),
            )

        if invoice_status:
            queryset = queryset.filter(
                status=invoice_status.upper(),
            )

        if search:
            search = search.strip()

            if search:
                queryset = queryset.filter(
                    Q(invoice_number__icontains=search)
                    | Q(party__full_name__icontains=search)
                    | Q(party__phone__icontains=search)
                )

        paginator = InvoicePagination()

        page = paginator.paginate_queryset(
            queryset,
            request,
        )

        data = InvoiceOutputSerializer(
            page,
            many=True,
        ).data

        return Response({
            'data': data,
            'pagination': {
                'page': paginator.page.number,
                'page_size': paginator.page_size,
                'total_items': paginator.page.paginator.count,
                'total_pages': paginator.page.paginator.num_pages,
            },
        })

    @transaction.atomic
    def post(self, request):
        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        # Match the day-closing lock order so invoice creation cannot race closing.
        shop = Shop.objects.select_for_update().filter(pk=request.user.shop_id).first()
        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه معتبر نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        serializer = InvoiceCreateSerializer(
            data=request.data,
            context={'request': request},
        )

        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'اطلاعات فاکتور معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )

        invoice_date = serializer.validated_data.get('invoice_date') or timezone.localdate()
        if DailyClosing.is_date_closed(request.user.shop_id, invoice_date):
            return error_response(
                'DAY_CLOSED',
                'این روز بسته شده است و امکان ثبت فاکتور جدید وجود ندارد.',
                status.HTTP_409_CONFLICT,
            )



        try:
            invoice = serializer.save()

        except serializers.ValidationError as exc:
            return error_response(
                'INVALID_INPUT',
                'اطلاعات فاکتور معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                exc.detail,
            )

        invoice = (
            get_invoice_queryset()
            .get(
                id=invoice.id,
                shop_id=request.user.shop_id,
            )
        )

        return Response(
            {
                'data': InvoiceOutputSerializer(invoice).data,
            },
            status=status.HTTP_201_CREATED,
        )


class InvoiceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, invoice_id):
        shop_id = request.user.shop_id

        if not shop_id:
            return None

        return get_object_or_404(
            get_invoice_queryset(),
            id=invoice_id,
            shop_id=shop_id,
        )

    def get(self, request, invoice_id):
        invoice = self.get_object(
            request,
            invoice_id,
        )

        if invoice is None:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        return Response({
            'data': InvoiceOutputSerializer(invoice).data,
        })


class InvoiceFinalizeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, invoice_id):
        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        try:
            invoice = finalize_invoice(
                invoice_id,
                request.user,
            )

        except Invoice.DoesNotExist:
            return error_response(
                'INVOICE_NOT_FOUND',
                'فاکتور پیدا نشد.',
                status.HTTP_404_NOT_FOUND,
            )

        except ValueError as exc:
            return error_response(
                'INVOICE_FINALIZE_FAILED',
                str(exc),
                status.HTTP_400_BAD_REQUEST,
            )

        invoice = (
            get_invoice_queryset()
            .get(
                id=invoice.id,
                shop_id=request.user.shop_id,
            )
        )

        return Response({
            'data': InvoiceOutputSerializer(invoice).data,
        })


class InvoiceReverseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, invoice_id):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند فاکتور را ابطال کند.', status.HTTP_403_FORBIDDEN)

        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        serializer = serializers.Serializer(
            data=request.data,
        )

        serializer.fields['reason'] = serializers.CharField(
            allow_blank=False,
            trim_whitespace=True,
            max_length=1000,
        )

        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT',
                'علت ابطال فاکتور معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                serializer.errors,
            )

        reason = serializer.validated_data['reason']

        try:
            invoice = reverse_invoice(
                invoice_id,
                request.user,
                reason,
            )

        except Invoice.DoesNotExist:
            return error_response(
                'INVOICE_NOT_FOUND',
                'فاکتور پیدا نشد.',
                status.HTTP_404_NOT_FOUND,
            )

        except ValueError as exc:
            return error_response(
                'INVOICE_REVERSAL_FAILED',
                str(exc),
                status.HTTP_400_BAD_REQUEST,
            )

        invoice = (
            get_invoice_queryset()
            .get(
                id=invoice.id,
                shop_id=request.user.shop_id,
            )
        )

        return Response({
            'data': InvoiceOutputSerializer(invoice).data,
        })


class InvoiceReturnView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, invoice_id):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند فاکتور را مرجوع کند.', status.HTTP_403_FORBIDDEN)

        serializer = serializers.Serializer(data=request.data)
        serializer.fields['reason'] = serializers.CharField(
            allow_blank=False, trim_whitespace=True, max_length=1000
        )
        if not serializer.is_valid():
            return error_response(
                'INVALID_INPUT', 'علت مرجوعی معتبر نیست.',
                status.HTTP_400_BAD_REQUEST, serializer.errors
            )
        try:
            invoice = reverse_invoice(
                invoice_id, request.user,
                f"مرجوعی کامل: {serializer.validated_data['reason']}"
            )
        except Invoice.DoesNotExist:
            return error_response('INVOICE_NOT_FOUND', 'فاکتور پیدا نشد.', status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return error_response('INVOICE_RETURN_FAILED', str(exc), status.HTTP_409_CONFLICT)
        invoice = get_invoice_queryset().get(id=invoice.id, shop_id=request.user.shop_id)
        return Response({'data': InvoiceOutputSerializer(invoice).data})


class InvoiceCorrectionView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, invoice_id):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند فاکتور را اصلاح کند.', status.HTTP_403_FORBIDDEN)

        original = get_invoice_queryset().filter(
            id=invoice_id, shop_id=request.user.shop_id
        ).first()
        if original is None:
            return error_response('INVOICE_NOT_FOUND', 'فاکتور پیدا نشد.', status.HTTP_404_NOT_FOUND)
        if original.status != Invoice.Status.FINALIZED:
            return error_response('INVOICE_NOT_CORRECTABLE', 'فقط فاکتور نهایی‌شده قابل اصلاح است.', status.HTTP_409_CONFLICT)

        reason = str(request.data.get('reason', '')).strip()
        replacement_data = request.data.get('replacement')
        if not reason or not isinstance(replacement_data, dict):
            return error_response(
                'INVALID_INPUT',
                'علت اصلاح و اطلاعات فاکتور جایگزین الزامی است.',
                status.HTTP_400_BAD_REQUEST,
                {'reason': ['الزامی است.'], 'replacement': ['باید یک شیء فاکتور معتبر باشد.']}
            )

        replacement_serializer = InvoiceCreateSerializer(
            data=replacement_data, context={'request': request}
        )
        if not replacement_serializer.is_valid():
            return error_response(
                'INVALID_REPLACEMENT_INVOICE',
                'اطلاعات فاکتور اصلاحی معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                replacement_serializer.errors
            )

        try:
            reverse_invoice(invoice_id, request.user, f"اصلاح فاکتور: {reason}")
            corrected = replacement_serializer.save()
            corrected.corrects_invoice = original
            corrected.correction_reason = reason
            corrected.save(update_fields=['corrects_invoice', 'correction_reason', 'updated_at'])
        except Invoice.DoesNotExist:
            return error_response('INVOICE_NOT_FOUND', 'فاکتور پیدا نشد.', status.HTTP_404_NOT_FOUND)
        except (ValueError, serializers.ValidationError) as exc:
            transaction.set_rollback(True)
            details = getattr(exc, 'detail', {})
            return error_response(
                'INVOICE_CORRECTION_FAILED',
                str(exc),
                status.HTTP_409_CONFLICT,
                details
            )

        corrected = get_invoice_queryset().get(id=corrected.id, shop_id=request.user.shop_id)
        reversed_original = get_invoice_queryset().get(id=original.id, shop_id=request.user.shop_id)
        return Response({
            'data': {
                'original_invoice': InvoiceOutputSerializer(reversed_original).data,
                'corrected_invoice': InvoiceOutputSerializer(corrected).data,
            }
        }, status=status.HTTP_201_CREATED)
