from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db.models import F, Q
from django.utils import timezone

from apps.notifications.models import SmsMessage
from apps.notifications.services import send_sms_message


class Command(BaseCommand):
    help = "پیامک‌های آماده ارسال را از صف پردازش می‌کند."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=50,
            help="حداکثر تعداد پیامک‌هایی که در هر اجرا پردازش می‌شوند.",
        )

    def handle(self, *args, **options):
        limit = options["limit"]

        if limit < 1:
            self.stderr.write(
                self.style.ERROR(
                    "مقدار limit باید حداقل 1 باشد."
                )
            )
            return

        now = timezone.now()

        pending_message_ids = list(
            SmsMessage.objects.filter(
                status__in=(
                    SmsMessage.Status.QUEUED,
                    SmsMessage.Status.FAILED,
                ),
                attempt_count__lt=F("max_attempts"),
            )
            .filter(
                Q(scheduled_for__isnull=True)
                | Q(scheduled_for__lte=now)
            )
            .order_by(
                "scheduled_for",
                "created_at",
            )
            .values_list("id", flat=True)[:limit]
        )

        if not pending_message_ids:
            self.stdout.write(
                self.style.WARNING(
                    "پیامک آماده‌ای برای ارسال وجود ندارد."
                )
            )
            return

        sent_count = 0
        failed_count = 0
        skipped_count = 0

        for message_id in pending_message_ids:
            try:
                sms_message = send_sms_message(
                    sms_message_id=message_id,
                )

                if sms_message.status == SmsMessage.Status.SENT:
                    sent_count += 1

                    self.stdout.write(
                        self.style.SUCCESS(
                            f"پیامک {message_id} با موفقیت ارسال شد."
                        )
                    )
                else:
                    failed_count += 1

                    self.stderr.write(
                        self.style.ERROR(
                            f"ارسال پیامک {message_id} ناموفق بود."
                        )
                    )

            except ValidationError as error:
                skipped_count += 1

                self.stderr.write(
                    self.style.WARNING(
                        f"پیامک {message_id} پردازش نشد: {error}"
                    )
                )

            except Exception as error:
                failed_count += 1

                self.stderr.write(
                    self.style.ERROR(
                        f"خطای پیش‌بینی‌نشده برای پیامک "
                        f"{message_id}: {error}"
                    )
                )

        self.stdout.write(
            "\n"
            f"ارسال موفق: {sent_count}\n"
            f"ارسال ناموفق: {failed_count}\n"
            f"پردازش‌نشده: {skipped_count}"
        )