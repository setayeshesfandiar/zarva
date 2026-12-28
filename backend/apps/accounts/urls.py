
from django.urls import path

from .views import (
    RegisterView,
    CsrfTokenView,
    LoginView,
    RefreshView,
    LogoutView,
    MeView,
    DeviceListView,
    DeviceRevokeView,
    LogoutAllDevicesView,
    ChangePasswordView,
    StaffListCreateView,
    StaffDetailView,
)


urlpatterns = [
    path('csrf/', CsrfTokenView.as_view(), name='csrf-token'),
    path('login/', LoginView.as_view(), name='login'),
    path('refresh/', RefreshView.as_view(), name='refresh'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('me/', MeView.as_view(), name='me'),
    path('register/', RegisterView.as_view(), name='register'),

    path('devices/', DeviceListView.as_view(), name='device-list'),
    path(
        'devices/<int:device_pk>/',
        DeviceRevokeView.as_view(),
        name='device-revoke',
    ),
    path(
        'devices/logout-all/',
        LogoutAllDevicesView.as_view(),
        name='logout-all-devices',
    ),
    path('staff/', StaffListCreateView.as_view(), name='staff-list-create'),
    path('staff/<int:staff_pk>/', StaffDetailView.as_view(), name='staff-detail'),
    path(
        'change-password/',
        ChangePasswordView.as_view(),
        name='change-password',
    ),
]
