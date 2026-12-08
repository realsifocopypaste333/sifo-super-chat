# SIFO Code Studio

Code Studio is a dedicated, VSCodium-inspired local coding workspace available from the SIFO navigation menu.

## Included

- Hierarchical, collapsible Source Explorer, create-file action, filename filtering, and bounded full-source text search with clickable results.
- Multiple open editor tabs with close protection, line numbers, offline lightweight syntax coloring, dirty-state tracking, Ctrl+S, Tab/Shift+Tab indentation, Enter auto-indent, find/replace, go-to-line, and word-wrap controls.
- Git status and active-file diff, plus Output/Problems panels. Diff capture is bounded to 24,000 characters, uses no shell, and disables external textconv helpers.
- A bounded project task runner for Django system checks and full Django tests, focused Code Studio tests, Python compilation, frontend production build, and Git whitespace checks. Commands are fixed by SIFO, run without a shell, require an active coding session, have per-task timeouts, bounded output capture, and terminate remaining child processes on timeout. Results are written to the active Working SQLite session as verification events.
- A live LSP availability indicator and per-file diagnostics. Diagnostics are recorded as verification events when a coding session is active.
- A Run LSP diagnostics action backed by the existing native LSP bridge. SIFO detects installed language-server executables; it does not install them automatically.
- A selectable team of 2–8 configured AI models. The team runs sequentially through the existing AI Collaborator engine, so role assignment, OpenCode Skills, LSP tools, provider configuration, transcript storage and collaborator memory remain shared.
- A reviewed AI patch workflow: agents are prompted to provide single-file unified diffs, and the latest diff can be imported directly from the agent feed. Code Studio validates path safety and `git apply --check`, then applies only after an explicit confirmation. The latest agent diff can be imported from the feed. Safe source-file creation is supported by Explorer and non-executable `100644` new-file patches. Deletions, multiple files, binary patches, renames, executable/symlink mode changes, secrets, protected folders and symlinks are rejected. Pre/post snapshots are recorded; if post-snapshot recording fails, the patch is reversed when possible.
- A coding session linked to the existing three-store Git/SQLite orchestrator. Starting a session retrieves related coding history; explicit file saves record pre-edit and post-edit snapshots in the Working store; finishing a session performs the existing bounded Git workspace capture.
- An explicit “Save as coding note” action that writes to the Coding Notes SQLite store and its Git repository. Outbox synchronization updates the primary orchestration ledger.

## File safety

- Only UTF-8 source/text files are editable in the browser editor. New files can be created only inside existing safe repository directories; file deletion and directory creation are not exposed.
- Files are limited to 512,000 bytes. Secret files, databases, vaults, dependencies, build output and symlink paths remain excluded by the existing workspace policy.
- Save uses the SHA-256 observed when the file was opened. If the on-disk file changes meanwhile, save is rejected rather than overwriting concurrent work.
- Saving and patch application are user actions. AI agents do not silently write files. An approved unified diff is applied by a fixed `git apply` invocation after validation; arbitrary shell commands are never accepted.
- Changes are recorded in the Working SQLite store before and after the explicit save. The existing finish-session capture scans the repository Git working tree, so pre-existing dirty Git files may also be included in the session capture.

## Scope

This is a lightweight browser IDE inspired by VSCodium, not a full VSCodium distribution. It does not currently provide the VS Code extension marketplace, debugger, arbitrary integrated shell, or full Monaco/CodeMirror editing engine. The editor remains a lightweight native text editor with syntax-color overlay rather than a complete VS Code language client. The existing SIFO System Terminal remains a separate navigation module. The editor's syntax coloring is local and intentionally lightweight.

Open **Code Studio** from the main SIFO navigation. Start a coding session before saving source changes.
