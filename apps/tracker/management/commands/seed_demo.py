from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from rest_framework.authtoken.models import Token

from apps.tracker import services
from apps.tracker.models import Application, Company, Interview

Status = Application.Status

DEMO_DATA = [
    # (company, role, work mode, path through the pipeline)
    ("Acme Software", "Django Developer Trainee", "remote", [Status.APPLIED, Status.INTERVIEWING]),
    ("Northwind Labs", "Python Backend Intern", "remote", [Status.APPLIED, Status.REJECTED]),
    ("Blue Orbit", "Junior Python Developer", "hybrid", [Status.APPLIED]),
    ("Kite Analytics", "Backend Engineer (Django REST)", "remote", [Status.APPLIED, Status.OFFER]),
    ("Greenfield Tech", "Software Engineer Trainee", "onsite", []),
]


class Command(BaseCommand):
    help = "Create a demo user with sample companies, applications and interviews."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo")
        parser.add_argument("--password", default="demo-pass-2026")

    @transaction.atomic
    def handle(self, *args, username, password, **options):
        User = get_user_model()
        user, created = User.objects.get_or_create(username=username)
        if created:
            user.set_password(password)
            user.save()
        else:
            user.applications.all().delete()
            user.companies.all().delete()

        for company_name, role, work_mode, path in DEMO_DATA:
            company = Company.objects.create(owner=user, name=company_name)
            application = services.create_application(
                owner=user, company=company, role_title=role, work_mode=work_mode
            )
            for status in path:
                application = services.change_status(application, status)
            if application.status == Status.INTERVIEWING:
                Interview.objects.create(
                    application=application,
                    round_name="Technical round",
                    scheduled_at=timezone.now() + timedelta(days=3),
                )

        token, _ = Token.objects.get_or_create(user=user)
        self.stdout.write(
            self.style.SUCCESS(f"Seeded {len(DEMO_DATA)} applications for '{username}'.")
        )
        self.stdout.write(f"API token: {token.key}")
