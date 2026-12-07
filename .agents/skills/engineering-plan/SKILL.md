---
name: engineering-plan
description: Plan multi-file engineering work, migrations, and complex feature changes.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [planning, architecture, implementation]
    category: software-development
    related_skills: [systematic-debugging, test-driven-development, architecture-review]
  sifo:
    domain: engineering
---

# Engineering Plan

## When to use
Use for multi-file changes, cross-layer features, migrations, dependency upgrades, architectural work, and bugs whose root cause is not yet clear. Skip the ceremony for a one-line, fully understood change.

## Procedure
1. Restate the requested outcome as observable acceptance criteria. Separate explicit requirements from assumptions.
2. Inspect repository instructions, current implementation, callers, tests, configuration, and deployment path. Map real entry points before proposing a design.
3. Identify constraints: public API contracts, data compatibility, authentication and authorization, provider/model routing, user data, platform support, performance, and backward compatibility.
4. Split work into small, ordered slices. For each slice record likely files/components, dependencies, risk, and a concrete verification step.
5. Prefer existing project services and patterns. Compare alternatives only when they materially change security, maintainability, reliability, or scope.
6. Choose the smallest plan that satisfies acceptance criteria. Mark unknowns and show how to resolve them with repository evidence, tests, LSP, or authoritative documentation.
7. When the user requested implementation, treat the plan as an execution guide and continue with the work; do not stop at a plan unless asked to plan only.
8. Revisit the plan when new evidence changes the root cause or scope. Do not expand the task with unrelated cleanup.

## Output
Provide a brief goal, scope, ordered implementation slices, key risks, and verification matrix. Keep completed work separate from planned work.

## Pitfalls
- Do not infer implementation details from filenames alone; read the actual code.
- Do not plan a migration without identifying existing data and rollback/recovery needs.
- Do not invent tools, commands, tests, dependencies, or project capabilities.
- Do not ask users to repeat information already present in the request or repository.

## Verification
Every implementation slice must have a specific check. The final report names checks actually run and any that remain unverified.
