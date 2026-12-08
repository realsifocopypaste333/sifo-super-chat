# SIFO Next architecture and migration contract

## Runtime shape

```
Browser (offline Babylon.js frontend)
        |
        v
Node.js gateway (static assets + session-gated API proxy)
        |
        v
Django HTTP/API adapter
        |
        +---- Chat service ---- Provider registry
        |                         +-- Ollama (local)
        |                         +-- OpenAI-compatible remote/custom endpoints
        |                         +-- additional native provider adapters (later)
        |
        +---- Collaborator service (durable session state + worker)
        |
        +---- SQLite repositories (new database path)
        |
        +---- Voice / files / skills / knowledge services (later phases)
```

The independent Python core in `backend/sifo_next` is framework-neutral. Django is the authenticated API adapter; Node.js serves the bundled frontend and forwards same-origin requests. Babylon.js is built into local static assets, so no browser CDN is required.

## Data preservation

1. Never write to the existing SQLite database during development or migration rehearsal.
2. New runtime data uses a separate database path.
3. Migration starts with a read-only inventory and schema inspection.
4. Each importer must be idempotent, transactional, and produce a count/checksum report.
5. Do not migrate secrets from Git or plaintext files. Existing credentials stay in their original protected runtime location until a secure migration path is explicitly tested.
6. Keep source data and backups until the new app has passed acceptance tests.

## Provider contract

Every adapter must implement model discovery (where supported), health check, and chat completion. Errors must identify provider, operation, HTTP status, and safe diagnostic text without exposing authorization headers, API keys, or secret-bearing URLs.

Provider/model identifiers use `provider::model`. Model availability is not inferred from a successful health check. Remote and local providers remain distinct.

## Collaborator contract

- A session has a durable ID, owner, topic, participant list, target rounds, transcript, status, and timestamps.
- Only one worker owns a session at a time.
- Pause is cooperative between model calls; an in-flight HTTP call may finish.
- Stop is cooperative and persisted; it must not mark a session stopped while a worker is still making a model call.
- A participant failure is recorded independently and must not erase successful responses from other participants.
- Consensus is reported only when every eligible participant explicitly votes agree in the same round.
- A final synthesis that cannot be generated must be labeled as a fallback, not presented as consensus.

## Acceptance gates

A module is not complete until it has:
1. isolated unit tests,
2. API contract tests,
3. failure-path tests,
4. an integration test using a local mock HTTP server,
5. documentation of required configuration and known limitations.

## Parallel branch policy

Work is developed on `rebuild/sifo-next-foundation`. No changes are made to `master` until the parallel implementation is reviewed and the user explicitly approves integration.
