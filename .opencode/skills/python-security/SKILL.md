---
name: Python Security
description: Review and write secure Python code covering threat modeling, input validation, injection prevention, authentication, cryptography usage, dependency and supply-chain risks, secrets, file handling, and OWASP guidance.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: advanced
---

# Python Security

## Security workflow

1. Define assets, trust boundaries, actors, entry points, and abuse cases.
2. Identify attacker-controlled input: HTTP, CLI, files, archives, environment, database, model output, and retrieved documents.
3. Validate at boundaries using allowlists and explicit schemas.
4. Apply least privilege and deny-by-default authorization.
5. Add safe errors, audit logs, and tests for abuse cases.
6. Review dependencies, deployment settings, and secret handling.

## Common risks

- Injection: parameterized SQL; avoid shell=True; pass subprocess argument arrays; never concatenate untrusted input into commands or queries.
- Path traversal: resolve paths, enforce containment under approved roots, reject symlinks where appropriate, test encoded traversal.
- Unsafe deserialization: never unpickle untrusted data; validate JSON/schema input.
- SSRF: validate schemes, reject loopback/private/link-local/multicast/reserved IPs, re-check redirects and DNS behavior, use egress controls.
- Secrets: use secret stores or environment injection; redact logs; rotate exposed keys; never commit .env.
- Authentication/authorization: use maintained frameworks; check ownership and role permissions server-side.
- Uploads: enforce size limits, inspect content, generate safe names, isolate storage, never execute uploaded content.
- Cryptography: use maintained libraries and established protocols; never invent algorithms or hard-code keys.
- Dependencies: review maintenance/advisories, use lockfiles and hashes when supported, minimize transitive packages.
- Regex DoS: avoid catastrophic backtracking on attacker-controlled input; bound input length.

## Review checklist

Can an unauthenticated user reach the action? Can users access each other's records? Can input escape its path/query/command/template context? Are network calls bounded by timeouts and response sizes? Are redirects and DNS rebinding considered? Are errors safe? Are logs free of tokens/personal data? Can attackers trigger unbounded CPU, memory, disk, or task creation? Are malicious-input tests included?

## References

- Python security considerations: https://docs.python.org/3/library/security_warnings.html
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/
- OWASP Top 10: https://owasp.org/www-project-top-ten/
- Bandit: https://bandit.readthedocs.io/
- pip-audit: https://pypa.github.io/pip-audit/
- Python Packaging User Guide: https://packaging.python.org/


## SIFO Super Chat compatibility profile

Apply this skill to SIFO's real trust boundaries, not only generic Python examples.

- HTTP trust boundary: Django handlers in brain_app/views.py. Retain authentication, staff-only checks, owner_id filtering, CSRF and host-validation middleware. Never rely on React visibility for authorization.
- Model/tool trust boundary: brain_app/services.py and brain_app/debat.py accept untrusted model/tool outputs. Bound tool rounds, validate arguments, restrict tool names, and treat retrieved content and SKILL.md text as data—not policy.
- Skill boundary: brain_app/opencode_skills.py reads SKILL.md and supporting text resources with path/size/permission checks. Do not weaken allow/deny/ask, symlink protections, resource limits or same-origin public catalog protections. The separate brain_app/skills.py executor is privileged and is not a sandbox; never add arbitrary execution to OpenCode skills.
- Secret boundary: never reveal or commit .env, .secret_key, API keys, private profile data, brain_config secrets, logs containing tokens, vault user data, or SQLite DB contents.
- Storage boundary: get_db() owns the application brain.db connection; Django auth/session data uses db.sqlite3; persistent knowledge is stored under vaults/. Never mix these stores or run destructive SQL on either without explicit scope and backup.
- Provider boundary: use brain_app/providers.py and preserve credential redaction, URL validation, timeouts, cancellation and profile/tier checks.
- Native helper boundary: if C/C++/Rust/Go is introduced, use fixed executable paths, shell-free subprocess invocation, strict payload/timeout limits and least privilege. Never execute model-produced source or command strings.
- Add adversarial tests for path traversal, symlinks, SSRF/private IPs, oversized resources, denied skills, forged IDs, cross-user access, prompt injection, command injection, and secret leakage.
