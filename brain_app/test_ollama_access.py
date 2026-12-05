import json
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.http import JsonResponse
from django.test import RequestFactory, SimpleTestCase

from brain_app.views import _authenticated_api_required, _staff_api_required, api_chat_stop


class AuthenticatedApiGuardTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.protected = _authenticated_api_required(
            lambda request: JsonResponse({"ok": True})
        )

    def test_anonymous_loopback_client_is_denied(self):
        request = self.factory.get("/")
        request.META["REMOTE_ADDR"] = "127.0.0.1"
        request.user = AnonymousUser()
        self.assertEqual(self.protected(request).status_code, 401)

    def test_anonymous_lan_client_is_denied(self):
        request = self.factory.get("/")
        request.META["REMOTE_ADDR"] = "192.168.1.20"
        request.user = AnonymousUser()
        self.assertEqual(self.protected(request).status_code, 401)

    def test_authenticated_lan_user_is_allowed(self):
        request = self.factory.get("/")
        request.META["REMOTE_ADDR"] = "192.168.1.20"

        class User:
            is_authenticated = True
            is_staff = False

        request.user = User()
        self.assertEqual(self.protected(request).status_code, 200)


class StaffApiGuardTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.protected = _staff_api_required(
            lambda request: JsonResponse({"ok": True})
        )

    def test_regular_authenticated_user_is_denied(self):
        request = self.factory.get("/")

        class User:
            is_authenticated = True
            is_staff = False

        request.user = User()
        self.assertEqual(self.protected(request).status_code, 403)

    def test_staff_user_is_allowed(self):
        request = self.factory.get("/")

        class User:
            is_authenticated = True
            is_staff = True

        request.user = User()
        self.assertEqual(self.protected(request).status_code, 200)

class EmergencyChatStopTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    @patch("brain_app.views.cancel_ollama_request", return_value=True)
    def test_authenticated_user_can_stop_only_their_request(self, cancel):
        request = self.factory.post(
            "/api/chat/stop/",
            data=json.dumps({"request_id": "stop-me"}),
            content_type="application/json",
        )

        class User:
            id = 73
            is_authenticated = True

        request.user = User()
        response = api_chat_stop(request)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(json.loads(response.content)["cancelled"])
        cancel.assert_called_once_with(73, "stop-me")

    def test_stop_rejects_invalid_request_id(self):
        request = self.factory.post(
            "/api/chat/stop/",
            data=json.dumps({"request_id": ""}),
            content_type="application/json",
        )

        class User:
            id = 73
            is_authenticated = True

        request.user = User()
        self.assertEqual(api_chat_stop(request).status_code, 400)
