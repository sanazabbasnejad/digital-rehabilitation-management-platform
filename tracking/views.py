from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import User
from apps.patients.models import Patient
from apps.prescriptions.models import Prescription, PrescriptionExerciseDay

from .models import ExerciseFeedback
from .services import submit_exercise_feedback


STAFF_ROLES = {
    User.Role.ADMIN,
    User.Role.RECEPTIONIST,
    User.Role.DOCTOR,
    User.Role.OCCUPATIONAL_THERAPIST,
    User.Role.PHYSIOTHERAPIST,
    User.Role.SPEECH_THERAPIST,
}


def _can_submit_feedback(user, schedule: PrescriptionExerciseDay) -> bool:
    patient = schedule.prescription_exercise.prescription.patient

    if user.role == User.Role.PATIENT:
        return patient.portal_user_id == user.pk

    if user.role in STAFF_ROLES:
        return True

    return False


@login_required
def exercise_feedback_submit_view(request, schedule_id: int):
    schedule = get_object_or_404(
        PrescriptionExerciseDay.objects.select_related(
            "prescription_exercise",
            "prescription_exercise__prescription",
            "prescription_exercise__prescription__patient",
            "prescription_exercise__prescription__practitioner",
            "prescription_exercise__exercise",
            "prescription_exercise__exercise__category",
        ),
        pk=schedule_id,
        is_active=True,
    )

    if not _can_submit_feedback(request.user, schedule):
        raise PermissionDenied("شما اجازه ثبت بازخورد برای این تمرین را ندارید.")

    target_date = timezone.localdate()

    existing_feedback = (
        ExerciseFeedback.objects
        .filter(
            schedule=schedule,
            feedback_date=target_date,
        )
        .first()
    )

    if request.method == "POST":
        try:
            submit_exercise_feedback(
                schedule=schedule,
                feedback_date=target_date,
                completion_status=request.POST.get("completion_status", ""),
                pain_score=request.POST.get("pain_score", ""),
                fatigue_score=request.POST.get("fatigue_score", ""),
                patient_comment=request.POST.get("patient_comment", ""),
                submitted_by=request.user,
                request=request,
            )

        except ValidationError as exc:
            messages.error(
                request,
                "ثبت بازخورد انجام نشد. لطفاً اطلاعات را بررسی کنید."
            )

            context = {
                "schedule": schedule,
                "target_date": target_date,
                "existing_feedback": existing_feedback,
                "status_choices": ExerciseFeedback.CompletionStatus.choices,
                "posted": request.POST,
                "errors": exc.messages,
            }

            return render(
                request,
                "tracking/exercise_feedback_form.html",
                context,
            )

        messages.success(
            request,
            "بازخورد تمرین با موفقیت ثبت شد."
        )

        return redirect("accounts:dashboard")

    context = {
        "schedule": schedule,
        "target_date": target_date,
        "existing_feedback": existing_feedback,
        "status_choices": ExerciseFeedback.CompletionStatus.choices,
        "posted": None,
        "errors": [],
    }

    return render(
        request,
        "tracking/exercise_feedback_form.html",
        context,
    )


@login_required
def practitioner_today_feedbacks_view(request):
    if request.user.role not in STAFF_ROLES:
        raise PermissionDenied("شما اجازه مشاهده بازخوردهای تمرین را ندارید.")

    target_date = timezone.localdate()

    feedbacks = (
        ExerciseFeedback.objects
        .select_related(
            "schedule",
            "schedule__prescription_exercise",
            "schedule__prescription_exercise__prescription",
            "schedule__prescription_exercise__prescription__patient",
            "schedule__prescription_exercise__prescription__practitioner",
            "schedule__prescription_exercise__exercise",
        )
        .filter(
            feedback_date=target_date,
        )
        .order_by(
            "schedule__prescription_exercise__prescription__patient__last_name",
            "schedule__prescription_exercise__prescription__patient__first_name",
            "schedule__prescription_exercise__display_order",
            "submitted_at",
        )
    )

    if request.user.role in {
        User.Role.DOCTOR,
        User.Role.OCCUPATIONAL_THERAPIST,
        User.Role.PHYSIOTHERAPIST,
        User.Role.SPEECH_THERAPIST,
    }:
        feedbacks = feedbacks.filter(
            schedule__prescription_exercise__prescription__practitioner=request.user,
        )

    return render(
        request,
        "tracking/practitioner_today_feedbacks.html",
        {
            "feedbacks": feedbacks,
            "target_date": target_date,
        },
    )


@login_required
def practitioner_patient_feedback_history_view(request, patient_id: int):
    if request.user.role not in STAFF_ROLES:
        raise PermissionDenied("شما اجازه مشاهده تاریخچه بازخوردهای بیمار را ندارید.")

    patient = get_object_or_404(
        Patient.objects.select_related("portal_user"),
        pk=patient_id,
    )

    if request.user.role in {
        User.Role.DOCTOR,
        User.Role.OCCUPATIONAL_THERAPIST,
        User.Role.PHYSIOTHERAPIST,
        User.Role.SPEECH_THERAPIST,
    }:
        has_access = Prescription.objects.filter(
            patient=patient,
            practitioner=request.user,
        ).exists()

        if not has_access:
            raise PermissionDenied("این بیمار در فهرست بیماران شما نیست.")

    feedbacks = (
        ExerciseFeedback.objects
        .select_related(
            "schedule",
            "schedule__prescription_exercise",
            "schedule__prescription_exercise__prescription",
            "schedule__prescription_exercise__prescription__patient",
            "schedule__prescription_exercise__prescription__practitioner",
            "schedule__prescription_exercise__exercise",
            "submitted_by",
        )
        .filter(
            schedule__prescription_exercise__prescription__patient=patient,
        )
        .order_by(
            "-feedback_date",
            "-submitted_at",
        )[:100]
    )

    return render(
        request,
        "tracking/practitioner_patient_feedback_history.html",
        {
            "patient": patient,
            "feedbacks": feedbacks,
        },
    )



@login_required
def practitioner_feedback_list_view(request):
    from django.core.exceptions import PermissionDenied
    from django.shortcuts import render

    from apps.tracking.models import ExerciseFeedback

    practitioner_roles = {
        "doctor",
        "occupational_therapist",
        "physiotherapist",
        "speech_therapist",
    }

    if request.user.role not in practitioner_roles:
        raise PermissionDenied(
            "شما اجازه مشاهده بازخورد بیماران را ندارید."
        )

    # QuerySet اصلی؛ هنوز slice نشده است.
    base_feedbacks = (
        ExerciseFeedback.objects
        .select_related(
            "schedule",
            "schedule__prescription_exercise",
            "schedule__prescription_exercise__exercise",
            "schedule__prescription_exercise__prescription",
            "schedule__prescription_exercise__prescription__patient",
        )
        .filter(
            schedule__prescription_exercise__prescription__practitioner=request.user,
        )
    )

    # آمار روی QuerySet اصلی محاسبه می‌شود.
    feedback_count = base_feedbacks.count()

    completed_count = base_feedbacks.filter(
        completion_status="completed",
    ).count()

    partial_count = base_feedbacks.filter(
        completion_status="partial",
    ).count()

    not_done_count = base_feedbacks.filter(
        completion_status="not_done",
    ).count()

    # فقط در آخر برای نمایش، 100 بازخورد اخیر گرفته می‌شود.
    feedbacks = (
        base_feedbacks
        .order_by(
            "-feedback_date",
            "-submitted_at",
        )[:100]
    )

    return render(
        request,
        "tracking/practitioner_feedback_list.html",
        {
            "feedbacks": feedbacks,
            "feedback_count": feedback_count,
            "completed_count": completed_count,
            "partial_count": partial_count,
            "not_done_count": not_done_count,
        },
    )
