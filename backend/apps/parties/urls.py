from django.urls import path

from .views import (
    PartyListCreateView,
    PartyDetailView,
)

urlpatterns = [
    path(
        '',
        PartyListCreateView.as_view(),
        name='party-list-create'
    ),

    path(
        '<int:party_id>/',
        PartyDetailView.as_view(),
        name='party-detail'
    ),
]