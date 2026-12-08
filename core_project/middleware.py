"""Restrict wildcard Django hosts to localhost and private-LAN destinations.

The server's DHCP address can change, so a fixed ALLOWED_HOSTS list is unsuitable
for LAN installs. This middleware keeps wildcard host matching bounded to
loopback/private IPs and local hostnames.
"""
import ipaddress
from urllib.parse import urlsplit

from django.conf import settings
from django.utils.http import is_same_domain


class LanHostValidationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw_host = request.META.get("HTTP_HOST", "")
        try:
            parsed = urlsplit("//" + raw_host)
            host = parsed.hostname
            valid_authority = bool(host) and parsed.path == "" and parsed.username is None
            if parsed.port is not None:
                valid_authority = valid_authority and 1 <= parsed.port <= 65535
        except ValueError:
            host = None
            valid_authority = False

        allowed = False
        if valid_authority and host:
            normalized = host.rstrip(".").lower()
            if normalized == "localhost":
                allowed = True
            else:
                try:
                    address = ipaddress.ip_address(normalized)
                    allowed = address.is_loopback or address.is_private
                except ValueError:
                    # Single-label machine names and conventional home-LAN
                    # suffixes are local names, not public DNS domains.
                    allowed = (
                        "." not in normalized
                        or normalized.endswith((".local", ".lan", ".home", ".home.arpa"))
                    )

        if allowed and "*" not in settings.ALLOWED_HOSTS:
            allowed = any(is_same_domain(normalized, pattern) for pattern in settings.ALLOWED_HOSTS)

        if not allowed:
            from django.http import HttpResponseBadRequest
            return HttpResponseBadRequest("Host tidak diizinkan untuk akses LAN SIFO.")
        return self.get_response(request)
