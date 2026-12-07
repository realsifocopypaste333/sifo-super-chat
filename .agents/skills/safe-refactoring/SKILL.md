---
name: safe-refactoring
description: Refactor existing code while preserving behavior, contracts, and user data.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [refactoring, maintainability, compatibility]
    category: software-development
    related_skills: [test-driven-development, code-review, architecture-review]
  sifo:
    domain: engineering
---

# Safe Refactoring

## When to use
Use when restructuring modules, extracting helpers, simplifying complex logic, renaming internal elements, reducing duplication, or changing architecture without intentionally changing product behavior.

## Procedure
1. Define the behavior and public contracts that must remain stable: inputs, outputs, errors, ordering, persistence, API fields, user-visible UI, and operational behavior.
2. Map callers and dependencies. Use LSP references/definitions when available and confirm with repository search and tests.
3. Identify hidden contracts such as environment variables, CLI arguments, database schema, serialized data, import paths, URLs, ports, filesystem layout, and installer expectations.
4. Add or strengthen characterization tests before structural edits. Capture edge behavior that may be undocumented.
5. Refactor in small, independently reviewable steps. Keep a working state after each step and avoid mixing feature additions with cleanup.
6. Prefer clear ownership and simple interfaces over generic frameworks or premature abstractions.
7. Preserve backward compatibility unless a breaking change was explicitly requested. For migrations, define data conversion, backup, validation, and recovery behavior.
8. Compare before/after tests, public interfaces, and relevant performance characteristics. Review the diff for accidental generated files and unrelated changes.

## Pitfalls
- Do not rename or remove an API, config key, database column, or user-data path simply because no direct caller was found.
- Do not combine formatting churn with semantic changes.
- Do not refactor without tests or a documented manual verification alternative.
- Do not equate fewer lines with simpler or safer code.

## Verification
Show which contracts were preserved, the focused regression checks, the broader suite/build checks, and any unavoidable behavior change.
