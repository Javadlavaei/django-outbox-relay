from __future__ import annotations

from typing import Any

from django.utils import timezone

from outbox_relay.conf import get_setting
from outbox_relay.models import OutboxEvent


def publish_event(
    topic: str,
    payload: dict[str, Any],
    *,
    aggregate_type: str = "",
    aggregate_id: str = "",
    idempotency_key: str | None = None,
    headers: dict[str, str] | None = None,
    max_attempts: int | None = None,
    delay_seconds: float = 0.0,
) -> OutboxEvent:
    when = timezone.now()
    if delay_seconds > 0:
        when = when + timezone.timedelta(seconds=delay_seconds)
    attempts_limit = max_attempts if max_attempts is not None else int(get_setting("MAX_ATTEMPTS"))

    defaults = {
        "topic": topic,
        "aggregate_type": aggregate_type,
        "aggregate_id": str(aggregate_id) if aggregate_id else "",
        "payload": payload,
        "headers": headers or {},
        "max_attempts": attempts_limit,
        "next_attempt_at": when,
    }
    if idempotency_key:
        event, _ = OutboxEvent.objects.get_or_create(
            idempotency_key=idempotency_key,
            defaults=defaults,
        )
        return event
    return OutboxEvent.objects.create(**defaults)
