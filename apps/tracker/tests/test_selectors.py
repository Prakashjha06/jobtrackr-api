from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.tracker import selectors
from apps.tracker.models import Application, Interview

from .factories import make_application, make_interview, make_user

Status = Application.Status


class PipelineStatsTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_empty_pipeline(self):
        stats = selectors.pipeline_stats(self.user)

        self.assertEqual(stats["total"], 0)
        self.assertEqual(stats["sent"], 0)
        self.assertEqual(stats["response_rate"], 0.0)
        self.assertEqual(set(stats["by_status"]), set(Status.values))

    def test_counts_and_response_rate(self):
        for status in [
            Status.WISHLIST,
            Status.APPLIED,
            Status.APPLIED,
            Status.INTERVIEWING,
            Status.OFFER,
            Status.REJECTED,
            Status.WITHDRAWN,
        ]:
            make_application(self.user, status=status)

        stats = selectors.pipeline_stats(self.user)

        self.assertEqual(stats["total"], 7)
        self.assertEqual(stats["by_status"][Status.APPLIED], 2)
        self.assertEqual(stats["sent"], 6)  # everything except the wishlist
        self.assertEqual(stats["response_rate"], 50.0)  # 3 replies out of 6 sent

    def test_only_counts_the_users_own_applications(self):
        make_application(self.user, status=Status.APPLIED)
        make_application(make_user(), status=Status.APPLIED)

        self.assertEqual(selectors.pipeline_stats(self.user)["total"], 1)

    def test_runs_a_single_query(self):
        make_application(self.user, status=Status.APPLIED)

        with self.assertNumQueries(1):
            selectors.pipeline_stats(self.user)


class UpcomingInterviewTests(TestCase):
    def test_only_future_pending_interviews(self):
        user = make_user()
        application = make_application(user)
        now = timezone.now()
        upcoming = make_interview(application, scheduled_at=now + timedelta(days=1))
        make_interview(application, scheduled_at=now - timedelta(days=1))
        make_interview(
            application, scheduled_at=now + timedelta(days=2), outcome=Interview.Outcome.PASSED
        )

        self.assertEqual(list(selectors.upcoming_interviews(user)), [upcoming])
