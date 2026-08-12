from django.urls import path

from . import views


app_name = "prescriptions"

urlpatterns = [
    path("new/", views.prescription_create_view, name="create"),
    path("<int:prescription_id>/activate/", views.prescription_activate_view, name="activate"),
    path("<int:prescription_id>/exercises/new/", views.prescription_exercise_add_view, name="add_exercise"),
    path("<int:prescription_id>/exercises/<int:prescribed_exercise_id>/days/new/", views.prescription_exercise_day_add_view, name="add_exercise_day"),
    path("<int:prescription_id>/", views.prescription_detail_view, name="detail"),
]
