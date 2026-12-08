# SIFO Code Studio

Code Studio is a dedicated, VSCodium-inspired local coding workspace available from the SIFO navigation menu.

## Included

- Source Explorer and bounded file search over the SIFO repository.
- Multiple open editor tabs, line numbers, offline lightweight syntax coloring, dirty-state tracking and Ctrl+S.
- A Git status panel and Output/Problems panels.
- A Run LSP diagnostics action backed by the existing native LSP bridge. SIFO detects installed language-server executables; it does not install them automatically.
- A selectable team of 2–8 configured AI models. The team runs sequentially through the existing AI Collaborator engine, so role assignment, OpenCode Skills, LSP tools, provider configuration, transcript storage and collaborator memory remain shared.
- A coding session linked to the existing three-store Git/SQLite orchestrator. Starting a session retrieves related coding history; explicit file saves record pre-edit and post-edit snapshots in the Working store; finishing a session performs the existing bounded Git workspace capture.
- An explicit “Save as coding note” action that writes to the Coding Notes SQLite store and its Git repository. Outbox synchronization updates the primary orchestration ledger.

## File safety

- Only existing UTF-8 source/text files are editable in the browser editor.
- Files are limited to 512 KiB. Secret files, databases, vaults, dependencies, build output and symlink paths remain excluded by the existing workspace policy.
- Save uses the SHA-256 observed when the file was opened. If the on-disk file changes meanwhile, save is rejected rather than overwriting concurrent work.
- Saving is a user action. AI agents inspect source and return findings or proposed patches; they do not silently write files or execute arbitrary shell commands.
- Changes are recorded in the Working SQLite store before and after the explicit save. The existing finish-session capture scans the repository Git working tree, so pre-existing dirty Git files may also be included in the session capture.

## Scope

This is a lightweight browser IDE inspired by VSCodium, not a full VSCodium distribution. It does not currently provide the VS Code extension marketplace, debugger, arbitrary integrated shell, or full Monaco/CodeMirror editing engine. The existing SIFO System Terminal remains a separate navigation module. The editor's syntax coloring is local and intentionally lightweight.

Open **Code Studio** from the main SIFO navigation. Start a coding session before saving source changes.
