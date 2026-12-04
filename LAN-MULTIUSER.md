# SIFO LAN Multi-user Setup

## What the installer configures

The current installer can configure SIFO for a trusted LAN:

- Gunicorn WSGI server, listening on `127.0.0.1:7779` by default; it listens on `0.0.0.0:7779` only when an optional LAN hostname/IP is supplied.
- One Gunicorn worker with eight threads (modest concurrent request capacity; a single worker keeps Ollama pull-progress state consistent).
- Django allowed-host and CSRF origin lists default to localhost; optional LAN hosts are added only when supplied.
- A persistent Django secret key and `DEBUG=0`.
- Session-based login for the UI and all API endpoints.
- Django staff-only checks for privileged administration actions.
- Optional UFW rule limited to the LAN CIDR.

Ollama and LiteLLM must remain bound to loopback and are not intended to be exposed on the LAN.

## Install and configure

Run the installer on the Debian server:

```bash
sudo ./install.sh
```

The LAN IP/hostname prompt is optional. Press Enter to use local-only mode at
`http://127.0.0.1:7779`; no IP address is required. To enable access from other
devices, enter the server LAN IPv4 address or hostname (for example
`192.168.1.20` or `sifo.home`). The LAN subnet prompt is also optional; enter a
CIDR such as `192.168.1.0/24` only if you want the installer to add a UFW rule.

The installer creates the first administrator account interactively if no
Django staff account exists.

After installation, open:

- Local: `http://127.0.0.1:7779`
- LAN (only if configured during installation): `http://SERVER-LAN-IP:7779`
- User administration: `http://SERVER-LAN-IP:7779/admin/`

Sign in with the administrator account. In Django Admin, add users and set
their passwords. Do not grant staff or superuser privileges to ordinary users.
Users then sign in with their own accounts from their LAN devices.

## Firewall

If UFW is active and you supplied a LAN CIDR, the installer adds a rule for
port 7779 from that subnet. Otherwise, configure the host firewall yourself.
Example:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 7779 proto tcp
sudo ufw status
```

Do not create a general `allow 7779/tcp` rule if the server is reachable
from untrusted networks.

## Concurrent usage and current limitations

Gunicorn is configured with one worker process and eight request threads.
The single worker keeps in-memory Ollama pull-progress state consistent. This
does not guarantee eight simultaneous model inferences. Model inference is constrained by CPU, RAM, GPU VRAM, Ollama's
scheduler, and provider rate limits.

The current application has shared knowledge memory, shared uploads, and
global provider/model settings. It is suitable as a trusted shared team/home
workspace, not yet as a tenant-isolated service for unrelated users. Per-user
private workspaces, quotas, and audit logs remain future work.

## Transport encryption warning

This initial LAN listener uses HTTP. Passwords, cookies, prompts, and files
are not encrypted in transit. Use only on a trusted isolated LAN. Before
using shared Wi-Fi, guest networks, or internet access, put SIFO behind an
HTTPS reverse proxy with a certificate trusted by all client devices, and
block direct access to port 7779 except from that proxy.

## Operations

```bash
sudo systemctl status sifo-super-chat
sudo journalctl -u sifo-super-chat -f
sudo systemctl restart sifo-super-chat
```
