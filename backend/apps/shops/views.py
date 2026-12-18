from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Shop
from .serializers import ShopSerializer


class ShopDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_shop(self, request):
        if not request.user.shop_id:
            return None
        return Shop.objects.filter(pk=request.user.shop_id, is_active=True).first()

    def get(self, request):
        shop = self.get_shop(request)
        if shop is None:
            return Response({'error': {'code': 'SHOP_NOT_FOUND', 'message': 'فروشگاه فعالی برای حساب پیدا نشد.', 'details': {}}}, status=status.HTTP_404_NOT_FOUND)
        return Response({'data': ShopSerializer(shop).data})

    def patch(self, request):
        if request.user.role != 'OWNER':
            return Response({'error': {'code': 'OWNER_REQUIRED', 'message': 'فقط مالک فروشگاه اجازه ویرایش تنظیمات را دارد.', 'details': {}}}, status=status.HTTP_403_FORBIDDEN)
        shop = self.get_shop(request)
        if shop is None:
            return Response({'error': {'code': 'SHOP_NOT_FOUND', 'message': 'فروشگاه فعالی برای حساب پیدا نشد.', 'details': {}}}, status=status.HTTP_404_NOT_FOUND)
        serializer = ShopSerializer(shop, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response({'error': {'code': 'INVALID_SHOP_DATA', 'message': 'اطلاعات فروشگاه معتبر نیست.', 'details': serializer.errors}}, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response({'data': serializer.data})
