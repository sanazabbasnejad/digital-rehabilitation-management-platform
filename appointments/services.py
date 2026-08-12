from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import log_activity
from apps.departments.models import Department
from apps.patients.models import Patient

from .models import Appointment
from .notifications import (
    cancel_pending_appointment_reminders,
    queue_appointment_sms_safely,
)


_KEEP_CURRENT = object()


@transaction.atomic
def create_appointment(
    *,
    patient: Patient,
    department: Department,
    start_at,
    end_at,
    practitioner: User | None = None,
    created_by: User | None = None,
    status: str = Appointment.Status.RESERVED,
    session_number: int | None = None,
    notes: str = "",
    conflict_override: bool = False,
    request=None,
) -> Appointment:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از ثبت نوبت در سامانه ذخیره شده باشد."
        )

    if department.pk is None:
        raise ValidationError(
            "بخش درمانی باید قبل از ثبت نوبت ذخیره شده باشد."
        )

    if practitioner is not None and practitioner.pk is None:
        raise ValidationError(
            "درمانگر باید قبل از ثبت نوبت ذخیره شده باشد."
        )

    patient = (
        Patient.objects
        .select_for_update()
        .get(pk=patient.pk)
    )

    if not patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان ثبت نوبت وجود ندارد."
        )

    department = (
        Department.objects
        .select_for_update()
        .get(pk=department.pk)
    )

    if practitioner is not None:
        practitioner = (
            User.objects
            .select_for_update()
            .get(pk=practitioner.pk)
        )

    appointment = Appointment(
        patient=patient,
        department=department,
        practitioner=practitioner,
        start_at=start_at,
        end_at=end_at,
        status=status,
        session_number=session_number,
        notes=notes.strip(),
        conflict_override=conflict_override,
        created_by=created_by,
    )

    appointment.full_clean()
    appointment.save()

    log_activity(
        actor=created_by,
        action=AuditLog.Action.CREATE,
        obj=appointment,
        description="نوبت جدید برای بیمار ثبت شد.",
        changes={
            "patient_id": patient.pk,
            "department_id": department.pk,
            "practitioner_id": (
                practitioner.pk
                if practitioner is not None
                else None
            ),
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
            "status": status,
            "conflict_override": conflict_override,
        },
        request=request,
    )

    queue_appointment_sms_safely(
        appointment=appointment,
        template_code="appointment_created",
        created_by=created_by,
        request=request,
    )

    return appointment


@transaction.atomic
def reschedule_appointment(
    *,
    appointment: Appointment,
    start_at,
    end_at,
    updated_by: User | None = None,
    department: Department | None = None,
    practitioner=_KEEP_CURRENT,
    notes: str | None = None,
    conflict_override: bool | None = None,
    request=None,
) -> Appointment:
    if appointment.pk is None:
        raise ValidationError(
            "نوبت باید قبل از ویرایش در سامانه ذخیره شده باشد."
        )

    appointment = (
        Appointment.objects
        .select_for_update()
        .get(pk=appointment.pk)
    )

    patient = (
        Patient.objects
        .select_for_update()
        .get(pk=appointment.patient_id)
    )

    if not patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان تغییر زمان یا مشخصات نوبت وجود ندارد."
        )

    selected_department = department or appointment.department

    if selected_department.pk is None:
        raise ValidationError(
            "بخش درمانی انتخاب‌شده هنوز ذخیره نشده است."
        )

    selected_department = (
        Department.objects
        .select_for_update()
        .get(pk=selected_department.pk)
    )

    if practitioner is _KEEP_CURRENT:
        selected_practitioner = appointment.practitioner
    else:
        selected_practitioner = practitioner

    if selected_practitioner is not None:
        if selected_practitioner.pk is None:
            raise ValidationError(
                "درمانگر انتخاب‌شده هنوز ذخیره نشده است."
            )

        selected_practitioner = (
            User.objects
            .select_for_update()
            .get(pk=selected_practitioner.pk)
        )

    old_values = {
        "department_id": appointment.department_id,
        "practitioner_id": appointment.practitioner_id,
        "start_at": appointment.start_at.isoformat(),
        "end_at": appointment.end_at.isoformat(),
        "notes": appointment.notes,
        "conflict_override": appointment.conflict_override,
    }

    appointment.patient = patient
    appointment.department = selected_department
    appointment.practitioner = selected_practitioner
    appointment.start_at = start_at
    appointment.end_at = end_at

    if notes is not None:
        appointment.notes = notes.strip()

    if conflict_override is not None:
        appointment.conflict_override = conflict_override

    appointment.full_clean()

    appointment.save(
        update_fields=(
            "department",
            "practitioner",
            "start_at",
            "end_at",
            "notes",
            "conflict_override",
            "updated_at",
        )
    )

    new_values = {
        "department_id": appointment.department_id,
        "practitioner_id": appointment.practitioner_id,
        "start_at": appointment.start_at.isoformat(),
        "end_at": appointment.end_at.isoformat(),
        "notes": appointment.notes,
        "conflict_override": appointment.conflict_override,
    }

    changes = {
        field_name: {
            "old": old_values[field_name],
            "new": new_values[field_name],
        }
        for field_name in old_values
        if old_values[field_name] != new_values[field_name]
    }

    log_activity(
        actor=updated_by,
        action=AuditLog.Action.UPDATE,
        obj=appointment,
        description="زمان یا مشخصات نوبت بیمار تغییر کرد.",
        changes=changes,
        request=request,
    )

    notification_fields = {
        "department_id",
        "start_at",
        "end_at",
    }

    if notification_fields.intersection(changes):
        cancel_pending_appointment_reminders(
            appointment=appointment,
            reason="تاریخ، ساعت یا بخش نوبت تغییر کرده است.",
        )

        queue_appointment_sms_safely(
            appointment=appointment,
            template_code="appointment_updated",
            created_by=updated_by,
            request=request,
        )

    return appointment


@transaction.atomic
def cancel_appointment(
    *,
    appointment: Appointment,
    cancellation_reason: str,
    cancelled_by: User | None = None,
    request=None,
) -> Appointment:
    if appointment.pk is None:
        raise ValidationError(
            "نوبت باید قبل از لغو در سامانه ذخیره شده باشد."
        )

    appointment = (
        Appointment.objects
        .select_for_update()
        .get(pk=appointment.pk)
    )

    if appointment.status == Appointment.Status.CANCELLED:
        raise ValidationError(
            "این نوبت قبلاً لغو شده است."
        )

    if appointment.status == Appointment.Status.COMPLETED:
        raise ValidationError(
            "نوبت تکمیل‌شده قابل لغو نیست."
        )

    cleaned_reason = cancellation_reason.strip()

    if not cleaned_reason:
        raise ValidationError(
            "ثبت علت لغو نوبت الزامی است."
        )

    old_status = appointment.status
    old_reason = appointment.cancellation_reason

    appointment.status = Appointment.Status.CANCELLED
    appointment.cancellation_reason = cleaned_reason

    appointment.full_clean()

    appointment.save(
        update_fields=(
            "status",
            "cancellation_reason",
            "updated_at",
        )
    )

    log_activity(
        actor=cancelled_by,
        action=AuditLog.Action.DEACTIVATE,
        obj=appointment,
        description="نوبت بیمار لغو شد.",
        changes={
            "status": {
                "old": old_status,
                "new": appointment.status,
            },
            "cancellation_reason": {
                "old": old_reason,
                "new": appointment.cancellation_reason,
            },
        },
        request=request,
    )

    cancel_pending_appointment_reminders(
        appointment=appointment,
        reason="نوبت بیمار لغو شده است.",
    )

    queue_appointment_sms_safely(
        appointment=appointment,
        template_code="appointment_cancelled",
        created_by=cancelled_by,
        request=request,
    )

    return appointment


ALLOWED_APPOINTMENT_STATUS_TRANSITIONS = {
    Appointment.Status.RESERVED: {
        Appointment.Status.CONFIRMED,
        Appointment.Status.ARRIVED,
        Appointment.Status.NO_SHOW,
    },
    Appointment.Status.CONFIRMED: {
        Appointment.Status.ARRIVED,
        Appointment.Status.NO_SHOW,
    },
    Appointment.Status.ARRIVED: {
        Appointment.Status.IN_PROGRESS,
        Appointment.Status.COMPLETED,
    },
    Appointment.Status.IN_PROGRESS: {
        Appointment.Status.COMPLETED,
    },
    Appointment.Status.COMPLETED: set(),
    Appointment.Status.CANCELLED: set(),
    Appointment.Status.NO_SHOW: set(),
}


@transaction.atomic
def change_appointment_status(
    *,
    appointment: Appointment,
    new_status: str,
    updated_by: User | None = None,
    request=None,
) -> Appointment:
    if appointment.pk is None:
        raise ValidationError(
            "نوبت باید قبل از تغییر وضعیت در سامانه ذخیره شده باشد."
        )

    valid_statuses = {
        status_value
        for status_value, _ in Appointment.Status.choices
    }

    if new_status not in valid_statuses:
        raise ValidationError(
            "وضعیت انتخاب‌شده برای نوبت معتبر نیست."
        )

    if new_status == Appointment.Status.CANCELLED:
        raise ValidationError(
            "برای لغو نوبت باید از سرویس cancel_appointment استفاده شود."
        )

    appointment = (
        Appointment.objects
        .select_for_update()
        .select_related("patient")
        .get(pk=appointment.pk)
    )

    if not appointment.patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال امکان تغییر وضعیت نوبت وجود ندارد."
        )

    old_status = appointment.status

    if old_status == new_status:
        raise ValidationError(
            "نوبت از قبل در همین وضعیت قرار دارد."
        )

    allowed_statuses = (
        ALLOWED_APPOINTMENT_STATUS_TRANSITIONS.get(
            old_status,
            set(),
        )
    )

    if new_status not in allowed_statuses:
        raise ValidationError(
            "تغییر وضعیت انتخاب‌شده برای این نوبت مجاز نیست."
        )

    if (
        new_status == Appointment.Status.NO_SHOW
        and timezone.now() < appointment.start_at
    ):
        raise ValidationError(
            "پیش از رسیدن زمان نوبت نمی‌توان بیمار را غایب ثبت کرد."
        )

    appointment.status = new_status
    appointment.full_clean()

    appointment.save(
        update_fields=(
            "status",
            "updated_at",
        )
    )

    log_activity(
        actor=updated_by,
        action=AuditLog.Action.UPDATE,
        obj=appointment,
        description="وضعیت نوبت بیمار تغییر کرد.",
        changes={
            "status": {
                "old": old_status,
                "new": appointment.status,
            },
        },
        request=request,
    )

    reminder_allowed_statuses = {
        Appointment.Status.RESERVED,
        Appointment.Status.CONFIRMED,
    }

    if appointment.status not in reminder_allowed_statuses:
        cancel_pending_appointment_reminders(
            appointment=appointment,
            reason=(
                "وضعیت نوبت به "
                f"«{appointment.get_status_display()}» تغییر کرده است."
            ),
        )

    return appointment
