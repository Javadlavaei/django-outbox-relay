# django-outbox-relay

Transactional outbox pattern for Django with idempotency keys, `SKIP LOCKED` batch claiming, exponential backoff, signed webhook delivery, and a dead-letter requeue admin action.

```text
transaction.atomic():
  Order.objects.create(...)          ──┐
  publish_event("order.created", ...) ─┴─► Postgres/SQLite commit (atomic)
                                              │
run_outbox_relay ◄────────────────────────────┘
  ├─ success ──► PUBLISHED
  ├─ failure ──► PENDING (exponential backoff + jitter)
  └─ max attempts ──► DEAD (requeue via queryset or Django Admin)
```

## Install

```bash
pip install .
# or with HTTP webhook transport:
pip install ".[http]"
```

Add `outbox_relay` to `INSTALLED_APPS` and run `python manage.py migrate`.

## Usage

Write events inside your database transaction:

```python
from django.db import transaction
from outbox_relay import publish_event

with transaction.atomic():
    order = Order.objects.create(total=4900)
    publish_event(
        "order.created",
        {"order_id": order.id, "total": order.total},
        aggregate_type="Order",
        aggregate_id=order.id,
        idempotency_key=f"order.created:{order.id}",
    )
```

Run the relay worker:

```bash
python manage.py run_outbox_relay --poll-interval 1.0
# or process a single batch and exit (cron/k8s Job):
python manage.py run_outbox_relay --once --purge-published-days 30
```

## Configuration

```python
OUTBOX_RELAY = {
    "MAX_ATTEMPTS": 5,
    "BASE_BACKOFF_SECONDS": 2.0,
    "MAX_BACKOFF_SECONDS": 300.0,
    "BATCH_SIZE": 50,
    "DEFAULT_TRANSPORT": "outbox_relay.transports.LoggingTransport",
}
```

## Tests

```bash
pytest -v
```

## License

MIT
