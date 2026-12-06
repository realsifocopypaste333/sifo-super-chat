# Backup & Restore — Karaoke TTS Engine + Full Model Picker

## Snapshot identity

- Backup branch: `backup/karaoke-engine-model-picker-2026-12-06`
- Source branch: `ui/playcanvas-web-ui`
- Source commit (CI passed): `ab65dda9a8819a7ed46fdab78e925afad5b24174`
- Created: 2026-12-06
- Purpose: preserve the stable two-line Karaoke TTS panel, selectable TTS engines, and the full inventory of registered/installed voice models.

## What this backup contains

### Karaoke panel
- Separate **Engine** and **Model** selectors inside the Karaoke TTS controls.
- The selected model is remembered independently for each engine in browser localStorage.
- Changing engine reloads the corresponding model list.
- Model language is taken from the selected model and sent with the synthesis request.
- Unavailable model profiles remain visible but disabled; the UI does not silently choose a different model.
- The existing stable two-line lyrics, in-place word highlighting, seek, play/pause/stop, volume, and speed controls are retained.

### Engine and model inventory
- **Piper Neural** lists all built-in and custom Piper profiles registered in Voice Studio. Each profile includes its language and availability; missing ONNX/config pairs appear disabled.
- **eSpeak NG** enumerates installed voice files using `espeak-ng --voices=all` and retains the exact `File` identifier used by the synthesis command.
- MBROLA voice entries are marked unavailable unless the `mbrola` runtime is present.
- The authenticated Karaoke API validates the exact selected model ID, engine, availability, and language before synthesis.
- The selected voice/model ID is passed to the backend for both Piper and eSpeak NG.

## Source files included in this snapshot

1. `brain_app/templates/brain_app/index.html` — Karaoke Engine/Model selectors, model-list rendering, per-engine preferences, and playback request.
2. `brain_app/media.py` — Piper profile inventory, eSpeak NG voice enumeration, exact model resolution, WAV synthesis, and karaoke timeline.
3. `brain_app/views.py` — authenticated API validation and routing to the selected engine/model.
4. `brain_app/tests.py` — tests for model inventory, exact model routing, language matching, and invalid models.
5. `tests/check_ui_js.py` — UI contracts for Engine/Model selectors and stable two-line karaoke behavior.

## Restore only the Karaoke Engine/Model feature files

Run from the repository directory. This restores only the five files above and preserves unrelated project files. The combined staged and unstaged diff is saved first.

```bash
git fetch origin
git diff HEAD -- brain_app/templates/brain_app/index.html brain_app/media.py brain_app/views.py brain_app/tests.py tests/check_ui_js.py > /tmp/sifo-karaoke-engine-model-before-restore.patch
git restore --source=origin/backup/karaoke-engine-model-picker-2026-12-06 --staged --worktree -- brain_app/templates/brain_app/index.html brain_app/media.py brain_app/views.py brain_app/tests.py tests/check_ui_js.py
sudo systemctl restart sifo-super-chat
```

The pre-restore patch is saved at `/tmp/sifo-karaoke-engine-model-before-restore.patch`. Review it before reapplying any local edits.

## Inspect the backup without changing the working tree

```bash
git fetch origin
git show origin/backup/karaoke-engine-model-picker-2026-12-06:brain_app/templates/brain_app/index.html
git show origin/backup/karaoke-engine-model-picker-2026-12-06:brain_app/media.py
```

## Create a separate branch from this complete snapshot

This keeps the current branch pointer unchanged. Commit or stash local edits first if Git reports that they would be overwritten.

```bash
git fetch origin
git switch -c restore/karaoke-engine-model-picker-2026-12-06 origin/backup/karaoke-engine-model-picker-2026-12-06
sudo systemctl restart sifo-super-chat
```

## Restore limitations and dependencies

- This is a Git source snapshot. It does not contain user databases, chat history, browser localStorage, environment configuration, Piper ONNX weights, Piper JSON voice configs, or eSpeak NG system packages.
- Existing Piper model files remain in the local `models/` directory; custom voice registrations remain in `models/voice_profiles.json`.
- eSpeak NG is optional on Debian. Install it separately when needed: `sudo apt install espeak-ng`.
- MBROLA voices become selectable only when the `mbrola` runtime is installed.
- Do not use `git reset --hard` or `git clean -fd` for ordinary restore operations; they can destroy unrelated local work or data.
