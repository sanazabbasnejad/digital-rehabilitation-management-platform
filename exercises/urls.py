from django.urls import path

from . import views

app_name = "exercises"

urlpatterns = [
    path(
        "practitioner/library/",
        views.practitioner_exercise_library_view,
        name="practitioner_library",
    ),
    path(
        "practitioner/new/",
        views.practitioner_exercise_create_view,
        name="practitioner_create",
    ),
    path(
        "practitioner/<int:exercise_id>/edit/",
        views.practitioner_exercise_edit_view,
        name="practitioner_edit",
    ),
    path(
        "practitioner/<int:exercise_id>/move/<str:direction>/",
        views.practitioner_exercise_move_view,
        name="practitioner_move",
    ),
]
