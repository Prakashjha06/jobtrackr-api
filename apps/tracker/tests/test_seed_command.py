from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from apps.tracker.models import Application


class SeedDemoCommandTests(TestCase):
    def test_seeds_demo_data_and_can_run_twice(self):
        for _ in range(2):
            call_command("seed_demo", stdout=StringIO())

        user = get_user_model().objects.get(username="demo")
        self.assertEqual(Application.objects.filter(owner=user).count(), 5)
        self.assertTrue(user.check_password("demo-pass-2026"))
        # Every application's history starts with its creation.
        for application in Application.objects.filter(owner=user):
            self.assertEqual(application.status_changes.first().from_status, "")
            self.assertEqual(application.status_changes.last().to_status, application.status)
