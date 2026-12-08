from django.contrib.auth import get_user_model
from django.test import TestCase


class LanAuthenticationFlowTests(TestCase):
    def setUp(self):
        self.client.defaults["HTTP_HOST"] = "localhost"
        self.client.defaults["REMOTE_ADDR"] = "127.0.0.1"

    def test_login_page_is_available_without_session(self):
        response = self.client.get("/accounts/login/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SIFO Super Chat")

    def test_localhost_can_open_chat_home_without_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SIFO Super Chat")

    def test_local_proxy_can_open_chat_home_without_login(self):
        self.client.defaults["HTTP_X_SIFO_CLIENT_ADDRESS"] = "::1"
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_remote_lan_client_is_redirected_to_login(self):
        self.client.defaults["REMOTE_ADDR"] = "192.168.1.55"
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_lan_client_through_local_node_proxy_still_requires_login(self):
        self.client.defaults["HTTP_X_SIFO_CLIENT_ADDRESS"] = "192.168.1.55"
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_loopback_reverse_proxy_with_non_loopback_host_still_requires_login(self):
        self.client.defaults["HTTP_HOST"] = "sifo.lan"
        self.client.defaults["HTTP_X_SIFO_CLIENT_ADDRESS"] = "127.0.0.1"
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_api_returns_json_401_for_remote_anonymous_user(self):
        self.client.defaults["REMOTE_ADDR"] = "192.168.1.55"
        response = self.client.get("/api/ollama/pull/status/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "Login diperlukan untuk menggunakan SIFO.")

    def test_local_anonymous_api_access_does_not_force_login(self):
        response = self.client.get("/api/chat/history/")
        self.assertNotEqual(response.status_code, 401)

    def test_staff_api_remains_protected_for_local_anonymous_user(self):
        response = self.client.post("/api/suara/voices/save/", data="{}", content_type="application/json")
        self.assertEqual(response.status_code, 401)

    def test_logged_in_user_can_open_chat_home(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(username="lan-user", password="test-password-strong")
        self.client.defaults["REMOTE_ADDR"] = "192.168.1.55"
        self.client.force_login(user)
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
