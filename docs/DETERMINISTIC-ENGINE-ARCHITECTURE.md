# SIFO Deterministic Coding Engine — one core, multiple languages

One language-neutral JSON specification, one Jinja renderer, language-specific source templates, shared browser assets and bounded language adapters. No model/API token is needed for the guided build.

    deterministic command parser / staged Q&A
      -> validated neutral sifo-spec.json
      -> shared renderer + Python/C/C++/Rust source templates
      -> generated browser CRUD workspace (forms, lists, search, edit/delete)
      -> required/min/max/unique validation
      -> optional Tree-sitter parse diagnostics
      -> Python AST + pytest + Ruff, C/C++ compiler, Rust cargo check/test
      -> JavaScript syntax check when Node.js is installed
      -> optional Playwright browser E2E suite
      -> bounded safe-repair/retry loop and verification report

The generated browser CRUD UI is local-first: records persist in that browser's localStorage and can be exported/imported as JSON. It is a working form/list interface, but it is not a multi-user server database or API-backed web application. Generated native-language sources remain independently buildable CLI starters; a network backend and database migrations are a separate future adapter, not implied by the browser UI.

The neutral schema supports Python, C, C++ and Rust mappings for text, integer, decimal, boolean and date fields. The parser accepts explicit Indonesian and English project-creation patterns; use the guided wizard for structured entities, pages, commands, validation rules and generation policy. Unknown natural-language requests are rejected instead of guessed.

Commands use fixed argv, no shell, bounded timeouts and capped retries. Python uses AST/pytest and optional Ruff. C/C++ use available native compilers. Rust uses offline Cargo checks/tests. Node syntax validation runs when Node.js is installed. Missing optional tools are reported as skipped, never as passed.

## Optional deeper validation

    pip install -r requirements-dev.txt
    playwright install chromium

Tree-sitter parses generated source before compiler validation. Playwright exercises the generated CRUD page in a real Chromium browser. The Playwright test is skipped when its Python package is unavailable; install the browser runtime before running it.

## Debian Testing toolchains

    sudo apt install build-essential clang clangd cmake rustc cargo nodejs npm

Python dependencies install Jinja2, pytest and Ruff through requirements.txt. Rust checks remain offline so they do not fetch dependencies during validation.
