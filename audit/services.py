from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db import models

from .models import AuditLog


def _get_request_information(request) -> dict[str, Any]:
    if request is None:
        return {
            "ip_address": None,
            "user_agent": "",
            "request_path": "",
        }

    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")

    if forwarded_for:
        ip_address = forwarded_for.split(",")[0].strip()
    else:
        ip_address = request.META.get("REMOTE_ADDR")

    return {
        "ip_address": ip_address,
        "user_agent": request.META.get(
            "HTTP_USER_AGENT",
            "",
        )[:500],
        "request_path": request.path[:500],
    }


def log_activity(
    *,
    action: str,
    actor=None,
    obj: models.Model | None = None,
    object_repr: str = "",
    description: str = "",
    changes: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
    request=None,
) -> AuditLog:
    content_type = None
    object_id = ""

    if obj is not None:
        content_type = ContentType.objects.get_for_model(
            obj,
            for_concrete_model=False,
        )
        object_id = str(obj.pk or "")
        object_repr = object_repr or str(obj)

    return AuditLog.objects.create(
        actor=actor,
        action=action,
        content_type=content_type,
        object_id=object_id,
        object_repr=object_repr[:300],
        description=description,
        changes=changes or {},
        metadata=metadata or {},
        **_get_request_information(request),
    )