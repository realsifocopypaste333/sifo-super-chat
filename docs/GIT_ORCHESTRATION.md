# SIFO Three-Store Git/SQLite Orchestration

This subsystem is a local-first, deterministic memory and work ledger. It does not
need an AI request to record, synchronize, validate, or snapshot project activity.

## Stores and Git vaults

| Runtime database | Responsibility | Git repository |
|---|---|---|
| `vaults/orchestration/main.sqlite3` | Primary event ledger and entity index | `vaults/main-orchestration` |
| `vaults/orchestration/coding.sqlite3` | Durable coding notes and note outbox | `vaults/coding-orchestration` |
| `vaults/orchestration/working.sqlite3` | Real workspace sessions, file changes, snapshots, and outbox | `vaults/working-coding` |

Human-readable coding notes are also committed as Markdown in
`vaults/coding-notes`. Each SQLite Git vault stores a verified 7-Zip snapshot
and a snapshot manifest. Runtime databases remain the live source; Git snapshots
are recovery/version-history artifacts, not databases opened directly by the app.

## Automatic runtime

The installer creates and enables `sifo-git-orchestrator.service`. The main
`sifo-super-chat.service` requires it, and the complete STOP ALL helper and
uninstaller manage it as a SIFO-owned service.

For an existing installation after pulling an update, install and enable the
dedicated worker once without rerunning the full installer:

```bash
sudo bash tools/enable-git-orchestrator.sh
sudo bash sifo-ctl.sh restart-all
```

The worker runs a deterministic maintenance cycle every 15 seconds:

1. Initialize/migrate the three SQLite schemas safely.
2. Deliver pending coding and working outbox events into the primary ledger
   using stable event IDs (safe to replay after a crash).
3. Inspect active coding sessions and capture changed Git workspace files.
4. Avoid duplicate snapshots when a file's operation and content hash have not
   changed.
5. Run SQLite integrity and foreign-key checks.
6. When the store revision changes, create verified Git snapshots of all three
   SQLite stores. Snapshot attempts have bounded retry backoff.

Coding-related chat requests open or reuse one active session for the project
root. The daemon then observes the actual local Git working tree; ordinary chat
questions do not create coding sessions. Session completion can be explicit
through the management command.

## Operator checks

Run from the project root with the installed virtual environment:

```bash
venv/bin/python manage.py sifo_git_orchestrator init
venv/bin/python manage.py sifo_git_orchestrator check
venv/bin/python manage.py sifo_git_orchestrator status
```

Inspect the background worker:

```bash
sudo systemctl status sifo-git-orchestrator.service
sudo journalctl -u sifo-git-orchestrator.service -b -n 200 --no-pager
```

Manually flush outboxes or snapshot all stores:

```bash
venv/bin/python manage.py sifo_git_orchestrator sync
venv/bin/python manage.py sifo_git_orchestrator snapshot-all
```

For a coding session:

```bash
venv/bin/python manage.py sifo_git_orchestrator start-work \
  --project-root "$PWD" --goal "Describe the coding task"
```

Use the returned session ID with `auto-capture` or `finish-work`. The normal
chat integration creates/reuses a session automatically for coding-related
requests, so this manual flow is mainly for operator diagnostics and external
coding tools.

## Guarantees and boundaries

- Outbox delivery is at-least-once; the primary event ID is unique, making
  replay idempotent.
- Each database connection is short-lived; WAL, foreign keys, and a busy timeout
  are enabled consistently.
- Workspace paths are constrained to the session project root.
- Individual file snapshots and total session snapshot sizes are bounded.
- The worker does not run Git push/pull or rewrite the user's project history.
- The worker records workspace changes; it does not itself edit source files or
  replace a real editor/agent's coding operations.
- A coding session remains active until explicitly finished. Keep only one
  active session per project root; the chat integration reuses it.
- Git snapshots require the installer's `7zip` package. Failures are logged and
  retried; they do not stop the chat web service.
