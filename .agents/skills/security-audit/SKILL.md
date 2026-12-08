---
name: security-audit
description: Audit application code and architecture for realistic security vulnerabilities.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [security, threat-model, application-security]
    category: security
    related_skills: [code-review, architecture-review]
  sifo:
    domain: security
---

# Security Audit

## When to use
Use for authentication and authorization changes, file/network access, parsers, subprocesses, multi-user data, secrets, provider integrations, uploads, deployment configuration, and security reviews.

## Procedure
1. Identify assets, actors, trust boundaries, entry points, privileged operations, and expected security properties. Include cross-user isolation and administrator boundaries.
2. Trace untrusted inputs to sensitive sinks: SQL, templates, shell/process arguments, filesystem paths, URLs, deserializers, logs, and provider/tool calls.
3. Review authentication separately from authorization. Check ownership at the server/API boundary; UI hiding is not access control.
4. Check common failure classes: injection, SSRF and redirects, DNS rebinding, path traversal and symlink escapes, secret exposure, insecure defaults, CSRF/CORS, session handling, dependency risk, resource exhaustion, and unsafe error messages.
5. Inspect concurrency and lifecycle risks: temporary files, permission changes, background tasks, cleanup, stale credentials, and partial writes.
6. Verify defenses in code and with safe, bounded tests. Use synthetic data and non-destructive checks; do not probe unrelated live systems or expose real credentials.
7. Rate findings by exploitability and impact. Include affected component, preconditions, attack path at a safe conceptual level, impact, and specific mitigation.
8. Recommend layered controls and regression tests. Avoid adding broad permissions or disabling protections to make a failing test pass.
9. State what was not examined and what requires a separate deployment/configuration audit.

## SIFO-specific checks
For SIFO, pay particular attention to provider API keys, Django authorization, user-owned chat/knowledge data, vaults/, SQLite/WAL boundaries, web-fetch SSRF protection, OpenCode skill/resource path containment, LSP subprocess execution, and installer/uninstaller preservation of user data.

## Pitfalls
- Do not claim a system is secure because one scanner or test passed.
- Do not publish exploit payloads, secrets, or private user data in the report.
- Do not weaken validation, authentication, network restrictions, or filesystem boundaries as a shortcut.

## Verification
Every finding should map to code/config evidence and a safe regression or deployment check. Separate confirmed vulnerabilities from hardening suggestions.
