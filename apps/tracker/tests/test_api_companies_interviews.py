from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .factories import make_application, make_company, make_interview, make_user

COMPANY_LIST_URL = reverse("tracker:company-list")
INTERVIEW_LIST_URL = reverse("tracker:interview-list")
UPCOMING_URL = reverse("tracker:interview-upcoming")


class CompanyApiTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_authenticate(self.user)

    def test_create_company(self):
        response = self.client.post(COMPANY_LIST_URL, {"name": "  Acme  ", "location": "Remote"})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["name"], "Acme")
        self.assertEqual(response.data["application_count"], 0)

    def test_company_names_are_unique_per_user_ignoring_case(self):
        make_company(self.user, name="Acme")

        response = self.client.post(COMPANY_LIST_URL, {"name": "acme"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_two_users_can_use_the_same_company_name(self):
        make_company(make_user(), name="Acme")

        response = self.client.post(COMPANY_LIST_URL, {"name": "Acme"})

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_rename_keeps_own_name_valid(self):
        company = make_company(self.user, name="Acme")

        response = self.client.patch(
            reverse("tracker:company-detail", args=[company.pk]),
            {"name": "Acme", "location": "Pune"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_counts_applications(self):
        company = make_company(self.user, name="Acme")
        make_application(self.user, company=company)
        make_application(self.user, company=company)

        response = self.client.get(COMPANY_LIST_URL)

        self.assertEqual(response.data["results"][0]["application_count"], 2)


class InterviewApiTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.application = make_application(self.user)
        self.client.force_authenticate(self.user)

    def test_schedule_interview(self):
        payload = {
            "application": self.application.pk,
            "round_name": "HR round",
            "scheduled_at": (timezone.now() + timedelta(days=2)).isoformat(),
        }

        response = self.client.post(INTERVIEW_LIST_URL, payload)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["outcome"], "pending")
        self.assertEqual(response.data["role_title"], self.application.role_title)

    def test_cannot_schedule_on_someone_elses_application(self):
        theirs = make_application(make_user())

        response = self.client.post(
            INTERVIEW_LIST_URL,
            {
                "application": theirs.pk,
                "round_name": "HR",
                "scheduled_at": timezone.now().isoformat(),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upcoming_lists_future_pending_only(self):
        soon = make_interview(self.application, scheduled_at=timezone.now() + timedelta(hours=5))
        make_interview(self.application, scheduled_at=timezone.now() - timedelta(days=1))
        make_interview(
            make_application(make_user()), scheduled_at=timezone.now() + timedelta(days=1)
        )

        response = self.client.get(UPCOMING_URL)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in response.data["results"]], [soon.pk])
