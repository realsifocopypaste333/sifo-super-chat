# Security Policy

## LAN deployment model

The main installer is designed for trusted-LAN access and binds the web UI to
`0.0.0.0:7779`. **The current default runtime is not loopback-only.** The
installer and the shipped `sifo-default` / `sifo-laptop-4gb` profiles also
configure Ollama with `OLLAMA_HOST=0.0.0.0:11434` and
`OLLAMA_ORIGINS=*`. The generated LiteLLM service binds to
`0.0.0.0:4000`; the internal Django service is configured on
`0.0.0.0:7780`. These listeners can be reached through any network interface
unless a host/network firewall blocks the source. The `OLLAMA_URL` and
`LITELLM_URL` values pointing at `127.0.0.1` are client destinations; they do
not restrict the servers' listening interfaces.

The installer's LAN firewall prompt is optional. It adds UFW allow rules for
ports 7779, 7780, 11434 and 4000 only when a non-empty LAN CIDR is supplied and
UFW is already active. Leaving the CIDR blank skips those rules; inactive UFW
produces a warning but does not enable or configure a firewall. Added allow
rules also do not remove pre-existing broad allow rules. **Do not expose ports
7780, 11434 or 4000 to the public internet, guest Wi-Fi, or untrusted networks.**
Before deployment, verify the actual listeners and effective firewall policy
with `ss -ltnp` and the host/network firewall. Restrict backend ports to the
specific trusted LAN CIDR, or change the service binding to loopback only after
testing the required LAN workflows. `OLLAMA_ORIGINS=*` relaxes browser-origin
checks; it is not authentication and does not replace network filtering.

Django's wildcard host setting is bounded by `LanHostValidationMiddleware`,
which accepts loopback/private IP addresses and local hostnames while rejecting
public DNS hosts and malformed authorities. That middleware protects Django
host validation; it does **not** protect the separate Ollama or LiteLLM
listeners. `DJANGO_ALLOWED_HOSTS` is honored as a second, exact Django host
allowlist.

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

The optional companion ecosystem can add other listeners. The native Hermes Webapp is intended for loopback `127.0.0.1:8000`; the modified Hermes WebUI is intended for loopback `127.0.0.1:8787`. The optional `hermes-lan-bridge.service` forwards TCP `0.0.0.0:8888` to the modified WebUI on `127.0.0.1:8787`, so it exposes that WebUI to the LAN and must only be enabled after its authentication is configured and the host firewall limits access to a trusted LAN/VPN. OpenCode Web is launched on `0.0.0.0:49374`; verify the authentication mechanism for the installed OpenCode version in `~/.local/state/sifo/opencode-web.log` before enabling network access, and restrict the port with a firewall. Do not expose either companion port directly to the public internet.

## Required operational safeguards

1. Keep `.env` private with mode 0600 and use a persistent high-entropy
   `DJANGO_SECRET_KEY`.
2. Keep `DJANGO_DEBUG=0`; rely on the LAN host-validation middleware and use the optional firewall CIDR restriction where appropriate.
3. The current installer binds Ollama and LiteLLM to all interfaces. Restrict
   ports 11434 and 4000 with an effective firewall rule for the intended LAN
   CIDR; do not expose them to public or untrusted networks. Treat loopback-only
   binding as a separate profile change that requires runtime verification.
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
