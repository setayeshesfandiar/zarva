from django.contrib import admin
from django.urls import path, include

from .health import health_check


urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/shop/', include('apps.shops.urls')),
    path('api/v1/parties/', include('apps.parties.urls')),
    path('api/v1/', include('apps.inventory.urls')),
    path('api/v1/', include('apps.goldrates.urls')),
    path('api/v1/', include('apps.invoices.urls')),

    path('api/v1/health/', health_check, name='health-check'),
    path('api/v1/', include('apps.payments.urls')),
    path('api/v1/', include('apps.closing.urls')),
    path('api/v1/', include('apps.auditlog.urls')),
]