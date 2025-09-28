from __future__ import annotations

import uuid

from django.db import models
from django.utils import timezone


class OutboxStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PROCESSING = "processing", "Processing"
    PUBLISHED = "published", "Published"
    DEAD = "dead", "Dead Letter"


class OutboxEventQuerySet(models.QuerySet):
    def due(self, now=None):
        moment = now or timezone.now()
        return self.filter(status=OutboxStatus.PENDING, next_attempt_at__lte=moment).order_by(
            "next_attempt_at", "created_at"
        )

    def dead(self):
        return self.filter(status=OutboxStatus.DEAD)

    def published(self):
        return self.filter(status=OutboxStatus.PUBLISHED)

    def requeue_dead(self) -> int:
        return self.filter(status=OutboxStatus.DEAD).update(
            status=OutboxStatus.PENDING,
            attempts=0,
            next_attempt_at=timezone.now(),
            last_error="",
        )


class OutboxEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    topic = models.CharField(max_length=128, db_index=True)
    aggregate_type = models.CharField(max_length=64, blank=True, default="")
    aggregate_id = models.CharField(max_length=128, blank=True, default="")
    idempotency_key = models.CharField(max_length=160, unique=True, null=True, blank=True)
    payload = models.JSONField(default=dict)
    headers = models.JSONField(default=dict)
    status = models.CharField(
        max_length=16,
        choices=OutboxStatus.choices,
        default=OutboxStatus.PENDING,
    )
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=5)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    published_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = OutboxEventQuerySet.as_manager()

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["status", "next_attempt_at"]),
            models.Index(fields=["aggregate_type", "aggregate_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.topic} [{self.status}] ({self.id})"
