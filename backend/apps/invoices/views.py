from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from rest_framework import serializers

from .models import Invoice
from .serializers import (
    InvoiceCreateSerializer,
    InvoiceOutputSerializer,
)
from .services import finalize_invoice, reverse_invoice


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


class InvoicePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class InvoiceListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status.HTTP_403_FORBIDDEN,
            )

        queryset = (
            Invoice.objects
            .filter(shop_id=request.user.shop_id)
            .select_related('party', 'created_by', 'gold_rate')
            .prefetch_related('items__product')
        )

        invoice_type = request.query_params.get('invoice_type')
        invoice_status = request.query_params.get('status')
        search = request.query_params.get('search')

        if invoice_type:
            queryset = queryset.filter(invoice_type=invoice_type.upper())

        if invoice_status:
            queryset = queryset.filter(status=invoice_status.upper())

        if search:
            queryset = queryset.filter(
                Q(invoice_number__icontains=search)
                | Q(party__full_name__icontains=search)
                | Q(party__phone__icontains=search)
            )

        paginator = InvoicePagination()
        page = paginator.paginate_queryset(queryset, request)

        data = InvoiceOutputSerializer(page, many=True).data

        return Response({
            'data': data,
            'pagination': {
                'page': paginator.page.number,
                'page_size': paginator.page_size,
                'total_items': paginator.page.paginator.count,
                'total_pages': paginator.page.paginator.num_pages,
            },
        })

    def post(self, request):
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

        try:
            invoice = serializer.save()
        except serializers.ValidationError as exc:
            return error_response(
                'INVALID_INPUT',
                'اطلاعات فاکتور معتبر نیست.',
                status.HTTP_400_BAD_REQUEST,
                exc.detail,
            )

        return Response(
            {'data': InvoiceOutputSerializer(invoice).data},
            status=status.HTTP_201_CREATED,
        )


class InvoiceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, invoice_id):
        return get_object_or_404(
            Invoice.objects
            .select_related('party', 'gold_rate')
            .prefetch_related('items__product'),
            id=invoice_id,
            shop_id=request.user.shop_id,
        )

    def get(self, request, invoice_id):
        invoice = self.get_object(request, invoice_id)
        return Response({
            'data': InvoiceOutputSerializer(invoice).data
        })


class InvoiceFinalizeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, invoice_id):
        try:
            invoice = finalize_invoice(invoice_id, request.user)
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
            Invoice.objects
            .select_related('party', 'gold_rate')
            .prefetch_related('items__product')
            .get(id=invoice.id)
        )

        return Response({
            'data': InvoiceOutputSerializer(invoice).data
        })


class InvoiceReverseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, invoice_id):
        reason = request.data.get('reason', '').strip()

        if not reason:
            return error_response(
                'REVERSAL_REASON_REQUIRED',
                'علت ابطال فاکتور الزامی است.',
                status.HTTP_400_BAD_REQUEST,
            )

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
            Invoice.objects
            .select_related('party', 'gold_rate')
            .prefetch_related('items__product')
            .get(id=invoice.id)
        )

        return Response({
            'data': InvoiceOutputSerializer(invoice).data
        })