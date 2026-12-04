# Security Policy

## LAN deployment model

SIFO can be exposed on a trusted private LAN through the Gunicorn service
installed by `install.sh`. The service binds to `0.0.0.0:7779`, while
Ollama and LiteLLM are configured on loopback (`127.0.0.1`) by the shipped profiles and service configuration. Verify the actual listener with `ss -ltnp` after applying a profile; do not expose either service to LAN clients. Access to the web UI and every
`api_*` endpoint requires an authenticated Django account.

The installer asks for the server's LAN IP address or hostname and writes
explicit values to `DJANGO_ALLOWED_HOSTS` and
`DJANGO_CSRF_TRUSTED_ORIGINS`. It does not set `ALLOWED_HOSTS=*`.
It can add a UFW rule restricted to the supplied LAN CIDR when UFW is active.

## Accounts and roles

- The installer creates the first Django staff account with
  `manage.py createsuperuser` when no staff account exists.
- Staff users can create and manage other accounts through `/admin/`.
- Ordinary authenticated users can use chat, read the shared knowledge
  features, and use permitted user features.
- Privileged operations (CLI, shutdown, model pull/delete, model/provider
  configuration changes, skill execution/management, repository sync,
  and destructive file actions) require a staff account.
- Anonymous users, including requests from localhost, are not implicitly trusted.

## Important shared-data limitation

This release uses a shared SQLite knowledge database, shared file storage,
shared model/provider configuration, and shared service processes. Multiple
signed-in users can use the service concurrently, but their knowledge,
uploaded files, and some application settings are not yet isolated by user.
Treat this as a trusted household/team shared workspace, not as a multi-tenant
service for mutually untrusted customers. Do not store confidential personal
documents until per-user data ownership and access control are implemented.

The Gunicorn default is one worker process with eight request threads. A
single worker is intentional because the current Ollama pull-progress state
is held in process memory; multiple workers would show inconsistent progress.
This provides modest concurrent request handling, not a guarantee of eight
simultaneous AI generations. Actual capacity depends on
CPU, RAM, GPU memory, model size, and upstream provider limits. Ollama may
serialize or queue inference depending on hardware and configuration.

## Transport security

The built-in LAN listener currently uses HTTP on port 7779. HTTP does not
encrypt passwords, session cookies, prompts, or uploaded files in transit.
Use it only on a trusted isolated LAN. For shared Wi-Fi, guest networks,
untrusted networks, or any internet exposure, place SIFO behind an HTTPS
reverse proxy (for example Nginx with a certificate trusted by client devices)
and firewall the Gunicorn port so only the proxy can reach it. Set
`SIFO_HTTPS_COOKIES=1` and `SIFO_TRUST_PROXY_HTTPS=1` in `.env` only when the
trusted proxy overwrites `X-Forwarded-Proto` with `https`; add the public HTTPS
origin to `DJANGO_CSRF_TRUSTED_ORIGINS`. See `docs/nginx-https-example.conf`.
Do not expose port 7779 directly to the public internet.

## Required operational safeguards

1. Keep `.env` private with mode 0600 and use a persistent high-entropy
   `DJANGO_SECRET_KEY`.
2. Keep `DJANGO_DEBUG=0`; use exact allowed hostnames/IPs.
3. Keep Ollama and LiteLLM on loopback/private interfaces; never publish their
   ports directly to the LAN.
4. Use a firewall allow rule for the LAN CIDR only.
5. Keep `CLI_MODE=restricted`; never enable unrestricted CLI for network use.
6. Back up SQLite databases, vaults, uploaded files, and model configuration.
7. Review logs for credentials and personal data before sharing them.
8. Apply updates and review every new endpoint for authentication and role
   checks.

## Reporting a vulnerability

Do not publish credentials, API keys, private model files, or exploitable
details in public issues. Report security concerns privately to the repository
maintainer with the affected commit, impact, and a minimal reproduction.

## Verification status

Automated tests cover selected authentication and role guards. CI and the
Debian LAN runtime still need to pass before this deployment is considered
verified. This document is not a claim of a completed penetration test.
