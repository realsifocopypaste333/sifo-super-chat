# SIFO Super Chat — Help / Panduan Pengguna

> Documentation and UI text: CC BY-SA 4.0. Third-party components keep their own licenses; see [LICENSE.md](LICENSE.md) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

This guide describes the current Django Web UI in `brain_app/templates/brain_app/index.html`. Some older feature descriptions from earlier prototypes are intentionally not repeated because those controls are not present in the current page.

## 1. First login

1. Open `http://127.0.0.1:7779` on the server, or `http://SERVER-LAN-IP:7779` from an allowed LAN client.
2. Sign in with the Django account created during installation.
3. Use the top model selector to choose an available provider/model. The active provider/model is global for this SIFO installation.
4. Use the top voice-language selector to choose dictation and karaoke TTS language. Available languages are populated from installed Piper profiles. It does **not** translate the interface.
5. Use the theme button or UI Customizer for visual preferences.

User and staff roles are different. Staff-only controls are hidden or disabled for ordinary users. See [LAN-MULTIUSER.md](LAN-MULTIUSER.md) and [SECURITY.md](SECURITY.md).

## 2. Navigation overview

| Page | What is available now |
|---|---|
| Chat AI | Text prompt, one file attachment, current-page in-memory context, model selector, microphone dictation and karaoke playback |
| Overview | Knowledge counters, active provider and recent Git activity |
| Mind Map | Concept list and relation count; this page is not yet a spatial graph canvas |
| Debat Multi-AI | Choose at least two available models, choose 1–3 rounds, watch progress, reopen archived transcripts |
| Agent Skills | Browse and run skills; no complete visual create/edit editor yet |
| Knowledge & Files | List shared files, upload via file picker, text preview and download |
| Terminal | Staff-only terminal surface governed by server-side `CLI_MODE`; keep `restricted` |
| Ollama Model Center | Ollama health/model list, model details, pull, select and delete; privileged actions require staff |
| Voice Studio | Voice-service status and standalone TTS generation/playback |
| Pengaturan | UI preferences, one custom OpenAI-compatible endpoint and Django Admin link |

## 3. Chat

- Type a message and press **Enter** to send.
- Press **Shift+Enter** to add a newline.
- Use the attachment button to select one file to send with a prompt.
- Use the microphone button to start/stop recording; browser microphone permission and a secure context (localhost or HTTPS) are required.
- Use **Dengarkan** on an AI response to generate karaoke-style TTS.
- The chat history is held in browser memory for the active page session. Reloading the page clears this visible conversation; there is no persistent per-user conversation archive yet.
- Message content is displayed as text. A full Markdown renderer/code highlighter is not shipped in this UI yet.

## 4. Model Center and AI providers

The model selector changes the global active provider/model. Ollama models are discovered from the local Ollama service. Built-in cloud model names are currently a static catalog and require the corresponding API key on the server.

To configure one additional compatible endpoint, open **Pengaturan → Hubungkan AI API lain** as an administrator:

1. Set a display label.
2. Enter the Base URL, e.g. `https://gateway.example/v1`.
3. Enter the exact model ID.
4. Enter an API key if required.
5. Save and activate, then use **Tes koneksi**.

Only one custom endpoint can be saved at a time. The endpoint must support OpenAI Chat Completions at `POST /chat/completions`. Public endpoints require HTTPS; HTTP is allowed only for localhost/private IPs. The API key is stored server-side in `.env` with permission `0600`; it is not encrypted at rest and is never returned by the configuration GET endpoint. See [Provider Configuration](docs/PROVIDER-CONFIGURATION.md).

## 5. Debat Multi-AI

1. Enter a topic.
2. Select at least two available provider/model participants.
3. Choose 1–3 rounds and start the debate.
4. The page polls progress and renders transcript entries.
5. Open an archived debate from the history list to inspect its transcript.

Debate availability depends on the configured providers, models and network/runtime state.

## 6. Agent Skills

The page lists installed skills and lets staff run a selected skill with input. The engine supports `shell`, `python`, `prompt` and `pipeline` definitions. The full visual skill authoring/editing interface is not currently implemented, so use the documented Git/SQLite workflow and review [ORCHESTRATOR.md](ORCHESTRATOR.md).

Python skills and `CLI_MODE=open` execute with the operating-system permissions of the SIFO service account; they are not a sandbox. Keep the terminal restricted and only run trusted skill definitions.

## 7. Knowledge & Files

- Use **Unggah berkas** to select a file.
- The page lists shared files and provides text preview and download actions.
- File content is stored under the Git vault and indexed by the knowledge service.
- The current page does not expose drag-and-drop or a delete button. Destructive file actions remain privileged backend operations.

Files and knowledge are shared across authenticated accounts in this release; they are not private per-user storage.

## 8. Voice

- The top-bar voice-language selector is populated from available Piper profiles and chooses speech language for dictation and karaoke.
- **Voice Studio** reports the voice service status and can generate/play TTS.
- Offline STT/TTS requires the relevant model assets and dependencies to be installed locally.
- Administrators can add custom Piper voices: copy the .onnx model and matching .onnx.json file into models/, then register the relative path, label and language code (such as id, en, ja or en-US) in Voice Studio. Saving an existing label updates its profile. Deleting a profile never deletes the model files.
- Built-in Indonesian and English voices cannot be deleted. STT currently has one faster-whisper model; its path, CPU/CUDA device, precision and beam size can be tuned in the server .env using SIFO_WHISPER_MODEL_DIR, SIFO_WHISPER_DEVICE, SIFO_WHISPER_COMPUTE_TYPE and SIFO_WHISPER_BEAM_SIZE. Multiple STT model profiles are not supported yet. Microphone access requires localhost or HTTPS.
- If a voice model is missing, download the optional assets using the installer or follow the setup steps in [README.md](README.md).

## 9. UI Customizer and accessibility

The Customizer supports:

- Dark / Light theme.
- Violet, Blue, Emerald, Rose and Amber accents.
- Comfortable / Compact density.
- Expanded / Collapsed desktop sidebar.
- System motion / Reduced motion.

Preferences are stored in the current browser profile, not in the Django account. The drawer supports Escape to close, focus return and keyboard focus containment. This is an accessibility baseline, not a formal WCAG certification.

## 10. Security and multi-user boundaries

- All web pages and API routes require an authenticated Django session.
- Staff-only operations include provider/model configuration, model pull/delete, skill execution/management, sync, terminal and shutdown.
- The knowledge database, uploaded files, provider/model setting and service resources are shared between accounts.
- The built-in LAN listener uses HTTP. Use only a trusted isolated LAN, or put SIFO behind a trusted HTTPS reverse proxy and firewall direct access to port 7779.
- Keep `DJANGO_DEBUG=0`, `.env` permission `0600`, `CLI_MODE=restricted`, and Ollama/LiteLLM on loopback.

See [SECURITY.md](SECURITY.md), [LAN-MULTIUSER.md](LAN-MULTIUSER.md) and [docs/RELEASE-CHECKLIST.md](docs/RELEASE-CHECKLIST.md).

## 11. Troubleshooting

| Symptom | What to check |
|---|---|
| Login page or HTTP 400 | Check `DJANGO_ALLOWED_HOSTS`, host header and CSRF trusted origins |
| Model list empty | Check `systemctl status ollama`, `ollama list`, and API keys in server `.env` |
| Provider test fails | Verify Base URL, exact model ID, key, outbound network and OpenAI-compatible response |
| Chat returns provider error | Check SIFO, Ollama/LiteLLM and provider logs |
| Microphone unavailable | Grant browser microphone permission; use localhost or HTTPS |
| TTS/STT unavailable | Check Voice Studio status and installed model assets |
| File upload rejected | Check `MAX_UPLOAD_MB`, Django request limits and Nginx `client_max_body_size` |
| Terminal says blocked | Expected in `CLI_MODE=restricted`; only allowlisted commands are accepted |

## 12. Developer/API notes

API endpoints require an authenticated session and POST requests require CSRF protection. Use the current route list in [core_project/urls.py](core_project/urls.py) as the source of truth; do not assume older prototype endpoints or UI controls still exist.
