from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

REGISTER_URL = reverse("accounts:register")
TOKEN_URL = reverse("accounts:token")
ME_URL = reverse("accounts:me")
PASSWORD = "Str0ng-test-pass!"


class AccountApiTests(APITestCase):
    def test_register_returns_a_working_token(self):
        response = self.client.post(
            REGISTER_URL, {"username": "prakash", "email": "p@example.com", "password": PASSWORD}
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertNotIn("password", response.data["user"])

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        me = self.client.get(ME_URL)
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.data["username"], "prakash")

    def test_weak_password_is_rejected(self):
        response = self.client.post(REGISTER_URL, {"username": "prakash", "password": "12345678"})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(get_user_model().objects.exists())

    def test_duplicate_username_is_rejected(self):
        get_user_model().objects.create_user(username="prakash", password=PASSWORD)

        response = self.client.post(REGISTER_URL, {"username": "prakash", "password": PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_returns_token(self):
        user = get_user_model().objects.create_user(username="prakash", password=PASSWORD)

        response = self.client.post(TOKEN_URL, {"username": "prakash", "password": PASSWORD})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["token"], Token.objects.get(user=user).key)

    def test_me_requires_authentication(self):
        self.assertEqual(self.client.get(ME_URL).status_code, status.HTTP_401_UNAUTHORIZED)
