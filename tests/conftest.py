import os

import django
import pytest
from django.core.management import call_command


def pytest_configure():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")
    django.setup()


@pytest.fixture(autouse=True)
def _clean_db():
    call_command("migrate", "--run-syncdb", verbosity=0)
    from outbox_relay.models import OutboxEvent

    OutboxEvent.objects.all().delete()
    yield
