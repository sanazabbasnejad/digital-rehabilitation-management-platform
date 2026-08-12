from django.urls import path

from . import views

app_name = "tracking"

urlpatterns = [
    path(
        "feedbacks/today/",
        views.practitioner_today_feedbacks_view,
        name="practitioner_today_feedbacks",
    ),
    path(
        "feedbacks/patient/<int:patient_id>/",
        views.practitioner_patient_feedback_history_view,
        name="practitioner_patient_feedback_history",
    ),
    path(
        "exercise-feedback/<int:schedule_id>/",
        views.exercise_feedback_submit_view,
        name="exercise_feedback_submit",
    ),
    path(
        "practitioner/feedbacks/",
        views.practitioner_feedback_list_view,
        name="practitioner_feedback_list",
    ),
]
