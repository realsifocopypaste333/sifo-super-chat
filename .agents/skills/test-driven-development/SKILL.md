---
name: test-driven-development
description: Implement behavior safely with failing tests and regression coverage.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [testing, tdd, regression]
    category: software-development
    related_skills: [systematic-debugging, code-review]
  sifo:
    domain: engineering
---

# Test-Driven Development

## When to use
Use for bug fixes, new behavior, API contracts, permission rules, data transformations, and refactors where correctness can be expressed as executable tests.

## Procedure
1. Inspect existing test conventions, fixtures, factories, provider adapters, and the code path under test. Reuse the project's test framework.
2. Write the smallest test that describes one externally observable behavior. Include a regression case for the reported defect.
3. Run the test before implementation and confirm it fails for the intended reason. A syntax/import failure is not a valid RED result.
4. Implement the smallest production change that makes the test pass. Avoid speculative abstractions and unrelated cleanup.
5. Add boundary and negative cases: missing or malformed input, permissions, empty results, timeouts, dependency errors, and compatibility behavior where applicable.
6. Refactor only after the behavior is covered. Keep each refactor behavior-preserving and run the tests again.
7. Run focused tests first, then the closest module-level suite and relevant static/build checks.
8. Review coverage quality: tests should assert outcomes and security boundaries, not private call sequences unless the sequence is itself the contract.

## Adapting when tests cannot run
If the repository has no test harness or prerequisites are unavailable, state that before proceeding. Add the best fitting test where feasible and use static/manual checks without claiming a successful RED-GREEN cycle.

## Pitfalls
- Do not rewrite tests merely to match a broken implementation.
- Do not over-mock the behavior under test.
- Do not use flaky timing or network calls when deterministic fixtures can test the contract.
- Do not skip the initial failing run and later describe the process as TDD.

## Verification
Record the test that failed before the change, passed after it, and any broader checks that were run. Clearly list unavailable checks.
