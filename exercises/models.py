from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class ExerciseCategory(models.Model):
    name = models.CharField(
        "نام دسته‌بندی",
        max_length=100,
        unique=True,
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

    class Meta:
        verbose_name = "دسته‌بندی تمرین"
        verbose_name_plural = "دسته‌بندی‌های تمرین"
        ordering = (
            "display_order",
            "name",
        )

    def __str__(self):
        return self.name



class BodyRegion(models.Model):
    name = models.CharField(
        "نام اندام / ناحیه بدن",
        max_length=100,
        unique=True,
    )

    parent = models.ForeignKey(
        "self",
        verbose_name="ناحیه اصلی",
        on_delete=models.SET_NULL,
        related_name="children",
        null=True,
        blank=True,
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

    class Meta:
        verbose_name = "ناحیه بدن"
        verbose_name_plural = "نواحی بدن"
        ordering = (
            "display_order",
            "name",
        )

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} / {self.name}"
        return self.name


class ConditionTag(models.Model):
    name = models.CharField(
        "نام بیماری / شرایط بالینی",
        max_length=120,
        unique=True,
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

    class Meta:
        verbose_name = "برچسب بیماری"
        verbose_name_plural = "برچسب‌های بیماری"
        ordering = (
            "display_order",
            "name",
        )

    def __str__(self):
        return self.name


class Exercise(models.Model):
    title = models.CharField(
        "نام تمرین",
        max_length=200,
        db_index=True,
    )

    category = models.ForeignKey(
        ExerciseCategory,
        verbose_name="دسته‌بندی",
        on_delete=models.SET_NULL,
        related_name="exercises",
        null=True,
        blank=True,
    )

    body_regions = models.ManyToManyField(
        BodyRegion,
        verbose_name="اندام‌ها / نواحی بدن",
        related_name="exercises",
        blank=True,
        help_text="هر تمرین می‌تواند به یک یا چند اندام و ناحیه بدن مرتبط باشد.",
    )

    condition_tags = models.ManyToManyField(
        ConditionTag,
        verbose_name="بیماری‌ها / شرایط مرتبط",
        related_name="exercises",
        blank=True,
        help_text="یک تمرین می‌تواند برای چند بیماری یا شرایط بالینی استفاده شود.",
    )

    short_description = models.CharField(
        "توضیح کوتاه",
        max_length=300,
        blank=True,
        help_text="توضیح کوتاهی که روی کارت تمرین نمایش داده می‌شود.",
    )

    instructions = models.TextField(
        "آموزش کامل تمرین",
        blank=True,
    )

    safety_notes = models.TextField(
        "نکات ایمنی",
        blank=True,
    )

    contraindications = models.TextField(
        "موارد منع انجام تمرین",
        blank=True,
    )

    cover_image = models.FileField(
        "تصویر اصلی تمرین",
        upload_to="exercises/covers/%Y/%m/",
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="ایجادکننده",
        on_delete=models.SET_NULL,
        related_name="created_exercises",
        null=True,
        blank=True,
    )

    is_active = models.BooleanField(
        "فعال",
        default=True,
        db_index=True,
    )

    display_order = models.PositiveIntegerField(
        default=0,
        db_index=True,
        verbose_name="ترتیب نمایش",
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
        verbose_name = "تمرین"
        verbose_name_plural = "تمرین‌ها"
        ordering = (
            "title",
        )
        indexes = [
            models.Index(
                fields=("is_active", "title"),
                name="exercise_active_title_idx",
            ),
            models.Index(
                fields=("category", "is_active"),
                name="exercise_category_idx",
            ),
        ]

    def __str__(self):
        return self.title


class ExerciseMedia(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "تصویر"
        GIF = "gif", "تصویر متحرک GIF"
        VIDEO = "video", "ویدئو"
        FILE = "file", "فایل"

    exercise = models.ForeignKey(
        Exercise,
        verbose_name="تمرین",
        on_delete=models.CASCADE,
        related_name="media_items",
    )

    media_type = models.CharField(
        "نوع رسانه",
        max_length=10,
        choices=MediaType.choices,
    )

    title = models.CharField(
        "عنوان رسانه",
        max_length=200,
        blank=True,
    )

    caption = models.TextField(
        "توضیح رسانه",
        blank=True,
    )

    uploaded_file = models.FileField(
        "فایل آپلودشده",
        upload_to="exercises/media/%Y/%m/",
        blank=True,
    )

    external_url = models.URLField(
        "لینک خارجی",
        max_length=500,
        blank=True,
        help_text="برای نمونه، لینک ویدئوی آپارات.",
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

    class Meta:
        verbose_name = "رسانه تمرین"
        verbose_name_plural = "رسانه‌های تمرین"
        ordering = (
            "display_order",
            "id",
        )
        indexes = [
            models.Index(
                fields=("exercise", "is_active", "display_order"),
                name="exercise_media_order_idx",
            ),
        ]

    def clean(self):
        super().clean()

        has_file = bool(self.uploaded_file)
        has_url = bool(self.external_url)

        if not has_file and not has_url:
            raise ValidationError(
                "برای رسانه باید فایل یا لینک خارجی وارد شود."
            )

        if has_file and has_url:
            raise ValidationError(
                "فقط یکی از فایل یا لینک خارجی را وارد کنید."
            )

    def __str__(self):
        return self.title or self.get_media_type_display()