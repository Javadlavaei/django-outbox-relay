from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone

from outbox_relay.conf import get_setting
from outbox_relay.models import OutboxEvent, OutboxStatus
from outbox_relay.transports import BaseTransport


@dataclass(frozen=True)
class RelayBatchStats:
    claimed: int = 0
    published: int = 0
    retried: int = 0
    dead: int = 0


def compute_backoff(
    attempt: int,
    *,
    base_seconds: float = 2.0,
    cap_seconds: float = 300.0,
    jitter: bool = True,
) -> float:
    raw = min(cap_seconds, base_seconds * (2 ** max(0, attempt - 1)))
    if not jitter:
        return raw
    return random.uniform(raw * 0.5, raw)


class OutboxRelay:
    def __init__(
        self,
        transport: BaseTransport,
        *,
        batch_size: int | None = None,
        base_backoff_seconds: float | None = None,
        max_backoff_seconds: float | None = None,
        jitter: bool = True,
    ) -> None:
        self.transport = transport
        self.batch_size = batch_size if batch_size is not None else int(get_setting("BATCH_SIZE"))
        self.base_backoff_seconds = (
            base_backoff_seconds
            if base_backoff_seconds is not None
            else float(get_setting("BASE_BACKOFF_SECONDS"))
        )
        self.max_backoff_seconds = (
            max_backoff_seconds
            if max_backoff_seconds is not None
            else float(get_setting("MAX_BACKOFF_SECONDS"))
        )
        self.jitter = jitter

    def _claim_due(self) -> list[OutboxEvent]:
        now = timezone.now()
        with transaction.atomic():
            qs = OutboxEvent.objects.due(now)
            if connection.features.has_select_for_update_skip_locked:
                qs = qs.select_for_update(skip_locked=True)
            events = list(qs[: self.batch_size])
            if not events:
                return []
            ids = [e.id for e in events]
            OutboxEvent.objects.filter(id__in=ids).update(status=OutboxStatus.PROCESSING)
            for ev in events:
                ev.status = OutboxStatus.PROCESSING
            return events

    def process_batch(self) -> RelayBatchStats:
        events = self._claim_due()
        published = 0
        retried = 0
        dead = 0

        for event in events:
            next_attempt = event.attempts + 1
            try:
                self.transport.send(event)
            except Exception as exc:
                err_text = f"{type(exc).__name__}: {exc}"[:2000]
                if next_attempt >= event.max_attempts:
                    OutboxEvent.objects.filter(id=event.id).update(
                        status=OutboxStatus.DEAD,
                        attempts=next_attempt,
                        last_error=err_text,
                    )
                    dead += 1
                else:
                    delay = compute_backoff(
                        next_attempt,
                        base_seconds=self.base_backoff_seconds,
                        cap_seconds=self.max_backoff_seconds,
                        jitter=self.jitter,
                    )
                    OutboxEvent.objects.filter(id=event.id).update(
                        status=OutboxStatus.PENDING,
                        attempts=next_attempt,
                        next_attempt_at=timezone.now() + timedelta(seconds=delay),
                        last_error=err_text,
                    )
                    retried += 1
            else:
                OutboxEvent.objects.filter(id=event.id).update(
                    status=OutboxStatus.PUBLISHED,
                    attempts=next_attempt,
                    published_at=timezone.now(),
                    last_error="",
                )
                published += 1

        return RelayBatchStats(
            claimed=len(events),
            published=published,
            retried=retried,
            dead=dead,
        )
