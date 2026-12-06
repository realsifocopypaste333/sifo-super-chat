# Backup & Restore — Karaoke TTS Engine + Complete Voice Model Picker

## Snapshot identity

- Backup branch: `backup/karaoke-full-engine-models-2026-12-06`
- Source branch: `ui/playcanvas-web-ui`
- Source snapshot commit: `41077695a31f118a4561f9c586d07911bb239a68`
- Created: 2026-12-06
- Purpose: preserve the two-line professional karaoke layout together with selectable TTS engines and all registered/installed voice models.

## What is included

### Karaoke UI
- Engine selector inside the Karaoke TTS transport row.
- Separate Model selector beside the engine selector.
- Per-engine model selection is remembered in the browser.
- The model list refreshes when the engine changes.
- Unavailable Piper profiles remain visible but are disabled.
- The selected model supplies its own language; the UI does not silently force the Voice Studio language.
- The existing stable two-line lyric viewport, in-place word highlight, playback controls, seek, volume, and playback speed remain intact.

### Engines and model inventories
- **Piper Neural**: all built-in and custom Piper voice profiles returned by Voice Studio, including availability state, language, and model path metadata.
- **eSpeak NG**: enumerates installed system voices from `espeak-ng --voices=all`, retaining each voice's exact `File` identifier and language.
- The backend validates the selected engine, model ID, availability, and language before synthesis.
- The selected voice/model ID is passed to the synthesis function for both engines.
- eSpeak NG model discovery and synthesis use argument arrays rather than shell command strings.

### Main source files in this snapshot

1. `brain_app/templates/brain_app/index.html` — engine/model controls, model catalog rendering, stored selection, and playback request.
2. `brain_app/media.py` — Piper/eSpeak NG model discovery, validation, synthesis, WAV assembly, and karaoke timeline.
3. `brain_app/views.py` — authenticated Karaoke API validation and selected-model routing.
4. `brain_app/tests.py` — backend/model API coverage.
5. `tests/check_ui_js.py` — UI DOM, API, two-line karaoke, and model-picker contracts.

## Restore only the Karaoke TTS files

From the repository directory, this restores the five source/test files listed above while preserving unrelated project files. It first saves the combined staged and unstaged diff of those files.

```bash
git fetch origin
git diff HEAD -- brain_app/templates/brain_app/index.html brain_app/media.py brain_app/views.py brain_app/tests.py tests/check_ui_js.py > /tmp/sifo-karaoke-engine-models-before-restore.patch
git restore --source=origin/backup/karaoke-full-engine-models-2026-12-06 --staged --worktree -- brain_app/templates/brain_app/index.html brain_app/media.py brain_app/views.py brain_app/tests.py tests/check_ui_js.py
sudo systemctl restart sifo-super-chat
```

The saved patch is at `/tmp/sifo-karaoke-engine-models-before-restore.patch`. Review it before reapplying any local work.

## Inspect the exact snapshot without changing files

```bash
git fetch origin
git show origin/backup/karaoke-full-engine-models-2026-12-06:brain_app/templates/brain_app/index.html
git show origin/backup/karaoke-full-engine-models-2026-12-06:brain_app/media.py
```

## Create a separate branch from this complete snapshot

This creates a separate branch at the backup snapshot; it does not reset the current branch. Commit or stash local edits first if Git reports that they would be overwritten.

```bash
git fetch origin
git switch -c restore/karaoke-full-engine-models-2026-12-06 origin/backup/karaoke-full-engine-models-2026-12-06
sudo systemctl restart sifo-super-chat
```

## Restore limitations

- This is a Git source snapshot. It does not include user databases, chat history, voice ONNX files, Piper JSON voice configs, eSpeak NG packages/voice assets, browser localStorage, or environment configuration.
- eSpeak NG remains optional. Install it separately on Debian when needed: `sudo apt install espeak-ng`.
- Piper models remain in the existing `models/` directory and registered Voice Studio profiles remain in `models/voice_profiles.json`.
- Do not use `git reset --hard` or `git clean -fd` for ordinary restores. Those commands can destroy unrelated local work or data.
