from __future__ import annotations

from django.contrib import admin
from django.utils.html import format_html

from outbox_relay.models import OutboxEvent, OutboxStatus

STATUS_COLORS = {
    OutboxStatus.PENDING: "#d97706",
    OutboxStatus.PROCESSING: "#2563eb",
    OutboxStatus.PUBLISHED: "#059669",
    OutboxStatus.DEAD: "#dc2626",
}


@admin.register(OutboxEvent)
class OutboxEventAdmin(admin.ModelAdmin):
    list_display = (
        "topic",
        "colored_status",
        "aggregate_type",
        "aggregate_id",
        "attempts",
        "next_attempt_at",
        "created_at",
    )
    list_filter = ("status", "topic", "created_at")
    search_fields = ("topic", "aggregate_id", "idempotency_key", "last_error")
    readonly_fields = ("id", "created_at", "published_at")
    actions = ("requeue_dead_events",)

    @admin.display(description="Status", ordering="status")
    def colored_status(self, obj: OutboxEvent) -> str:
        color = STATUS_COLORS.get(obj.status, "#6b7280")
        return format_html(
            "<span style='color:{};font-weight:600'>{}</span>",
            color,
            obj.get_status_display(),
        )

    @admin.action(description="Requeue selected dead events")
    def requeue_dead_events(self, request, queryset) -> None:
        count = queryset.requeue_dead()
        self.message_user(request, f"Requeued {count} dead-letter event(s).")
