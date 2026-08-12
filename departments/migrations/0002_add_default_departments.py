from datetime import time

from django.db import migrations


DEFAULT_DEPARTMENTS = [
    {
        "name": "ویزیت پزشک",
        "code": "doctor-visit",
        "color": "#2563EB",
        "default_duration_minutes": 30,
        "simultaneous_capacity": 1,
        "display_order": 1,
    },
    {
        "name": "تردمیل ضد جاذبه",
        "code": "anti-gravity-treadmill",
        "color": "#DC2626",
        "default_duration_minutes": 50,
        "simultaneous_capacity": 1,
        "display_order": 2,
    },
    {
        "name": "کاردرمانی",
        "code": "occupational-therapy",
        "color": "#16A34A",
        "default_duration_minutes": 45,
        "simultaneous_capacity": 1,
        "display_order": 3,
    },
    {
        "name": "فیزیوتراپی",
        "code": "physiotherapy",
        "color": "#7C3AED",
        "default_duration_minutes": 45,
        "simultaneous_capacity": 1,
        "display_order": 4,
    },
    {
        "name": "گفتاردرمانی",
        "code": "speech-therapy",
        "color": "#CA8A04",
        "default_duration_minutes": 45,
        "simultaneous_capacity": 1,
        "display_order": 5,
    },
    {
        "name": "ربات توانبخشی",
        "code": "rehabilitation-robot",
        "color": "#EA580C",
        "default_duration_minutes": 45,
        "simultaneous_capacity": 1,
        "display_order": 6,
    },
]


def create_default_departments(apps, schema_editor):
    Department = apps.get_model("departments", "Department")

    for department_data in DEFAULT_DEPARTMENTS:
        code = department_data["code"]

        Department.objects.update_or_create(
            code=code,
            defaults={
                **department_data,
                "working_start_time": time(8, 0),
                "working_end_time": time(18, 0),
                "is_bookable": True,
                "is_active": True,
            },
        )


def remove_default_departments(apps, schema_editor):
    Department = apps.get_model("departments", "Department")

    codes = [
        department["code"]
        for department in DEFAULT_DEPARTMENTS
    ]

    Department.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("departments", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_default_departments,
            remove_default_departments,
        ),
    ]