from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import models


class AuditLog(models.Model):
    class Action(models.TextChoices):
        CREATE = "create", "ایجاد"
        UPDATE = "update", "ویرایش"
        DELETE = "delete", "حذف"
        ACTIVATE = "activate", "فعال‌سازی"
        DEACTIVATE = "deactivate", "غیرفعال‌سازی"
        LOGIN = "login", "ورود به سامانه"
        LOGOUT = "logout", "خروج از سامانه"
        OTHER = "other", "سایر"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="انجام‌دهنده",
        on_delete=models.SET_NULL,
        related_name="audit_logs",
        null=True,
        blank=True,
    )

    action = models.CharField(
        "نوع فعالیت",
        max_length=20,
        choices=Action.choices,
        db_index=True,
    )

    content_type = models.ForeignKey(
        ContentType,
        verbose_name="نوع اطلاعات",
        on_delete=models.SET_NULL,
        related_name="fakhr_audit_logs",
        null=True,
        blank=True,
    )

    object_id = models.CharField(
        "شناسه رکورد",
        max_length=64,
        blank=True,
        db_index=True,
    )

    object_repr = models.CharField(
        "عنوان رکورد",
        max_length=300,
        blank=True,
    )

    description = models.TextField(
        "شرح فعالیت",
        blank=True,
    )

    changes = models.JSONField(
        "تغییرات",
        default=dict,
        blank=True,
        help_text="مقدار قبلی و جدید فیلدهای تغییرکرده در این بخش ذخیره می‌شود.",
    )

    metadata = models.JSONField(
        "اطلاعات تکمیلی",
        default=dict,
        blank=True,
    )

    ip_address = models.GenericIPAddressField(
        "نشانی IP",
        null=True,
        blank=True,
    )

    user_agent = models.CharField(
        "مشخصات مرورگر و دستگاه",
        max_length=500,
        blank=True,
    )

    request_path = models.CharField(
        "مسیر درخواست",
        max_length=500,
        blank=True,
    )

    created_at = models.DateTimeField(
        "زمان فعالیت",
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        verbose_name = "گزارش فعالیت"
        verbose_name_plural = "گزارش فعالیت‌ها"

        ordering = (
            "-created_at",
        )

        indexes = [
            models.Index(
                fields=("actor", "created_at"),
                name="audit_actor_created_idx",
            ),
            models.Index(
                fields=("content_type", "object_id"),
                name="audit_object_idx",
            ),
            models.Index(
                fields=("action", "created_at"),
                name="audit_action_created_idx",
            ),
        ]

    def __str__(self):
        actor_name = str(self.actor) if self.actor else "سیستم"
        return (
            f"{actor_name} - "
            f"{self.get_action_display()} - "
            f"{self.object_repr or self.object_id}"
        )