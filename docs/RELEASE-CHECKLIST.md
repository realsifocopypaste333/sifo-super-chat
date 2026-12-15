# SIFO Super Chat — Release & Verification Checklist

This checklist is the release gate for a release-candidate branch targeting `master`. A green source CI is necessary but does not prove that a target Debian host, GPU, audio devices, or external provider works.

## 1. Repository integrity

- [ ] Confirm the release candidate is based on the latest `master`.
- [ ] Confirm the release diff contains only reviewed changes and `master` is updated only through an approved merge.
- [ ] Review the branch diff and commit history.
- [ ] Check for secrets, local databases, model weights, logs and generated uploads in the diff.
- [ ] Confirm license and third-party notices for added dependencies/assets.

## 2. Automated checks

Run in a clean virtual environment:

```bash
python3 -m pip install -r requirements.txt
bash -n install.sh
bash -n sifo-ctl.sh
bash -n sifo-desktop.sh
python3 -m compileall -q .
DJANGO_SECRET_KEY=ci-only-not-for-production DJANGO_DEBUG=1 python3 manage.py check
DJANGO_SECRET_KEY=ci-only-not-for-production DJANGO_DEBUG=1 python3 manage.py test brain_app --verbosity 2
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

- [ ] Latest commit-specific GitHub Actions run is green.
- [ ] No tests are skipped unexpectedly.
- [ ] Provider tests cover valid/invalid URLs, secret persistence, key non-disclosure, missing keys, error status and OpenAI-compatible request format.
- [ ] Django tests cover login, anonymous access, staff-only routes, CSRF, malformed JSON and size limits.
- [ ] UI JavaScript syntax check passes after Django template substitution (`python tests/check_ui_js.py`).
- [ ] Shell syntax checks cover `install.sh`, `install-sifo-super-chat.sh`, `uninstaller.sh`, `uninstall.sh`, `sifo-ctl.sh`, `sifo-desktop.sh`, `sifo-control-center.sh`, `sifo-ecosystem.sh`, and `sifo-system-stop.sh`.
- [ ] UI API route references resolve to registered views.

## 3. Browser UI/UX

- [ ] Login/logout and expired-session behavior.
- [ ] Installer browser launch: only `http://127.0.0.1:7779/` opens in a graphical desktop session; headless/SSH sessions do not launch a browser; Hermes/OpenCode companion URLs are never auto-opened.
- [ ] All sidebar destinations open without console errors.
- [ ] Desktop expanded/collapsed sidebar and mobile drawer.
- [ ] Dark/light, all accent colors, density, reduced motion and reset preferences.
- [ ] Customizer keyboard focus, Escape close, focus return and screen-reader labels.
- [ ] Switch ID / EN and verify shell/legacy labels, headings, placeholders, title/data tooltips, aria-label/aria-description/aria-valuetext and dynamically rendered controls; confirm chat/model/user content is not rewritten.
- [ ] Workspace typography: body, heading and monospace selectors each visibly change their intended targets; verify font-face requests resolve under `/static/brain_app/frontend/fonts/tts/`; verify font size/weight/style/line-height/letter-spacing/paragraph-spacing, live preview and reset behavior.
- [ ] Karaoke/TTS typography remains independently configurable from workspace typography; verify system-font fallback when cached WOFF2 assets are unavailable offline.
- [ ] Chat send, Shift+Enter, file attachment, errors and model switching.
- [ ] Debate participant validation, live progress, transcript and history.
- [ ] File upload, preview, download and rejected oversized file.
- [ ] Ollama pull progress, details, select and delete permissions.
- [ ] Voice Studio: add/update/remove custom Piper profile, preview selected profile, built-in protection, missing model and invalid path states.
- [ ] Chat karaoke uses the selected voice and repeated phrases highlight the correct text offsets.
- [ ] Microphone permission, STT, missing Whisper model and invalid audio states.
- [ ] Staff and ordinary-user screens differ correctly.
- [ ] No broken layout at 360 px, 768 px, 1024 px and wide desktop.
- [ ] No XSS from user messages, file names, skill names or provider labels.
- [ ] Keyboard-only and screen-reader smoke test.

## 4. Provider integration

- [ ] Ollama local chat and embedding.
- [ ] LiteLLM authentication and configured model aliases.
- [ ] Each cloud provider with a valid test key (never commit keys).
- [ ] Custom endpoint: save, reload service, verify key still works, test connection, send chat, test wrong key/model and unreachable host.
- [ ] Confirm custom endpoint uses HTTPS when public and only private/local HTTP where allowed.
- [ ] Confirm the UI does not echo or return stored API keys.
- [ ] Confirm no provider secret appears in browser storage, logs or Git.

## 5. Debian host integration

Record actual host facts: Debian release, kernel, CPU, RAM, GPU, Mesa driver, Python, Ollama, browser and model versions.

- [ ] Fresh install and upgrade path.
- [ ] `sudo bash install.sh --help` and `sudo bash install-sifo-super-chat.sh --help` run without a TTY; verify `--lang=id|en`, `--skip-voice` and `sifo-ctl.sh --help`.
- [ ] Verify the main installer always uses the fixed SIFO Core profile and exposes no companion-installation menu.
- [ ] Verify `sudo bash install.sh` installs SIFO Super Chat + Ollama Vulkan + LiteLLM and reuses an existing Ollama binary and model store.
- [ ] Verify existing Ollama model tags are never removed or replaced, and existing tags are skipped rather than downloaded again.
- [ ] Verify an identical SIFO-owned Vulkan drop-in is not rewritten and an active Ollama service is not restarted; a changed SIFO-owned drop-in is backed up before one required restart.
- [ ] Verify a matching existing `sifo-litellm.service` unit is preserved and an already-active LiteLLM service is not restarted unnecessarily.
- [ ] Verify Hermes, OpenCode and LAN Bridge are not installed, stopped, disabled or modified by the main installer; verify `socat` is not an installation dependency.
- [ ] Verify the separate `install-sifo-super-chat.sh` route remains SIFO-only without adding Ollama or LiteLLM.
- [ ] Verify Stop All and desktop shortcut across system/user systemd scopes; absent units are reported as missing and an unavailable known user bus is reported as incomplete rather than success.
- [ ] Existing .env backup and virtualenv preservation; existing service-unit backup.
- [ ] Port 7779 occupied by an unrelated process: installer must not kill it.
- [ ] Uninstaller default and --yes preserve project data; --purge creates a complete protected backup first.
- [ ] Uninstaller restores/removes only SIFO-owned Ollama backend drop-in and leaves Ollama/model store installed.
- [ ] Existing configuration backup and restore.
- [ ] systemd service start/stop/restart and journal logs.
- [ ] Verify actual Ollama, LiteLLM, Django and web listeners with `ss -ltnp`; the current installer binds ports 7779, 7780, 11434 and 4000 to all interfaces.
- [ ] Verify an effective host/network firewall restricts ports 7780, 11434 and 4000 to the intended trusted LAN CIDR; confirm no pre-existing broad allow rule overrides it. The installer only adds UFW CIDR allow rules when a CIDR is supplied and UFW is already active.
- [ ] If the deployment is intended to be local-only, change the Ollama/LiteLLM service bindings to loopback in the managed profile and verify the actual listeners after restart; do not assume `OLLAMA_URL=127.0.0.1` changes the Ollama server bind.
- [ ] SIFO web listener is reachable only on intended LAN interfaces/subnet.
- [ ] HTTPS reverse proxy and firewall; direct port 7779 blocked when proxy is used.
- [ ] SQLite integrity, orchestrator check/sync, Git vault snapshot and restore.
- [ ] TTS/STT with real audio hardware and downloaded models.
- [ ] GPU inference validated from Ollama/runtime logs; Vulkan preflight alone is not proof of GPU inference.
- [ ] A host without a supported physical Vulkan GPU is rejected by the strict installer; no silent CPU inference fallback is accepted.

## 6. Security and privacy

- [ ] Keep `DJANGO_DEBUG=0`, exact allowed hosts, persistent high-entropy secret and `.env` mode 0600.
- [ ] Keep `CLI_MODE=restricted`.
- [ ] Verify every API route has authentication and correct staff authorization.
- [ ] Verify Ollama/LiteLLM are reachable only from the intended trusted LAN CIDR and are blocked from public, guest and untrusted networks; the current installer binds backend listeners to all interfaces, so this requires a verified host/network firewall.
- [ ] Verify reverse proxy TLS and secure cookie settings for HTTPS deployments.
- [ ] Review shared workspace warning: knowledge, files and provider/model config are not isolated by account.
- [ ] Do not expose this version to mutually untrusted tenants or public internet.

## 7. Release decision

A release may be called verified only when the latest CI is green, browser tests pass, target Debian runtime checks are recorded, provider integration is tested, and the security review is complete. Until then, describe the state as **development / integration pending**, not production-ready.
