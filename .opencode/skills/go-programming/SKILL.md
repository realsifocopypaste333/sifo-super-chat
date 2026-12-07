---
name: Go Programming
description: Teach idiomatic Go and engineer production services from basics through packages, interfaces, error handling, concurrency, modules, testing, profiling, and deployment.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: go
  level: beginner-professional
---

# Go Programming

## Project context

Inspect go.mod, go.work, Go version, module path, build tags, generated code, and CI. Preserve the project's supported Go version and module policy. Do not edit generated files unless the task explicitly requires regeneration.

## Curriculum

1. Setup and tools: go version, go env, go run/build/test, gofmt, go vet, modules and packages.
2. Basics: declarations, constants, types, conversions, control flow, functions, multiple returns.
3. Data: arrays, slices, maps, structs, pointers, methods, embedding.
4. Interfaces: implicit implementation, small interfaces, composition, type assertions, generics and constraints.
5. Errors: explicit error returns, wrapping with %w, errors.Is/As, sentinel vs typed errors, context-rich messages.
6. Packages and modules: visibility, import paths, dependency management, workspaces, internal packages.
7. Standard library: io, os, fs, net/http, encoding/json, time, context, database/sql, log/slog.
8. Concurrency: goroutines, channels, select, mutexes, atomics, WaitGroup, cancellation, worker pools, memory model.
9. Runtime: garbage collection, escape analysis, profiling, pprof, race detector, tracing.
10. Services: HTTP APIs, middleware, graceful shutdown, configuration, observability, database transactions.
11. Reliability: timeouts, context propagation, bounded queues, retries with jitter, idempotency, backpressure.
12. Delivery: cross-compilation, reproducible builds, containers, vulnerability checks and operational runbooks.

## Idiomatic Go rules

- Follow Effective Go and gofmt; do not invent formatting conventions.
- Keep interfaces small and define them near consumers when appropriate.
- Handle errors explicitly; never discard meaningful errors with blank identifiers.
- Pass context.Context explicitly as the first parameter for request-scoped work; do not store request contexts in structs.
- Always provide cancellation and resource cleanup for goroutines; avoid goroutine leaks.
- Do not close channels from the receiver side or close a channel more than once.
- Avoid shared mutable state when channels or ownership simplify correctness; use synchronization where needed.
- Use sync.Once, mutexes, atomics, and pools only for a justified purpose.
- Do not use panic for ordinary error handling.

## Verification

Run gofmt, go test ./..., go vet ./..., and go test -race ./... when supported. Add table-driven tests, fuzz tests, benchmarks, and coverage for meaningful edge cases. Check module versions and govulncheck when available. Report skipped platform-specific checks.

## Exercises

Create a tested CLI, streaming JSON processor, cancellation-safe worker pool, REST service with graceful shutdown, and benchmarked data structure.

## References

- Go documentation: https://go.dev/doc/
- A Tour of Go: https://go.dev/tour/
- Go language specification: https://go.dev/ref/spec
- Effective Go: https://go.dev/doc/effective_go
- Go tutorials: https://go.dev/doc/tutorial/
- Go by Example: https://gobyexample.com/
