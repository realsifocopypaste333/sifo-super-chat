---
name: performance-profiling
description: Measure and improve performance without guessing or hiding bottlenecks.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [performance, profiling, optimization]
    category: software-development
    related_skills: [systematic-debugging, architecture-review, safe-refactoring]
  sifo:
    domain: engineering
---

# Performance Profiling

## When to use
Use for slow requests, large repositories, high CPU or memory, UI jank, slow database queries, startup delays, expensive model/tool loops, and throughput regressions.

## Procedure
1. Define the user-visible workload, input size, environment, expected target, and current baseline. Use representative data without exposing private content.
2. Measure before changing code. Separate startup, network, database, model/provider latency, CPU, memory, I/O, rendering, and queue wait where possible.
3. Profile the narrowest relevant path using tools actually available in the environment. If profiling tools are absent, use bounded timings and logs and disclose their limitations.
4. Find the dominant cost and verify the profile is repeatable. Do not optimize a hotspot based on intuition alone.
5. Consider algorithmic complexity, query count/indexes, serialization, repeated parsing, unnecessary network calls, cache hit rate, resource cleanup, and UI rendering.
6. Choose an optimization that preserves behavior and security. Define cache keys, invalidation, bounds, ownership, and stale-data behavior before adding caches.
7. Add or update a performance regression check where stable and meaningful. Re-run the same workload under comparable conditions.
8. Report baseline and after measurements, environment, sample size, variance, and trade-offs. If measurements are not comparable, do not claim a percentage improvement.

## Pitfalls
- Do not cache authorization decisions or user-specific data without correct identity and invalidation boundaries.
- Do not trade correctness, freshness, or security for an unmeasured speedup.
- Do not use synthetic microbenchmarks as proof of production performance.

## Verification
Show the measured bottleneck, reproducible workload, before/after result, and correctness tests. Clearly distinguish measured improvement from expected benefit.
