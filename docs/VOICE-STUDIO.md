# Voice Studio — Piper & Whisper Management

Voice Studio includes a multilingual Piper catalog sourced from the official `rhasspy/piper-voices` Hugging Face repository.

## Search and download voices

1. Sign in as a Django staff user.
2. Open Voice Studio → Katalog suara.
3. Search by voice name or language, or filter by language.
4. Select **Unduh**. SIFO downloads the ONNX model and its matching `.onnx.json` metadata into `models/piper/<language>/`, verifies the published MD5 checksums, and registers the voice automatically.
5. Choose the language and voice in the TTS Studio or chat karaoke player.

The catalog lists the available languages, voice variants, quality labels, speaker counts, and approximate model sizes. Model binaries are not downloaded until the administrator explicitly selects a voice. The first catalog load requires internet access from the SIFO server; installed voices work offline afterwards.

Piper voice models are provided by the upstream project and retain their upstream licenses and model terms. Review the model card/license before deployment.

## Local/custom Piper profiles

Administrators can still register trusted local models manually. A Piper voice requires both `voice-name.onnx` and `voice-name.onnx.json`. Copy them into `models/`, then register the relative ONNX path in Voice Studio.

The backend resolves the path and rejects traversal, symlinks escaping the models directory, non-ONNX files, missing models and missing JSON metadata. Profiles are stored in `models/voice_profiles.json` with restrictive file permissions and atomic replacement.

Removing a custom profile removes only its registry entry and in-memory voice cache. It does not delete model files.

## Languages and chat playback

The TTS language selector is populated from installed voice profiles, including language-region variants such as `id_ID`, `en_US`, and `ja_JP`. Chat speech-recognition language codes are kept in their short language-family form where required by the STT engine.

The selected voice ID is stored in the current browser's local storage, separately for each language code. Chat karaoke playback uses that selection. The selection is browser-local, not a shared server preference.

## STT status and limitations

Speech-to-text currently uses faster-whisper with the configured model/device settings. Voice Studio reports whether the configured model is available. A multi-model STT catalog and STT model download manager are separate from the Piper TTS catalog.

## API

- GET `/api/suara/voices/` — authenticated installed voice catalog and service status.
- GET `/api/suara/voices/catalog/?q=&language=` — authenticated search of the upstream Piper catalog.
- POST `/api/suara/voices/download/` — staff-only download/install by official catalog key.
- POST `/api/suara/voices/save/` — staff-only local profile add/update.
- POST `/api/suara/voices/delete/` — staff-only custom profile removal.
- POST `/api/suara/tts/` — synthesize one WAV, optional voice ID.
- POST `/api/suara/karaoke/` — synthesize WAV plus phrase timeline, optional voice ID.

All write APIs require an authenticated staff session and CSRF protection. The download endpoint accepts a catalog key only; it never accepts arbitrary URLs or filesystem paths.
