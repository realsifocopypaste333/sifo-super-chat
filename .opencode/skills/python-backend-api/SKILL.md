---
name: Python Backend and APIs
description: Design and implement Python backend services and REST APIs with Django, FastAPI, Flask, validation, authentication, database transactions, async I/O, OpenAPI, deployment, and secure testing.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: advanced
---

# Python Backend and APIs

## Framework choice

- Django: integrated ORM, migrations, admin, authentication, and batteries-included applications.
- FastAPI: typed API-first services, dependency injection, validation, OpenAPI, and async support.
- Flask: small flexible applications where the team intentionally selects extensions and structure.

Do not migrate frameworks without a concrete requirement. Inspect framework and version first.

## API workflow

1. Define resources, operations, schemas, and error semantics.
2. Validate untrusted input at the boundary.
3. Use explicit status codes and stable error formats.
4. Add pagination, filtering, sorting, and request-size limits where appropriate.
5. Document with OpenAPI or established framework tooling.
6. Version breaking changes deliberately.
7. Add request IDs and structured logs without sensitive payloads.

## Security and integrity

- Enforce authentication and object-level authorization on every protected endpoint.
- Never rely on frontend visibility to protect backend actions.
- Use CSRF protection for cookie-authenticated browser requests.
- Configure CORS narrowly; no wildcard origins with credentials.
- Use parameterized ORM/SQL operations.
- Apply transactions for multi-step writes and define rollback.
- Protect uploads with size limits, content validation, safe filenames, storage isolation, and malware scanning where appropriate.
- Use maintained auth libraries; never design custom cryptography.
- Keep secrets outside source control and redact errors.

## Database and background work

- Add migrations and test against realistic existing data.
- Avoid long-running work in request handlers; use a task queue when justified.
- Make jobs idempotent and retry-safe.
- Bound database connections and external service timeouts.
- Consider pooling, indexes, N+1 queries, locking, and isolation.

Use async endpoints only when the I/O stack is async-compatible. Do not call blocking ORM or HTTP clients directly on the event loop without the framework's supported bridge.

Test permission boundaries, malformed requests, duplicate submissions, rollback, timeout, unavailable dependencies, upload abuse, and cross-user isolation.

## References

- Django: https://docs.djangoproject.com/
- FastAPI: https://fastapi.tiangolo.com/
- Flask: https://flask.palletsprojects.com/
- OWASP API Security Top 10: https://owasp.org/www-project-api-security/
- HTTP semantics: https://www.rfc-editor.org/rfc/rfc9110
