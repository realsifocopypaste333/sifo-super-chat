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
