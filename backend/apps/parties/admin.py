from django.contrib import admin

from .models import Party


@admin.register(Party)
class PartyAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'full_name',
        'phone',
        'national_id',
        'shop',
        'is_active',
        'created_at',
    )

    list_filter = (
        'is_active',
        'shop',
    )

    search_fields = (
        'full_name',
        'phone',
        'national_id',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )