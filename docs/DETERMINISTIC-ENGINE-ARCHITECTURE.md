# SIFO Deterministic Coding Engine — one core, multiple languages

One language-neutral JSON specification, one Jinja renderer, language-specific source templates, shared browser assets and bounded language adapters. No model/API token is needed for the guided build.

    deterministic command parser / staged Q&A
      -> validated neutral sifo-spec.json
      -> shared renderer + Python/C/C++/Rust source templates
      -> generated browser CRUD workspace (forms, lists, search, edit/delete)
      -> required/min/max/unique validation
      -> Tree-sitter parse diagnostics
      -> Python AST + pytest + Ruff, C/C++ compiler, Rust cargo check/test
      -> JavaScript syntax check when Node.js is installed
      -> optional Playwright browser E2E suite
      -> bounded safe-repair/retry loop and verification report

The generated browser CRUD UI is local-first: records persist in that browser's localStorage and can be exported/imported as JSON. It is a working form/list interface, but it is not a multi-user server database or API-backed web application. Generated native-language sources remain independently buildable CLI starters; a network backend and database migrations are a separate future adapter, not implied by the browser UI.

The neutral schema supports Python, C, C++ and Rust mappings for text, integer, decimal, boolean and date fields. The parser accepts explicit Indonesian and English project-creation patterns; use the guided wizard for structured entities, pages, commands, validation rules and generation policy. Unknown natural-language requests are rejected instead of guessed.

Commands use fixed argv, no shell, bounded timeouts and capped retries. Python uses AST/pytest and optional Ruff. C/C++ use available native compilers. Rust uses offline Cargo checks/tests. Node syntax validation runs when Node.js is installed. Missing required tools (Tree-sitter, Node.js, pytest, and the selected native toolchain) fail validation. Ruff remains optional and is reported as skipped when absent.

## Optional deeper validation

    pip install -r requirements-dev.txt
    playwright install chromium

Tree-sitter parses generated source before compiler validation. Playwright exercises the generated CRUD page in a real Chromium browser. The browser test runs in its dedicated GitHub Actions workflow.

## Debian Testing toolchains

    sudo apt install build-essential clang clangd cmake rustc cargo nodejs npm

Python dependencies install Jinja2, pytest and Ruff through requirements.txt. Rust checks remain offline so they do not fetch dependencies during validation.


## Roadmap conformance audit

The following items are deliberately **not marked complete** by the current
implementation:

- **Phase A — guided app creation:** the staged Q&A and editable JSON are
  implemented. The generated CRUD screen is a static browser application that
  stores records in localStorage. It is not yet served as a managed Code Studio
  preview, and it does not use a server-side SQLite/PostgreSQL data layer.
- **Phase B — neutral model and templates:** Python, C, C++ and Rust type maps,
  templates and a shared renderer are present. Native language templates are
  starter/typed-model code; the shared browser UI supplies CRUD independently
  of the native language.
- **Phase C — C diagnostics and repair:** compiler diagnostics are returned,
  but C/C++ diagnostics are not yet normalized into a complete repair-rule
  catalog and are not auto-repaired. They remain review-only.
- **Phase D — C++ and Rust:** C++ compiler checks and Rust offline Cargo checks
  are implemented. Safe automated repair is limited to the current Ruff and
  Cargo-fix paths; it is not a general-purpose refactoring engine.
- **Phase E — parser and browser tests:** explicit Indonesian/English command
  patterns and the guided wizard are implemented, not arbitrary free-form
  natural-language understanding. A Chromium Playwright E2E workflow now
  exercises generated CRUD behavior; Tree-sitter is a required source-validation stage.

Cross-cutting architecture still requiring implementation:

- A validated dependency graph, knowledge/skill registry, risk classification
  and granular approval policy are not yet part of the deterministic plan.
  Current plans are bounded file-write lists with explicit confirmation.
- The process adapters use fixed argv, timeouts and bounded output, but they
  are **not OS/container sandboxes**. Do not treat them as hostile-code
  isolation.
- The three SQLite stores and idempotent outboxes exist. Coding notes are
  committed to their local Git vault and actual workspace snapshots are
  recorded, but coding-note search is currently bounded lexical scanning, not
  FTS5. Real coding sessions do not yet create isolated Git worktrees/branches
  or record a complete patch/commit lifecycle.
- Failed verification returns diagnostics and retains generated files for
  inspection; a user-facing restore/rollback control for a completed generated
  project is not yet implemented.

These gaps are part of the remaining roadmap, not silently treated as done.
