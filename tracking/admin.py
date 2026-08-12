from django.contrib import admin

from .models import ExerciseFeedback


@admin.register(ExerciseFeedback)
class ExerciseFeedbackAdmin(admin.ModelAdmin):
    list_display = (
        "patient_name",
        "exercise_name",
        "feedback_date",
        "completion_status",
        "submitted_by",
        "submitted_at",
    )

    list_filter = (
        "completion_status",
        "feedback_date",
    )

    search_fields = (
        "schedule__prescription_exercise__prescription__patient__first_name",
        "schedule__prescription_exercise__prescription__patient__last_name",
        "schedule__prescription_exercise__exercise__title",
        "patient_comment",
        "submitted_by__username",
        "submitted_by__first_name",
        "submitted_by__last_name",
    )

    autocomplete_fields = (
        "schedule",
        "submitted_by",
    )

    list_select_related = (
        "schedule",
        "schedule__prescription_exercise",
        "schedule__prescription_exercise__exercise",
        "schedule__prescription_exercise__prescription",
        "schedule__prescription_exercise__prescription__patient",
        "submitted_by",
    )

    readonly_fields = (
        "submitted_at",
        "updated_at",
    )

    ordering = (
        "-feedback_date",
        "-submitted_at",
    )

    date_hierarchy = "feedback_date"

    list_per_page = 20

    @admin.display(description="بیمار")
    def patient_name(self, obj):
        return obj.patient

    @admin.display(description="تمرین")
    def exercise_name(self, obj):
        return obj.exercise