from django.contrib.auth.models import AnonymousUser
from django.http import JsonResponse
from django.test import RequestFactory, SimpleTestCase

from brain_app.views import _local_or_staff_required


class LocalOrStaffAccessGuardTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.protected = _local_or_staff_required(
            lambda request: JsonResponse({"ok": True})
        )

    def test_loopback_client_is_allowed(self):
        request = self.factory.get("/")
        request.META["REMOTE_ADDR"] = "127.0.0.1"
        request.user = AnonymousUser()
        self.assertEqual(self.protected(request).status_code, 200)

    def test_remote_anonymous_client_is_denied(self):
        request = self.factory.get("/")
        request.META["REMOTE_ADDR"] = "192.0.2.10"
        request.user = AnonymousUser()
        response = self.protected(request)
        self.assertEqual(response.status_code, 403)

    def test_remote_staff_user_is_allowed(self):
        request = self.factory.get("/")
        request.META["REMOTE_ADDR"] = "192.0.2.10"

        class StaffUser:
            is_authenticated = True
            is_staff = True

        request.user = StaffUser()
        self.assertEqual(self.protected(request).status_code, 200)

    def test_invalid_remote_address_is_denied(self):
        request = self.factory.get("/")
        request.META["REMOTE_ADDR"] = "not-an-ip"
        request.user = AnonymousUser()
        self.assertEqual(self.protected(request).status_code, 403)
