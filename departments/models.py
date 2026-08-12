from datetime import time

from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models


hex_color_validator = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="رنگ باید به‌صورت کد شش‌رقمی باشد؛ مانند #E53935.",
)


class Department(models.Model):
    name = models.CharField(
        "نام بخش یا خدمت",
        max_length=120,
        unique=True,
    )

    code = models.SlugField(
        "کد بخش",
        max_length=50,
        unique=True,
        help_text="یک کد انگلیسی مانند robot یا physiotherapy",
    )

    color = models.CharField(
        "رنگ نمایشی",
        max_length=7,
        default="#2563EB",
        validators=[hex_color_validator],
        help_text="برای نمایش نوبت‌های این بخش در تقویم",
    )

    default_duration_minutes = models.PositiveSmallIntegerField(
        "مدت پیش‌فرض هر جلسه",
        default=30,
        validators=[
            MinValueValidator(5),
            MaxValueValidator(480),
        ],
    )

    simultaneous_capacity = models.PositiveSmallIntegerField(
        "ظرفیت هم‌زمان",
        default=1,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(100),
        ],
        help_text="تعداد بیمارانی که هم‌زمان می‌توانند در این بخش نوبت داشته باشند.",
    )

    working_start_time = models.TimeField(
        "ساعت شروع فعالیت",
        default=time(8, 0),
    )

    working_end_time = models.TimeField(
        "ساعت پایان فعالیت",
        default=time(18, 0),
    )

    display_order = models.PositiveSmallIntegerField(
        "ترتیب نمایش",
        default=0,
    )

    is_bookable = models.BooleanField(
        "قابل رزرو",
        default=True,
        db_index=True,
    )

    is_active = models.BooleanField(
        "فعال",
        default=True,
        db_index=True,
    )

    created_at = models.DateTimeField(
        "زمان ایجاد",
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        "آخرین ویرایش",
        auto_now=True,
    )

    class Meta:
        verbose_name = "بخش یا خدمت"
        verbose_name_plural = "بخش‌ها و خدمات"
        ordering = (
            "display_order",
            "name",
        )
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    working_end_time__gt=models.F("working_start_time"),
                ),
                name="department_end_after_start",
            ),
        ]

    def __str__(self):
        return self.name