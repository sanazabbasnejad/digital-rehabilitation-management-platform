from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.utils.module_loading import import_string


@dataclass
class SmsDeliveryResult:
    success: bool
    provider_message_id: str = ""
    provider_status: str = ""
    raw_response: dict[str, Any] = field(default_factory=dict)
    error: str = ""


class BaseSmsBackend(ABC):
    @abstractmethod
    def send(
        self,
        *,
        recipient_mobile: str,
        body: str,
    ) -> SmsDeliveryResult:
        raise NotImplementedError


class ConsoleSmsBackend(BaseSmsBackend):
    """
    درگاه آزمایشی توسعه.

    پیامک واقعی ارسال نمی‌شود و فقط اطلاعات آن در ترمینال
    نمایش داده می‌شود.
    """

    def send(
        self,
        *,
        recipient_mobile: str,
        body: str,
    ) -> SmsDeliveryResult:
        provider_message_id = f"console-{uuid4()}"

        print(
            "\n"
            "========== SMS DEVELOPMENT BACKEND ==========\n"
            f"To: {recipient_mobile}\n"
            f"Body: {body}\n"
            f"Message ID: {provider_message_id}\n"
            "=============================================\n"
        )

        return SmsDeliveryResult(
            success=True,
            provider_message_id=provider_message_id,
            provider_status="development_simulated",
            raw_response={
                "backend": "console",
                "simulated": True,
            },
        )


def get_sms_backend() -> BaseSmsBackend:
    backend_path = getattr(
        settings,
        "SMS_BACKEND",
        "apps.notifications.backends.ConsoleSmsBackend",
    )

    backend_class = import_string(backend_path)
    backend = backend_class()

    if not isinstance(backend, BaseSmsBackend):
        raise TypeError(
            "درگاه پیامک باید از BaseSmsBackend ارث‌بری کند."
        )

    return backend