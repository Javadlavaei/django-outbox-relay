from __future__ import annotations

import hashlib
import hmac
import json
import logging
from collections.abc import Callable
from typing import Protocol

from outbox_relay.models import OutboxEvent

logger = logging.getLogger("outbox_relay")


class BaseTransport(Protocol):
    def send(self, event: OutboxEvent) -> None: ...


class LoggingTransport:
    def send(self, event: OutboxEvent) -> None:
        logger.info("outbox event published: %s %s", event.topic, event.id)


class CallableTransport:
    def __init__(self, handler: Callable[[OutboxEvent], None]) -> None:
        self._handler = handler

    def send(self, event: OutboxEvent) -> None:
        self._handler(event)


class WebhookTransport:
    def __init__(
        self,
        url: str,
        *,
        secret: str = "",
        timeout_s: float = 10.0,
        client=None,
    ) -> None:
        self.url = url
        self.secret = secret
        self.timeout_s = timeout_s
        self._client = client

    def send(self, event: OutboxEvent) -> None:
        import httpx

        body = json.dumps(
            {
                "id": str(event.id),
                "topic": event.topic,
                "aggregate_type": event.aggregate_type,
                "aggregate_id": event.aggregate_id,
                "payload": event.payload,
                "created_at": event.created_at.isoformat(),
            }
        ).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "X-Outbox-Topic": event.topic,
            "X-Outbox-Event-Id": str(event.id),
        }
        if event.idempotency_key:
            headers["X-Idempotency-Key"] = event.idempotency_key
        if event.headers:
            headers.update({str(k): str(v) for k, v in event.headers.items()})
        if self.secret:
            sig = hmac.new(self.secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
            headers["X-Outbox-Signature-256"] = f"sha256={sig}"

        if self._client is not None:
            resp = self._client.post(self.url, content=body, headers=headers, timeout=self.timeout_s)
            resp.raise_for_status()
            return

        with httpx.Client(timeout=self.timeout_s) as client:
            resp = client.post(self.url, content=body, headers=headers)
            resp.raise_for_status()
