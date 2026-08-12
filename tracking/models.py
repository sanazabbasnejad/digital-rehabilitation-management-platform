from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class ExerciseFeedback(models.Model):
    class CompletionStatus(models.TextChoices):
        COMPLETED = "completed", "کامل انجام دادم"
        PARTIAL = "partial", "بخشی از تمرین را انجام دادم"
        NOT_DONE = "not_done", "انجام ندادم"

    schedule = models.ForeignKey(
        "prescriptions.PrescriptionExerciseDay",
        verbose_name="برنامه روزانه تمرین",
        on_delete=models.PROTECT,
        related_name="feedbacks",
    )

    feedback_date = models.DateField(
        "تاریخ انجام تمرین",
        db_index=True,
    )

    completion_status = models.CharField(
        "وضعیت انجام تمرین",
        max_length=20,
        choices=CompletionStatus.choices,
        db_index=True,
    )

    pain_score = models.PositiveSmallIntegerField(
        "میزان درد",
        null=True,
        blank=True,
        help_text="عددی بین ۰ تا ۱۰؛ صفر یعنی بدون درد و ۱۰ یعنی بیشترین درد.",
    )

    fatigue_score = models.PositiveSmallIntegerField(
        "میزان خستگی",
        null=True,
        blank=True,
        help_text="عددی بین ۰ تا ۱۰؛ صفر یعنی بدون خستگی و ۱۰ یعنی بیشترین خستگی.",
    )

    patient_comment = models.CharField(
        "توضیح کوتاه بیمار",
        max_length=500,
        blank=True,
    )

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="ثبت‌کننده بازخورد",
        on_delete=models.SET_NULL,
        related_name="submitted_exercise_feedbacks",
        null=True,
        blank=True,
        help_text="ممکن است بیمار، پدر، مادر یا همراه او باشد.",
    )

    submitted_at = models.DateTimeField(
        "زمان ثبت بازخورد",
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        "آخرین ویرایش",
        auto_now=True,
    )

    class Meta:
        verbose_name = "بازخورد تمرین"
        verbose_name_plural = "بازخوردهای تمرین"

        ordering = (
            "-feedback_date",
            "-submitted_at",
        )

        constraints = [
            models.UniqueConstraint(
                fields=(
                    "schedule",
                    "feedback_date",
                ),
                name="unique_feedback_per_schedule_and_date",
            ),
            models.CheckConstraint(
                condition=Q(
                    completion_status__in=[
                        "completed",
                        "partial",
                        "not_done",
                    ]
                ),
                name="valid_exercise_completion_status",
            ),
            models.CheckConstraint(
                condition=(
                    Q(pain_score__isnull=True)
                    | Q(pain_score__gte=0, pain_score__lte=10)
                ),
                name="valid_exercise_feedback_pain_score",
            ),
            models.CheckConstraint(
                condition=(
                    Q(fatigue_score__isnull=True)
                    | Q(fatigue_score__gte=0, fatigue_score__lte=10)
                ),
                name="valid_exercise_feedback_fatigue_score",
            ),
        ]

        indexes = [
            models.Index(
                fields=(
                    "feedback_date",
                    "completion_status",
                ),
                name="feedback_date_status_idx",
            ),
            models.Index(
                fields=(
                    "schedule",
                    "feedback_date",
                ),
                name="feedback_schedule_date_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if self.pain_score is not None and not 0 <= self.pain_score <= 10:
            raise ValidationError(
                {
                    "pain_score": "میزان درد باید عددی بین ۰ تا ۱۰ باشد."
                }
            )

        if self.fatigue_score is not None and not 0 <= self.fatigue_score <= 10:
            raise ValidationError(
                {
                    "fatigue_score": "میزان خستگی باید عددی بین ۰ تا ۱۰ باشد."
                }
            )

        if not self.schedule_id or not self.feedback_date:
            return

        prescription = (
            self.schedule
            .prescription_exercise
            .prescription
        )

        if not (
            prescription.start_date
            <= self.feedback_date
            <= prescription.end_date
        ):
            raise ValidationError(
                {
                    "feedback_date": (
                        "تاریخ بازخورد باید داخل بازه زمانی نسخه درمانی باشد."
                    )
                }
            )

        # در Python دوشنبه عدد صفر است.
        # این تبدیل باعث می‌شود شنبه عدد صفر باشد.
        persian_weekday = (
            self.feedback_date.weekday() + 2
        ) % 7

        if persian_weekday != self.schedule.weekday:
            raise ValidationError(
                {
                    "feedback_date": (
                        "این تمرین برای روز انتخاب‌شده در برنامه هفتگی بیمار ثبت نشده است."
                    )
                }
            )

    @property
    def patient(self):
        return (
            self.schedule
            .prescription_exercise
            .prescription
            .patient
        )

    @property
    def exercise(self):
        return (
            self.schedule
            .prescription_exercise
            .exercise
        )

    def __str__(self):
        return (
            f"{self.patient} - "
            f"{self.exercise} - "
            f"{self.feedback_date}"
        )
