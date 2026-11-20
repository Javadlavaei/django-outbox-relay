__version__ = "0.3.0"

__all__ = [
    "OutboxRelay",
    "RelayBatchStats",
    "__version__",
    "compute_backoff",
    "publish_event",
]


def __getattr__(name: str):
    if name == "publish_event":
        from outbox_relay.publisher import publish_event

        return publish_event
    if name in ("OutboxRelay", "RelayBatchStats", "compute_backoff"):
        from outbox_relay import relay

        return getattr(relay, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
