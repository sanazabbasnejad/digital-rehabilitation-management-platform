from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import log_activity
from apps.exercises.models import Exercise
from apps.patients.models import Patient

from .models import Prescription, PrescriptionExercise, PrescriptionExerciseDay


PRACTITIONER_ROLES = {
    User.Role.DOCTOR,
    User.Role.OCCUPATIONAL_THERAPIST,
    User.Role.PHYSIOTHERAPIST,
    User.Role.SPEECH_THERAPIST,
}


def _validate_practitioner(practitioner: User | None) -> User | None:
    if practitioner is None:
        return None

    if practitioner.pk is None:
        raise ValidationError(
            "درمانگر یا پزشک باید قبل از ثبت نسخه در سامانه ذخیره شده باشد."
        )

    practitioner = (
        User.objects
        .select_for_update()
        .get(pk=practitioner.pk)
    )

    if practitioner.role not in PRACTITIONER_ROLES:
        raise ValidationError(
            "فقط پزشک یا درمانگر می‌تواند نسخه درمانی ثبت کند."
        )

    if not practitioner.is_active:
        raise ValidationError(
            "حساب کاربری پزشک یا درمانگر غیرفعال است."
        )

    return practitioner


@transaction.atomic
def create_prescription_draft(
    *,
    patient: Patient,
    start_date,
    end_date,
    practitioner: User | None = None,
    source_appointment=None,
    session_number: int | None = None,
    general_notes: str = "",
    created_by: User | None = None,
    request=None,
) -> Prescription:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از ثبت نسخه در سامانه ذخیره شده باشد."
        )

    patient = (
        Patient.objects
        .select_for_update()
        .get(pk=patient.pk)
    )

    if not patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان ثبت نسخه درمانی وجود ندارد."
        )

    practitioner = _validate_practitioner(practitioner)

    if source_appointment is not None:
        if source_appointment.pk is None:
            raise ValidationError(
                "جلسه مرتبط باید قبل از اتصال به نسخه ذخیره شده باشد."
            )

        if source_appointment.patient_id != patient.pk:
            raise ValidationError(
                "جلسه مرتبط باید متعلق به همین بیمار باشد."
            )

    prescription = Prescription(
        patient=patient,
        practitioner=practitioner,
        source_appointment=source_appointment,
        start_date=start_date,
        end_date=end_date,
        session_number=session_number,
        status=Prescription.Status.DRAFT,
        general_notes=general_notes.strip(),
        created_by=created_by,
    )

    prescription.full_clean()
    prescription.save()

    log_activity(
        actor=created_by,
        action=AuditLog.Action.CREATE,
        obj=prescription,
        description="پیش‌نویس نسخه درمانی برای بیمار ساخته شد.",
        changes={
            "patient_id": {
                "old": None,
                "new": patient.pk,
            },
            "practitioner_id": {
                "old": None,
                "new": practitioner.pk if practitioner else None,
            },
            "start_date": {
                "old": "",
                "new": str(prescription.start_date),
            },
            "end_date": {
                "old": "",
                "new": str(prescription.end_date),
            },
            "status": {
                "old": "",
                "new": prescription.status,
            },
        },
        request=request,
    )

    return prescription


@transaction.atomic
def activate_prescription(
    *,
    prescription: Prescription,
    activated_by: User | None = None,
    request=None,
) -> Prescription:
    if prescription.pk is None:
        raise ValidationError(
            "نسخه باید قبل از فعال‌سازی در سامانه ذخیره شده باشد."
        )

    prescription = (
        Prescription.objects
        .select_for_update()
        .select_related("patient")
        .get(pk=prescription.pk)
    )

    if not prescription.patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان فعال‌سازی نسخه درمانی وجود ندارد."
        )

    if prescription.status == Prescription.Status.ACTIVE:
        raise ValidationError(
            "این نسخه از قبل فعال است."
        )

    if prescription.status in {
        Prescription.Status.COMPLETED,
        Prescription.Status.CANCELLED,
    }:
        raise ValidationError(
            "نسخه پایان‌یافته یا لغوشده قابل فعال‌سازی نیست."
        )

    active_exercises_count = (
        prescription.prescribed_exercises
        .filter(is_active=True)
        .count()
    )

    if active_exercises_count == 0:
        raise ValidationError(
            "برای فعال‌سازی نسخه، حداقل یک تمرین فعال باید ثبت شده باشد."
        )

    previous_active = (
        Prescription.objects
        .select_for_update()
        .filter(
            patient=prescription.patient,
            status=Prescription.Status.ACTIVE,
        )
        .exclude(pk=prescription.pk)
        .order_by("-activated_at", "-created_at")
        .first()
    )

    old_status = prescription.status
    old_replaces_id = prescription.replaces_id

    if previous_active is not None:
        previous_active.status = Prescription.Status.COMPLETED

        previous_active.full_clean()

        previous_active.save(
            update_fields=(
                "status",
                "updated_at",
            )
        )

        prescription.replaces = previous_active

    prescription.status = Prescription.Status.ACTIVE
    prescription.activated_at = timezone.now()

    prescription.full_clean()

    try:
        prescription.save(
            update_fields=(
                "status",
                "activated_at",
                "replaces",
                "updated_at",
            )
        )

    except IntegrityError as exc:
        raise ValidationError(
            "برای این بیمار یک نسخه فعال دیگر وجود دارد."
        ) from exc

    log_activity(
        actor=activated_by,
        action=AuditLog.Action.ACTIVATE,
        obj=prescription,
        description="نسخه درمانی بیمار فعال شد.",
        changes={
            "status": {
                "old": old_status,
                "new": prescription.status,
            },
            "activated_at": {
                "old": None,
                "new": prescription.activated_at.isoformat(),
            },
            "replaces_id": {
                "old": old_replaces_id,
                "new": prescription.replaces_id,
            },
            "previous_active_completed_id": {
                "old": None,
                "new": previous_active.pk if previous_active else None,
            },
        },
        request=request,
    )

    return prescription


@transaction.atomic
def complete_prescription(
    *,
    prescription: Prescription,
    completed_by: User | None = None,
    request=None,
) -> Prescription:
    if prescription.pk is None:
        raise ValidationError(
            "نسخه باید قبل از پایان‌دادن در سامانه ذخیره شده باشد."
        )

    prescription = (
        Prescription.objects
        .select_for_update()
        .get(pk=prescription.pk)
    )

    if prescription.status == Prescription.Status.COMPLETED:
        raise ValidationError(
            "این نسخه قبلاً پایان یافته است."
        )

    if prescription.status == Prescription.Status.CANCELLED:
        raise ValidationError(
            "نسخه لغوشده قابل پایان‌دادن نیست."
        )

    old_status = prescription.status

    prescription.status = Prescription.Status.COMPLETED

    prescription.full_clean()

    prescription.save(
        update_fields=(
            "status",
            "updated_at",
        )
    )

    log_activity(
        actor=completed_by,
        action=AuditLog.Action.UPDATE,
        obj=prescription,
        description="نسخه درمانی بیمار پایان یافت.",
        changes={
            "status": {
                "old": old_status,
                "new": prescription.status,
            },
        },
        request=request,
    )

    return prescription


@transaction.atomic
def cancel_prescription(
    *,
    prescription: Prescription,
    cancellation_reason: str,
    cancelled_by: User | None = None,
    request=None,
) -> Prescription:
    if prescription.pk is None:
        raise ValidationError(
            "نسخه باید قبل از لغو در سامانه ذخیره شده باشد."
        )

    prescription = (
        Prescription.objects
        .select_for_update()
        .get(pk=prescription.pk)
    )

    if prescription.status == Prescription.Status.CANCELLED:
        raise ValidationError(
            "این نسخه قبلاً لغو شده است."
        )

    if prescription.status == Prescription.Status.COMPLETED:
        raise ValidationError(
            "نسخه پایان‌یافته قابل لغو نیست."
        )

    cleaned_reason = cancellation_reason.strip()

    if not cleaned_reason:
        raise ValidationError(
            "ثبت علت لغو نسخه الزامی است."
        )

    old_status = prescription.status

    prescription.status = Prescription.Status.CANCELLED

    prescription.full_clean()

    prescription.save(
        update_fields=(
            "status",
            "updated_at",
        )
    )

    log_activity(
        actor=cancelled_by,
        action=AuditLog.Action.DEACTIVATE,
        obj=prescription,
        description="نسخه درمانی بیمار لغو شد.",
        changes={
            "status": {
                "old": old_status,
                "new": prescription.status,
            },
            "cancellation_reason": {
                "old": "",
                "new": cleaned_reason,
            },
        },
        request=request,
    )

    return prescription



def _ensure_prescription_can_be_edited(prescription: Prescription) -> None:
    if prescription.status != Prescription.Status.DRAFT:
        raise ValidationError(
            "فقط نسخه پیش‌نویس قابل ویرایش تمرین‌ها و برنامه روزانه است."
        )


@transaction.atomic
def add_prescription_exercise(
    *,
    prescription: Prescription,
    exercise: Exercise,
    patient_instructions: str = "",
    internal_notes: str = "",
    display_order: int = 0,
    created_by: User | None = None,
    request=None,
) -> PrescriptionExercise:
    if prescription.pk is None:
        raise ValidationError(
            "نسخه باید قبل از افزودن تمرین در سامانه ذخیره شده باشد."
        )

    if exercise.pk is None:
        raise ValidationError(
            "تمرین باید قبل از افزودن به نسخه در سامانه ذخیره شده باشد."
        )

    prescription = (
        Prescription.objects
        .select_for_update()
        .select_related("patient")
        .get(pk=prescription.pk)
    )

    if not prescription.patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان افزودن تمرین به نسخه وجود ندارد."
        )

    _ensure_prescription_can_be_edited(prescription)

    exercise = (
        Exercise.objects
        .select_for_update()
        .get(pk=exercise.pk)
    )

    if not exercise.is_active:
        raise ValidationError(
            "تمرین انتخاب‌شده غیرفعال است."
        )

    prescribed_exercise = PrescriptionExercise(
        prescription=prescription,
        exercise=exercise,
        patient_instructions=patient_instructions.strip(),
        internal_notes=internal_notes.strip(),
        display_order=display_order,
        is_active=True,
    )

    prescribed_exercise.full_clean()

    try:
        prescribed_exercise.save()

    except IntegrityError as exc:
        raise ValidationError(
            "این تمرین قبلاً به این نسخه اضافه شده است."
        ) from exc

    log_activity(
        actor=created_by,
        action=AuditLog.Action.CREATE,
        obj=prescribed_exercise,
        description="تمرین به نسخه درمانی بیمار اضافه شد.",
        changes={
            "prescription_id": {
                "old": None,
                "new": prescription.pk,
            },
            "exercise_id": {
                "old": None,
                "new": exercise.pk,
            },
            "display_order": {
                "old": None,
                "new": prescribed_exercise.display_order,
            },
            "is_active": {
                "old": None,
                "new": prescribed_exercise.is_active,
            },
        },
        request=request,
    )

    return prescribed_exercise


@transaction.atomic
def add_prescription_exercise_day(
    *,
    prescription_exercise: PrescriptionExercise,
    weekday: int,
    sets: int | None = None,
    repetitions: int | None = None,
    duration_seconds: int | None = None,
    times_per_day: int = 1,
    preferred_time=None,
    timing_instruction: str = "",
    daily_notes: str = "",
    created_by: User | None = None,
    request=None,
) -> PrescriptionExerciseDay:
    if prescription_exercise.pk is None:
        raise ValidationError(
            "تمرین نسخه باید قبل از افزودن برنامه روزانه ذخیره شده باشد."
        )

    prescription_exercise = (
        PrescriptionExercise.objects
        .select_for_update()
        .select_related(
            "prescription",
            "prescription__patient",
            "exercise",
        )
        .get(pk=prescription_exercise.pk)
    )

    prescription = prescription_exercise.prescription

    if not prescription.patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان افزودن برنامه روزانه وجود ندارد."
        )

    _ensure_prescription_can_be_edited(prescription)

    if not prescription_exercise.is_active:
        raise ValidationError(
            "برای تمرین غیرفعال نمی‌توان برنامه روزانه ثبت کرد."
        )

    if times_per_day < 1:
        raise ValidationError(
            "تعداد دفعات انجام در روز باید حداقل ۱ باشد."
        )

    schedule = PrescriptionExerciseDay(
        prescription_exercise=prescription_exercise,
        weekday=weekday,
        sets=sets,
        repetitions=repetitions,
        duration_seconds=duration_seconds,
        times_per_day=times_per_day,
        preferred_time=preferred_time,
        timing_instruction=timing_instruction.strip(),
        daily_notes=daily_notes.strip(),
        is_active=True,
    )

    schedule.full_clean()

    try:
        schedule.save()

    except IntegrityError as exc:
        raise ValidationError(
            "برای این تمرین در این روز قبلاً برنامه ثبت شده است."
        ) from exc

    log_activity(
        actor=created_by,
        action=AuditLog.Action.CREATE,
        obj=schedule,
        description="برنامه روزانه برای تمرین نسخه ثبت شد.",
        changes={
            "prescription_exercise_id": {
                "old": None,
                "new": prescription_exercise.pk,
            },
            "weekday": {
                "old": None,
                "new": schedule.weekday,
            },
            "sets": {
                "old": None,
                "new": schedule.sets,
            },
            "repetitions": {
                "old": None,
                "new": schedule.repetitions,
            },
            "duration_seconds": {
                "old": None,
                "new": schedule.duration_seconds,
            },
            "times_per_day": {
                "old": None,
                "new": schedule.times_per_day,
            },
        },
        request=request,
    )

    return schedule
