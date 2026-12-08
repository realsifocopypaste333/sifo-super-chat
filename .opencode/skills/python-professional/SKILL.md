---
name: Python Professional Engineering
description: Design, build, review, and maintain production-grade Python systems using clean architecture, packaging, dependency management, observability, reliability, CI, migrations, and performance engineering.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: professional
---

# Python Professional Engineering

## Engineering principles

- Start from requirements, constraints, and measurable acceptance criteria.
- Inspect existing architecture and conventions before proposing structure.
- Prefer the simplest design that preserves clear boundaries and testability.
- Use composition and dependency injection where they reduce coupling; avoid needless abstraction.
- Keep I/O at boundaries and core business rules deterministic where practical.
- Make failure modes explicit and observable.

## Architecture

- Identify domain entities, use cases, adapters, and infrastructure boundaries.
- Separate HTTP/UI, application services, domain logic, and persistence where appropriate.
- Define Protocol/ABC interfaces only when they clarify substitutability.
- Keep modules cohesive; avoid circular imports and oversized service modules.
- Inject external services, clocks, filesystems, and clients for testability.
- Choose sync/async deliberately based on dependencies and workload.
- Design idempotent operations for retries and distributed workflows.

## Production concerns

### Configuration and secrets
- Use validated settings and environment-based configuration.
- Never log secrets, authorization headers, tokens, passwords, or sensitive URLs.
- Fail closed when security-critical configuration is missing.
- Separate development, test, and production settings.

### Reliability
- Set connection/read timeouts.
- Bound retries and use exponential backoff with jitter; retry only safe operations.
- Handle partial failure and cancellation.
- Use transactions and explicit consistency boundaries.
- Add health/readiness checks for meaningful dependencies.

### Observability
- Use structured logging with request/correlation IDs.
- Track latency, error rates, queue depth, and resource saturation.
- Avoid high-cardinality labels and personal data in logs.
- Expose actionable operator errors without leaking internals to users.

### Data and delivery
- Validate at input boundaries; use parameterized SQL and transactions.
- Make migrations additive and reversible where feasible.
- Consider locking, concurrency, backup, rollback, and data volume.
- Define format/lint/type-check/test commands in project metadata or CI.
- Keep lockfiles consistent with dependency changes.
- Build reproducible packages and containers.
- Review dependency license, provenance, and maintenance.
- Add release notes for user-visible behavior changes.

## Code review checklist

Correctness and edge cases; auth and input validation; secret handling; timeouts and cleanup; transaction/concurrency behavior; realistic performance; API compatibility and migrations; success/failure/boundary/regression tests; logging and metrics; documentation and deployment impact.

## Professional exercises

- Refactor a monolithic endpoint into tested application services without changing its API.
- Add an idempotent background job with retries and observability.
- Introduce a schema migration with backup and rollback plan.
- Profile a real bottleneck and report baseline versus measured improvement.
- Create a release pipeline with lint, typing, tests, package build, and dependency audit.

## References

- Python Packaging User Guide: https://packaging.python.org/
- PEP index: https://peps.python.org/
- Python Developer Guide: https://devguide.python.org/
- Architecture Patterns with Python: https://www.cosmicpython.com/book/preface.html
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/


## SIFO Super Chat compatibility profile

Use this skill as the production-engineering guide for changes to SIFO's actual Python backend.

### Current architecture contract
- Django project/configuration: core_project/settings.py, core_project/urls.py, core_project/wsgi.py.
- HTTP/application boundary: brain_app/views.py and the authenticated/staff-only decorators defined there.
- Chat orchestration: brain_app/services.py; model/provider adapters: brain_app/providers.py.
- AI Collaborator: brain_app/debat.py; OpenCode skill discovery and permissions: brain_app/opencode_skills.py.
- Persistent application data: brain_app/services.py::get_db() opens brain.db; Django auth/session data is configured separately in db.sqlite3.
- Long-lived knowledge and files are stored under vaults/ and managed by brain_app/orchestrator.py. Git remote synchronization is not automatic.
- Primary frontend: React/Vite/PlayCanvas under frontend/src/; frontend/server.mjs is the same-origin Express proxy and Gunicorn launcher.

### Non-breaking change rules
- Preserve existing public API routes in core_project/urls.py and request/response contracts consumed by frontend/src/main.jsx.
- Enforce the existing authentication, staff permission and owner-isolation checks at the backend boundary. A hidden button is never authorization.
- Keep all model traffic behind brain_app/providers.py. Do not hard-code OpenAI/Ollama/LiteLLM endpoints or bypass saved profile/tier behavior.
- Keep OpenCode skills as read-only SKILL.md guidance. Do not conflate them with brain_app/skills.py and its user-authored vaults/skills/*.json execution engine.
- Use orchestrator atomic-write/Git functions for durable text/vault changes. Do not edit live SQLite files or commit .env, .secret_key, private vault data, credentials, model weights or build outputs.
- Do not change install.sh, uninstaller.sh, ports, systemd startup, dependencies or deployment layout unless the requested change requires it and the impact is explicitly tested.

### Verification
Use the repository venv. Run manage.py check and focused Django tests, then the relevant full suite. For frontend-facing changes run npm run build --prefix frontend. For installer changes run the existing installer-safety tests and shell syntax/static checks. Report exactly what ran, skipped, and why; never infer runtime success from a clean diff.
