from django.contrib import admin

from .models import SmsMessage, SmsTemplate


@admin.register(SmsTemplate)
class SmsTemplateAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "code",
        "is_active",
        "updated_at",
    )

    list_filter = (
        "is_active",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "title",
        "code",
        "body_template",
        "description",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = (
        "title",
    )

    list_per_page = 20

    save_on_top = True

    fieldsets = (
        (
            "مشخصات قالب",
            {
                "fields": (
                    "title",
                    "code",
                    "is_active",
                )
            },
        ),
        (
            "متن پیامک",
            {
                "fields": (
                    "body_template",
                    "description",
                )
            },
        ),
        (
            "زمان‌ها",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )


@admin.register(SmsMessage)
class SmsMessageAdmin(admin.ModelAdmin):
    list_display = (
        "recipient_mobile",
        "template",
        "status",
        "attempt_count",
        "scheduled_for",
        "sent_at",
        "created_at",
    )

    list_filter = (
        "status",
        "template",
        "created_at",
        "scheduled_for",
        "sent_at",
    )

    search_fields = (
        "recipient_mobile",
        "body",
        "provider_message_id",
        "provider_status",
        "last_error",
        "object_id",
        "created_by__username",
        "created_by__first_name",
        "created_by__last_name",
    )

    list_select_related = (
        "template",
        "content_type",
        "created_by",
    )

    readonly_fields = (
        "recipient_mobile",
        "template",
        "body",
        "status",
        "content_type",
        "object_id",
        "provider_message_id",
        "provider_status",
        "attempt_count",
        "max_attempts",
        "scheduled_for",
        "sent_at",
        "failed_at",
        "last_error",
        "provider_response",
        "metadata",
        "created_by",
        "created_at",
        "updated_at",
    )

    ordering = (
        "-created_at",
    )

    date_hierarchy = "created_at"

    list_per_page = 30

    fieldsets = (
        (
            "اطلاعات پیامک",
            {
                "fields": (
                    "recipient_mobile",
                    "template",
                    "body",
                    "status",
                )
            },
        ),
        (
            "ارسال و تلاش‌ها",
            {
                "fields": (
                    "attempt_count",
                    "max_attempts",
                    "scheduled_for",
                    "sent_at",
                    "failed_at",
                    "last_error",
                )
            },
        ),
        (
            "پاسخ سرویس پیامک",
            {
                "fields": (
                    "provider_message_id",
                    "provider_status",
                    "provider_response",
                )
            },
        ),
        (
            "رکورد مرتبط",
            {
                "fields": (
                    "content_type",
                    "object_id",
                    "metadata",
                )
            },
        ),
        (
            "اطلاعات سیستمی",
            {
                "fields": (
                    "created_by",
                    "created_at",
                    "updated_at",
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