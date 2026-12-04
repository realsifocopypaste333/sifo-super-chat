# Voice Studio — Piper & Whisper Management

Voice Studio provides a safe UI for registering multiple Piper TTS models while keeping model binaries under administrator control.

## Piper voice file layout

A Piper voice requires both files: voice-name.onnx and voice-name.onnx.json.

Copy them into the project models/ directory. Subdirectories are supported, for example models/voices/id/voice-name.onnx. The path entered in the UI must be relative to models/, never an absolute path.

The backend resolves the path and rejects traversal, symlinks escaping the models directory, non-ONNX files, missing models and missing JSON metadata.

## Add or update a profile

1. Sign in as a Django staff user.
2. Open Voice Studio → Katalog suara.
3. Enter a display label, language (id or en) and relative ONNX path.
4. Select Simpan profil.
5. Choose the new voice in the TTS preview and generate audio.

Saving the same label updates that profile ID. A new label creates another profile. The registry is stored in models/voice_profiles.json with restrictive file permissions and atomic replacement.

## Remove a profile

Use Hapus beside a custom profile. This removes only its registry entry and in-memory voice cache. The ONNX files remain on disk. Built-in Indonesian and English profile IDs are protected.

## Chat playback

Voice Studio stores the selected voice ID in the current browser's local storage, separately for each installed language code. Chat karaoke playback uses that selection. The selection is browser-local, not a shared server preference.

## STT status and limitations

Speech-to-text currently uses one faster-whisper model from models/faster-whisper-small with CPU/int8 inference. Voice Studio reports whether it is available. A multi-model STT catalog, GPU STT selector, upload/download manager and automatic voice discovery are not implemented yet.

## API

- GET /api/suara/voices/ — authenticated voice catalog and service status.
- POST /api/suara/voices/save/ — staff-only profile add/update.
- POST /api/suara/voices/delete/ — staff-only custom profile removal.
- POST /api/suara/tts/ — synthesize one WAV, optional voice_id.
- POST /api/suara/karaoke/ — synthesize WAV plus phrase timeline, optional voice_id.

All write APIs require an authenticated staff session and CSRF protection. Voice profiles are configuration, not a way to upload executable code. Only trusted Piper model files should be installed on the server.
