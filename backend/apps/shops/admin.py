from django.contrib import admin
from .models import Shop, ShopMembership


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'is_active', 'created_at')
    search_fields = ('name',)
    list_filter = ('is_active',)


@admin.register(ShopMembership)
class ShopMembershipAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'shop',
        'role',
        'is_active',
        'is_primary'
    )
    list_filter = ('role', 'is_active', 'is_primary')
    search_fields = ('user__username', 'shop__name')