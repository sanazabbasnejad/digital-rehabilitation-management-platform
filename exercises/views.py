from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Max, Q
from .forms import ExerciseForm
from .models import Exercise, BodyRegion, ConditionTag
from django.shortcuts import get_object_or_404, redirect, render

# Create your views here.



@login_required
def practitioner_exercise_library_view(request):
    practitioner_roles = {
        "doctor",
        "occupational_therapist",
        "physiotherapist",
        "speech_therapist",
    }

    if (
        request.user.role not in practitioner_roles
        and request.user.role != "admin"
    ):
        raise PermissionDenied(
            "شما اجازه مشاهده بانک تمرین‌ها را ندارید."
        )

    exercises = (
        Exercise.objects
        .prefetch_related(
            "body_regions",
            "condition_tags",
        )
        .all()
    )

    query = request.GET.get("q", "").strip()
    body_region_id = request.GET.get(
        "body_region",
        "",
    ).strip()

    condition_id = request.GET.get(
        "condition",
        "",
    ).strip()

    status = request.GET.get(
        "status",
        "",
    ).strip()

    if query:
        exercises = exercises.filter(
            Q(title__icontains=query)
        )

    if body_region_id.isdigit():
        exercises = exercises.filter(
            body_regions__id=int(body_region_id)
        )

    if condition_id.isdigit():
        exercises = exercises.filter(
            condition_tags__id=int(condition_id)
        )

    # فقط در صورتی که مدل فیلد is_active داشته باشد.
    exercise_field_names = {
        field.name
        for field in Exercise._meta.fields
    }

    has_is_active = "is_active" in exercise_field_names

    if has_is_active:
        if status == "active":
            exercises = exercises.filter(
                is_active=True
            )

        elif status == "inactive":
            exercises = exercises.filter(
                is_active=False
            )

    exercises = (
        exercises
        .distinct()
        .order_by("display_order", "title", "id")
    )

    body_regions = (
        BodyRegion.objects
        .filter(is_active=True)
        .select_related("parent")
        .order_by(
            "parent_id",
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

    return render(
        request,
        "exercises/practitioner_library.html",
        {
            "exercises": exercises,
            "body_regions": body_regions,
            "condition_tags": condition_tags,
            "query": query,
            "selected_body_region": body_region_id,
            "selected_condition": condition_id,
            "selected_status": status,
            "has_is_active": has_is_active,
            "exercise_count": exercises.count(),
        },
    )



@login_required
def practitioner_exercise_create_view(request):
    allowed_roles = {
        "admin",
        "doctor",
        "occupational_therapist",
        "physiotherapist",
        "speech_therapist",
    }

    if request.user.role not in allowed_roles:
        raise PermissionDenied(
            "شما اجازه افزودن تمرین را ندارید."
        )

    if request.method == "POST":
        form = ExerciseForm(
            request.POST,
            request.FILES,
        )

        if form.is_valid():
            exercise = form.save(commit=False)

            exercise.created_by = request.user

            max_order = (
                Exercise.objects
                .aggregate(max_order=Max("display_order"))
                .get("max_order")
                or 0
            )

            exercise.display_order = max_order + 10
            exercise.save()

            form.save_m2m()

            return redirect(
                "exercises:practitioner_library"
            )

    else:
        form = ExerciseForm(
            initial={
                "is_active": True,
            }
        )

    return render(
        request,
        "exercises/practitioner_exercise_form.html",
        {
            "form": form,
            "page_mode": "create",
            "exercise": None,
        },
    )



@login_required
def practitioner_exercise_edit_view(request, exercise_id: int):
    allowed_roles = {
        "admin",
        "doctor",
        "occupational_therapist",
        "physiotherapist",
        "speech_therapist",
    }

    if request.user.role not in allowed_roles:
        raise PermissionDenied(
            "شما اجازه ویرایش تمرین را ندارید."
        )

    exercise = get_object_or_404(
        Exercise.objects.prefetch_related(
            "body_regions",
            "condition_tags",
        ),
        pk=exercise_id,
    )

    if request.method == "POST":
        form = ExerciseForm(
            request.POST,
            request.FILES,
            instance=exercise,
        )

        if form.is_valid():
            form.save()

            return redirect(
                "exercises:practitioner_library"
            )

    else:
        form = ExerciseForm(
            instance=exercise,
        )

    return render(
        request,
        "exercises/practitioner_exercise_form.html",
        {
            "form": form,
            "page_mode": "edit",
            "exercise": exercise,
        },
    )



@login_required
def practitioner_exercise_move_view(
    request,
    exercise_id: int,
    direction: str,
):
    allowed_roles = {
        "admin",
        "doctor",
        "occupational_therapist",
        "physiotherapist",
        "speech_therapist",
    }

    if request.user.role not in allowed_roles:
        raise PermissionDenied(
            "شما اجازه تغییر ترتیب تمرین‌ها را ندارید."
        )

    if request.method != "POST":
        return redirect(
            "exercises:practitioner_library"
        )

    exercise = get_object_or_404(
        Exercise,
        pk=exercise_id,
    )

    ordered = list(
        Exercise.objects
        .order_by(
            "display_order",
            "title",
            "id",
        )
        .values_list(
            "id",
            "display_order",
        )
    )

    ids = [
        row[0]
        for row in ordered
    ]

    try:
        index = ids.index(exercise.id)
    except ValueError:
        return redirect(
            "exercises:practitioner_library"
        )

    target_index = None

    if direction == "previous" and index > 0:
        target_index = index - 1

    elif (
        direction == "next"
        and index < len(ids) - 1
    ):
        target_index = index + 1

    if target_index is None:
        return redirect(
            "exercises:practitioner_library"
        )

    target_id = ids[target_index]

    target = get_object_or_404(
        Exercise,
        pk=target_id,
    )

    current_order = exercise.display_order
    target_order = target.display_order

    # برای رکوردهای قدیمی که ترتیب یکسان دارند
    if current_order == target_order:
        for position, item_id in enumerate(
            ids,
            start=1,
        ):
            Exercise.objects.filter(
                pk=item_id
            ).update(
                display_order=position * 10
            )

        exercise.refresh_from_db()
        target.refresh_from_db()

        current_order = exercise.display_order
        target_order = target.display_order

    exercise.display_order = target_order
    target.display_order = current_order

    exercise.save(
        update_fields=["display_order"]
    )

    target.save(
        update_fields=["display_order"]
    )

    return redirect(
        "exercises:practitioner_library"
    )
