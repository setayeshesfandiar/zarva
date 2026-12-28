from django.contrib import admin, messages
from django.utils import timezone

from .models import Shop


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'owner_name',
        'phone',
        'license_status',
        'license_approved_at',
        'is_active',
    )
    search_fields = ('name', 'owner_name', 'phone')
    list_filter = ('license_status', 'is_active')
    readonly_fields = ('created_at', 'updated_at', 'license_approved_at', 'license_approved_by')
    actions = ('approve_permanent_license', 'reject_license', 'suspend_license')

    @admin.action(description='تأیید خرید و فعال‌سازی مجوز دائمی')
    def approve_permanent_license(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(
                request,
                'فقط مدیر اصلی زروا اجازه تأیید مجوز را دارد.',
                level=messages.ERROR,
            )
            return

        updated = 0
        for shop in queryset:
            shop.license_status = Shop.LicenseStatus.ACTIVE
            shop.license_approved_at = timezone.now()
            shop.license_approved_by = request.user.get_username()
            shop.is_active = True
            shop.save(update_fields=[
                'license_status',
                'license_approved_at',
                'license_approved_by',
                'is_active',
                'updated_at',
            ])
            updated += 1

        self.message_user(
            request,
            f'مجوز دائمی {updated} فروشگاه فعال شد.',
            level=messages.SUCCESS,
        )

    @admin.action(description='رد درخواست مجوز')
    def reject_license(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(
                request,
                'فقط مدیر اصلی زروا اجازه رد درخواست را دارد.',
                level=messages.ERROR,
            )
            return

        updated = queryset.update(
            license_status=Shop.LicenseStatus.REJECTED,
            license_approved_at=None,
            license_approved_by='',
        )
        self.message_user(
            request,
            f'درخواست {updated} فروشگاه رد شد.',
            level=messages.SUCCESS,
        )

    @admin.action(description='مسدودکردن مجوز فروشگاه')
    def suspend_license(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(
                request,
                'فقط مدیر اصلی زروا اجازه مسدودکردن مجوز را دارد.',
                level=messages.ERROR,
            )
            return

        updated = queryset.update(
            license_status=Shop.LicenseStatus.SUSPENDED,
        )
        self.message_user(
            request,
            f'مجوز {updated} فروشگاه مسدود شد.',
            level=messages.SUCCESS,
        )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
