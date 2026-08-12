from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
)
from django.dispatch import receiver

from .models import AuditLog
from .services import log_activity


@receiver(user_logged_in)
def record_user_login(sender, request, user, **kwargs):
    log_activity(
        actor=user,
        action=AuditLog.Action.LOGIN,
        obj=user,
        description="ورود موفق کاربر به سامانه",
        request=request,
    )


@receiver(user_logged_out)
def record_user_logout(sender, request, user, **kwargs):
    log_activity(
        actor=user,
        action=AuditLog.Action.LOGOUT,
        obj=user if user and user.pk else None,
        object_repr=str(user) if user else "",
        description="خروج کاربر از سامانه",
        request=request,
    )