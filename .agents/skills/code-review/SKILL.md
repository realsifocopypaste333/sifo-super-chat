---
name: code-review
description: Review code changes for actionable defects, regressions, and security problems.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [code-review, defects, security, quality]
    category: software-development
    related_skills: [security-audit, test-driven-development, safe-refactoring]
  sifo:
    domain: engineering
---

# Code Review

## When to use
Use when reviewing a diff, commit, pull request, uncommitted change, generated code, or a proposed implementation. Default to read-only review unless the user also requests fixes.

## Procedure
1. Establish the exact review target and base revision. Read the complete diff and relevant surrounding code.
2. Trace changed contracts into callers, API consumers, database writes, configuration, installer/service behavior, and tests.
3. Look for defects with concrete consequences: incorrect behavior, data loss, auth bypass, cross-user access, injection, SSRF, path traversal, resource leaks, race conditions, broken compatibility, and missing error handling.
4. Check whether tests exercise the changed behavior and realistic failure boundaries. A passing test suite does not eliminate the need to inspect the diff.
5. Use native LSP references/definitions/diagnostics where available, but verify findings in source. Do not invent diagnostics or report unsupported LSP results.
6. For each finding, provide severity, file and line, triggering scenario, impact, and a practical correction. Order the highest-impact findings first.
7. Report only actionable findings. Do not turn style preferences, hypothetical concerns without a trigger, or missing tests with no relevant risk into high-severity defects.
8. If no findings are identified, say so and state the scope and checks performed; do not claim the code is defect-free.

## Severity guide
- Critical: exploitable issue or likely irreversible data/security impact.
- High: major user-visible breakage, privilege violation, or data corruption under a realistic path.
- Medium: bounded functional defect, compatibility regression, or reliability/performance issue.
- Low: limited impact with a clear correction.

## Pitfalls
- Do not silently modify the reviewed code.
- Do not report line numbers that were not checked against the reviewed revision.
- Do not duplicate the same root cause as multiple findings.
- Separate confirmed defects from questions and residual risks.

## Verification
A useful review is defect-first, evidence-linked, reproducible, and explicit about areas not reviewed.
