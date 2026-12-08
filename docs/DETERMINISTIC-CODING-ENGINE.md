# SIFO Deterministic Coding Engine

## Shared architecture

The deterministic engine has one parser, one versioned neutral JSON
specification, one Jinja renderer, one bounded executor and one retry loop.
Language-specific behavior is isolated in type maps, template packs and
compiler/test adapters.

Supported starter targets: Python, C, C++ and Rust.

## Neutral JSON specification

The schema describes:
- project name and target language
- entities and fields using abstract types: text, integer, decimal, boolean, date
- pages and CLI commands
- validation rules
- generation policy: safe_auto_fix, max_retries (0–2), auto_run

The source specification is saved as sifo-spec.json in every generated
project. Source code is generated from this neutral data; it is not stored
inside the specification.

## Template and adapter matrix

| Language | Template pack | Verification |
|---|---|---|
| Python | templates/python | compileall, pytest when installed, Ruff when installed |
| C | templates/c | cc/gcc/clang bounded compile |
| C++ | templates/cpp | c++/g++/clang++ bounded compile |
| Rust | templates/rust | cargo check --offline --message-format=json and cargo test |

All compiler commands use fixed argument arrays, no shell, timeouts and
bounded output. Rust compiler-message JSON is normalized into diagnostics.
The shared retry loop is capped at two attempts. Safe repair is opt-in and
uses only Ruff's safe fixes and Cargo's compiler-suggested fixes. C/C++
diagnostics are reported for review; the engine does not invent source edits.

## Code Studio flow

1. Enter a supported deterministic command or paste a neutral JSON spec.
2. The server validates the schema and renders a plan without calling AI.
3. Review every generated file and path.
4. Start a Code Studio session and explicitly confirm execution.
5. The server rebuilds the canonical plan and rejects client-edited plans.
6. Files are written only inside the workspace; existing files are never
   overwritten and symlink/path traversal targets are rejected.
7. Working SQLite snapshots are recorded and outboxes are synchronized.
8. Language adapters validate the project. If enabled, the bounded safe-fix
   rules may run and validation is repeated.
9. If validation passes and auto_run is enabled, the generated CLI starter is
   launched with a fixed command and a strict timeout.

## Current boundaries

This stage creates typed CLI starter projects, preserves the JSON model, runs
bounded compiler/tests and returns diagnostics/output. It does not yet create
arbitrary production web interfaces, database migrations, or full business
logic from vague descriptions. Those require explicit schema and templates
for each supported component.
