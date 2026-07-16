from __future__ import annotations

import time
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.module_loading import import_string

from outbox_relay.conf import get_setting
from outbox_relay.models import OutboxEvent, OutboxStatus
from outbox_relay.relay import OutboxRelay


class Command(BaseCommand):
    help = "Deliver pending transactional outbox events using the configured transport."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="process one batch and exit")
        parser.add_argument("--batch-size", type=int, default=None)
        parser.add_argument("--poll-interval", type=float, default=1.0)
        parser.add_argument("--purge-published-days", type=int, default=None)

    def handle(self, *args, **options):
        transport_cls = import_string(get_setting("DEFAULT_TRANSPORT"))
        relay = OutboxRelay(transport_cls(), batch_size=options["batch_size"])

        if options["purge_published_days"] is not None:
            cutoff = timezone.now() - timedelta(days=options["purge_published_days"])
            deleted, _ = OutboxEvent.objects.filter(
                status=OutboxStatus.PUBLISHED,
                published_at__lt=cutoff,
            ).delete()
            self.stdout.write(f"Purged {deleted} published event(s).")

        while True:
            stats = relay.process_batch()
            if stats.claimed:
                self.stdout.write(
                    f"claimed={stats.claimed} published={stats.published} "
                    f"retried={stats.retried} dead={stats.dead}"
                )
            if options["once"]:
                return
            if stats.claimed == 0:
                time.sleep(options["poll_interval"])
