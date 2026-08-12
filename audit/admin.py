from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "actor",
        "action",
        "object_repr",
        "content_type",
        "ip_address",
        "created_at",
    )

    list_filter = (
        "action",
        "content_type",
        "created_at",
    )

    search_fields = (
        "actor__username",
        "actor__first_name",
        "actor__last_name",
        "object_id",
        "object_repr",
        "description",
        "ip_address",
        "request_path",
    )

    list_select_related = (
        "actor",
        "content_type",
    )

    readonly_fields = (
        "actor",
        "action",
        "content_type",
        "object_id",
        "object_repr",
        "description",
        "changes",
        "metadata",
        "ip_address",
        "user_agent",
        "request_path",
        "created_at",
    )

    ordering = (
        "-created_at",
    )

    date_hierarchy = "created_at"

    list_per_page = 20

    fieldsets = (
        (
            "اطلاعات فعالیت",
            {
                "fields": (
                    "actor",
                    "action",
                    "created_at",
                    "description",
                )
            },
        ),
        (
            "رکورد مرتبط",
            {
                "fields": (
                    "content_type",
                    "object_id",
                    "object_repr",
                )
            },
        ),
        (
            "جزئیات تغییرات",
            {
                "fields": (
                    "changes",
                    "metadata",
                )
            },
        ),
        (
            "اطلاعات درخواست",
            {
                "fields": (
                    "ip_address",
                    "user_agent",
                    "request_path",
                )
            },
        ),
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False