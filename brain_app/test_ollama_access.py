from django.contrib.auth.models import AnonymousUser
from django.http import JsonResponse
from django.test import RequestFactory, SimpleTestCase

from brain_app.views import _authenticated_api_required, _staff_api_required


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
