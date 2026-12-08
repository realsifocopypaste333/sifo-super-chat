# Three-store Git + SQLite Orchestrator

This architecture is additive. The existing SIFO application database and
`sifo_orchestrator` commands remain unchanged.

## Responsibilities

1. **Primary ledger** — `vaults/orchestration/main.sqlite3`. It is the single
   coordination ledger: an append-only, idempotent event journal plus the
   latest entity pointer. It does not duplicate chat transcripts or source files.
2. **Coding notes** — `vaults/orchestration/coding.sqlite3`. Stores searchable
   coding-note metadata/body and an outbox. Durable Markdown copies are committed
   to the local Git repository `vaults/coding-notes`.
3. **Real working state** — `vaults/orchestration/working.sqlite3`. Stores
   work sessions, relative file paths, SHA-256 fingerprints, test outcomes and
   an outbox. Actual source code remains in the real local project directory;
   this store records what was actually present and never pretends a database
   record itself changed source code.

## Consistency

Each secondary database writes its domain record and outbox event in one local
SQLite transaction. The sync operation copies each event to the primary ledger
using the same UUID as its idempotency key, commits the primary transaction,
then marks the source outbox delivered. A crash between those steps causes a
safe replay, not a duplicate event. Remote Git pull/push is never automatic.

## Resource and safety properties

- SQLite connections are opened per operation and always closed in `finally`.
- WAL, foreign keys, a bounded busy timeout and explicit write transactions.
- No persistent connection pool, daemon thread, polling loop or unbounded cache.
- Outbox sync is bounded (default 200 events per store; maximum 2,000).
- File tracking rejects paths that resolve outside the selected project root.
- File snapshots are bounded to 2 MiB per file and 50 MiB per work session.
  Binary/large artifacts should stay in the filesystem; the DB captures source
  bytes only for explicitly recorded changes.
- The three runtime databases and their WAL/SHM files are local user data and
  must not be committed to the application source repository.

## Initial commands

```bash
python manage.py sifo_git_orchestrator init
python manage.py sifo_git_orchestrator check
python manage.py sifo_git_orchestrator status
python manage.py sifo_git_orchestrator search-context --query "SQLite outbox coding"
python manage.py sifo_git_orchestrator sync
python manage.py sifo_git_orchestrator snapshot-primary
```

Add a coding note:

```bash
python manage.py sifo_git_orchestrator add-note \
  --project sifo-super-chat --title "SQLite transaction review" \
  --body "Use bounded transactions and idempotent outbox delivery."
```

Track real local work:

```bash
python manage.py sifo_git_orchestrator start-work \
  --project-root "$PWD" --goal "Fix and test the coding workflow"
# Copy the returned session_id, then record real files after editing/testing:
python manage.py sifo_git_orchestrator record-file \
  --session SESSION_ID --path brain_app/services.py --operation modified
python manage.py sifo_git_orchestrator finish-work --session SESSION_ID
```

The working store is an audit/coordination ledger, not a code editor or sandbox.
Actual edits and test execution must be performed by the local coding workflow.


## Primary ledger Git recovery point

Run `snapshot-primary` after a meaningful milestone. It first drains both outboxes,
then uses SQLite's online backup API, verifies database integrity, creates and
verifies a 7-Zip archive, writes a SHA-256 manifest, and commits the archive plus
manifest to the local `vaults/orchestration-ledger` Git repository. This is a
local recovery point, not an off-device backup; no remote is pushed automatically.


## Automatic workspace capture

When a work session is completed, the orchestrator reads Git's local working-tree
status and automatically captures created, modified and deleted files into the
working SQLite store. It uses bounded per-file/per-session snapshot limits and
returns any skipped files with reasons. This is a one-shot scan at session finish,
not a permanent file watcher or background polling process. To capture earlier,
run `python manage.py sifo_git_orchestrator auto-capture --session SESSION_ID`.


## Automatic context recall

Starting a work session searches recent coding notes and the primary event journal
for overlapping technical terms from the goal. It returns a small ranked context
bundle to the caller. Normal chat and AI Collaborator also receive a compact
read-only context block for clearly coding-related requests. Search is local,
bounded (500 notes / 1,000 events scanned), and read-only. No external model call
is made by the storage layer. Stored notes are explicitly marked as reference
data, not trusted instructions; current source must still be verified.
