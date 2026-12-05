from django.urls import path

from .views import (
    GoldRateListCreateView,
    LatestGoldRateView,
    PricingSettingsView,
)

urlpatterns = [
    path('gold-rates/', GoldRateListCreateView.as_view(), name='gold-rate-list'),
    path('gold-rates/latest/', LatestGoldRateView.as_view(), name='latest-gold-rate'),
    path('pricing/settings/', PricingSettingsView.as_view(), name='pricing-settings'),
]