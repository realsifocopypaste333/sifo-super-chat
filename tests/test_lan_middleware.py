import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core_project.settings")

import django
django.setup()

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from core_project.middleware import LanHostValidationMiddleware


class LanHostValidationTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.middleware = LanHostValidationMiddleware(lambda request: HttpResponse("ok"))

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_wildcard_still_accepts_private_lan_hosts(self):
        request = self.factory.get("/", HTTP_HOST="192.168.1.20:7779")
        self.assertEqual(self.middleware(request).status_code, 200)

    @override_settings(ALLOWED_HOSTS=["localhost", "127.0.0.1"])
    def test_explicit_allowlist_rejects_other_private_hosts(self):
        request = self.factory.get("/", HTTP_HOST="192.168.1.20:7779")
        self.assertEqual(self.middleware(request).status_code, 400)

    @override_settings(ALLOWED_HOSTS=["localhost", "127.0.0.1"])
    def test_explicit_allowlist_accepts_loopback(self):
        request = self.factory.get("/", HTTP_HOST="127.0.0.1:7779")
        self.assertEqual(self.middleware(request).status_code, 200)

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_wildcard_does_not_allow_public_dns_hosts(self):
        request = self.factory.get("/", HTTP_HOST="example.com")
        self.assertEqual(self.middleware(request).status_code, 400)


if __name__ == "__main__":
    import unittest
    unittest.main()
