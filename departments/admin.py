from django.contrib import admin

from .models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "code",
        "default_duration_minutes",
        "simultaneous_capacity",
        "working_start_time",
        "working_end_time",
        "is_bookable",
        "is_active",
    )

    list_filter = (
        "is_bookable",
        "is_active",
    )

    search_fields = (
        "name",
        "code",
    )

    ordering = (
        "display_order",
        "name",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "اطلاعات اصلی",
            {
                "fields": (
                    "name",
                    "code",
                    "color",
                    "display_order",
                )
            },
        ),
        (
            "تنظیمات نوبت‌دهی",
            {
                "fields": (
                    "default_duration_minutes",
                    "simultaneous_capacity",
                    "working_start_time",
                    "working_end_time",
                    "is_bookable",
                )
            },
        ),
        (
            "وضعیت",
            {
                "fields": (
                    "is_active",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )