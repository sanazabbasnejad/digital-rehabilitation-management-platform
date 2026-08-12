from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.departments.models import Department
from apps.patients.models import Patient

from .models import Appointment, AppointmentRequest


UPCOMING_APPOINTMENT_STATUSES = {
    Appointment.Status.RESERVED,
    Appointment.Status.CONFIRMED,
    Appointment.Status.ARRIVED,
    Appointment.Status.IN_PROGRESS,
}


def get_upcoming_appointments_for_patient(
    *,
    patient: Patient,
    from_datetime=None,
    limit: int | None = 10,
) -> QuerySet[Appointment]:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از دریافت نوبت‌ها در سامانه ذخیره شده باشد."
        )

    if from_datetime is None:
        from_datetime = timezone.now()

    if limit is not None and limit < 1:
        raise ValidationError(
            "تعداد نوبت‌های درخواستی باید حداقل ۱ باشد."
        )

    appointments = (
        Appointment.objects
        .select_related(
            "patient",
            "department",
            "practitioner",
        )
        .filter(
            patient=patient,
            start_at__gte=from_datetime,
            status__in=UPCOMING_APPOINTMENT_STATUSES,
        )
        .order_by("start_at", "id")
    )

    if limit is None:
        return appointments

    return appointments[:limit]


def get_nearest_appointment_for_patient(
    *,
    patient: Patient,
    from_datetime=None,
) -> Appointment | None:
    upcoming_appointments = get_upcoming_appointments_for_patient(
        patient=patient,
        from_datetime=from_datetime,
        limit=1,
    )

    return upcoming_appointments[0] if upcoming_appointments else None


def get_pending_appointment_requests_for_patient(
    *,
    patient: Patient,
) -> QuerySet[AppointmentRequest]:
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید قبل از دریافت درخواست‌های نوبت در سامانه ذخیره شده باشد."
        )

    return (
        AppointmentRequest.objects
        .select_related(
            "patient",
            "department",
            "preferred_practitioner",
            "submitted_by",
        )
        .filter(
            patient=patient,
            status=AppointmentRequest.Status.PENDING,
        )
        .order_by("preferred_date", "created_at")
    )



PRACTITIONER_DASHBOARD_ROLES = {
    User.Role.DOCTOR,
    User.Role.OCCUPATIONAL_THERAPIST,
    User.Role.PHYSIOTHERAPIST,
    User.Role.SPEECH_THERAPIST,
}


def _validate_practitioner_for_dashboard(
    *,
    practitioner: User,
) -> User:
    if practitioner.pk is None:
        raise ValidationError(
            "درمانگر باید قبل از دریافت داشبورد در سامانه ذخیره شده باشد."
        )

    practitioner = User.objects.get(pk=practitioner.pk)

    if not practitioner.is_active:
        raise ValidationError(
            "حساب کاربری درمانگر غیرفعال است."
        )

    if practitioner.role not in PRACTITIONER_DASHBOARD_ROLES:
        raise ValidationError(
            "فقط پزشک یا درمانگر می‌تواند داشبورد درمانگر داشته باشد."
        )

    return practitioner


def get_appointments_for_practitioner_between(
    *,
    practitioner: User,
    start_at,
    end_at,
    statuses: set[str] | None = None,
) -> QuerySet[Appointment]:
    practitioner = _validate_practitioner_for_dashboard(
        practitioner=practitioner,
    )

    if end_at <= start_at:
        raise ValidationError(
            "زمان پایان بازه باید بعد از زمان شروع باشد."
        )

    if statuses is None:
        statuses = UPCOMING_APPOINTMENT_STATUSES

    return (
        Appointment.objects
        .select_related(
            "patient",
            "department",
            "practitioner",
        )
        .filter(
            practitioner=practitioner,
            start_at__gte=start_at,
            start_at__lt=end_at,
            status__in=statuses,
        )
        .order_by("start_at", "id")
    )


def get_today_appointments_for_practitioner(
    *,
    practitioner: User,
    target_date=None,
    statuses: set[str] | None = None,
) -> QuerySet[Appointment]:
    if target_date is None:
        target_date = timezone.localdate()

    start_at = timezone.make_aware(
        timezone.datetime.combine(
            target_date,
            timezone.datetime.min.time(),
        ),
        timezone.get_current_timezone(),
    )

    end_at = start_at + timezone.timedelta(days=1)

    return get_appointments_for_practitioner_between(
        practitioner=practitioner,
        start_at=start_at,
        end_at=end_at,
        statuses=statuses,
    )



RECEPTION_CALENDAR_STATUSES = {
    Appointment.Status.RESERVED,
    Appointment.Status.CONFIRMED,
    Appointment.Status.ARRIVED,
    Appointment.Status.IN_PROGRESS,
    Appointment.Status.COMPLETED,
    Appointment.Status.NO_SHOW,
}


def get_appointments_between(
    *,
    start_at,
    end_at,
    department: Department | None = None,
    practitioner: User | None = None,
    statuses: set[str] | None = None,
) -> QuerySet[Appointment]:
    if end_at <= start_at:
        raise ValidationError(
            "زمان پایان بازه باید بعد از زمان شروع باشد."
        )

    if statuses is None:
        statuses = RECEPTION_CALENDAR_STATUSES

    appointments = (
        Appointment.objects
        .select_related(
            "patient",
            "department",
            "practitioner",
            "created_by",
        )
        .filter(
            start_at__gte=start_at,
            start_at__lt=end_at,
            status__in=statuses,
        )
    )

    if department is not None:
        if department.pk is None:
            raise ValidationError(
                "بخش باید قبل از فیلتر نوبت‌ها در سامانه ذخیره شده باشد."
            )

        appointments = appointments.filter(
            department_id=department.pk,
        )

    if practitioner is not None:
        if practitioner.pk is None:
            raise ValidationError(
                "درمانگر باید قبل از فیلتر نوبت‌ها در سامانه ذخیره شده باشد."
            )

        appointments = appointments.filter(
            practitioner_id=practitioner.pk,
        )

    return appointments.order_by(
        "start_at",
        "department__display_order",
        "id",
    )


def get_appointments_for_date(
    *,
    target_date=None,
    department: Department | None = None,
    practitioner: User | None = None,
    statuses: set[str] | None = None,
) -> QuerySet[Appointment]:
    if target_date is None:
        target_date = timezone.localdate()

    start_at = timezone.make_aware(
        timezone.datetime.combine(
            target_date,
            timezone.datetime.min.time(),
        ),
        timezone.get_current_timezone(),
    )

    end_at = start_at + timezone.timedelta(days=1)

    return get_appointments_between(
        start_at=start_at,
        end_at=end_at,
        department=department,
        practitioner=practitioner,
        statuses=statuses,
    )


def get_pending_appointment_requests(
    *,
    department: Department | None = None,
    practitioner: User | None = None,
    limit: int | None = 50,
) -> QuerySet[AppointmentRequest]:
    if limit is not None and limit < 1:
        raise ValidationError(
            "تعداد درخواست‌های درخواستی باید حداقل ۱ باشد."
        )

    requests = (
        AppointmentRequest.objects
        .select_related(
            "patient",
            "department",
            "preferred_practitioner",
            "submitted_by",
            "reviewed_by",
            "linked_appointment",
        )
        .filter(
            status=AppointmentRequest.Status.PENDING,
        )
    )

    if department is not None:
        if department.pk is None:
            raise ValidationError(
                "بخش باید قبل از فیلتر درخواست‌ها در سامانه ذخیره شده باشد."
            )

        requests = requests.filter(
            department_id=department.pk,
        )

    if practitioner is not None:
        if practitioner.pk is None:
            raise ValidationError(
                "درمانگر باید قبل از فیلتر درخواست‌ها در سامانه ذخیره شده باشد."
            )

        requests = requests.filter(
            preferred_practitioner_id=practitioner.pk,
        )

    requests = requests.order_by(
        "preferred_date",
        "created_at",
        "id",
    )

    if limit is None:
        return requests

    return requests[:limit]



def get_patient_appointment_request_history(
    patient,
    limit: int = 20,
):
    if patient.pk is None:
        raise ValidationError(
            "بیمار باید پیش از دریافت تاریخچه درخواست‌های نوبت در سامانه ذخیره شده باشد."
        )

    return (
        AppointmentRequest.objects
        .select_related(
            "department",
            "preferred_practitioner",
            "reviewed_by",
            "linked_appointment",
        )
        .filter(patient=patient)
        .exclude(status=AppointmentRequest.Status.PENDING)
        .order_by("-created_at")[:limit]
    )
