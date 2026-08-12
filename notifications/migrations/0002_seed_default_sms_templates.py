from django.db import migrations


DEFAULT_TEMPLATES = [
    {
        "code": "temporary_credentials",
        "title": "ارسال نام کاربری و رمز عبور موقت",
        "body_template": (
            "سلام {full_name}، حساب شما در سامانه توانبخشی ساخته شد. "
            "نام کاربری: {username} "
            "رمز عبور موقت: {temporary_password}"
        ),
        "description": (
            "هنگام ساخت حساب بیمار، همراه بیمار یا کارکنان ارسال می‌شود."
        ),
    },
    {
        "code": "appointment_created",
        "title": "ثبت نوبت جدید",
        "body_template": (
            "سلام {patient_name}، نوبت شما برای {department_name} "
            "در تاریخ {appointment_date} ساعت {appointment_time} ثبت شد."
        ),
        "description": "پس از ثبت نوبت جدید برای بیمار ارسال می‌شود.",
    },
    {
        "code": "appointment_updated",
        "title": "تغییر نوبت",
        "body_template": (
            "سلام {patient_name}، زمان نوبت {department_name} شما تغییر کرد. "
            "زمان جدید: {appointment_date} ساعت {appointment_time}"
        ),
        "description": "پس از تغییر تاریخ، ساعت یا بخش نوبت ارسال می‌شود.",
    },
    {
        "code": "appointment_cancelled",
        "title": "لغو نوبت",
        "body_template": (
            "سلام {patient_name}، نوبت {department_name} شما در تاریخ "
            "{appointment_date} ساعت {appointment_time} لغو شد."
        ),
        "description": "پس از لغو نوبت برای بیمار ارسال می‌شود.",
    },
    {
        "code": "appointment_reminder",
        "title": "یادآوری نوبت",
        "body_template": (
            "یادآوری: {patient_name} عزیز، نوبت {department_name} شما "
            "در تاریخ {appointment_date} ساعت {appointment_time} است."
        ),
        "description": "پیش از زمان مراجعه برای یادآوری ارسال می‌شود.",
    },
]


def create_default_templates(apps, schema_editor):
    SmsTemplate = apps.get_model(
        "notifications",
        "SmsTemplate",
    )

    for template_data in DEFAULT_TEMPLATES:
        SmsTemplate.objects.update_or_create(
            code=template_data["code"],
            defaults={
                "title": template_data["title"],
                "body_template": template_data["body_template"],
                "description": template_data["description"],
                "is_active": True,
            },
        )


def remove_default_templates(apps, schema_editor):
    SmsTemplate = apps.get_model(
        "notifications",
        "SmsTemplate",
    )

    template_codes = [
        template_data["code"]
        for template_data in DEFAULT_TEMPLATES
    ]

    SmsTemplate.objects.filter(
        code__in=template_codes,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("notifications", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_default_templates,
            remove_default_templates,
        ),
    ]