from django.contrib import admin

from .models import Appointment, AppointmentRequest


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        "patient",
        "department",
        "practitioner",
        "start_at",
        "end_at",
        "status",
        "session_number",
        "conflict_override",
    )

    list_filter = (
        "status",
        "department",
        "conflict_override",
        "start_at",
    )

    search_fields = (
        "patient__first_name",
        "patient__last_name",
        "patient__national_id",
        "patient__contact_mobile",
        "department__name",
        "practitioner__username",
        "practitioner__first_name",
        "practitioner__last_name",
        "notes",
        "cancellation_reason",
    )

    autocomplete_fields = (
        "patient",
        "department",
        "practitioner",
        "created_by",
    )

    list_select_related = (
        "patient",
        "department",
        "practitioner",
        "created_by",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    date_hierarchy = "start_at"

    ordering = (
        "start_at",
    )

    list_per_page = 20

    save_on_top = True

    fieldsets = (
        (
            "مشخصات نوبت",
            {
                "fields": (
                    "patient",
                    "department",
                    "practitioner",
                    "start_at",
                    "end_at",
                    "status",
                    "session_number",
                )
            },
        ),
        (
            "توضیحات و لغو",
            {
                "fields": (
                    "notes",
                    "cancellation_reason",
                )
            },
        ),
        (
            "کنترل تداخل",
            {
                "fields": (
                    "conflict_override",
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

    def save_model(self, request, obj, form, change):
        if obj.created_by_id is None:
            obj.created_by = request.user

        super().save_model(
            request,
            obj,
            form,
            change,
        )


@admin.register(AppointmentRequest)
class AppointmentRequestAdmin(admin.ModelAdmin):
    list_display = (
        "patient",
        "department",
        "preferred_date",
        "preferred_time_start",
        "preferred_time_end",
        "preferred_practitioner",
        "status",
        "created_at",
    )

    list_filter = (
        "status",
        "department",
        "preferred_date",
        "created_at",
    )

    search_fields = (
        "patient__first_name",
        "patient__last_name",
        "patient__national_id",
        "patient__contact_mobile",
        "department__name",
        "preferred_practitioner__username",
        "preferred_practitioner__first_name",
        "preferred_practitioner__last_name",
        "patient_notes",
        "review_notes",
    )

    autocomplete_fields = (
        "patient",
        "department",
        "preferred_practitioner",
        "submitted_by",
        "reviewed_by",
        "linked_appointment",
    )

    list_select_related = (
        "patient",
        "department",
        "preferred_practitioner",
        "submitted_by",
        "reviewed_by",
        "linked_appointment",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    date_hierarchy = "preferred_date"

    ordering = (
        "-created_at",
    )

    list_per_page = 20

    save_on_top = True

    fieldsets = (
        (
            "اطلاعات بیمار و خدمت",
            {
                "fields": (
                    "patient",
                    "department",
                    "preferred_practitioner",
                )
            },
        ),
        (
            "زمان ترجیحی",
            {
                "fields": (
                    "preferred_date",
                    "preferred_time_start",
                    "preferred_time_end",
                )
            },
        ),
        (
            "توضیحات بیمار",
            {
                "fields": (
                    "patient_notes",
                    "submitted_by",
                )
            },
        ),
        (
            "بررسی درخواست",
            {
                "fields": (
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "review_notes",
                    "linked_appointment",
                )
            },
        ),
        (
            "اطلاعات سیستمی",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        if obj.submitted_by_id is None:
            obj.submitted_by = request.user

        super().save_model(
            request,
            obj,
            form,
            change,
        )