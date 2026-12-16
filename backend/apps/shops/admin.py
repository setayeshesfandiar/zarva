from django.contrib import admin
from .models import Shop


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'owner_name',
        'phone',
        'is_active',
    )
    search_fields = ('name', 'owner_name', 'phone')
    list_filter = ('is_active',)