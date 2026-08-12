from datetime import date, time

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import log_activity
from apps.departments.models import Department
from apps.patients.models import Patient

from .models import Appointment, AppointmentRequest
from .services import create_appointment


PRACTITIONER_ROLES = {
    User.Role.DOCTOR,
    User.Role.OCCUPATIONAL_THERAPIST,
    User.Role.PHYSIOTHERAPIST,
    User.Role.SPEECH_THERAPIST,
}


@transaction.atomic
def create_appointment_request(
    *,
    patient: Patient,
    department: Department,
    preferred_date: date,
    submitted_by: User | None = None,
    preferred_practitioner: User | None = None,
    preferred_time_start: time | None = None,
    preferred_time_end: time | None = None,
    patient_notes: str = "",
    request=None,
) -> AppointmentRequest:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید پیش از ثبت درخواست در سامانه ذخیره شده باشد."
        )

    if department.pk is None:
        raise ValidationError(
            "بخش درمانی باید پیش از ثبت درخواست ذخیره شده باشد."
        )

    if preferred_practitioner is not None:
        if preferred_practitioner.pk is None:
            raise ValidationError(
                "پزشک یا درمانگر ترجیحی باید قبلاً ذخیره شده باشد."
            )

        if preferred_practitioner.role not in PRACTITIONER_ROLES:
            raise ValidationError(
                {
                    "preferred_practitioner": (
                        "کاربر انتخاب‌شده پزشک یا درمانگر نیست."
                    )
                }
            )

    patient = (
        Patient.objects
        .select_for_update()
        .select_related("portal_user")
        .get(pk=patient.pk)
    )

    department = (
        Department.objects
        .select_for_update()
        .get(pk=department.pk)
    )

    if preferred_practitioner is not None:
        preferred_practitioner = (
            User.objects
            .select_for_update()
            .get(pk=preferred_practitioner.pk)
        )

    if not patient.is_active:
        raise ValidationError(
            "برای بیمار غیرفعال نمی‌توان درخواست نوبت ثبت کرد."
        )

    if not department.is_active or not department.is_bookable:
        raise ValidationError(
            "بخش انتخاب‌شده در حال حاضر امکان پذیرش نوبت ندارد."
        )

    if preferred_date < timezone.localdate():
        raise ValidationError(
            {
                "preferred_date": (
                    "تاریخ ترجیحی درخواست نمی‌تواند مربوط به گذشته باشد."
                )
            }
        )

    if (
        submitted_by is not None
        and submitted_by.role == User.Role.PATIENT
        and patient.portal_user_id != submitted_by.pk
    ):
        raise ValidationError(
            "این حساب اجازه ثبت درخواست برای بیمار انتخاب‌شده را ندارد."
        )

    duplicate_request_exists = (
        AppointmentRequest.objects
        .filter(
            patient=patient,
            department=department,
            preferred_date=preferred_date,
            status=AppointmentRequest.Status.PENDING,
        )
        .exists()
    )

    if duplicate_request_exists:
        raise ValidationError(
            "برای این بیمار، بخش و تاریخ قبلاً یک درخواست در انتظار ثبت شده است."
        )

    appointment_request = AppointmentRequest(
        patient=patient,
        department=department,
        preferred_practitioner=preferred_practitioner,
        preferred_date=preferred_date,
        preferred_time_start=preferred_time_start,
        preferred_time_end=preferred_time_end,
        patient_notes=patient_notes.strip(),
        status=AppointmentRequest.Status.PENDING,
        submitted_by=submitted_by,
    )

    appointment_request.full_clean()
    appointment_request.save()

    log_activity(
        actor=submitted_by,
        action=AuditLog.Action.CREATE,
        obj=appointment_request,
        description="درخواست نوبت جدید برای بیمار ثبت شد.",
        changes={
            "patient_id": patient.pk,
            "department_id": department.pk,
            "preferred_practitioner_id": (
                preferred_practitioner.pk
                if preferred_practitioner is not None
                else None
            ),
            "preferred_date": preferred_date.isoformat(),
            "preferred_time_start": (
                preferred_time_start.isoformat()
                if preferred_time_start is not None
                else None
            ),
            "preferred_time_end": (
                preferred_time_end.isoformat()
                if preferred_time_end is not None
                else None
            ),
            "status": AppointmentRequest.Status.PENDING,
        },
        request=request,
    )

    return appointment_request


@transaction.atomic
def reject_appointment_request(
    *,
    appointment_request: AppointmentRequest,
    review_notes: str,
    reviewed_by: User | None = None,
    request=None,
) -> AppointmentRequest:
    if appointment_request.pk is None:
        raise ValidationError(
            "درخواست نوبت باید پیش از بررسی در سامانه ذخیره شده باشد."
        )

    appointment_request = (
        AppointmentRequest.objects
        .select_for_update()
        .get(pk=appointment_request.pk)
    )

    if appointment_request.status != AppointmentRequest.Status.PENDING:
        raise ValidationError(
            "فقط درخواست‌های در انتظار بررسی قابل رد هستند."
        )

    cleaned_review_notes = review_notes.strip()

    if not cleaned_review_notes:
        raise ValidationError(
            {
                "review_notes": (
                    "برای رد درخواست نوبت، ثبت دلیل رد الزامی است."
                )
            }
        )

    old_status = appointment_request.status
    reviewed_at = timezone.now()

    appointment_request.status = AppointmentRequest.Status.REJECTED
    appointment_request.reviewed_by = reviewed_by
    appointment_request.reviewed_at = reviewed_at
    appointment_request.review_notes = cleaned_review_notes

    appointment_request.full_clean()

    appointment_request.save(
        update_fields=(
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_notes",
            "updated_at",
        )
    )

    log_activity(
        actor=reviewed_by,
        action=AuditLog.Action.UPDATE,
        obj=appointment_request,
        description="درخواست نوبت بیمار رد شد.",
        changes={
            "status": {
                "old": old_status,
                "new": appointment_request.status,
            },
            "reviewed_by_id": {
                "old": None,
                "new": reviewed_by.pk if reviewed_by is not None else None,
            },
            "reviewed_at": {
                "old": None,
                "new": reviewed_at.isoformat(),
            },
            "review_notes": {
                "old": "",
                "new": cleaned_review_notes,
            },
        },
        request=request,
    )

    return appointment_request


@transaction.atomic
def approve_appointment_request(
    *,
    appointment_request: AppointmentRequest,
    start_at,
    end_at,
    reviewed_by: User | None = None,
    practitioner: User | None = None,
    review_notes: str = "",
    session_number: int | None = None,
    appointment_notes: str = "",
    conflict_override: bool = False,
    request=None,
) -> AppointmentRequest:
    if appointment_request.pk is None:
        raise ValidationError(
            "درخواست نوبت باید پیش از تایید در سامانه ذخیره شده باشد."
        )

    if timezone.is_naive(start_at) or timezone.is_naive(end_at):
        raise ValidationError(
            "زمان شروع و پایان نوبت باید دارای منطقه زمانی معتبر باشند."
        )

    if start_at <= timezone.now():
        raise ValidationError(
            {
                "start_at": (
                    "زمان نوبت تاییدشده باید مربوط به آینده باشد."
                )
            }
        )

    appointment_request = (
        AppointmentRequest.objects
        .select_for_update()
        .select_related(
            "patient",
            "department",
            "preferred_practitioner",
        )
        .get(pk=appointment_request.pk)
    )

    if appointment_request.status != AppointmentRequest.Status.PENDING:
        raise ValidationError(
            "فقط درخواست‌های در انتظار بررسی قابل تایید هستند."
        )

    selected_practitioner = (
        practitioner
        if practitioner is not None
        else appointment_request.preferred_practitioner
    )

    if selected_practitioner is not None:
        if selected_practitioner.pk is None:
            raise ValidationError(
                "پزشک یا درمانگر انتخاب‌شده هنوز ذخیره نشده است."
            )

        selected_practitioner = (
            User.objects
            .select_for_update()
            .get(pk=selected_practitioner.pk)
        )

        if selected_practitioner.role not in PRACTITIONER_ROLES:
            raise ValidationError(
                {
                    "practitioner": (
                        "کاربر انتخاب‌شده پزشک یا درمانگر نیست."
                    )
                }
            )

    appointment = create_appointment(
        patient=appointment_request.patient,
        department=appointment_request.department,
        practitioner=selected_practitioner,
        start_at=start_at,
        end_at=end_at,
        created_by=reviewed_by,
        status=Appointment.Status.RESERVED,
        session_number=session_number,
        notes=appointment_notes,
        conflict_override=conflict_override,
        request=request,
    )

    old_status = appointment_request.status
    reviewed_at = timezone.now()
    cleaned_review_notes = review_notes.strip()

    appointment_request.status = AppointmentRequest.Status.APPROVED
    appointment_request.reviewed_by = reviewed_by
    appointment_request.reviewed_at = reviewed_at
    appointment_request.review_notes = cleaned_review_notes
    appointment_request.linked_appointment = appointment

    appointment_request.full_clean()

    appointment_request.save(
        update_fields=(
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_notes",
            "linked_appointment",
            "updated_at",
        )
    )

    log_activity(
        actor=reviewed_by,
        action=AuditLog.Action.UPDATE,
        obj=appointment_request,
        description="درخواست نوبت بیمار تایید و نوبت ایجاد شد.",
        changes={
            "status": {
                "old": old_status,
                "new": appointment_request.status,
            },
            "reviewed_by_id": {
                "old": None,
                "new": reviewed_by.pk if reviewed_by is not None else None,
            },
            "reviewed_at": {
                "old": None,
                "new": reviewed_at.isoformat(),
            },
            "review_notes": {
                "old": "",
                "new": cleaned_review_notes,
            },
            "linked_appointment_id": {
                "old": None,
                "new": appointment.pk,
            },
        },
        request=request,
    )

    return appointment_request


@transaction.atomic
def cancel_appointment_request(
    *,
    appointment_request: AppointmentRequest,
    cancelled_by: User,
    request=None,
) -> AppointmentRequest:
    if appointment_request.pk is None:
        raise ValidationError(
            "درخواست نوبت باید پیش از لغو در سامانه ذخیره شده باشد."
        )

    if cancelled_by is None or cancelled_by.pk is None:
        raise ValidationError(
            "برای لغو درخواست، ورود به حساب کاربری الزامی است."
        )

    appointment_request = (
        AppointmentRequest.objects
        .select_for_update()
        .select_related(
            "patient",
            "patient__portal_user",
        )
        .get(pk=appointment_request.pk)
    )

    if appointment_request.status != AppointmentRequest.Status.PENDING:
        raise ValidationError(
            "فقط درخواست‌های در انتظار بررسی قابل لغو هستند."
        )

    if cancelled_by.role != User.Role.PATIENT:
        raise ValidationError(
            "این عملیات فقط از حساب بیمار یا همراه بیمار مجاز است."
        )

    if appointment_request.patient.portal_user_id != cancelled_by.pk:
        raise ValidationError(
            "این حساب اجازه لغو درخواست نوبت این بیمار را ندارد."
        )

    old_status = appointment_request.status

    appointment_request.status = AppointmentRequest.Status.CANCELLED

    appointment_request.full_clean()

    appointment_request.save(
        update_fields=(
            "status",
            "updated_at",
        )
    )

    log_activity(
        actor=cancelled_by,
        action=AuditLog.Action.DEACTIVATE,
        obj=appointment_request,
        description="درخواست نوبت توسط بیمار یا همراه او لغو شد.",
        changes={
            "status": {
                "old": old_status,
                "new": appointment_request.status,
            },
        },
        request=request,
    )

    return appointment_request
