# Security Policy

## Supported deployment boundary

The installer currently binds the Django development server to
`127.0.0.1:7779`. Treat this loopback-only deployment as the supported
default. Do not expose the Django development server directly to a LAN,
the public internet, or an untrusted reverse proxy.

The application contains powerful local features (model management, CLI
integration, skills, file operations, and service controls). A browser-accessible
application with those capabilities must be treated as a privileged local
administration surface.

## Access checks in the application

The shared `_local_or_staff_required` view guard allows requests originating
from a loopback address. Non-loopback requests require an authenticated Django
staff account. The guard is applied to selected write, CLI, system-control,
skill-management, file-management, and Ollama model-management endpoints.

This guard is defense in depth, not a complete network authentication system.
It does not replace Django authentication, CSRF protection, a properly
configured reverse proxy, firewall rules, or an application-wide authorization
review. Read-only endpoints and chat endpoints must not be assumed private
if the application is deliberately exposed.

## Deployment requirements before network exposure

Before making SIFO reachable from another machine:

1. Deploy behind a maintained production WSGI/ASGI server, not
   `manage.py runserver`.
2. Configure HTTPS, `DJANGO_ALLOWED_HOSTS`, and
   `CSRF_TRUSTED_ORIGINS` for the exact hostnames.
3. Require login for every user-facing endpoint and apply explicit
   per-view permissions. Keep staff-only permissions for administrative actions.
4. Keep Ollama and LiteLLM bound to loopback or a private isolated network.
5. Configure firewall rules and rate limits; limit upload size and request time.
6. Set a persistent, high-entropy `DJANGO_SECRET_KEY`; keep `.env` private
   with restrictive filesystem permissions.
7. Review every command/skill capability. Never enable unrestricted CLI mode
   for a network-accessible service.
8. Review logs for secrets and personal data before sharing diagnostic output.

## Reporting a vulnerability

Please do not publish credentials, API keys, private model files, or exploitable
details in public issues. Report security concerns privately to the repository
maintainer and include the affected commit, impact, and a minimal reproduction.

## Current verification status

The repository includes automated tests for selected access-control and
Ollama-manager behavior, plus a GitHub Actions workflow. Passing those tests
would not constitute a full security audit. The project still requires a
runtime review on its target Debian system and a complete endpoint/permission
audit before any network-exposed production deployment.
