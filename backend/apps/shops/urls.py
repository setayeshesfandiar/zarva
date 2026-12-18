from django.urls import path

from .views import ShopDetailView

urlpatterns = [
    path('', ShopDetailView.as_view(), name='shop-detail'),
]
