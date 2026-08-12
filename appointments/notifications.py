from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import log_activity
from apps.core.dates import (
    format_jalali_date,
    format_tehran_time,
)
from apps.notifications.models import SmsMessage
from apps.notifications.services import queue_sms_from_template

from .models import Appointment


def get_appointment_recipient_mobile(
    appointment: Appointment,
) -> str:
    patient = appointment.patient

    if patient.contact_mobile:
        return patient.contact_mobile

    if (
        patient.portal_user
        and patient.portal_user.mobile_number
    ):
        return patient.portal_user.mobile_number

    raise ValidationError(
        "برای بیمار یا حساب همراه او شماره موبایل معتبری ثبت نشده است."
    )


def queue_appointment_sms(
    *,
    appointment: Appointment,
    template_code: str,
    created_by=None,
    idempotency_key: str | None = None,
) -> SmsMessage:
    if appointment.pk is None:
        raise ValidationError(
            "نوبت باید پیش از ثبت پیامک ذخیره شده باشد."
        )

    patient = appointment.patient
    department = appointment.department

    recipient_mobile = get_appointment_recipient_mobile(
        appointment,
    )

    patient_name = (
        f"{patient.first_name} {patient.last_name}"
    ).strip()

    return queue_sms_from_template(
        template_code=template_code,
        recipient_mobile=recipient_mobile,
        context={
            "patient_name": patient_name,
            "department_name": department.name,
            "appointment_date": format_jalali_date(
                appointment.start_at,
                include_weekday=True,
            ),
            "appointment_time": format_tehran_time(
                appointment.start_at,
            ),
        },
        created_by=created_by,
        obj=appointment,
        metadata={
            "appointment_id": appointment.pk,
            "patient_id": patient.pk,
            "department_id": department.pk,
            "notification_type": template_code,
        },
        idempotency_key=idempotency_key,
    )


def queue_appointment_sms_safely(
    *,
    appointment: Appointment,
    template_code: str,
    created_by=None,
    request=None,
    idempotency_key: str | None = None,
) -> SmsMessage | None:
    try:
        return queue_appointment_sms(
            appointment=appointment,
            template_code=template_code,
            created_by=created_by,
            idempotency_key=idempotency_key,
        )

    except Exception as error:
        log_activity(
            actor=created_by,
            action=AuditLog.Action.OTHER,
            obj=appointment,
            description="ثبت پیامک نوبت در صف ناموفق بود.",
            metadata={
                "template_code": template_code,
                "idempotency_key": idempotency_key,
                "error_type": type(error).__name__,
                "error": str(error),
            },
            request=request,
        )

        return None


@transaction.atomic
def queue_appointment_reminder_if_needed(
    *,
    appointment: Appointment,
    created_by=None,
    request=None,
) -> SmsMessage | None:
    if appointment.pk is None:
        raise ValidationError(
            "نوبت باید پیش از ثبت یادآوری ذخیره شده باشد."
        )

    appointment = (
        Appointment.objects
        .select_for_update()
        .select_related(
            "patient",
            "patient__portal_user",
            "department",
        )
        .get(pk=appointment.pk)
    )

    reminder_allowed_statuses = {
        Appointment.Status.RESERVED,
        Appointment.Status.CONFIRMED,
    }

    if appointment.status not in reminder_allowed_statuses:
        return None

    start_timestamp = int(
        appointment.start_at.timestamp()
    )

    idempotency_key = (
        f"appointment-reminder:"
        f"{appointment.pk}:"
        f"{start_timestamp}"
    )

    return queue_appointment_sms_safely(
        appointment=appointment,
        template_code="appointment_reminder",
        created_by=created_by,
        request=request,
        idempotency_key=idempotency_key,
    )


def cancel_pending_appointment_reminders(
    *,
    appointment: Appointment,
    reason: str,
) -> int:
    if appointment.pk is None:
        raise ValidationError(
            "نوبت باید پیش از لغو یادآوری ذخیره شده باشد."
        )

    cleaned_reason = reason.strip()

    if not cleaned_reason:
        raise ValidationError(
            "ثبت علت لغو پیامک یادآوری الزامی است."
        )

    content_type = ContentType.objects.get_for_model(
        Appointment,
        for_concrete_model=False,
    )

    return (
        SmsMessage.objects
        .filter(
            content_type=content_type,
            object_id=str(appointment.pk),
            template__code="appointment_reminder",
            status__in=(
                SmsMessage.Status.QUEUED,
                SmsMessage.Status.FAILED,
            ),
        )
        .update(
            status=SmsMessage.Status.CANCELLED,
            provider_status="cancelled_before_delivery",
            last_error=cleaned_reason,
            updated_at=timezone.now(),
        )
    )