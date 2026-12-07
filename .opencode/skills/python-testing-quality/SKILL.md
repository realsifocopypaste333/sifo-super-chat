---
name: Python Testing and Quality
description: Write reliable Python tests and improve code quality with pytest, unittest, fixtures, parametrization, mocks, coverage, property-based testing, static typing, linting, and CI.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: intermediate-advanced
---

# Python Testing and Quality

## Testing strategy

Test observable behavior at the narrowest useful level:
- Unit tests for deterministic logic.
- Integration tests for database, filesystem, HTTP, queues, and framework boundaries.
- Contract tests for external interfaces and provider adapters.
- End-to-end tests for critical user workflows.
- Regression tests for every fixed bug.

Do not mock everything. Prefer real lightweight dependencies such as temporary directories, in-memory databases, and local test servers when clearer.

## pytest workflow

- Follow repository test runner and conventions.
- Use descriptive test names and arrange/act/assert.
- Use fixtures for reusable setup; keep fixture scope narrow.
- Use parametrization for input matrices and edge cases.
- Use tmp_path, monkeypatch, caplog, and capsys appropriately.
- Mark slow, integration, network, and hardware-dependent tests.
- Avoid internet, wall-clock timing, global machine state, and real credentials.

## unittest and mocks

- Know TestCase, setUp, tearDown, subTest, and unittest.mock.
- Mock external boundaries, not internal implementation details.
- Assert calls only when interaction is part of the contract.
- Patch the name where the code under test looks it up.
- Use autospec/spec_set when useful.

## Quality gates

- Format with the configured formatter (Ruff format or Black).
- Lint with configured Ruff rules or established project linter.
- Type-check with mypy or Pyright/basedpyright when configured.
- Use coverage to find missing behavior, not as a vanity percentage.
- Audit dependencies and scan for hard-coded secrets.
- Run the same commands locally that CI uses.

## Bug-fix test matrix

1. Reproduce with a failing test.
2. Add a minimal fix.
3. Test normal behavior.
4. Test boundary and malformed inputs.
5. Test failure/exception behavior.
6. Test authorization and data isolation where relevant.
7. Run neighboring regression tests.
8. Report skipped tests and external prerequisites.

Avoid implementation-detail tests, sleep-based concurrency, swallowed exceptions, crash-only assertions, and order-dependent tests.

## Practice

Create tests for a CLI parser, JSON file store, async retry helper, REST endpoint, and database transaction. Include happy path, invalid input, boundary, permission denied, timeout, and cleanup.

## References

- pytest: https://docs.pytest.org/
- unittest: https://docs.python.org/3/library/unittest.html
- unittest.mock: https://docs.python.org/3/library/unittest.mock.html
- Hypothesis: https://hypothesis.readthedocs.io/
- Ruff: https://docs.astral.sh/ruff/
- Coverage.py: https://coverage.readthedocs.io/
