
from decimal import Decimal
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import InventoryItem, InventoryMovement
from .serializers import (
    ProductSerializer,
    InventoryMovementSerializer,
    InventoryAdjustmentSerializer,
    InventoryOpeningBalanceSerializer,
)
from django.utils import timezone
from django.utils.dateparse import parse_date
from apps.closing.models import DailyClosing
from apps.shops.models import Shop


def success_response(data, status_code=status.HTTP_200_OK):
    return Response(
        {'data': data},
        status=status_code
    )


def error_response(
    code,
    message,
    details=None,
    status_code=status.HTTP_400_BAD_REQUEST
):
    return Response(
        {
            'error': {
                'code': code,
                'message': message,
                'details': details or {}
            }
        },
        status=status_code
    )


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

        return paginator.get_paginated_response(serializer.data)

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
        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        return get_object_or_404(
            InventoryItem,
            id=product_id,
            shop_id=request.user.shop_id,
            is_active=True
        )

    def get(self, request, product_id):
        product = self.get_product(request, product_id)

        if isinstance(product, Response):
            return product

        return success_response(
            ProductSerializer(
                product,
                context={'request': request}
            ).data
        )

    @transaction.atomic
    def patch(self, request, product_id):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند مشخصات محصول را ویرایش کند.', status_code=status.HTTP_403_FORBIDDEN)

        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        product = get_object_or_404(
            InventoryItem.objects.select_for_update(),
            id=product_id,
            shop_id=request.user.shop_id,
            is_active=True
        )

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

        data = serializer.validated_data

        new_owner = data.get('owner_party', product.owner_party)

        protected_fields_changed = (
            data.get('purity', product.purity) != product.purity
            or data.get('category', product.category) != product.category
            or data.get(
                'ownership_type',
                product.ownership_type
            ) != product.ownership_type
            or (
                new_owner.id if new_owner else None
            ) != product.owner_party_id
        )

        has_movements = InventoryMovement.objects.filter(
            shop_id=request.user.shop_id,
            product=product
        ).exists()

        if has_movements and protected_fields_changed:
            return error_response(
                'PRODUCT_HISTORY_LOCKED',
                'مشخصات اصلی محصول دارای سابقه گردش موجودی قابل تغییر نیست.',
                {
                    'fields': [
                        'purity',
                        'category',
                        'ownership_type',
                        'owner_party'
                    ]
                },
                status.HTTP_409_CONFLICT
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

        owned_totals = owned_movements.aggregate(
            quantity=Sum('quantity_change'),
            weight=Sum('weight_change_grams')
        )

        consigned_totals = consigned_movements.aggregate(
            quantity=Sum('quantity_change'),
            weight=Sum('weight_change_grams')
        )

        owned_quantity = owned_totals['quantity'] or 0
        consigned_quantity = consigned_totals['quantity'] or 0

        owned_weight = (
            owned_totals['weight'] or Decimal('0.000')
        )

        consigned_weight = (
            consigned_totals['weight'] or Decimal('0.000')
        )

        return success_response({
            'total_items': owned_quantity + consigned_quantity,
            'shop_owned_items': owned_quantity,
            'consigned_items': consigned_quantity,
            'total_shop_owned_weight_grams': str(owned_weight),
            'total_consigned_weight_grams': str(consigned_weight),
            'total_weight_grams': str(
                owned_weight + consigned_weight
            ),
            'categories': categories,
        })


class InventoryMovementListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        queryset = InventoryMovement.objects.filter(
            shop_id=request.user.shop_id
        ).select_related('product', 'party')

        product_id = request.query_params.get('product_id')
        movement_type = request.query_params.get('movement_type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if product_id:
            try:
                parsed_product_id = int(product_id)
                if parsed_product_id <= 0:
                    raise ValueError
            except ValueError:
                return error_response(
                    'INVALID_PRODUCT_ID',
                    'شناسه محصول معتبر نیست.',
                    {'product_id': ['باید عدد صحیح مثبت باشد.']},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(product_id=parsed_product_id)

        if movement_type:
            queryset = queryset.filter(
                movement_type=movement_type
            )

        parsed_date_from = None
        parsed_date_to = None

        if date_from:
            parsed_date_from = parse_date(date_from)
            if parsed_date_from is None:
                return error_response(
                    'INVALID_DATE_RANGE',
                    'فرمت تاریخ شروع معتبر نیست.',
                    {'date_from': ['فرمت صحیح YYYY-MM-DD است.']},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(created_at__date__gte=parsed_date_from)

        if date_to:
            parsed_date_to = parse_date(date_to)
            if parsed_date_to is None:
                return error_response(
                    'INVALID_DATE_RANGE',
                    'فرمت تاریخ پایان معتبر نیست.',
                    {'date_to': ['فرمت صحیح YYYY-MM-DD است.']},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(created_at__date__lte=parsed_date_to)

        if parsed_date_from and parsed_date_to and parsed_date_from > parsed_date_to:
            return error_response(
                'INVALID_DATE_RANGE',
                'تاریخ شروع نمی‌تواند بعد از تاریخ پایان باشد.',
                status_code=status.HTTP_400_BAD_REQUEST,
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

        return paginator.get_paginated_response(serializer.data)

class InventoryOpeningBalanceView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند موجودی اولیه ثبت کند.', status_code=status.HTTP_403_FORBIDDEN)

        shop_id = request.user.shop_id

        if not shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        # Opening balances mutate stock, so serialize them with day closing too.
        shop = Shop.objects.select_for_update().filter(pk=shop_id).first()
        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه معتبر نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )
        if DailyClosing.is_date_closed(shop_id, timezone.localdate()):
            return error_response(
                'DAY_CLOSED',
                'این روز بسته شده است و امکان ثبت موجودی اولیه وجود ندارد.',
                status_code=status.HTTP_409_CONFLICT,
            )

        serializer = InventoryOpeningBalanceSerializer(
            data=request.data,
            context={'request': request}
        )

        if not serializer.is_valid():
            return error_response(
                'VALIDATION_ERROR',
                'اطلاعات موجودی اولیه معتبر نیست.',
                serializer.errors
            )

        data = serializer.validated_data

        quantity = data['quantity']
        unit_weight = data['weight_grams']
        total_weight = unit_weight * quantity

        owner_party = data.get('owner_party')

        product = InventoryItem.objects.create(
            shop_id=shop_id,
            name=data['name'],
            category=data['category'],
            purity=data['purity'],
            weight_grams=unit_weight,
            quantity=quantity,
            ownership_type=data['ownership_type'],
            owner_party=owner_party,
            description=data['description']
        )

        movement = InventoryMovement.objects.create(
            shop_id=shop_id,
            product=product,
            movement_type=InventoryMovement.MovementType.OPENING_BALANCE,
            quantity_change=quantity,
            weight_change_grams=total_weight,
            reason='ثبت موجودی اولیه',
            party=owner_party,
            source_type='OPENING_BALANCE',
            source_id=product.id,
            created_by=request.user
        )

        return success_response(
            {
                'product': ProductSerializer(
                    product,
                    context={'request': request}
                ).data,
                'movement': InventoryMovementSerializer(
                    movement
                ).data
            },
            status.HTTP_201_CREATED
        )
class InventoryAdjustmentView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند موجودی را اصلاح کند.', status_code=status.HTTP_403_FORBIDDEN)

        shop_id = request.user.shop_id

        if not shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )
        
        # Use the same lock order as day closing and invoice finalization.
        shop = Shop.objects.select_for_update().filter(pk=shop_id).first()
        if shop is None:
            return error_response(
                'SHOP_REQUIRED',
                'فروشگاه معتبر نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        if DailyClosing.is_date_closed(shop_id, timezone.localdate()):
            return error_response(
                'DAY_CLOSED',
                'این روز بسته شده است و امکان اصلاح موجودی وجود ندارد.',
                status_code=status.HTTP_409_CONFLICT,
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

        new_quantity = (
            current_quantity + data['quantity_change']
        )

        new_weight = (
            current_weight + data['weight_change_grams']
        )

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


class ProductQrLookupView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, qr_id):
        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        product = InventoryItem.objects.filter(
            shop_id=request.user.shop_id,
            is_active=True,
        ).filter(
            Q(qr_code_id=qr_id) | Q(product_code=qr_id)
        ).select_related('owner_party').first()

        if product is None:
            return error_response(
                'PRODUCT_NOT_FOUND',
                'کالایی با این شناسه پیدا نشد.',
                status_code=status.HTTP_404_NOT_FOUND
            )

        return success_response(
            ProductSerializer(
                product,
                context={'request': request}
            ).data
        )
