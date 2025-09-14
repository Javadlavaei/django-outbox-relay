from django.apps import AppConfig


class OutboxRelayConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "outbox_relay"
    verbose_name = "Outbox Relay"
