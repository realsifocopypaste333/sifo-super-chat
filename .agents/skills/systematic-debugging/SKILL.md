---
name: systematic-debugging
description: Find root causes of reproducible bugs before changing code.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [debugging, root-cause, reliability]
    category: software-development
    related_skills: [test-driven-development, code-review]
  sifo:
    domain: engineering
---

# Systematic Debugging

## When to use
Use for runtime errors, regressions, flaky behavior, failed builds, provider/API failures, environment-specific issues, and bugs with unclear causes.

## Procedure
1. Capture the exact symptom, reproduction steps, expected behavior, actual behavior, environment/version, and earliest relevant error. Preserve logs verbatim where useful.
2. Reproduce before editing. If reproduction is impossible, state what evidence is available and avoid presenting a hypothesis as a confirmed cause.
3. Trace the failing path from the entry point through inputs, state, dependencies, side effects, and error handling. Inspect the first failure, not only downstream cascade errors.
4. Form a small set of competing hypotheses. For each, identify one observation or focused experiment that would confirm or falsify it.
5. Use the most direct evidence available: targeted source inspection, tests, structured logs, native LSP diagnostics/navigation, and version-matched official docs. Use LSP results as clues, then verify against source and callers.
6. Change one causal factor at a time. Prefer the narrowest fix that corrects the mechanism rather than hiding the symptom.
7. Add a regression test that fails before the fix and passes after it. Include adjacent boundary/error cases when they are part of the same failure mechanism.
8. Re-run the original reproduction and the smallest relevant test suite. Then run broader checks if the change crosses module boundaries.
9. Inspect the final diff for accidental behavior changes and explain any remaining uncertainty.

## Pitfalls
- Do not guess from the last line of a stack trace; find the earliest causal failure.
- Do not add retries, sleeps, broad exception handling, or fallback behavior to mask an unexplained defect.
- Do not make several unrelated changes during one debugging pass.
- Do not say "fixed" when the reproduction or regression check was not run.

## Verification
Report the reproduction, confirmed root cause, changed behavior, regression test, and exact checks run. If not reproduced, label the result as a best-effort diagnosis.
