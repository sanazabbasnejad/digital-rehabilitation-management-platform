from datetime import datetime, timedelta

import jdatetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.exercises.models import BodyRegion, ConditionTag, Exercise
from apps.patients.models import Patient

from .models import Prescription, PrescriptionExercise, PrescriptionExerciseDay, PrescriptionExercise, PrescriptionExerciseDay
from .services import add_prescription_exercise, add_prescription_exercise_day, activate_prescription, create_prescription_draft


PRACTITIONER_ROLES = {
    User.Role.DOCTOR,
    User.Role.OCCUPATIONAL_THERAPIST,
    User.Role.PHYSIOTHERAPIST,
    User.Role.SPEECH_THERAPIST,
}

RECEPTION_ROLES = {
    User.Role.ADMIN,
    User.Role.RECEPTIONIST,
}


def _ensure_practitioner_user(user: User) -> None:
    if user.role not in PRACTITIONER_ROLES:
        raise PermissionDenied(
            "فقط پزشک یا درمانگر می‌تواند نسخه درمانی ثبت کند."
        )


def _can_view_prescription(user: User, prescription: Prescription) -> bool:
    if user.is_superuser or user.role in RECEPTION_ROLES:
        return True

    if user.role in PRACTITIONER_ROLES and prescription.practitioner_id == user.pk:
        return True

    if (
        user.role == User.Role.PATIENT
        and prescription.patient.portal_user_id == user.pk
        and prescription.status == Prescription.Status.ACTIVE
    ):
        return True

    return False


def _parse_date(raw_value, field_label="تاریخ"):
    value = (raw_value or "").strip()

    if not value:
        raise ValidationError(
            f"{field_label} الزامی است."
        )

    # Accept Jalali format: 1405/05/16 or 1405-05-16
    normalized_value = value.replace("-", "/")

    try:
        parts = normalized_value.split("/")

        if len(parts) == 3:
            year = int(parts[0])
            month = int(parts[1])
            day = int(parts[2])

            if year < 1700:
                return jdatetime.date(
                    year,
                    month,
                    day,
                ).togregorian()

    except (TypeError, ValueError):
        pass

    # Accept Gregorian values too, for old browser/native inputs
    for date_format in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%m/%d/%Y",
    ):
        try:
            return datetime.strptime(
                value,
                date_format,
            ).date()

        except ValueError:
            continue

    raise ValidationError(
        f"{field_label} معتبر نیست. تاریخ را به شکل 1405/05/16 وارد کنید."
    )



def _parse_positive_int_or_none(value: str, field_label: str):
    value = value.strip()

    if not value:
        return None

    try:
        parsed_value = int(value)
    except ValueError:
        raise ValidationError(
            f"{field_label} باید عددی باشد."
        )

    if parsed_value < 1:
        raise ValidationError(
            f"{field_label} باید بزرگ‌تر از صفر باشد."
        )

    return parsed_value


def _parse_non_negative_int(value: str, field_label: str, default: int = 0):
    value = value.strip()

    if not value:
        return default

    try:
        parsed_value = int(value)
    except ValueError:
        raise ValidationError(
            f"{field_label} باید عددی باشد."
        )

    if parsed_value < 0:
        raise ValidationError(
            f"{field_label} نمی‌تواند منفی باشد."
        )

    return parsed_value


def _parse_positive_int_or_default(value: str, field_label: str, default: int = 1):
    value = value.strip()

    if not value:
        return default

    try:
        parsed_value = int(value)
    except ValueError:
        raise ValidationError(
            f"{field_label} باید عددی باشد."
        )

    if parsed_value < 1:
        raise ValidationError(
            f"{field_label} باید بزرگ‌تر از صفر باشد."
        )

    return parsed_value


def _parse_time_or_none(value: str, field_label: str):
    value = value.strip()

    if not value:
        return None

    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError:
        raise ValidationError(
            f"{field_label} را درست وارد کنید."
        )


@login_required
def prescription_create_view(request):
    _ensure_practitioner_user(request.user)

    patients = (
        Patient.objects
        .filter(is_active=True)
        .order_by("last_name", "first_name", "id")
    )

    selected_patient = None
    source_appointment = None

    selected_patient_id = (
        request.POST.get("patient", "").strip()
        if request.method == "POST"
        else request.GET.get("patient", "").strip()
    )

    selected_appointment_id = (
        request.POST.get("source_appointment", "").strip()
        if request.method == "POST"
        else request.GET.get("appointment", "").strip()
    )

    if selected_patient_id:
        selected_patient = patients.filter(pk=selected_patient_id).first()

    if selected_appointment_id:
        source_appointment = get_object_or_404(
            Appointment.objects.select_related("patient", "department", "practitioner"),
            pk=selected_appointment_id,
            practitioner=request.user,
        )

        selected_patient = source_appointment.patient
        selected_patient_id = str(selected_patient.pk)

    initial_start_date = timezone.localdate()
    initial_end_date = initial_start_date + timedelta(days=14)

    if request.method == "POST":
        errors = []

        if selected_patient is None:
            errors.append("بیمار را انتخاب کنید.")

        try:
            start_date = _parse_date(
                request.POST.get("start_date", ""),
                "تاریخ شروع",
            )
        except ValidationError as error:
            start_date = None
            errors.extend(error.messages)

        try:
            end_date = _parse_date(
                request.POST.get("end_date", ""),
                "تاریخ پایان",
            )
        except ValidationError as error:
            end_date = None
            errors.extend(error.messages)

        try:
            session_number = _parse_positive_int_or_none(
                request.POST.get("session_number", ""),
                "شماره جلسه",
            )
        except ValidationError as error:
            session_number = None
            errors.extend(error.messages)

        if not errors:
            try:
                prescription = create_prescription_draft(
                    patient=selected_patient,
                    practitioner=request.user,
                    source_appointment=source_appointment,
                    start_date=start_date,
                    end_date=end_date,
                    session_number=session_number,
                    general_notes=request.POST.get("general_notes", ""),
                    created_by=request.user,
                    request=request,
                )
            except ValidationError as error:
                if hasattr(error, "message_dict"):
                    for field_messages in error.message_dict.values():
                        for message in field_messages:
                            messages.error(request, message)
                else:
                    for message in error.messages:
                        messages.error(request, message)
            else:
                messages.success(
                    request,
                    "پیش‌نویس نسخه درمانی با موفقیت ثبت شد.",
                )
                return redirect("prescriptions:detail", prescription_id=prescription.pk)

        for error in errors:
            messages.error(request, error)

    return render(
        request,
        "prescriptions/create.html",
        {
            "patients": patients,
            "selected_patient": selected_patient,
            "source_appointment": source_appointment,
            "selected_patient_id": selected_patient_id,
            "initial_start_date": initial_start_date,
            "initial_end_date": initial_end_date,
            "form_data": request.POST if request.method == "POST" else {},
        },
    )


@login_required
def prescription_detail_view(
    request,
    prescription_id: int,
):
    prescription = get_object_or_404(
        Prescription.objects
        .select_related(
            "patient",
            "practitioner",
            "created_by",
            "source_appointment",
        )
        .prefetch_related(
            "prescribed_exercises__exercise",
            "prescribed_exercises__weekly_schedules",
        ),
        pk=prescription_id,
    )

    if not _can_view_prescription(
        request.user,
        prescription,
    ):
        raise PermissionDenied(
            "شما اجازه مشاهده این نسخه را ندارید."
        )

    schedules = list(
        PrescriptionExerciseDay.objects
        .select_related(
            "prescription_exercise",
            "prescription_exercise__exercise",
        )
        .filter(
            prescription_exercise__prescription=prescription,
            prescription_exercise__is_active=True,
            is_active=True,
        )
        .order_by(
            "weekday",
            "priority",
            "id",
        )
    )

    schedule_map = {
        value: []
        for value, _ in PrescriptionExerciseDay.Weekday.choices
    }

    for schedule in schedules:
        schedule_map[schedule.weekday].append(
            schedule
        )

    weekly_days = [
        {
            "value": value,
            "label": label,
            "schedules": schedule_map[value],
        }
        for value, label
        in PrescriptionExerciseDay.Weekday.choices
    ]

    return render(
        request,
        "prescriptions/detail.html",
        {
            "prescription": prescription,
            "weekly_days": weekly_days,
            "schedule_count": len(schedules),
        },
    )



@login_required
def prescription_exercise_add_view(request, prescription_id: int):
    _ensure_practitioner_user(request.user)
    practitioner = request.user

    prescription = get_object_or_404(
        Prescription.objects.select_related(
            "patient",
            "practitioner",
        ).prefetch_related(
            "prescribed_exercises",
        ),
        pk=prescription_id,
    )

    if prescription.practitioner_id != practitioner.pk:
        raise PermissionDenied(
            "شما اجازه افزودن تمرین به این نسخه را ندارید."
        )

    if prescription.status != Prescription.Status.DRAFT:
        messages.error(
            request,
            "فقط به نسخه پیش‌نویس می‌توان تمرین اضافه کرد."
        )
        return redirect(
            "prescriptions:detail",
            prescription_id=prescription.pk,
        )

    already_added_ids = prescription.prescribed_exercises.values_list(
        "exercise_id",
        flat=True,
    )

    exercises = (
        Exercise.objects
        .filter(is_active=True)
        .exclude(pk__in=already_added_ids)
        .prefetch_related(
            "body_regions",
            "body_regions__parent",
            "condition_tags",
        )
        .order_by("title")
    )

    top_regions = (
        BodyRegion.objects
        .filter(
            is_active=True,
            parent__isnull=True,
        )
        .prefetch_related("children")
        .order_by(
            "display_order",
            "name",
        )
    )

    condition_tags = (
        ConditionTag.objects
        .filter(is_active=True)
        .order_by(
            "display_order",
            "name",
        )
    )

    if request.method == "POST":
        exercise_id = request.POST.get("exercise_id")

        if not exercise_id:
            messages.error(
                request,
                "ابتدا یک تمرین را از کتابخانه انتخاب کنید."
            )
        else:
            exercise = get_object_or_404(
                exercises,
                pk=exercise_id,
            )

            try:
                display_order = _parse_non_negative_int(
                    request.POST.get("display_order"),
                    "ترتیب نمایش",
                    default=0,
                )

                prescribed_exercise = add_prescription_exercise(
                    prescription=prescription,
                    exercise=exercise,
                    patient_instructions=request.POST.get(
                        "patient_instructions",
                        "",
                    ),
                    internal_notes=request.POST.get(
                        "internal_notes",
                        "",
                    ),
                    display_order=display_order,
                    created_by=request.user,
                    request=request,
                )

            except ValidationError as exc:
                messages.error(
                    request,
                    " ".join(exc.messages),
                )

            else:
                messages.success(
                    request,
                    "تمرین به نسخه اضافه شد. حالا برنامه انجام آن را تنظیم کنید."
                )

                return redirect(
                    "prescriptions:add_exercise_day",
                    prescription_id=prescription.pk,
                    prescribed_exercise_id=prescribed_exercise.pk,
                )

    return render(
        request,
        "prescriptions/add_exercise.html",
        {
            "prescription": prescription,
            "exercises": exercises,
            "top_regions": top_regions,
            "condition_tags": condition_tags,
        },
    )


@login_required
def prescription_exercise_day_add_view(
    request,
    prescription_id: int,
    prescribed_exercise_id: int,
):
    _ensure_practitioner_user(request.user)

    prescription = get_object_or_404(
        Prescription.objects.select_related(
            "patient",
            "practitioner",
        ),
        pk=prescription_id,
    )

    if prescription.practitioner_id != request.user.pk:
        raise PermissionDenied(
            "شما اجازه تنظیم برنامه این نسخه را ندارید."
        )

    prescribed_exercise = get_object_or_404(
        PrescriptionExercise.objects.select_related(
            "exercise",
            "prescription",
        ),
        pk=prescribed_exercise_id,
        prescription=prescription,
        is_active=True,
    )

    existing_weekdays = list(
        prescribed_exercise.weekly_schedules
        .filter(is_active=True)
        .values_list("weekday", flat=True)
    )

    selected_weekdays = []

    def parse_optional_positive(raw_value, field_label):
        value = (raw_value or "").strip()

        if not value:
            return None

        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValidationError(
                f"{field_label} باید عدد صحیح باشد."
            )

        if number < 1:
            raise ValidationError(
                f"{field_label} باید حداقل ۱ باشد."
            )

        return number

    def parse_required_positive(raw_value, field_label, default=1):
        value = (raw_value or "").strip()

        if not value:
            return default

        return parse_optional_positive(
            value,
            field_label,
        )

    def parse_preferred_time(raw_value):
        value = (raw_value or "").strip()

        if not value:
            return None

        try:
            return datetime.strptime(
                value,
                "%H:%M",
            ).time()
        except ValueError:
            raise ValidationError(
                "ساعت پیشنهادی معتبر نیست."
            )

    if request.method == "POST":
        raw_weekdays = request.POST.getlist("weekdays")

        try:
            if not raw_weekdays:
                raise ValidationError(
                    "حداقل یک روز از هفته را انتخاب کنید."
                )

            valid_weekdays = {
                value
                for value, _ in PrescriptionExerciseDay.Weekday.choices
            }

            for raw_weekday in raw_weekdays:
                try:
                    weekday = int(raw_weekday)
                except (TypeError, ValueError):
                    raise ValidationError(
                        "روز انتخاب‌شده معتبر نیست."
                    )

                if weekday not in valid_weekdays:
                    raise ValidationError(
                        "روز انتخاب‌شده معتبر نیست."
                    )

                if weekday in existing_weekdays:
                    raise ValidationError(
                        "برای یکی از روزهای انتخاب‌شده قبلاً برنامه ثبت شده است."
                    )

                if weekday not in selected_weekdays:
                    selected_weekdays.append(weekday)

            sets = parse_optional_positive(
                request.POST.get("sets"),
                "تعداد ست",
            )

            repetitions = parse_optional_positive(
                request.POST.get("repetitions"),
                "تعداد تکرار",
            )

            duration_seconds = parse_optional_positive(
                request.POST.get("duration_seconds"),
                "مدت تمرین",
            )

            times_per_day = parse_required_positive(
                request.POST.get("times_per_day"),
                "دفعات انجام در روز",
                default=1,
            )

            preferred_time = parse_preferred_time(
                request.POST.get("preferred_time")
            )

            timing_instruction = request.POST.get(
                "timing_instruction",
                "",
            )

            daily_notes = request.POST.get(
                "daily_notes",
                "",
            )

            with transaction.atomic():
                for weekday in selected_weekdays:
                    add_prescription_exercise_day(
                        prescription_exercise=prescribed_exercise,
                        weekday=weekday,
                        sets=sets,
                        repetitions=repetitions,
                        duration_seconds=duration_seconds,
                        times_per_day=times_per_day,
                        preferred_time=preferred_time,
                        timing_instruction=timing_instruction,
                        daily_notes=daily_notes,
                        created_by=request.user,
                        request=request,
                    )

        except ValidationError as exc:
            messages.error(
                request,
                " ".join(exc.messages),
            )

        else:
            messages.success(
                request,
                f"برنامه تمرین برای {len(selected_weekdays)} روز با موفقیت ثبت شد."
            )

            return redirect(
                "prescriptions:detail",
                prescription_id=prescription.pk,
            )

    return render(
        request,
        "prescriptions/add_exercise_day.html",
        {
            "prescription": prescription,
            "prescribed_exercise": prescribed_exercise,
            "weekday_choices": PrescriptionExerciseDay.Weekday.choices,
            "existing_weekdays": existing_weekdays,
            "selected_weekdays": selected_weekdays,
        },
    )



@login_required
def prescription_activate_view(request, prescription_id: int):
    _ensure_practitioner_user(request.user)

    prescription = get_object_or_404(
        Prescription.objects.select_related(
            "patient",
            "practitioner",
        ),
        pk=prescription_id,
    )

    if prescription.practitioner_id != request.user.pk:
        raise PermissionDenied(
            "شما اجازه فعال‌سازی این نسخه را ندارید."
        )

    if request.method == "POST":
        try:
            activate_prescription(
                prescription=prescription,
                activated_by=request.user,
                request=request,
            )
        except ValidationError as error:
            if hasattr(error, "message_dict"):
                for field_messages in error.message_dict.values():
                    for message in field_messages:
                        messages.error(request, message)
            else:
                for message in error.messages:
                    messages.error(request, message)
        else:
            messages.success(
                request,
                "نسخه درمانی با موفقیت فعال شد.",
            )
            return redirect("prescriptions:detail", prescription_id=prescription.pk)

    return render(
        request,
        "prescriptions/activate.html",
        {
            "prescription": prescription,
        },
    )
