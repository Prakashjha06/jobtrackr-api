from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.tracker.models import Application

from .factories import make_application, make_company, make_interview, make_user

Status = Application.Status
LIST_URL = reverse("tracker:application-list")
STATS_URL = reverse("tracker:application-stats")


def detail_url(pk: int) -> str:
    return reverse("tracker:application-detail", args=[pk])


def status_url(pk: int) -> str:
    return reverse("tracker:application-change-status", args=[pk])


class ApplicationAuthTests(APITestCase):
    def test_requires_authentication(self):
        response = self.client.get(LIST_URL)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ApplicationApiTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.company = make_company(self.user, name="Acme")
        self.client.force_authenticate(self.user)

    # --- create -----------------------------------------------------------

    def test_create_application(self):
        payload = {
            "company": self.company.pk,
            "role_title": "Django Developer Trainee",
            "work_mode": "remote",
            "status": "applied",
        }

        response = self.client.post(LIST_URL, payload)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["company_name"], "Acme")
        self.assertEqual(response.data["status"], "applied")
        self.assertIsNotNone(response.data["applied_on"])
        self.assertEqual(response.data["interview_count"], 0)
        application = Application.objects.get(pk=response.data["id"])
        self.assertEqual(application.owner, self.user)
        self.assertEqual(application.status_changes.count(), 1)

    def test_cannot_create_with_someone_elses_company(self):
        other_company = make_company(make_user())

        response = self.client.post(
            LIST_URL, {"company": other_company.pk, "role_title": "Python Intern"}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("company", response.data)

    def test_cannot_create_past_the_top_of_the_pipeline(self):
        response = self.client.post(
            LIST_URL, {"company": self.company.pk, "role_title": "Intern", "status": "offer"}
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_salary_range_is_validated(self):
        response = self.client.post(
            LIST_URL,
            {
                "company": self.company.pk,
                "role_title": "Intern",
                "salary_min": 50000,
                "salary_max": 20000,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("salary_max", response.data)

    # --- read -------------------------------------------------------------

    def test_list_shows_only_own_applications(self):
        mine = make_application(self.user, company=self.company)
        make_application(make_user())

        response = self.client.get(LIST_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in response.data["results"]], [mine.pk])

    def test_other_users_application_is_not_found(self):
        theirs = make_application(make_user())

        response = self.client.get(detail_url(theirs.pk))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_filter_by_status_and_search(self):
        make_application(
            self.user, company=self.company, role_title="Django Trainee", status="applied"
        )
        make_application(
            self.user, company=self.company, role_title="Data Analyst", status="applied"
        )
        make_application(
            self.user, company=self.company, role_title="Django Intern", status="wishlist"
        )

        response = self.client.get(LIST_URL, {"status": "applied", "search": "django"})

        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["role_title"], "Django Trainee")

    def test_detail_includes_history_and_interviews(self):
        application = make_application(self.user, company=self.company, status=Status.APPLIED)
        make_interview(application)

        response = self.client.get(detail_url(application.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["interview_count"], 1)
        self.assertEqual(len(response.data["interviews"]), 1)
        self.assertIn("interviewing", response.data["allowed_next_statuses"])

    def test_list_query_count_does_not_grow_with_rows(self):
        make_application(self.user, company=self.company)
        with CaptureQueriesContext(connection) as one_row:
            self.client.get(LIST_URL)

        for _ in range(10):
            application = make_application(self.user, company=make_company(self.user))
            make_interview(application)
        with CaptureQueriesContext(connection) as many_rows:
            response = self.client.get(LIST_URL)

        self.assertEqual(response.data["count"], 11)
        self.assertEqual(len(one_row), len(many_rows))

    # --- update -----------------------------------------------------------

    def test_patch_updates_plain_fields(self):
        application = make_application(self.user, company=self.company)

        response = self.client.patch(detail_url(application.pk), {"notes": "Referred by a friend"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["notes"], "Referred by a friend")

    def test_patch_cannot_change_status(self):
        application = make_application(self.user, company=self.company, status=Status.APPLIED)

        response = self.client.patch(detail_url(application.pk), {"status": "offer"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        application.refresh_from_db()
        self.assertEqual(application.status, Status.APPLIED)

    # --- status endpoint --------------------------------------------------

    def test_change_status(self):
        application = make_application(self.user, company=self.company, status=Status.APPLIED)

        response = self.client.post(status_url(application.pk), {"status": "interviewing"})

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["status"], "interviewing")
        self.assertEqual(response.data["status_changes"][-1]["to_status"], "interviewing")

    def test_change_status_rejects_invalid_move(self):
        application = make_application(self.user, company=self.company, status=Status.WISHLIST)

        response = self.client.post(status_url(application.pk), {"status": "offer"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", response.data)

    def test_change_status_on_someone_elses_application(self):
        theirs = make_application(make_user(), status=Status.APPLIED)

        response = self.client.post(status_url(theirs.pk), {"status": "interviewing"})

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # --- delete & stats ---------------------------------------------------

    def test_delete(self):
        application = make_application(self.user, company=self.company)

        response = self.client.delete(detail_url(application.pk))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Application.objects.filter(pk=application.pk).exists())

    def test_stats_endpoint(self):
        make_application(self.user, company=self.company, status=Status.APPLIED)
        make_application(self.user, company=self.company, status=Status.INTERVIEWING)

        response = self.client.get(STATS_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total"], 2)
        self.assertEqual(response.data["response_rate"], 50.0)
