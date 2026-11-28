from django.contrib import admin
from django.urls import path, include
from .health import health_check


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/health/', health_check, name='health-check'),
]