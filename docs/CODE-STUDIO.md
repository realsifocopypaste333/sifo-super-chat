# SIFO Code Studio

Code Studio is a dedicated, VSCodium-inspired local coding workspace available from the SIFO navigation menu.

## Included

- Hierarchical, collapsible Source Explorer, create-file action, filename filtering, and bounded full-source text search with clickable results.
- Multiple open editor tabs with close protection and a Monaco Editor-powered editing surface: language-aware syntax, minimap, folding, bracket-pair colorization, sticky scroll, inline suggestions, parameter hints, smooth cursor, word wrapping, dirty-state tracking, Ctrl+S, find/replace, go-to-line, and fallback to the built-in editor if the Monaco CDN is unavailable.
- Git status and active-file diff, plus Output/Problems panels. Diff capture is bounded to 24,000 characters, uses no shell, and disables external textconv helpers.
- A bounded project task runner for Django system checks and full Django tests, focused Code Studio tests, Python compilation, frontend production build, and Git whitespace checks. Commands are fixed by SIFO, run without a shell, require an active coding session, have per-task timeouts, bounded output capture, and terminate remaining child processes on timeout. Results are written to the active Working SQLite session as verification events.
- A live LSP availability indicator and per-file diagnostics. LSP errors, warnings, information and hints are rendered as native Monaco editor markers and are cleared/restored when switching files. Diagnostics are recorded as verification events when a coding session is active.
- A Run LSP diagnostics action backed by the existing native LSP bridge. SIFO detects installed language-server executables; it does not install them automatically.
- A selectable team of 2–8 configured AI models. The team runs sequentially through the existing AI Collaborator engine, so role assignment, OpenCode Skills, LSP tools, provider configuration, transcript storage and collaborator memory remain shared.
- A reviewed AI patch workflow: agents are prompted to provide single-file unified diffs, and the latest diff can be imported directly from the agent feed. Code Studio validates path safety and `git apply --check`, then applies only after an explicit confirmation. The latest agent diff can be imported from the feed. Safe source-file creation is supported by Explorer and non-executable `100644` new-file patches. Deletions, multiple files, binary patches, renames, executable/symlink mode changes, secrets, protected folders and symlinks are rejected. Pre/post snapshots are recorded; if post-snapshot recording fails, the patch is reversed when possible.
- A coding session linked to the existing three-store Git/SQLite orchestrator. Starting a session retrieves related coding history; explicit file saves record pre-edit and post-edit snapshots in the Working store; finishing a session performs the existing bounded Git workspace capture.
- An explicit “Save as coding note” action that writes to the Coding Notes SQLite store and its Git repository. Outbox synchronization updates the primary orchestration ledger.

## File safety

- Only UTF-8 source/text files are editable in the browser editor. New files can be created only inside existing safe repository directories; file deletion and directory creation are not exposed.
- Files are limited to 512,000 bytes. Secret files, databases, vaults, dependencies, build output and symlink paths remain excluded by the existing workspace policy.
- Save uses the SHA-256 observed when the file was opened. If the on-disk file changes meanwhile, save is rejected rather than overwriting concurrent work.
- Manual patch application always requires explicit review and confirmation. The **Autonomous coding loop is disabled by default**; enabling it is an explicit opt-in to apply only validated single-file text patches and run the fixed allow-listed checks (with up to two repair cycles). Patch application uses a fixed `git apply` invocation after validation; arbitrary shell commands are never accepted.
- Changes are recorded in the Working SQLite store before and after the explicit save. The existing finish-session capture scans the repository Git working tree, so pre-existing dirty Git files may also be included in the session capture.

## Scope

This is a VSCodium-inspired browser IDE, not a full VSCodium distribution. Monaco is loaded from the pinned Monaco Editor 0.52.2 CDN build, with the native editor retained as a fallback when the CDN is unavailable. Monaco provides the editing surface and built-in language features; the existing SIFO LSP bridge remains responsible for project-specific diagnostics. The VS Code extension marketplace and full VS Code extension-host compatibility are not provided. The existing SIFO System Terminal remains a separate navigation module; arbitrary shell execution is not exposed through the AI patch workflow.

Open **Code Studio** from the main SIFO navigation. Start a coding session before saving source changes.
