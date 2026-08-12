from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class Prescription(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        ACTIVE = "active", "فعال"
        COMPLETED = "completed", "پایان‌یافته"
        CANCELLED = "cancelled", "لغوشده"

    patient = models.ForeignKey(
        "patients.Patient",
        verbose_name="بیمار",
        on_delete=models.PROTECT,
        related_name="prescriptions",
    )

    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="پزشک یا درمانگر تجویزکننده",
        on_delete=models.SET_NULL,
        related_name="issued_prescriptions",
        null=True,
        blank=True,
    )

    source_appointment = models.ForeignKey(
        "appointments.Appointment",
        verbose_name="جلسه مرتبط",
        on_delete=models.SET_NULL,
        related_name="prescriptions",
        null=True,
        blank=True,
    )

    replaces = models.ForeignKey(
        "self",
        verbose_name="نسخه قبلی",
        on_delete=models.SET_NULL,
        related_name="replacement_prescriptions",
        null=True,
        blank=True,
        help_text="نسخه‌ای که این نسخه جایگزین آن شده است.",
    )

    start_date = models.DateField(
        "تاریخ شروع",
        db_index=True,
    )

    end_date = models.DateField(
        "تاریخ پایان",
        db_index=True,
    )

    session_number = models.PositiveIntegerField(
        "شماره جلسه",
        null=True,
        blank=True,
    )

    status = models.CharField(
        "وضعیت نسخه",
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    general_notes = models.TextField(
        "توضیحات عمومی نسخه",
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="ثبت‌کننده",
        on_delete=models.SET_NULL,
        related_name="created_prescriptions",
        null=True,
        blank=True,
    )

    activated_at = models.DateTimeField(
        "زمان فعال‌سازی",
        null=True,
        blank=True,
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
        verbose_name = "نسخه درمانی"
        verbose_name_plural = "نسخه‌های درمانی"

        ordering = (
            "-start_date",
            "-created_at",
        )

        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="prescription_end_on_or_after_start",
            ),
            models.UniqueConstraint(
                fields=("patient",),
                condition=Q(status="active"),
                name="unique_active_prescription_per_patient",
            ),
        ]

        indexes = [
            models.Index(
                fields=("patient", "status"),
                name="presc_patient_status_idx",
            ),
            models.Index(
                fields=("practitioner", "start_date"),
                name="presc_pract_start_idx",
            ),
            models.Index(
                fields=("status", "start_date", "end_date"),
                name="presc_status_dates_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.start_date
            and self.end_date
            and self.end_date < self.start_date
        ):
            raise ValidationError(
                {
                    "end_date": (
                        "تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد."
                    )
                }
            )

        if self.replaces_id and self.replaces_id == self.pk:
            raise ValidationError(
                {
                    "replaces": (
                        "یک نسخه نمی‌تواند جایگزین خودش باشد."
                    )
                }
            )

        if (
            self.replaces_id
            and self.patient_id
            and self.replaces.patient_id != self.patient_id
        ):
            raise ValidationError(
                {
                    "replaces": (
                        "نسخه قبلی باید متعلق به همین بیمار باشد."
                    )
                }
            )

    def __str__(self):
        return (
            f"نسخه {self.patient} "
            f"از {self.start_date} تا {self.end_date}"
        )


class PrescriptionExercise(models.Model):
    prescription = models.ForeignKey(
        Prescription,
        verbose_name="نسخه",
        on_delete=models.CASCADE,
        related_name="prescribed_exercises",
    )

    exercise = models.ForeignKey(
        "exercises.Exercise",
        verbose_name="تمرین",
        on_delete=models.PROTECT,
        related_name="prescription_items",
    )

    patient_instructions = models.TextField(
        "دستور اختصاصی برای بیمار",
        blank=True,
        help_text="این متن در صفحه تمرین برای بیمار نمایش داده می‌شود.",
    )

    internal_notes = models.TextField(
        "یادداشت داخلی درمانگر",
        blank=True,
        help_text="این بخش برای بیمار نمایش داده نمی‌شود.",
    )

    display_order = models.PositiveSmallIntegerField(
        "ترتیب نمایش",
        default=0,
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
        verbose_name = "تمرین نسخه"
        verbose_name_plural = "تمرین‌های نسخه"

        ordering = (
            "display_order",
            "id",
        )

        constraints = [
            models.UniqueConstraint(
                fields=("prescription", "exercise"),
                name="unique_exercise_per_prescription",
            ),
        ]

        indexes = [
            models.Index(
                fields=(
                    "prescription",
                    "is_active",
                    "display_order",
                ),
                name="presc_exercise_order_idx",
            ),
        ]

    def __str__(self):
        return f"{self.prescription.patient} - {self.exercise}"


class PrescriptionExerciseDay(models.Model):
    class Weekday(models.IntegerChoices):
        SATURDAY = 0, "شنبه"
        SUNDAY = 1, "یکشنبه"
        MONDAY = 2, "دوشنبه"
        TUESDAY = 3, "سه‌شنبه"
        WEDNESDAY = 4, "چهارشنبه"
        THURSDAY = 5, "پنج‌شنبه"
        FRIDAY = 6, "جمعه"

    class TimePeriod(models.TextChoices):
        FREE = "free", "آزاد"
        MORNING = "morning", "صبح"
        NOON = "noon", "ظهر"
        EVENING = "evening", "عصر"
        NIGHT = "night", "شب"

    prescription_exercise = models.ForeignKey(
        PrescriptionExercise,
        verbose_name="تمرین نسخه",
        on_delete=models.CASCADE,
        related_name="weekly_schedules",
    )

    weekday = models.PositiveSmallIntegerField(
        "روز هفته",
        choices=Weekday.choices,
        db_index=True,
    )

    priority = models.PositiveSmallIntegerField(
        "اولویت نمایش",
        default=1,
        db_index=True,
        help_text="عدد کمتر زودتر به بیمار نمایش داده می‌شود.",
    )

    time_period = models.CharField(
        "زمان کلی انجام",
        max_length=20,
        choices=TimePeriod.choices,
        default=TimePeriod.FREE,
        db_index=True,
    )

    sets = models.PositiveSmallIntegerField(
        "تعداد ست",
        null=True,
        blank=True,
    )

    repetitions = models.PositiveSmallIntegerField(
        "تعداد تکرار در هر ست",
        null=True,
        blank=True,
    )

    duration_seconds = models.PositiveIntegerField(
        "مدت انجام به ثانیه",
        null=True,
        blank=True,
    )

    times_per_day = models.PositiveSmallIntegerField(
        "تعداد دفعات در روز",
        default=1,
    )

    preferred_time = models.TimeField(
        "ساعت پیشنهادی انجام",
        null=True,
        blank=True,
    )

    timing_instruction = models.CharField(
        "توضیح زمان انجام",
        max_length=200,
        blank=True,
        help_text="مثلاً صبح و عصر یا بعد از صبحانه.",
    )

    daily_notes = models.TextField(
        "توضیحات اختصاصی این روز",
        blank=True,
    )

    is_active = models.BooleanField(
        "فعال",
        default=True,
        db_index=True,
    )

    class Meta:
        verbose_name = "برنامه روزانه تمرین"
        verbose_name_plural = "برنامه روزانه تمرین‌ها"

        ordering = (
            "weekday",
            "priority",
            "id",
        )

        constraints = []

        indexes = [
            models.Index(
                fields=(
                    "weekday",
                    "is_active",
                ),
                name="presc_day_active_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.prescription_exercise.exercise} - "
            f"{self.get_weekday_display()}"
        )