from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class Appointment(models.Model):
    class Status(models.TextChoices):
        RESERVED = "reserved", "رزروشده"
        CONFIRMED = "confirmed", "تأییدشده"
        ARRIVED = "arrived", "بیمار مراجعه کرده"
        IN_PROGRESS = "in_progress", "در حال درمان"
        COMPLETED = "completed", "انجام‌شده"
        CANCELLED = "cancelled", "لغوشده"
        NO_SHOW = "no_show", "عدم مراجعه"

    patient = models.ForeignKey(
        "patients.Patient",
        verbose_name="بیمار",
        on_delete=models.PROTECT,
        related_name="appointments",
    )

    department = models.ForeignKey(
        "departments.Department",
        verbose_name="بخش یا خدمت",
        on_delete=models.PROTECT,
        related_name="appointments",
    )

    practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="پزشک یا درمانگر",
        on_delete=models.SET_NULL,
        related_name="assigned_appointments",
        null=True,
        blank=True,
    )

    start_at = models.DateTimeField(
        "زمان شروع",
        db_index=True,
    )

    end_at = models.DateTimeField(
        "زمان پایان",
        db_index=True,
    )

    status = models.CharField(
        "وضعیت نوبت",
        max_length=20,
        choices=Status.choices,
        default=Status.RESERVED,
        db_index=True,
    )

    session_number = models.PositiveIntegerField(
        "شماره جلسه",
        null=True,
        blank=True,
    )

    notes = models.TextField(
        "توضیحات",
        blank=True,
    )

    cancellation_reason = models.TextField(
        "دلیل لغو",
        blank=True,
    )

    conflict_override = models.BooleanField(
        "ثبت با وجود تداخل",
        default=False,
        help_text=(
            "در صورت تأیید مسئول برای ثبت نوبت متداخل "
            "استفاده می‌شود."
        ),
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="ثبت‌کننده نوبت",
        on_delete=models.SET_NULL,
        related_name="created_appointments",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        "زمان ثبت",
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        "آخرین ویرایش",
        auto_now=True,
    )

    class Meta:
        verbose_name = "نوبت"
        verbose_name_plural = "نوبت‌ها"
        ordering = ("start_at",)

        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")),
                name="appointment_end_after_start",
            ),
        ]

        indexes = [
            models.Index(
                fields=("department", "start_at"),
                name="appt_dept_start_idx",
            ),
            models.Index(
                fields=("patient", "start_at"),
                name="appt_patient_start_idx",
            ),
            models.Index(
                fields=("practitioner", "start_at"),
                name="appt_pract_start_idx",
            ),
            models.Index(
                fields=("status", "start_at"),
                name="appt_status_start_idx",
            ),
        ]

    def clean(self):
        super().clean()

        if not self.start_at or not self.end_at:
            return

        if self.end_at <= self.start_at:
            raise ValidationError(
                {
                    "end_at": (
                        "زمان پایان باید بعد از زمان شروع باشد."
                    )
                }
            )

        if self.conflict_override:
            return

        active_statuses = [
            self.Status.RESERVED,
            self.Status.CONFIRMED,
            self.Status.ARRIVED,
            self.Status.IN_PROGRESS,
        ]

        overlapping_appointments = (
            Appointment.objects
            .filter(
                start_at__lt=self.end_at,
                end_at__gt=self.start_at,
                status__in=active_statuses,
            )
            .exclude(pk=self.pk)
        )

        if self.patient_id:
            patient_conflict = (
                overlapping_appointments
                .filter(patient_id=self.patient_id)
                .select_related("department")
                .first()
            )

            if patient_conflict:
                raise ValidationError(
                    {
                        "start_at": (
                            "این بیمار در بازه زمانی انتخاب‌شده "
                            "یک نوبت دیگر در بخش "
                            f"«{patient_conflict.department}» دارد."
                        )
                    }
                )

        if self.practitioner_id:
            practitioner_conflict = (
                overlapping_appointments
                .filter(practitioner_id=self.practitioner_id)
                .select_related("patient")
                .first()
            )

            if practitioner_conflict:
                raise ValidationError(
                    {
                        "practitioner": (
                            "این درمانگر در بازه زمانی انتخاب‌شده "
                            "برای بیمار "
                            f"«{practitioner_conflict.patient}» "
                            "نوبت دیگری دارد."
                        )
                    }
                )

        if self.department_id:
            department_conflicts_count = (
                overlapping_appointments
                .filter(department_id=self.department_id)
                .count()
            )

            if (
                department_conflicts_count
                >= self.department.simultaneous_capacity
            ):
                raise ValidationError(
                    {
                        "department": (
                            "ظرفیت هم‌زمان این بخش در بازه "
                            "انتخاب‌شده تکمیل است. برای ثبت "
                            "اجباری، گزینه «ثبت با وجود تداخل» "
                            "را فعال کنید."
                        )
                    }
                )

    def __str__(self):
        return (
            f"{self.patient} - "
            f"{self.department} - "
            f"{self.start_at:%Y-%m-%d %H:%M}"
        )


class AppointmentRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        APPROVED = "approved", "تأییدشده"
        REJECTED = "rejected", "ردشده"
        CANCELLED = "cancelled", "لغوشده توسط بیمار"

    patient = models.ForeignKey(
        "patients.Patient",
        verbose_name="بیمار",
        on_delete=models.PROTECT,
        related_name="appointment_requests",
    )

    department = models.ForeignKey(
        "departments.Department",
        verbose_name="بخش یا خدمت درخواستی",
        on_delete=models.PROTECT,
        related_name="appointment_requests",
    )

    preferred_practitioner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="پزشک یا درمانگر ترجیحی",
        on_delete=models.SET_NULL,
        related_name="preferred_appointment_requests",
        null=True,
        blank=True,
    )

    preferred_date = models.DateField(
        "تاریخ ترجیحی",
        db_index=True,
    )

    preferred_time_start = models.TimeField(
        "شروع بازه زمانی ترجیحی",
        null=True,
        blank=True,
        help_text=(
            "در صورت خالی‌بودن، بیمار محدودیت زمانی مشخصی ندارد."
        ),
    )

    preferred_time_end = models.TimeField(
        "پایان بازه زمانی ترجیحی",
        null=True,
        blank=True,
    )

    patient_notes = models.TextField(
        "توضیحات بیمار",
        blank=True,
    )

    status = models.CharField(
        "وضعیت درخواست",
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="ثبت‌کننده درخواست",
        on_delete=models.SET_NULL,
        related_name="submitted_appointment_requests",
        null=True,
        blank=True,
        help_text=(
            "حساب بیمار، همراه بیمار یا کاربری که درخواست را ثبت کرده است."
        ),
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="بررسی‌کننده درخواست",
        on_delete=models.SET_NULL,
        related_name="reviewed_appointment_requests",
        null=True,
        blank=True,
    )

    reviewed_at = models.DateTimeField(
        "زمان بررسی",
        null=True,
        blank=True,
    )

    review_notes = models.TextField(
        "توضیحات بررسی",
        blank=True,
        help_text=(
            "علت رد درخواست یا توضیحات منشی در این بخش ثبت می‌شود."
        ),
    )

    linked_appointment = models.OneToOneField(
        Appointment,
        verbose_name="نوبت ایجادشده",
        on_delete=models.SET_NULL,
        related_name="source_request",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        "زمان ثبت درخواست",
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        "آخرین ویرایش",
        auto_now=True,
    )

    class Meta:
        verbose_name = "درخواست نوبت"
        verbose_name_plural = "درخواست‌های نوبت"
        ordering = ("-created_at",)

        indexes = [
            models.Index(
                fields=("status", "preferred_date"),
                name="appt_req_status_date_idx",
            ),
            models.Index(
                fields=("patient", "status"),
                name="appt_req_patient_status_idx",
            ),
            models.Index(
                fields=("department", "preferred_date"),
                name="appt_req_dept_date_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        preferred_time_start__isnull=True,
                        preferred_time_end__isnull=True,
                    )
                    |
                    Q(
                        preferred_time_start__isnull=False,
                        preferred_time_end__isnull=False,
                        preferred_time_end__gt=F(
                            "preferred_time_start"
                        ),
                    )
                ),
                name="appt_req_time_window_valid",
            ),
            models.UniqueConstraint(
                fields=(
                    "patient",
                    "department",
                    "preferred_date",
                ),
                condition=Q(status="pending"),
                name="uniq_pending_appt_req_day",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="approved",
                        linked_appointment__isnull=False,
                    )
                    |
                    (
                        ~Q(status="approved")
                        & Q(linked_appointment__isnull=True)
                    )
                ),
                name="appt_req_approval_link_valid",
            ),
        ]

    def clean(self):
        super().clean()

        start_is_set = self.preferred_time_start is not None
        end_is_set = self.preferred_time_end is not None

        if start_is_set != end_is_set:
            raise ValidationError(
                {
                    "preferred_time_start": (
                        "برای تعیین بازه زمانی، ساعت شروع و پایان "
                        "باید هر دو ثبت شوند."
                    ),
                    "preferred_time_end": (
                        "برای تعیین بازه زمانی، ساعت شروع و پایان "
                        "باید هر دو ثبت شوند."
                    ),
                }
            )

        if (
            self.preferred_time_start
            and self.preferred_time_end
            and self.preferred_time_end
            <= self.preferred_time_start
        ):
            raise ValidationError(
                {
                    "preferred_time_end": (
                        "پایان بازه زمانی باید بعد از شروع آن باشد."
                    )
                }
            )

        if (
            self.status == self.Status.REJECTED
            and not self.review_notes.strip()
        ):
            raise ValidationError(
                {
                    "review_notes": (
                        "برای رد درخواست، ثبت دلیل رد الزامی است."
                    )
                }
            )

        if (
            self.status == self.Status.APPROVED
            and not self.linked_appointment_id
        ):
            raise ValidationError(
                {
                    "linked_appointment": (
                        "درخواست تأییدشده باید به یک نوبت واقعی "
                        "متصل باشد."
                    )
                }
            )

        if (
            self.status != self.Status.APPROVED
            and self.linked_appointment_id
        ):
            raise ValidationError(
                {
                    "linked_appointment": (
                        "فقط درخواست تأییدشده می‌تواند به نوبت واقعی "
                        "متصل باشد."
                    )
                }
            )

        if self.linked_appointment_id:
            linked_appointment = self.linked_appointment

            if (
                self.patient_id
                and linked_appointment.patient_id
                != self.patient_id
            ):
                raise ValidationError(
                    {
                        "linked_appointment": (
                            "نوبت انتخاب‌شده متعلق به این بیمار نیست."
                        )
                    }
                )

            if (
                self.department_id
                and linked_appointment.department_id
                != self.department_id
            ):
                raise ValidationError(
                    {
                        "linked_appointment": (
                            "بخش نوبت ایجادشده با بخش درخواست "
                            "مطابقت ندارد."
                        )
                    }
                )

    def __str__(self):
        return (
            f"{self.patient} - "
            f"{self.department} - "
            f"{self.preferred_date:%Y-%m-%d}"
        )