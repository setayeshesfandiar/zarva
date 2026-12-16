from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum, F, DecimalField, ExpressionWrapper
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework import status

from .models import InventoryItem, InventoryMovement
from .serializers import (
    ProductSerializer,
    InventoryMovementSerializer,
    InventoryAdjustmentSerializer,
)


def success_response(data, status_code=status.HTTP_200_OK):
    return Response({'data': data}, status=status_code)


def error_response(
    code,
    message,
    details=None,
    status_code=status.HTTP_400_BAD_REQUEST
):
    return Response({
        'error': {
            'code': code,
            'message': message,
            'details': details or {}
        }
    }, status=status_code)


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response({
            'data': data,
            'pagination': {
                'page': self.page.number,
                'page_size': self.page.paginator.per_page,
                'total_items': self.page.paginator.count,
                'total_pages': self.page.paginator.num_pages,
            }
        })


class ProductListCreateView(APIView):

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return InventoryItem.objects.filter(
            shop_id=self.request.user.shop_id,
            is_active=True
        ).select_related('owner_party')

    def get(self, request):

        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        queryset = self.get_queryset()

        search = request.query_params.get('search')
        category = request.query_params.get('category')
        purity = request.query_params.get('purity')
        ownership_type = request.query_params.get('ownership_type')

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
            )

        if category:
            queryset = queryset.filter(category=category)

        if purity:
            if not purity.isdigit():
                return error_response(
                    'VALIDATION_ERROR',
                    'خلوص واردشده معتبر نیست.',
                    {'purity': ['باید عدد صحیح باشد.']}
                )
            queryset = queryset.filter(purity=int(purity))

        if ownership_type:
            if ownership_type not in ['SHOP_OWNED', 'CONSIGNED']:
                return error_response(
                    'VALIDATION_ERROR',
                    'نوع مالکیت معتبر نیست.',
                    {'ownership_type': ['مقدار نامعتبر است.']}
                )
            queryset = queryset.filter(
                ownership_type=ownership_type
            )

        paginator = StandardPagination()
        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self
        )

        serializer = ProductSerializer(
            page,
            many=True,
            context={'request': request}
        )

        return paginator.get_paginated_response(
            serializer.data
        )

    def post(self, request):

        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        serializer = ProductSerializer(
            data=request.data,
            context={'request': request}
        )

        if not serializer.is_valid():
            return error_response(
                'VALIDATION_ERROR',
                'اطلاعات محصول معتبر نیست.',
                serializer.errors
            )

        product = serializer.save(
            shop_id=request.user.shop_id
        )

        return success_response(
            ProductSerializer(
                product,
                context={'request': request}
            ).data,
            status.HTTP_201_CREATED
        )


class ProductDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get_product(self, request, product_id):
        return get_object_or_404(
            InventoryItem,
            id=product_id,
            shop_id=request.user.shop_id,
            is_active=True
        )

    def get(self, request, product_id):

        product = self.get_product(request, product_id)

        return success_response(
            ProductSerializer(
                product,
                context={'request': request}
            ).data
        )

    def patch(self, request, product_id):

        product = self.get_product(request, product_id)

        serializer = ProductSerializer(
            product,
            data=request.data,
            partial=True,
            context={'request': request}
        )

        if not serializer.is_valid():
            return error_response(
                'VALIDATION_ERROR',
                'اطلاعات محصول معتبر نیست.',
                serializer.errors
            )

        serializer.save()

        return success_response(serializer.data)


class InventorySummaryView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        shop_id = request.user.shop_id

        if not shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        products = InventoryItem.objects.filter(
            shop_id=shop_id,
            is_active=True
        )

        movements = InventoryMovement.objects.filter(
            shop_id=shop_id
        )

        categories = []

        category_values = products.values_list(
            'category',
            flat=True
        ).distinct()

        for category in category_values:

            category_product_ids = products.filter(
                category=category
            ).values_list('id', flat=True)

            category_movements = movements.filter(
                product_id__in=category_product_ids
            )

            quantity = (
                category_movements.aggregate(
                    total=Sum('quantity_change')
                )['total'] or 0
            )

            weight = (
                category_movements.aggregate(
                    total=Sum('weight_change_grams')
                )['total'] or Decimal('0.000')
            )

            categories.append({
                'category': category,
                'quantity': quantity,
                'weight_grams': str(weight),
            })

        owned_ids = products.filter(
            ownership_type='SHOP_OWNED'
        ).values_list('id', flat=True)

        consigned_ids = products.filter(
            ownership_type='CONSIGNED'
        ).values_list('id', flat=True)

        owned_movements = movements.filter(
            product_id__in=owned_ids
        )

        consigned_movements = movements.filter(
            product_id__in=consigned_ids
        )

        owned_quantity = (
            owned_movements.aggregate(
                total=Sum('quantity_change')
            )['total'] or 0
        )

        consigned_quantity = (
            consigned_movements.aggregate(
                total=Sum('quantity_change')
            )['total'] or 0
        )

        owned_weight = (
            owned_movements.aggregate(
                total=Sum('weight_change_grams')
            )['total'] or Decimal('0.000')
        )

        return success_response({
            'total_items': owned_quantity + consigned_quantity,
            'shop_owned_items': owned_quantity,
            'consigned_items': consigned_quantity,
            'total_shop_owned_weight_grams': str(owned_weight),
            'categories': categories,
        })


class InventoryMovementListView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        queryset = InventoryMovement.objects.filter(
            shop_id=request.user.shop_id
        ).select_related('product', 'party')

        product_id = request.query_params.get('product_id')
        movement_type = request.query_params.get('movement_type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if product_id:
            queryset = queryset.filter(product_id=product_id)

        if movement_type:
            queryset = queryset.filter(
                movement_type=movement_type
            )

        if date_from:
            queryset = queryset.filter(
                created_at__date__gte=date_from
            )

        if date_to:
            queryset = queryset.filter(
                created_at__date__lte=date_to
            )

        paginator = StandardPagination()
        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self
        )

        serializer = InventoryMovementSerializer(
            page,
            many=True
        )

        return paginator.get_paginated_response(
            serializer.data
        )


class InventoryAdjustmentView(APIView):

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):

        shop_id = request.user.shop_id

        if not shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        serializer = InventoryAdjustmentSerializer(
            data=request.data
        )

        if not serializer.is_valid():
            return error_response(
                'VALIDATION_ERROR',
                'اطلاعات اصلاح موجودی معتبر نیست.',
                serializer.errors
            )

        data = serializer.validated_data

        try:
            product = InventoryItem.objects.select_for_update().get(
                id=data['product_id'],
                shop_id=shop_id,
                is_active=True
            )
        except InventoryItem.DoesNotExist:
            return error_response(
                'INVALID_PRODUCT',
                'محصول موردنظر پیدا نشد.',
                status_code=status.HTTP_404_NOT_FOUND
            )

        current = InventoryMovement.objects.filter(
            product=product,
            shop_id=shop_id
        ).aggregate(
            quantity=Sum('quantity_change'),
            weight=Sum('weight_change_grams')
        )

        current_quantity = current['quantity'] or 0
        current_weight = current['weight'] or Decimal('0.000')

        new_quantity = current_quantity + data['quantity_change']
        new_weight = current_weight + data['weight_change_grams']

        if new_quantity < 0 or new_weight < 0:
            return error_response(
                'INSUFFICIENT_STOCK',
                'موجودی جدید نمی‌تواند منفی باشد.',
                {
                    'available_quantity': current_quantity,
                    'available_weight_grams': str(current_weight)
                },
                status.HTTP_409_CONFLICT
            )

        movement = InventoryMovement.objects.create(
            shop_id=shop_id,
            product=product,
            movement_type='ADJUSTMENT',
            quantity_change=data['quantity_change'],
            weight_change_grams=data['weight_change_grams'],
            reason=data['reason'],
            created_by=request.user
        )

        return success_response(
            InventoryMovementSerializer(movement).data,
            status.HTTP_201_CREATED
        )