from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AuditLog


class AuditLogPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 100


class AuditLogListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != 'OWNER':
            return Response({'error': {'code': 'OWNER_REQUIRED', 'message': 'فقط مالک فروشگاه اجازه مشاهده سوابق را دارد.', 'details': {}}}, status=status.HTTP_403_FORBIDDEN)
        if not request.user.shop_id:
            return Response({'error': {'code': 'SHOP_REQUIRED', 'message': 'کاربر به فروشگاه متصل نیست.', 'details': {}}}, status=status.HTTP_403_FORBIDDEN)

        queryset = AuditLog.objects.filter(shop_id=request.user.shop_id).select_related('actor')
        action = request.query_params.get('action')
        entity_type = request.query_params.get('entity_type')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if action:
            if action.upper() not in AuditLog.Action.values:
                return Response({'error': {'code': 'INVALID_ACTION', 'message': 'نوع عملیات معتبر نیست.', 'details': {}}}, status=status.HTTP_400_BAD_REQUEST)
            queryset = queryset.filter(action=action.upper())
        if entity_type:
            queryset = queryset.filter(entity_type=entity_type[:80])
        if date_from:
            parsed = parse_date(date_from)
            if parsed is None:
                return Response({'error': {'code': 'INVALID_DATE', 'message': 'فرمت تاریخ معتبر نیست.', 'details': {'date_from': ['فرمت صحیح YYYY-MM-DD است.']}}}, status=status.HTTP_400_BAD_REQUEST)
            queryset = queryset.filter(created_at__date__gte=parsed)
        if date_to:
            parsed = parse_date(date_to)
            if parsed is None:
                return Response({'error': {'code': 'INVALID_DATE', 'message': 'فرمت تاریخ معتبر نیست.', 'details': {'date_to': ['فرمت صحیح YYYY-MM-DD است.']}}}, status=status.HTTP_400_BAD_REQUEST)
            queryset = queryset.filter(created_at__date__lte=parsed)

        paginator = AuditLogPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        data = [{
            'id': item.id,
            'action': item.action,
            'entity_type': item.entity_type,
            'entity_id': item.entity_id,
            'changes': item.changes,
            'actor': ({'id': item.actor_id, 'username': item.actor.username} if item.actor_id else None),
            'request': {'method': item.request_method, 'path': item.request_path, 'ip_address': item.ip_address},
            'created_at': item.created_at,
        } for item in page]
        return Response({
            'data': data,
            'pagination': {
                'page': paginator.page.number,
                'page_size': paginator.page.paginator.per_page,
                'total_items': paginator.page.paginator.count,
                'total_pages': paginator.page.paginator.num_pages,
            },
        })
