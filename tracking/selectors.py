from datetime import date

from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from apps.patients.models import Patient

from .models import ExerciseFeedback


def get_patient_exercise_feedbacks_for_date(
    *,
    patient: Patient,
    target_date: date | None = None,
) -> QuerySet[ExerciseFeedback]:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از دریافت بازخوردهای تمرین در سامانه ذخیره شده باشد."
        )

    if target_date is None:
        target_date = timezone.localdate()

    return (
        ExerciseFeedback.objects
        .select_related(
            "schedule",
            "schedule__prescription_exercise",
            "schedule__prescription_exercise__prescription",
            "schedule__prescription_exercise__exercise",
            "submitted_by",
        )
        .filter(
            schedule__prescription_exercise__prescription__patient=patient,
            feedback_date=target_date,
        )
        .order_by(
            "schedule__prescription_exercise__display_order",
            "schedule_id",
        )
    )


def get_patient_exercise_feedback_map_for_date(
    *,
    patient: Patient,
    target_date: date | None = None,
) -> dict[int, ExerciseFeedback]:
    feedbacks = get_patient_exercise_feedbacks_for_date(
        patient=patient,
        target_date=target_date,
    )

    return {
        feedback.schedule_id: feedback
        for feedback in feedbacks
    }


def get_patient_exercise_feedback_history(
    *,
    patient: Patient,
    limit: int | None = 50,
) -> QuerySet[ExerciseFeedback]:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از دریافت تاریخچه بازخوردها در سامانه ذخیره شده باشد."
        )

    if limit is not None and limit < 1:
        raise ValidationError(
            "تعداد بازخوردهای درخواستی باید حداقل ۱ باشد."
        )

    feedbacks = (
        ExerciseFeedback.objects
        .select_related(
            "schedule",
            "schedule__prescription_exercise",
            "schedule__prescription_exercise__prescription",
            "schedule__prescription_exercise__exercise",
            "submitted_by",
        )
        .filter(
            schedule__prescription_exercise__prescription__patient=patient,
        )
        .order_by(
            "-feedback_date",
            "-submitted_at",
        )
    )

    if limit is None:
        return feedbacks

    return feedbacks[:limit]