from io import StringIO

import httpx
import pytest
from django.core.management import call_command
from django.db import transaction

from outbox_relay import OutboxRelay, compute_backoff, publish_event
from outbox_relay.models import OutboxEvent, OutboxStatus
from outbox_relay.transports import CallableTransport, WebhookTransport


def test_rollback_discards_outbox_event():
    with pytest.raises(RuntimeError, match="boom"), transaction.atomic():
        publish_event("order.created", {"order_id": 1})
        raise RuntimeError("boom")
    assert OutboxEvent.objects.count() == 0


def test_idempotency_key_deduplicates():
    e1 = publish_event("user.signup", {"user_id": 7}, idempotency_key="signup:7")
    e2 = publish_event("user.signup", {"user_id": 7}, idempotency_key="signup:7")
    assert e1.id == e2.id
    assert OutboxEvent.objects.count() == 1


def test_relay_publishes_retries_and_dead_letters():
    delivered = []
    publish_event("email.send", {"to": "a@example.com"}, max_attempts=2)

    relay_ok = OutboxRelay(CallableTransport(delivered.append), jitter=False)
    stats = relay_ok.process_batch()
    assert stats.published == 1
    assert len(delivered) == 1
    assert OutboxEvent.objects.get().status == OutboxStatus.PUBLISHED

    OutboxEvent.objects.all().delete()
    failing = publish_event("webhook.call", {"x": 1}, max_attempts=2)

    def boom(_event):
        raise ConnectionError("remote down")

    relay_fail = OutboxRelay(CallableTransport(boom), base_backoff_seconds=0.0, jitter=False)
    s1 = relay_fail.process_batch()
    assert s1.retried == 1
    failing.refresh_from_db()
    assert failing.status == OutboxStatus.PENDING
    assert failing.attempts == 1
    assert "ConnectionError" in failing.last_error

    s2 = relay_fail.process_batch()
    assert s2.dead == 1
    failing.refresh_from_db()
    assert failing.status == OutboxStatus.DEAD
    assert OutboxEvent.objects.dead().requeue_dead() == 1
    failing.refresh_from_db()
    assert failing.status == OutboxStatus.PENDING
    assert failing.attempts == 0


def test_webhook_transport_signs_request():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["sig"] = request.headers.get("x-outbox-signature-256")
        seen["idem"] = request.headers.get("x-idempotency-key")
        return httpx.Response(200, json={"ok": True})

    event = publish_event("invoice.paid", {"amount": 50}, idempotency_key="inv:50")
    client = httpx.Client(transport=httpx.MockTransport(handler))
    WebhookTransport("https://hooks.example.com/in", secret="shh", client=client).send(event)
    assert seen["sig"].startswith("sha256=")
    assert seen["idem"] == "inv:50"


def test_backoff_and_management_command():
    assert compute_backoff(1, base_seconds=2.0, cap_seconds=60.0, jitter=False) == 2.0
    assert compute_backoff(4, base_seconds=2.0, cap_seconds=10.0, jitter=False) == 10.0
    publish_event("job.done", {"ok": True})
    out = StringIO()
    call_command("run_outbox_relay", "--once", stdout=out)
    assert "published=1" in out.getvalue()
