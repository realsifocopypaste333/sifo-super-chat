---
name: architecture-review
description: Evaluate software architecture, boundaries, trade-offs, and migration risks.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [architecture, system-design, tradeoffs]
    category: software-development
    related_skills: [engineering-plan, safe-refactoring, security-audit]
  sifo:
    domain: engineering
---

# Architecture Review

## When to use
Use for new systems, cross-module features, service boundaries, platform integrations, major dependency changes, data migrations, and designs with meaningful reliability or security trade-offs.

## Procedure
1. Describe the problem, users, existing system, constraints, scale assumptions, and required quality attributes.
2. Inspect the actual architecture and operational lifecycle: entry points, data stores, APIs, queues, providers, deployment, observability, backups, and failure recovery.
3. Draw a concise component and data-flow map. Mark trust boundaries, ownership, synchronous/asynchronous edges, and sources of truth.
4. Identify at least two viable approaches when alternatives materially differ. Compare complexity, maintainability, performance, security, availability, cost, portability, and migration effort.
5. Examine failure modes: unavailable dependencies, partial writes, duplicate requests, retries, timeouts, stale state, concurrent updates, and recovery.
6. Prefer the least complex design that meets explicit constraints. Reuse existing SIFO services and avoid adding a second way to do the same job.
7. Specify contracts, state transitions, configuration, data migration, compatibility, rollout, rollback, and observability.
8. Record unresolved assumptions and decisions that require user or operator input. Do not invent workload numbers or operational guarantees.

## Deliverable
Provide current-state summary, proposed design, alternatives considered, key trade-offs, risks, migration/rollback strategy, and open questions. Use a diagram only when it clarifies real component or data flow.

## Pitfalls
- Do not propose a new service, database, queue, or framework without a concrete need.
- Do not confuse a diagram with proof that the implementation exists.
- Do not omit operations, security, and recovery from a production architecture.

## Verification
Tie each major quality attribute to an observable test, metric, failure simulation, or operational check.
