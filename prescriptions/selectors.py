from datetime import date

from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.patients.models import Patient

from .models import (
    Prescription,
    PrescriptionExerciseDay,
)


def get_persian_weekday_for_date(value: date) -> int:
    return (value.weekday() + 2) % 7


def get_active_prescription_for_patient(
    *,
    patient: Patient,
    target_date: date | None = None,
) -> Prescription | None:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از دریافت نسخه فعال در سامانه ذخیره شده باشد."
        )

    if target_date is None:
        target_date = timezone.localdate()

    return (
        Prescription.objects
        .select_related(
            "patient",
            "practitioner",
            "source_appointment",
            "replaces",
        )
        .filter(
            patient=patient,
            status=Prescription.Status.ACTIVE,
            start_date__lte=target_date,
            end_date__gte=target_date,
        )
        .order_by("-activated_at", "-created_at")
        .first()
    )


def get_patient_prescription_history(
    *,
    patient: Patient,
) -> QuerySet[Prescription]:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از دریافت تاریخچه نسخه‌ها در سامانه ذخیره شده باشد."
        )

    return (
        Prescription.objects
        .select_related(
            "patient",
            "practitioner",
            "source_appointment",
            "replaces",
        )
        .filter(patient=patient)
        .order_by("-start_date", "-created_at")
    )


def get_patient_exercise_schedule_for_date(
    *,
    patient: Patient,
    target_date: date | None = None,
) -> QuerySet[PrescriptionExerciseDay]:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از دریافت برنامه تمرینی در سامانه ذخیره شده باشد."
        )

    if target_date is None:
        target_date = timezone.localdate()

    active_prescription = get_active_prescription_for_patient(
        patient=patient,
        target_date=target_date,
    )

    if active_prescription is None:
        return PrescriptionExerciseDay.objects.none()

    weekday = get_persian_weekday_for_date(target_date)

    return (
        PrescriptionExerciseDay.objects
        .select_related(
            "prescription_exercise",
            "prescription_exercise__prescription",
            "prescription_exercise__exercise",
            "prescription_exercise__exercise__category",
        )
        .filter(
            prescription_exercise__prescription=active_prescription,
            prescription_exercise__is_active=True,
            prescription_exercise__exercise__is_active=True,
            weekday=weekday,
            is_active=True,
        )
        .order_by(
            "prescription_exercise__display_order",
            "id",
        )
    )



PRACTITIONER_SELECTOR_ROLES = {
    User.Role.DOCTOR,
    User.Role.OCCUPATIONAL_THERAPIST,
    User.Role.PHYSIOTHERAPIST,
    User.Role.SPEECH_THERAPIST,
}


def _validate_practitioner_for_prescription_selectors(
    *,
    practitioner: User,
) -> User:
    if practitioner.pk is None:
        raise ValidationError(
            "درمانگر باید قبل از دریافت نسخه‌ها در سامانه ذخیره شده باشد."
        )

    practitioner = User.objects.get(pk=practitioner.pk)

    if not practitioner.is_active:
        raise ValidationError(
            "حساب کاربری درمانگر غیرفعال است."
        )

    if practitioner.role not in PRACTITIONER_SELECTOR_ROLES:
        raise ValidationError(
            "فقط پزشک یا درمانگر می‌تواند نسخه‌های درمانی را در داشبورد ببیند."
        )

    return practitioner


def get_active_prescriptions_for_practitioner(
    *,
    practitioner: User,
    target_date: date | None = None,
) -> QuerySet[Prescription]:
    practitioner = _validate_practitioner_for_prescription_selectors(
        practitioner=practitioner,
    )

    if target_date is None:
        target_date = timezone.localdate()

    return (
        Prescription.objects
        .select_related(
            "patient",
            "practitioner",
            "source_appointment",
            "replaces",
        )
        .filter(
            practitioner=practitioner,
            patient__is_active=True,
            status=Prescription.Status.ACTIVE,
            start_date__lte=target_date,
            end_date__gte=target_date,
        )
        .order_by(
            "patient__last_name",
            "patient__first_name",
            "id",
        )
    )


def get_patients_with_active_prescriptions_for_practitioner(
    *,
    practitioner: User,
    target_date: date | None = None,
) -> QuerySet[Patient]:
    practitioner = _validate_practitioner_for_prescription_selectors(
        practitioner=practitioner,
    )

    if target_date is None:
        target_date = timezone.localdate()

    return (
        Patient.objects
        .select_related("portal_user")
        .filter(
            is_active=True,
            prescriptions__practitioner=practitioner,
            prescriptions__status=Prescription.Status.ACTIVE,
            prescriptions__start_date__lte=target_date,
            prescriptions__end_date__gte=target_date,
        )
        .distinct()
        .order_by(
            "last_name",
            "first_name",
            "id",
        )
    )
