from string import Formatter
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from apps.core.phone_numbers import normalize_iran_mobile_number

from .backends import SmsDeliveryResult, get_sms_backend
from .models import SmsMessage, SmsTemplate


def render_sms_template(
    template_text: str,
    context: dict[str, Any],
) -> str:
    required_fields = {
        field_name
        for _, field_name, _, _ in Formatter().parse(template_text)
        if field_name
    }

    missing_fields = sorted(
        field_name
        for field_name in required_fields
        if field_name not in context
    )

    if missing_fields:
        raise ValidationError(
            "مقادیر این متغیرهای قالب ارسال نشده‌اند: "
            + "، ".join(missing_fields)
        )

    try:
        return template_text.format_map(context).strip()

    except (KeyError, ValueError, AttributeError) as error:
        raise ValidationError(
            "ساختار قالب پیامک یا مقادیر ارسالی معتبر نیست."
        ) from error


def _has_same_sms_payload(
    sms_message: SmsMessage,
    *,
    recipient_mobile: str,
    body: str,
    template: SmsTemplate | None,
    content_type: ContentType | None,
    object_id: str,
    scheduled_for,
) -> bool:
    return (
        sms_message.recipient_mobile == recipient_mobile
        and sms_message.body == body
        and sms_message.template_id
        == (template.pk if template is not None else None)
        and sms_message.content_type_id
        == (
            content_type.pk
            if content_type is not None
            else None
        )
        and sms_message.object_id == object_id
        and sms_message.scheduled_for == scheduled_for
    )


@transaction.atomic
def queue_sms(
    *,
    recipient_mobile: str,
    body: str,
    template: SmsTemplate | None = None,
    created_by=None,
    obj: models.Model | None = None,
    scheduled_for=None,
    metadata: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> SmsMessage:
    content_type = None
    object_id = ""

    if obj is not None:
        if obj.pk is None:
            raise ValidationError(
                "رکورد مرتبط باید قبل از ثبت پیامک ذخیره شده باشد."
            )

        content_type = ContentType.objects.get_for_model(
            obj,
            for_concrete_model=False,
        )

        object_id = str(obj.pk)

    cleaned_recipient_mobile = normalize_iran_mobile_number(
        recipient_mobile
    )

    cleaned_body = body.strip()

    if not cleaned_body:
        raise ValidationError(
            "متن پیامک نمی‌تواند خالی باشد."
        )

    cleaned_idempotency_key = (
        idempotency_key.strip()
        if idempotency_key
        else None
    )

    if (
        cleaned_idempotency_key
        and len(cleaned_idempotency_key) > 255
    ):
        raise ValidationError(
            "کلید یکتای پیامک نمی‌تواند بیشتر از ۲۵۵ نویسه باشد."
        )

    sms_values = {
        "recipient_mobile": cleaned_recipient_mobile,
        "template": template,
        "body": cleaned_body,
        "status": SmsMessage.Status.QUEUED,
        "content_type": content_type,
        "object_id": object_id,
        "scheduled_for": scheduled_for,
        "metadata": metadata or {},
        "created_by": created_by,
    }

    if not cleaned_idempotency_key:
        sms_message = SmsMessage(
            **sms_values,
        )

        sms_message.full_clean()
        sms_message.save()

        return sms_message

    existing_message = (
        SmsMessage.objects
        .filter(
            idempotency_key=cleaned_idempotency_key,
        )
        .first()
    )

    if existing_message is not None:
        same_payload = _has_same_sms_payload(
            existing_message,
            recipient_mobile=cleaned_recipient_mobile,
            body=cleaned_body,
            template=template,
            content_type=content_type,
            object_id=object_id,
            scheduled_for=scheduled_for,
        )

        if not same_payload:
            raise ValidationError(
                "این کلید یکتا قبلاً برای پیامک دیگری استفاده شده است."
            )

        return existing_message

    candidate_message = SmsMessage(
        idempotency_key=cleaned_idempotency_key,
        **sms_values,
    )

    candidate_message.full_clean(
        validate_unique=False,
    )

    sms_message, created = SmsMessage.objects.get_or_create(
        idempotency_key=cleaned_idempotency_key,
        defaults=sms_values,
    )

    if not created:
        same_payload = _has_same_sms_payload(
            sms_message,
            recipient_mobile=cleaned_recipient_mobile,
            body=cleaned_body,
            template=template,
            content_type=content_type,
            object_id=object_id,
            scheduled_for=scheduled_for,
        )

        if not same_payload:
            raise ValidationError(
                "این کلید یکتا قبلاً برای پیامک دیگری استفاده شده است."
            )

    return sms_message


def queue_sms_from_template(
    *,
    template_code: str,
    recipient_mobile: str,
    context: dict[str, Any],
    created_by=None,
    obj: models.Model | None = None,
    scheduled_for=None,
    metadata: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> SmsMessage:
    try:
        sms_template = SmsTemplate.objects.get(
            code=template_code,
            is_active=True,
        )

    except SmsTemplate.DoesNotExist as error:
        raise ValidationError(
            "قالب پیامک فعال با این کد پیدا نشد."
        ) from error

    rendered_body = render_sms_template(
        sms_template.body_template,
        context,
    )

    return queue_sms(
        recipient_mobile=recipient_mobile,
        body=rendered_body,
        template=sms_template,
        created_by=created_by,
        obj=obj,
        scheduled_for=scheduled_for,
        metadata=metadata,
        idempotency_key=idempotency_key,
    )


def send_sms_message(
    *,
    sms_message_id: int,
) -> SmsMessage:
    now = timezone.now()

    with transaction.atomic():
        sms_message = (
            SmsMessage.objects
            .select_for_update()
            .get(pk=sms_message_id)
        )

        if sms_message.status == SmsMessage.Status.SENT:
            return sms_message

        if sms_message.status == SmsMessage.Status.CANCELLED:
            raise ValidationError(
                "پیامک لغوشده قابل ارسال نیست."
            )

        if sms_message.status == SmsMessage.Status.SENDING:
            raise ValidationError(
                "این پیامک هم‌اکنون در حال ارسال است."
            )

        if (
            sms_message.scheduled_for
            and sms_message.scheduled_for > now
        ):
            raise ValidationError(
                "زمان برنامه‌ریزی‌شده ارسال این پیامک هنوز نرسیده است."
            )

        if sms_message.attempt_count >= sms_message.max_attempts:
            raise ValidationError(
                "تعداد تلاش‌های مجاز برای ارسال این پیامک تمام شده است."
            )

        sms_message.status = SmsMessage.Status.SENDING
        sms_message.attempt_count += 1
        sms_message.last_error = ""

        sms_message.save(
            update_fields=(
                "status",
                "attempt_count",
                "last_error",
                "updated_at",
            )
        )

    backend = get_sms_backend()

    try:
        delivery_result = backend.send(
            recipient_mobile=sms_message.recipient_mobile,
            body=sms_message.body,
        )

    except Exception as error:
        delivery_result = SmsDeliveryResult(
            success=False,
            provider_status="backend_exception",
            error=str(error),
        )

    completed_at = timezone.now()

    with transaction.atomic():
        sms_message = (
            SmsMessage.objects
            .select_for_update()
            .get(pk=sms_message_id)
        )

        sms_message.provider_message_id = (
            delivery_result.provider_message_id
        )

        sms_message.provider_status = (
            delivery_result.provider_status
        )

        sms_message.provider_response = (
            delivery_result.raw_response or {}
        )

        if delivery_result.success:
            sms_message.status = SmsMessage.Status.SENT
            sms_message.sent_at = completed_at
            sms_message.failed_at = None
            sms_message.last_error = ""

        else:
            sms_message.status = SmsMessage.Status.FAILED
            sms_message.failed_at = completed_at
            sms_message.last_error = (
                delivery_result.error
                or "ارسال پیامک با خطای نامشخص مواجه شد."
            )

        sms_message.save(
            update_fields=(
                "status",
                "provider_message_id",
                "provider_status",
                "provider_response",
                "sent_at",
                "failed_at",
                "last_error",
                "updated_at",
            )
        )

    return sms_message