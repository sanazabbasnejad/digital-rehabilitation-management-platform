from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.appointments.notifications import (
    queue_appointment_reminder_if_needed,
)


class Command(BaseCommand):
    help = "برای نوبت‌های نزدیک، پیامک یادآوری را در صف قرار می‌دهد."

    def add_arguments(self, parser):
        parser.add_argument(
            "--hours-ahead",
            type=int,
            default=24,
            help="یادآوری برای چند ساعت آینده بررسی شود.",
        )

        parser.add_argument(
            "--window-minutes",
            type=int,
            default=60,
            help="عرض بازه بررسی بر حسب دقیقه.",
        )

        parser.add_argument(
            "--limit",
            type=int,
            default=500,
            help="حداکثر تعداد نوبت‌های بررسی‌شده در هر اجرا.",
        )

    def handle(self, *args, **options):
        hours_ahead = options["hours_ahead"]
        window_minutes = options["window_minutes"]
        limit = options["limit"]

        if hours_ahead < 0:
            self.stderr.write(
                self.style.ERROR(
                    "مقدار hours-ahead نمی‌تواند منفی باشد."
                )
            )
            return

        if window_minutes < 1:
            self.stderr.write(
                self.style.ERROR(
                    "مقدار window-minutes باید حداقل 1 باشد."
                )
            )
            return

        if limit < 1:
            self.stderr.write(
                self.style.ERROR(
                    "مقدار limit باید حداقل 1 باشد."
                )
            )
            return

        now = timezone.now()

        window_start = now + timedelta(
            hours=hours_ahead,
        )

        window_end = window_start + timedelta(
            minutes=window_minutes,
        )

        appointment_ids = list(
            Appointment.objects.filter(
                status__in=(
                    Appointment.Status.RESERVED,
                    Appointment.Status.CONFIRMED,
                ),
                start_at__gte=window_start,
                start_at__lt=window_end,
            )
            .order_by("start_at")
            .values_list("id", flat=True)[:limit]
        )

        if not appointment_ids:
            self.stdout.write(
                self.style.WARNING(
                    "نوبتی برای ثبت یادآوری در این بازه پیدا نشد."
                )
            )
            return

        queued_count = 0
        skipped_count = 0
        failed_count = 0

        for appointment_id in appointment_ids:
            try:
                appointment = Appointment(
                    pk=appointment_id,
                )

                sms_message = (
                    queue_appointment_reminder_if_needed(
                        appointment=appointment,
                    )
                )

                if sms_message is None:
                    skipped_count += 1
                else:
                    queued_count += 1

                    self.stdout.write(
                        self.style.SUCCESS(
                            f"یادآوری نوبت {appointment_id} "
                            "در صف قرار گرفت."
                        )
                    )

            except Exception as error:
                failed_count += 1

                self.stderr.write(
                    self.style.ERROR(
                        f"خطا در پردازش نوبت "
                        f"{appointment_id}: {error}"
                    )
                )

        self.stdout.write(
            "\n"
            f"ثبت‌شده در صف: {queued_count}\n"
            f"تکراری یا غیرمجاز: {skipped_count}\n"
            f"خطادار: {failed_count}"
        )