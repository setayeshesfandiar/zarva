from django.urls import path

from .views import DailyClosingView, DailyReopenView, ReportsView

urlpatterns = [
    path('day-closing/', DailyClosingView.as_view(), name='daily-closing'),
    path('day-closing/reopen/', DailyReopenView.as_view(), name='daily-closing-reopen'),
    path('reports/', ReportsView.as_view(), name='reports'),
]
