---
name: Rust Programming
description: Teach Rust from beginner to advanced systems and application development with ownership, borrowing, lifetimes, traits, generics, error handling, async, Cargo, testing, and safe concurrency.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: rust
  level: beginner-professional
---

# Rust Programming

## Project context

Inspect rust-toolchain.toml, Cargo.toml, edition, MSRV, workspace members, feature flags, target triples, and CI before changing code. Respect the repository's Rust version and edition. Prefer stable Rust unless the project explicitly uses nightly features.

## Curriculum

1. Setup: rustup, rustc, cargo, rustfmt, clippy, cargo new/check/build/run/test/doc.
2. Basics: variables, mutability, scalar/compound types, control flow, functions, modules, visibility.
3. Ownership: move semantics, Copy, borrowing, mutable/immutable references, slices, stack/heap intuition.
4. Lifetimes: elision, lifetime parameters, lifetime bounds, static, lifetimes in structs and APIs.
5. Data modeling: structs, enums, pattern matching, Option, Result, error propagation with ?.
6. Collections and iterators: Vec, String, HashMap, slices, iterators, closures, ownership through iterators.
7. Abstraction: traits, generics, associated types, trait objects, bounds, coherence, blanket implementations.
8. Error design: thiserror/anyhow only when dependencies fit project needs; preserve actionable context and avoid panic for expected failures.
9. Advanced types: smart pointers, interior mutability, Send/Sync, Pin, async traits and dyn compatibility as appropriate.
10. Concurrency: threads, channels, atomics, locks, scoped threads, async runtimes, cancellation and backpressure.
11. Unsafe Rust: raw pointers, unsafe blocks/functions/traits, FFI, aliasing and validity invariants; minimize unsafe surface and document every safety invariant.
12. Systems and delivery: no_std/embedded where relevant, serialization, networking, benchmarking, profiling, cross-compilation and release builds.

## Safety rules

- Prefer safe Rust and make unsafe code exceptional, small, auditable, and justified.
- For every unsafe block, document why each operation satisfies its safety requirements.
- Avoid unwrap/expect in recoverable production paths; use them only when invariants are demonstrably guaranteed.
- Do not clone blindly to satisfy the borrow checker. Reconsider ownership and data flow.
- Avoid blocking calls in async tasks; use runtime-supported blocking facilities.
- Bound spawned tasks and channels; propagate cancellation and errors.
- Do not claim Rust's type system proves whole-program correctness or eliminates logic, resource, FFI, or unsafe bugs.

## Workflow

Run cargo fmt --check, cargo clippy --all-targets --all-features where feasible, cargo test, and cargo doc --no-deps. Respect workspace and feature-specific checks. Use Miri, sanitizers, fuzzing, and Criterion benchmarks when useful and available. Do not add dependencies without checking license, maintenance, MSRV, feature footprint, and supply-chain implications.

## Exercises

Build a CLI parser, typed configuration loader, safe concurrent work queue, HTTP service, and a small FFI wrapper with a documented safety contract.

## References

- The Rust Programming Language: https://doc.rust-lang.org/book/
- Rust by Example: https://doc.rust-lang.org/rust-by-example/
- Rust standard library: https://doc.rust-lang.org/std/
- Rustlings exercises: https://github.com/rust-lang/rustlings
- Cargo book: https://doc.rust-lang.org/cargo/


## SIFO Super Chat compatibility profile

The current SIFO application is Python/Django + React/Vite + a Node same-origin proxy; Rust is not a current runtime dependency. Use Rust for tutoring, review, or a specifically requested native helper—not as an assumed replacement for the existing stack.

- Do not add rustup, Cargo, or a Rust toolchain to the mandatory Debian/Ubuntu installer. Treat Rust tooling as optional and detect its version/MSRV.
- If a Rust helper is requested, isolate it as an optional component and define a stable CLI contract (prefer JSON lines on stdin/stdout). Keep the existing Django API as the user-facing boundary; do not add a new port or service without an explicit requirement.
- Invoke from Python only through a fixed executable and shell-free subprocess arguments, with strict request/response limits, timeouts, cancellation behavior, and nonzero-exit handling. Never execute user/model-supplied Rust source through SIFO's skill engine.
- Keep unsafe Rust small and documented; validate every FFI boundary. Avoid coupling native code to SIFO's SQLite files or secrets.
- Preserve provider routing, brain_app/opencode_skills.py permissions, and vaults/ persistence. Do not write generated Cargo targets or binaries into tracked source.
- Verify cargo fmt, Clippy, tests, and the integration contract only when Cargo is available; report skipped toolchain checks honestly.

Do not rewrite Python chat, AI Collaborator, or the Node/React frontend in Rust unless that is the explicit task.
