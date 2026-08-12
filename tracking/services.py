from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import log_activity
from apps.prescriptions.models import Prescription, PrescriptionExerciseDay

from .models import ExerciseFeedback


STAFF_ROLES = {
    User.Role.ADMIN,
    User.Role.RECEPTIONIST,
    User.Role.DOCTOR,
    User.Role.OCCUPATIONAL_THERAPIST,
    User.Role.PHYSIOTHERAPIST,
    User.Role.SPEECH_THERAPIST,
}


def _clean_score(value, field_label: str) -> int | None:
    if value in (None, ""):
        return None

    try:
        cleaned_value = int(value)

    except (TypeError, ValueError) as exc:
        raise ValidationError(
            f"{field_label} باید عددی بین ۰ تا ۱۰ باشد."
        ) from exc

    if not 0 <= cleaned_value <= 10:
        raise ValidationError(
            f"{field_label} باید عددی بین ۰ تا ۱۰ باشد."
        )

    return cleaned_value


@transaction.atomic
def submit_exercise_feedback(
    *,
    schedule: PrescriptionExerciseDay,
    feedback_date,
    completion_status: str,
    patient_comment: str = "",
    pain_score: int | str | None = None,
    fatigue_score: int | str | None = None,
    submitted_by: User | None = None,
    request=None,
) -> ExerciseFeedback:
    if schedule.pk is None:
        raise ValidationError(
            "برنامه تمرین باید قبل از ثبت بازخورد در سامانه ذخیره شده باشد."
        )

    valid_statuses = {
        status_value
        for status_value, _ in ExerciseFeedback.CompletionStatus.choices
    }

    if completion_status not in valid_statuses:
        raise ValidationError(
            "وضعیت انجام تمرین معتبر نیست."
        )

    cleaned_pain_score = _clean_score(
        pain_score,
        "میزان درد",
    )

    cleaned_fatigue_score = _clean_score(
        fatigue_score,
        "میزان خستگی",
    )

    schedule = (
        PrescriptionExerciseDay.objects
        .select_for_update()
        .select_related(
            "prescription_exercise",
            "prescription_exercise__prescription",
            "prescription_exercise__prescription__patient",
            "prescription_exercise__exercise",
        )
        .get(pk=schedule.pk)
    )

    prescription_exercise = schedule.prescription_exercise
    prescription = prescription_exercise.prescription
    patient = prescription.patient

    if not patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان ثبت بازخورد تمرین وجود ندارد."
        )

    if prescription.status != Prescription.Status.ACTIVE:
        raise ValidationError(
            "فقط برای نسخه فعال می‌توان بازخورد تمرین ثبت کرد."
        )

    if not prescription_exercise.is_active:
        raise ValidationError(
            "برای تمرین غیرفعال امکان ثبت بازخورد وجود ندارد."
        )

    if not prescription_exercise.exercise.is_active:
        raise ValidationError(
            "تمرین انتخاب‌شده غیرفعال است."
        )

    if not schedule.is_active:
        raise ValidationError(
            "برنامه روزانه این تمرین غیرفعال است."
        )

    if submitted_by is not None:
        if submitted_by.pk is None:
            raise ValidationError(
                "کاربر ثبت‌کننده بازخورد باید در سامانه ذخیره شده باشد."
            )

        submitted_by = (
            User.objects
            .select_for_update()
            .get(pk=submitted_by.pk)
        )

        if not submitted_by.is_active:
            raise ValidationError(
                "حساب کاربری ثبت‌کننده بازخورد غیرفعال است."
            )

        if submitted_by.role == User.Role.PATIENT:
            if patient.portal_user_id != submitted_by.pk:
                raise ValidationError(
                    "این کاربر اجازه ثبت بازخورد برای این بیمار را ندارد."
                )

        elif submitted_by.role not in STAFF_ROLES:
            raise ValidationError(
                "نقش کاربر برای ثبت بازخورد تمرین مجاز نیست."
            )

    cleaned_comment = patient_comment.strip()

    feedback = (
        ExerciseFeedback.objects
        .select_for_update()
        .filter(
            schedule=schedule,
            feedback_date=feedback_date,
        )
        .first()
    )

    if feedback is None:
        feedback = ExerciseFeedback(
            schedule=schedule,
            feedback_date=feedback_date,
            completion_status=completion_status,
            pain_score=cleaned_pain_score,
            fatigue_score=cleaned_fatigue_score,
            patient_comment=cleaned_comment,
            submitted_by=submitted_by,
        )

        feedback.full_clean()

        try:
            feedback.save()

        except IntegrityError as exc:
            raise ValidationError(
                "برای این تمرین در این تاریخ قبلاً بازخورد ثبت شده است."
            ) from exc

        log_activity(
            actor=submitted_by,
            action=AuditLog.Action.CREATE,
            obj=feedback,
            description="بازخورد تمرین بیمار ثبت شد.",
            changes={
                "schedule_id": {
                    "old": None,
                    "new": schedule.pk,
                },
                "feedback_date": {
                    "old": "",
                    "new": str(feedback.feedback_date),
                },
                "completion_status": {
                    "old": "",
                    "new": feedback.completion_status,
                },
                "pain_score": {
                    "old": None,
                    "new": feedback.pain_score,
                },
                "fatigue_score": {
                    "old": None,
                    "new": feedback.fatigue_score,
                },
                "patient_comment": {
                    "old": "",
                    "new": feedback.patient_comment,
                },
            },
            request=request,
        )

        return feedback

    old_values = {
        "completion_status": feedback.completion_status,
        "pain_score": feedback.pain_score,
        "fatigue_score": feedback.fatigue_score,
        "patient_comment": feedback.patient_comment,
        "submitted_by_id": feedback.submitted_by_id,
    }

    feedback.completion_status = completion_status
    feedback.pain_score = cleaned_pain_score
    feedback.fatigue_score = cleaned_fatigue_score
    feedback.patient_comment = cleaned_comment
    feedback.submitted_by = submitted_by

    feedback.full_clean()

    new_values = {
        "completion_status": feedback.completion_status,
        "pain_score": feedback.pain_score,
        "fatigue_score": feedback.fatigue_score,
        "patient_comment": feedback.patient_comment,
        "submitted_by_id": feedback.submitted_by_id,
    }

    changes = {
        field_name: {
            "old": old_values[field_name],
            "new": new_values[field_name],
        }
        for field_name in old_values
        if old_values[field_name] != new_values[field_name]
    }

    if not changes:
        return feedback

    feedback.save(
        update_fields=(
            "completion_status",
            "pain_score",
            "fatigue_score",
            "patient_comment",
            "submitted_by",
            "updated_at",
        )
    )

    log_activity(
        actor=submitted_by,
        action=AuditLog.Action.UPDATE,
        obj=feedback,
        description="بازخورد تمرین بیمار ویرایش شد.",
        changes=changes,
        request=request,
    )

    return feedback
