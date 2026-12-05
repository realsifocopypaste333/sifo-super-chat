from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class LanAuthenticationFlowTests(TestCase):
    def setUp(self):
        # The application intentionally rejects Django's synthetic testserver host.
        # Exercise the real LAN policy with an explicitly allowed local host.
        self.client.defaults["HTTP_HOST"] = "localhost"

    def test_login_page_is_available_without_session(self):
        response = self.client.get("/accounts/login/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SIFO Super Chat")

    def test_chat_home_redirects_anonymous_user_to_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_api_returns_json_401_for_anonymous_user(self):
        response = self.client.get("/api/ollama/pull/status/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "Login diperlukan untuk menggunakan SIFO.")

    def test_logged_in_user_can_open_chat_home(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(username="lan-user", password="test-password-strong")
        self.client.force_login(user)
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
