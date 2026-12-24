"""Small helpers that build test data with sensible defaults."""

from itertools import count

from django.contrib.auth import get_user_model

from apps.tracker.models import Application, Company, Interview

_sequence = count(1)
TEST_PASSWORD = "Str0ng-test-pass!"


def make_user(username: str | None = None):
    username = username or f"user{next(_sequence)}"
    return get_user_model().objects.create_user(username=username, password=TEST_PASSWORD)


def make_company(owner, name: str | None = None, **fields) -> Company:
    return Company.objects.create(owner=owner, name=name or f"Company {next(_sequence)}", **fields)


def make_application(owner, company: Company | None = None, **fields) -> Application:
    fields.setdefault("role_title", "Django Developer Trainee")
    return Application.objects.create(owner=owner, company=company or make_company(owner), **fields)


def make_interview(application: Application, **fields) -> Interview:
    from django.utils import timezone

    fields.setdefault("round_name", "Technical round")
    fields.setdefault("scheduled_at", timezone.now())
    return Interview.objects.create(application=application, **fields)
