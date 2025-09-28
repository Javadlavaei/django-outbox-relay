import uuid

import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="OutboxEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("topic", models.CharField(db_index=True, max_length=128)),
                ("aggregate_type", models.CharField(blank=True, default="", max_length=64)),
                ("aggregate_id", models.CharField(blank=True, default="", max_length=128)),
                ("idempotency_key", models.CharField(blank=True, max_length=160, null=True, unique=True)),
                ("payload", models.JSONField(default=dict)),
                ("headers", models.JSONField(default=dict)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("processing", "Processing"),
                            ("published", "Published"),
                            ("dead", "Dead Letter"),
                        ],
                        default="pending",
                        max_length=16,
                    ),
                ),
                ("attempts", models.PositiveIntegerField(default=0)),
                ("max_attempts", models.PositiveIntegerField(default=5)),
                ("next_attempt_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("published_at", models.DateTimeField(blank=True, null=True)),
                ("last_error", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "ordering": ["created_at"],
                "indexes": [
                    models.Index(fields=["status", "next_attempt_at"], name="outbox_rela_status_7c2e5d_idx"),
                    models.Index(
                        fields=["aggregate_type", "aggregate_id"],
                        name="outbox_rela_aggrega_2d52c1_idx",
                    ),
                ],
            },
        ),
    ]
