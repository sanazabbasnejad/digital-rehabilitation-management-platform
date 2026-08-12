from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

from apps.core.phone_numbers import normalize_iran_mobile_number


iran_mobile_validator = RegexValidator(
    regex=r"^09\d{9}$",
    message="شماره موبایل باید ۱۱ رقم و با 09 شروع شود.",
)


class SmsTemplate(models.Model):
    code = models.SlugField(
        "کد قالب",
        max_length=60,
        unique=True,
        help_text="یک کد انگلیسی ثابت مانند appointment_created",
    )

    title = models.CharField(
        "عنوان قالب",
        max_length=150,
    )

    body_template = models.TextField(
        "متن قالب پیامک",
        help_text=(
            "متغیرها را داخل آکولاد بنویسید؛ "
            "برای مثال: {patient_name} یا {appointment_time}"
        ),
    )

    description = models.TextField(
        "توضیحات",
        blank=True,
    )

    is_active = models.BooleanField(
        "فعال است",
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
        verbose_name = "قالب پیامک"
        verbose_name_plural = "قالب‌های پیامک"
        ordering = ("title",)

    def __str__(self):
        return self.title


class SmsMessage(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "در صف ارسال"
        SENDING = "sending", "در حال ارسال"
        SENT = "sent", "ارسال‌شده"
        FAILED = "failed", "ناموفق"
        CANCELLED = "cancelled", "لغوشده"

    recipient_mobile = models.CharField(
        "شماره گیرنده",
        max_length=11,
        validators=(iran_mobile_validator,),
        db_index=True,
    )

    template = models.ForeignKey(
        SmsTemplate,
        verbose_name="قالب پیامک",
        on_delete=models.SET_NULL,
        related_name="messages",
        null=True,
        blank=True,
    )

    body = models.TextField(
        "متن نهایی پیامک",
    )

    status = models.CharField(
        "وضعیت",
        max_length=20,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
    )

    content_type = models.ForeignKey(
        ContentType,
        verbose_name="نوع رکورد مرتبط",
        on_delete=models.SET_NULL,
        related_name="fakhr_sms_messages",
        null=True,
        blank=True,
    )

    object_id = models.CharField(
        "شناسه رکورد مرتبط",
        max_length=64,
        blank=True,
        db_index=True,
    )

    idempotency_key = models.CharField(
        "کلید یکتای عملیات",
        max_length=255,
        null=True,
        blank=True,
        unique=True,
        help_text=(
            "برای جلوگیری از ثبت چندباره یک پیامک مشابه "
            "استفاده می‌شود."
        ),
    )

    provider_message_id = models.CharField(
        "شناسه پیام در سرویس پیامک",
        max_length=150,
        blank=True,
        db_index=True,
    )

    provider_status = models.CharField(
        "وضعیت اعلام‌شده توسط سرویس پیامک",
        max_length=100,
        blank=True,
    )

    attempt_count = models.PositiveSmallIntegerField(
        "تعداد تلاش‌های ارسال",
        default=0,
    )

    max_attempts = models.PositiveSmallIntegerField(
        "حداکثر تعداد تلاش",
        default=3,
        validators=(MinValueValidator(1),),
    )

    scheduled_for = models.DateTimeField(
        "زمان برنامه‌ریزی‌شده برای ارسال",
        null=True,
        blank=True,
        db_index=True,
    )

    sent_at = models.DateTimeField(
        "زمان ارسال موفق",
        null=True,
        blank=True,
    )

    failed_at = models.DateTimeField(
        "زمان آخرین خطا",
        null=True,
        blank=True,
    )

    last_error = models.TextField(
        "آخرین خطا",
        blank=True,
    )

    provider_response = models.JSONField(
        "پاسخ سرویس پیامک",
        default=dict,
        blank=True,
    )

    metadata = models.JSONField(
        "اطلاعات تکمیلی",
        default=dict,
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="ایجادکننده",
        on_delete=models.SET_NULL,
        related_name="created_sms_messages",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        "زمان ایجاد",
        auto_now_add=True,
        db_index=True,
    )

    updated_at = models.DateTimeField(
        "آخرین ویرایش",
        auto_now=True,
    )

    class Meta:
        verbose_name = "پیامک"
        verbose_name_plural = "پیامک‌ها"

        ordering = ("-created_at",)

        indexes = [
            models.Index(
                fields=("status", "scheduled_for"),
                name="sms_status_schedule_idx",
            ),
            models.Index(
                fields=("recipient_mobile", "created_at"),
                name="sms_recipient_created_idx",
            ),
            models.Index(
                fields=("template", "status"),
                name="sms_template_status_idx",
            ),
            models.Index(
                fields=("content_type", "object_id"),
                name="sms_related_object_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_attempts__gte=1),
                name="sms_max_attempts_gte_1",
            ),
        ]

    def _normalize_recipient_mobile(self):
        self.recipient_mobile = normalize_iran_mobile_number(
            self.recipient_mobile
        )

    def clean_fields(self, exclude=None):
        self._normalize_recipient_mobile()
        super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        self._normalize_recipient_mobile()

    def save(self, *args, **kwargs):
        self._normalize_recipient_mobile()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.recipient_mobile} - "
            f"{self.get_status_display()}"
        )