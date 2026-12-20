from django.contrib import admin

from .models import GoldRate


@admin.register(GoldRate)
class GoldRateAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'shop',
        'rate_per_gram',
        'karat',
        'effective_at',
        'created_by',
    )
    list_filter = ('shop', 'karat', 'effective_at')
    search_fields = ('shop__name', 'notes')
    readonly_fields = ('created_at',)
    ordering = ('-effective_at',)