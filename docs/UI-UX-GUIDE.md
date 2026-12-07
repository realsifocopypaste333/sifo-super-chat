# SIFO Super Chat — UI/UX Guide

This guide describes the current React shell and its embedded Django workspace on `master`. It intentionally distinguishes shipped behavior from work that is still planned.

## Product direction

SIFO is a local-first AI workspace for GNU/Linux. The interface uses a desktop workspace pattern: a persistent top bar, grouped navigation, a scrollable page workspace, and a contextual settings drawer. On small screens the sidebar becomes an off-canvas navigation panel.

## Visual system

- **Surfaces:** layered background, surface, elevated surface and card surfaces.
- **Typography:** configurable workspace/body font from the 100-family local catalog or system fonts, separate heading and monospace/code families, adjustable content size/weight/style/line height/letter spacing/paragraph spacing, and a live preview. The same content typography settings are applied to the React shell and embedded Django workspace; code sizing and Karaoke/TTS typography remain independent.
- **Shape:** consistent 10–16 px rounded controls/cards.
- **Accent:** Violet by default; Blue, Emerald, Rose and Amber are available.
- **Themes:** Dark and Light.
- **Density:** Comfortable and Compact.
- **Motion:** follows the operating-system preference by default; users can explicitly reduce motion.
- **Layout:** desktop sidebar can collapse; mobile navigation becomes a drawer.

The UI Customizer stores preferences in browser `localStorage`. Workspace typography settings are applied to both the React shell and embedded Django workspace. These settings are local to the browser profile and are not synced to a Django account or other devices.

## Main navigation

| Destination | Current behavior |
|---|---|
| Chat AI | Text/file requests, model selector, microphone dictation and karaoke playback; conversation sessions/messages persist per authenticated user in SQLite and appear in the history drawer |
| Overview | Knowledge counters, selected provider and recent Git activity |
| Mind Map | Concept list and relation count; not yet a spatial graph canvas |
| Debat Multi-AI | Participant selection, round count, progress polling, transcript and history |
| Agent Skills | Browse and run skills; full visual authoring/editor is not yet implemented |
| Knowledge & Files | List, upload, text preview and download shared files |
| Terminal | Staff-only command UI; server policy is controlled by `CLI_MODE` |
| Ollama Model Center | Ollama status, model listing, details, pull, select and delete |
| Voice Studio | Piper voice catalog, profile add/update/remove, voice preview, Whisper availability status |
| Pengaturan | UI preferences, custom OpenAI-compatible endpoint setup and Django Admin link |

## Interaction and keyboard behavior

- **Chat:** Enter sends; Shift+Enter inserts a newline. The composer grows up to its configured height.
- **Navigation:** the top-left button collapses the desktop sidebar or opens/closes mobile navigation.
- **Customizer:** open from the top bar or Settings; Escape closes it; Tab and Shift+Tab stay inside the drawer; focus returns to the trigger after closing.
- **Voice:** the top-bar voice-language selector is populated from installed Piper profiles and controls dictation/karaoke speech language. It does not translate the UI.
- **Model selection:** changing the model updates the global provider/model setting. It is not a private per-user preference.
- **Privileged actions:** staff-only controls are disabled or hidden for ordinary authenticated users. Backend authorization remains authoritative.

## Accessibility baseline

- Semantic buttons, labels, navigation landmarks and page headings.
- Visible keyboard focus indicators.
- Live status regions for asynchronous actions.
- Accessible names on icon-only controls.
- Customizer dialog semantics, inert background state, Escape close and focus containment.
- Reduced-motion preference and responsive mobile navigation.

This is a baseline, not a formal WCAG conformance claim. Screen-reader testing, color-contrast measurements and full keyboard-only browser testing remain release tasks.

## Known UX gaps (not represented as finished)

1. **Conversation management:** conversation sessions and messages are persisted per authenticated user in SQLite and exposed in the chat-history drawer. Search, rename and archive are not currently provided.
2. **Markdown rendering:** chat content is rendered as text, not a complete safe Markdown renderer with code highlighting, tables and copy-code controls.
3. **Mind Map visualization:** the current page renders concept rows and counts, not an interactive spatial node/edge graph.
4. **Skills authoring:** API capabilities exist, but the UI is currently a browser/runner rather than a full create/edit/version editor.
5. **Provider catalog:** multiple named Custom AI profiles can be saved (up to 100), with add, activate and delete actions. One profile is active at a time; in-place edit and failover across profiles are not implemented.
6. **Interface translation:** the ID/EN dictionary is applied to the React shell and embedded legacy workspace, including navigation labels, static controls, placeholders, document titles, tooltips and accessibility attributes. Chat/model responses, user-authored content, filenames and external provider output remain unchanged by design; voice/dictation language is managed separately.
7. **Live status:** service health and model pull status refresh when the relevant page is loaded or refreshed; there is no global real-time system-health center.
8. **Voice management:** multiple Piper voice profiles are now supported; STT still uses one Whisper model and has no model catalog.
9. **Browser verification:** automated JavaScript syntax checks do not replace browser visual, responsive, keyboard, screen-reader and end-to-end tests.

## Recommended next UX milestones

- Add conversation search, rename and archive actions to the existing owner-scoped conversation history.
- Add safe Markdown rendering and accessible code blocks.
- Build a real graph visualization with keyboard-accessible node details and list fallback.
- Add a complete skill editor with validation, diff preview and run history.
- Add in-place editing and optional failover policies to the existing multi-profile Custom AI manager.
- Add a multi-model STT catalog and managed download/verification UI.
- Add browser-based language snapshots and coverage checks for newly introduced visible strings, tooltips and accessibility labels.
- Add browser automation for desktop/mobile flows and accessibility checks.

Do not claim a gap above is complete until its implementation and tests are merged.
