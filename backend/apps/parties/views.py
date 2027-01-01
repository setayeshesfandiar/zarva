from django.db.models import Q

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.exceptions import NotFound

from .models import Party
from .serializers import PartySerializer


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


class PartyPagination(PageNumberPagination):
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


class PartyListCreateView(APIView):

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        shop_id = self.request.user.shop_id

        if not shop_id:
            return Party.objects.none()

        return Party.objects.filter(
            shop_id=shop_id,
            is_active=True
        )

    def get(self, request):

        if not request.user.shop_id:
            return error_response(
                'SHOP_REQUIRED',
                'کاربر به فروشگاه متصل نیست.',
                status_code=status.HTTP_403_FORBIDDEN
            )

        queryset = self.get_queryset()

        search = request.query_params.get('search')
        role = request.query_params.get('role')

        if search:
            queryset = queryset.filter(
                Q(full_name__icontains=search)
                | Q(phone__icontains=search)
                | Q(national_id__icontains=search)
            )

        if role:
            allowed_roles = [
                choice[0] for choice in Party.Role.choices
            ]

            if role not in allowed_roles:
                return error_response(
                    'VALIDATION_ERROR',
                    'نقش انتخاب‌شده معتبر نیست.',
                    {'role': ['مقدار نامعتبر است.']}
                )

            queryset = queryset.filter(roles__contains=[role])

        paginator = PartyPagination()

        try:
            page = paginator.paginate_queryset(
                queryset,
                request,
                view=self
            )
        except NotFound:
            return error_response(
                'VALIDATION_ERROR',
                'شماره صفحه معتبر نیست.',
                {'page': ['صفحه درخواستی وجود ندارد.']}
            )

        serializer = PartySerializer(page, many=True)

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

        serializer = PartySerializer(data=request.data)

        if not serializer.is_valid():
            return error_response(
                'VALIDATION_ERROR',
                'اطلاعات ارسالی معتبر نیست.',
                serializer.errors
            )

        party = serializer.save(
            shop_id=request.user.shop_id
        )

        return success_response(
            PartySerializer(party).data,
            status.HTTP_201_CREATED
        )


class PartyDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get_object(self, request, party_id):

        if not request.user.shop_id:
            return None

        return Party.objects.filter(
            id=party_id,
            shop_id=request.user.shop_id,
            is_active=True
        ).first()

    def get(self, request, party_id):

        party = self.get_object(request, party_id)

        if party is None:
            return error_response(
                'RESOURCE_NOT_FOUND',
                'شخص موردنظر پیدا نشد.',
                status_code=status.HTTP_404_NOT_FOUND
            )

        return success_response(
            PartySerializer(party).data
        )

    def patch(self, request, party_id):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند اطلاعات طرف حساب را ویرایش کند.', status_code=status.HTTP_403_FORBIDDEN)


        party = self.get_object(request, party_id)

        if party is None:
            return error_response(
                'RESOURCE_NOT_FOUND',
                'شخص موردنظر پیدا نشد.',
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = PartySerializer(
            party,
            data=request.data,
            partial=True
        )

        if not serializer.is_valid():
            return error_response(
                'VALIDATION_ERROR',
                'اطلاعات ارسالی معتبر نیست.',
                serializer.errors
            )

        serializer.save()

        return success_response(
            serializer.data
        )

    def put(self, request, party_id):
        if request.user.role != 'OWNER':
            return error_response('OWNER_REQUIRED', 'فقط مالک می‌تواند اطلاعات طرف حساب را ویرایش کند.', status_code=status.HTTP_403_FORBIDDEN)


        party = self.get_object(request, party_id)

        if party is None:
            return error_response(
                'RESOURCE_NOT_FOUND',
                'شخص موردنظر پیدا نشد.',
                status_code=status.HTTP_404_NOT_FOUND
            )

        serializer = PartySerializer(
            party,
            data=request.data
        )

        if not serializer.is_valid():
            return error_response(
                'VALIDATION_ERROR',
                'اطلاعات ارسالی معتبر نیست.',
                serializer.errors
            )

        serializer.save()

        return success_response(
            serializer.data
        )