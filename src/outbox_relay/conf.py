from __future__ import annotations

from django.conf import settings

DEFAULTS = {
    "MAX_ATTEMPTS": 5,
    "BASE_BACKOFF_SECONDS": 2.0,
    "MAX_BACKOFF_SECONDS": 300.0,
    "BATCH_SIZE": 50,
    "DEFAULT_TRANSPORT": "outbox_relay.transports.LoggingTransport",
}


def get_setting(name: str):
    config = getattr(settings, "OUTBOX_RELAY", {})
    return config.get(name, DEFAULTS[name])
