# SIFO Deterministic Coding Engine — one core, multiple languages

One language-neutral JSON specification, one shared Jinja renderer, one
bounded execution pipeline, and separate language template packs/adapters.

    staged no-AI Q&A wizard / answers
      -> deterministic parser
      -> neutral sifo-spec.json
      -> language selection
      -> templates/{python,c,cpp,rust}
      -> shared Jinja renderer
      -> pytest/ruff, C/C++ compiler, cargo JSON diagnostics
      -> shared retry loop and safe repair rules
      -> verification report

The schema stores project name/language, entities, abstract field types
(text, integer, decimal, boolean, date), pages, CLI commands, validation
rules, and generation policy. It never stores language-specific source code.
Native type mappings live in specification.LANGUAGE_TYPES.

Python uses compileall, pytest and optional Ruff. C/C++ use fixed-argument
compiler invocations with timeouts. Rust uses cargo check --offline with
--message-format=json and cargo test. Commands never run through a shell.
Retries are capped at two. Safe repairs are opt-in and limited to Ruff safe
fixes and Cargo compiler suggestions. C/C++ diagnostics are reported without
attempting arbitrary source rewrites.

This milestone generates typed CLI starter projects and stores the full
neutral spec. It does not claim arbitrary web pages, migrations, or complete
applications from unrestricted natural-language descriptions.

## Debian Testing toolchains

The Python dependencies install Jinja2, pytest and Ruff through requirements.txt.
For native checks and the optional C/C++ LSP, install the system toolchains:

    sudo apt install build-essential clang clangd cmake rustc cargo

Missing native tools are reported as skipped, not silently marked as compiler
success. Rust checks run offline so they do not fetch dependencies during a
workspace validation.
