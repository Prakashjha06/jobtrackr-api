from django.test import TestCase
from django.utils import timezone

from apps.tracker import services
from apps.tracker.models import Application, StatusChange

from .factories import make_application, make_company, make_user

Status = Application.Status


class CreateApplicationTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.company = make_company(self.user)

    def test_defaults_to_wishlist_and_logs_history(self):
        application = services.create_application(
            owner=self.user, company=self.company, role_title="Python Intern"
        )

        self.assertEqual(application.status, Status.WISHLIST)
        self.assertIsNone(application.applied_on)
        change = StatusChange.objects.get(application=application)
        self.assertEqual((change.from_status, change.to_status), ("", Status.WISHLIST))

    def test_starting_as_applied_sets_applied_on(self):
        application = services.create_application(
            owner=self.user, company=self.company, role_title="Python Intern", status=Status.APPLIED
        )

        self.assertEqual(application.applied_on, timezone.localdate())

    def test_cannot_start_past_the_top_of_the_pipeline(self):
        with self.assertRaises(services.InvalidStatusTransition):
            services.create_application(
                owner=self.user,
                company=self.company,
                role_title="Python Intern",
                status=Status.OFFER,
            )
        self.assertFalse(Application.objects.exists())


class ChangeStatusTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_valid_move_updates_status_and_logs_it(self):
        application = make_application(self.user, status=Status.APPLIED)

        updated = services.change_status(application, Status.INTERVIEWING)

        self.assertEqual(updated.status, Status.INTERVIEWING)
        application.refresh_from_db()
        self.assertEqual(application.status, Status.INTERVIEWING)
        change = application.status_changes.get()
        self.assertEqual(
            (change.from_status, change.to_status), (Status.APPLIED, Status.INTERVIEWING)
        )

    def test_moving_to_applied_fills_applied_on_once(self):
        application = make_application(self.user, status=Status.WISHLIST)

        updated = services.change_status(application, Status.APPLIED)

        self.assertEqual(updated.applied_on, timezone.localdate())

    def test_invalid_move_raises_and_changes_nothing(self):
        application = make_application(self.user, status=Status.WISHLIST)

        with self.assertRaises(services.InvalidStatusTransition) as ctx:
            services.change_status(application, Status.OFFER)

        self.assertIn("wishlist", str(ctx.exception))
        application.refresh_from_db()
        self.assertEqual(application.status, Status.WISHLIST)
        self.assertFalse(application.status_changes.exists())

    def test_closed_statuses_are_final(self):
        for final_status in (Status.REJECTED, Status.WITHDRAWN):
            application = make_application(self.user, status=final_status)
            for target in Status.values:
                self.assertFalse(services.can_transition(final_status, target))
            with self.assertRaises(services.InvalidStatusTransition):
                services.change_status(application, Status.APPLIED)

    def test_same_status_is_not_a_move(self):
        application = make_application(self.user, status=Status.APPLIED)

        with self.assertRaises(services.InvalidStatusTransition):
            services.change_status(application, Status.APPLIED)

    def test_every_status_has_a_transition_rule(self):
        self.assertEqual(set(services.ALLOWED_TRANSITIONS), set(Status.values))
