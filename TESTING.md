# Testing and Verification

This project is developed for GNU/Linux. Run checks in a clean virtual
environment before installing or upgrading a SIFO instance.

## Fast source checks

```bash
python3 -m compileall -q .
python3 manage.py check
python3 manage.py test brain_app --verbosity 2
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash -n install.sh
bash -n install-sifo-super-chat.sh
bash install.sh --help
bash install-sifo-super-chat.sh --help
bash -n uninstaller.sh
bash -n uninstall.sh
bash uninstall.sh --help
bash -n sifo-ctl.sh
bash sifo-ctl.sh --help
bash -n sifo-desktop.sh
bash -n sifo-control-center.sh
bash -n sifo-ecosystem.sh
bash -n sifo-system-stop.sh
python tests/check_ui_js.py  # requires Node.js for JavaScript syntax validation
```

Set a non-production test secret when running Django checks in CI:

```bash
DJANGO_SECRET_KEY=ci-only-not-for-production DJANGO_DEBUG=1 python3 manage.py check
```

## What the automated checks cover

- Django application system checks.
- Tests discovered by Django under `brain_app`, including the Ollama model-manager helper, authenticated API guard, staff-only
  action guard, and LAN login flow.
- Unit tests for installer/uninstaller safety: the six-choice main profile menu, the option-3 standalone submenu and safe handoff, default selections, language/voice-flag propagation, profile/cleanup boundaries, no arbitrary port killing, preservation of existing .env/virtualenv, optional voice download, data-preserving uninstall defaults and backup-before-purge.
- Documentation/help regression tests: README, HELP.md, the technical reference, standalone installation guide, release checklist and CLI help must describe the same six-choice menu, standalone submenu, legacy Ollama/LiteLLM profile and service-isolation contract.
- Unit tests for the Stop All helper: system/user allowlists, missing/inactive units, graceful stop, bounded SIGKILL escalation, and explicit incomplete status when the known desktop-user systemd bus is unavailable.
- Frontend contract checks for the 100-family font catalog, independent workspace/heading/monospace typography controls, font-face static URLs, selector precedence, and Indonesian/English shell/legacy labels, placeholders, tooltips and accessibility attributes.
- Installer contract checks that only the main SIFO Web UI is opened automatically. Main-installer profiles follow their documented companion-service stop policy; the dedicated standalone installer instead leaves existing Hermes Gateway/WebUIs, LAN Bridge, OpenCode, Ollama and LiteLLM services untouched. Native Hermes one-use handoff remains manual.
- Unit tests for the Mesa Vulkan driver preflight, including RADV, ANV, NVK,
  missing `vulkaninfo`, failed Vulkan queries, and fallback when a non-Mesa
  or mixed driver set is reported.
- Profile regression tests that ensure Ollama binds to loopback and does not enable wildcard CORS.
- Python source compilation.

The GitHub Actions workflow runs these checks on pushes, pull requests, and
manual dispatches. The current frontend build workflow, when triggered by frontend changes, also validates the production Vite build. The inline UI JavaScript is syntax-checked in CI after replacing Django template placeholders. See the Actions tab for the commit-specific result.

## Runtime checks still required on Debian

Automated CI does not prove that the application works with the host's
hardware, systemd, audio stack, GPU driver, Ollama installation, or local
model files. On the target Debian machine, additionally verify:

1. Install and start the application using the documented route: main installer menu option 3 then submenu option 1, or run `install-sifo-super-chat.sh` directly. Verify that existing companion services retain their prior state.
2. Run `systemctl --no-pager --full status ollama sifo-litellm sifo-super-chat`.
3. Run `curl -I http://127.0.0.1:7779/` (expect a login redirect) and exercise
   login, logout, and the UI in a browser.
4. Pull a small model and embedding model; test chat and semantic memory.
5. Confirm Ollama logs and runtime process information for the actual
   inference backend. `vulkaninfo` detecting a Mesa driver alone is not proof
   that Ollama used Vulkan.
6. Verify that a machine without a physical supported Vulkan GPU is rejected by the strict installer and that chat never silently falls back to CPU inference.
7. Exercise TTS, STT, file upload/download, backup/restore, and service control.
8. Verify that remote API requests are denied unless the caller is an
   authenticated Django staff user, and that loopback UI requests work.
9. Review service logs and confirm no API keys, credentials, or private
   document contents are exposed.

## Release gate

Do not call a release production-ready until source checks pass, the
commit-specific CI run is green, the Debian runtime checklist has been
completed, and the security review has covered every exposed route and
privileged operation. Record the hardware, Debian version, Python version,
Ollama version, model names, and test outcomes with the release.
