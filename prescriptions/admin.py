from django.contrib import admin

from .models import (
    Prescription,
    PrescriptionExercise,
    PrescriptionExerciseDay,
)


class PrescriptionExerciseInline(admin.TabularInline):
    model = PrescriptionExercise
    extra = 0
    show_change_link = True

    autocomplete_fields = (
        "exercise",
    )

    fields = (
        "exercise",
        "patient_instructions",
        "internal_notes",
        "display_order",
        "is_active",
    )

    ordering = (
        "display_order",
        "id",
    )


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = (
        "patient",
        "practitioner",
        "start_date",
        "end_date",
        "session_number",
        "status",
        "activated_at",
    )

    list_filter = (
        "status",
        "practitioner",
    )

    search_fields = (
        "patient__first_name",
        "patient__last_name",
        "patient__national_id",
        "patient__contact_mobile",
        "practitioner__first_name",
        "practitioner__last_name",
        "practitioner__username",
        "general_notes",
    )

    autocomplete_fields = (
        "patient",
        "practitioner",
        "source_appointment",
        "replaces",
        "created_by",
    )

    list_select_related = (
        "patient",
        "practitioner",
        "source_appointment",
        "replaces",
        "created_by",
    )

    readonly_fields = (
        "activated_at",
        "created_at",
        "updated_at",
    )

    ordering = (
        "-start_date",
        "-created_at",
    )

    list_per_page = 20

    inlines = (
        PrescriptionExerciseInline,
    )

    fieldsets = (
        (
            "اطلاعات نسخه",
            {
                "fields": (
                    "patient",
                    "practitioner",
                    "source_appointment",
                    "session_number",
                    "start_date",
                    "end_date",
                    "status",
                )
            },
        ),
        (
            "نسخه قبلی و توضیحات",
            {
                "fields": (
                    "replaces",
                    "general_notes",
                )
            },
        ),
        (
            "اطلاعات ثبت",
            {
                "fields": (
                    "created_by",
                    "activated_at",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )


class PrescriptionExerciseDayInline(admin.TabularInline):
    model = PrescriptionExerciseDay
    extra = 0

    fields = (
        "weekday",
        "sets",
        "repetitions",
        "duration_seconds",
        "times_per_day",
        "preferred_time",
        "timing_instruction",
        "daily_notes",
        "is_active",
    )

    ordering = (
        "weekday",
        "id",
    )


@admin.register(PrescriptionExercise)
class PrescriptionExerciseAdmin(admin.ModelAdmin):
    list_display = (
        "prescription",
        "exercise",
        "display_order",
        "is_active",
        "updated_at",
    )

    list_filter = (
        "is_active",
        "exercise__category",
    )

    search_fields = (
        "prescription__patient__first_name",
        "prescription__patient__last_name",
        "exercise__title",
        "patient_instructions",
        "internal_notes",
    )

    autocomplete_fields = (
        "prescription",
        "exercise",
    )

    list_select_related = (
        "prescription",
        "prescription__patient",
        "exercise",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = (
        "prescription",
        "display_order",
    )

    list_per_page = 20

    inlines = (
        PrescriptionExerciseDayInline,
    )


@admin.register(PrescriptionExerciseDay)
class PrescriptionExerciseDayAdmin(admin.ModelAdmin):
    list_display = (
        "prescription_exercise",
        "weekday",
        "sets",
        "repetitions",
        "duration_seconds",
        "times_per_day",
        "is_active",
    )

    list_filter = (
        "weekday",
        "is_active",
    )

    search_fields = (
        "prescription_exercise__exercise__title",
        "prescription_exercise__prescription__patient__first_name",
        "prescription_exercise__prescription__patient__last_name",
        "timing_instruction",
        "daily_notes",
    )

    autocomplete_fields = (
        "prescription_exercise",
    )

    list_select_related = (
        "prescription_exercise",
        "prescription_exercise__exercise",
        "prescription_exercise__prescription",
        "prescription_exercise__prescription__patient",
    )

    ordering = (
        "prescription_exercise",
        "weekday",
    )

    list_per_page = 20