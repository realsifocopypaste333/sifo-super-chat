# SIFO Deterministic Coding Engine

## Implemented first milestone

The engine is deterministic and does not import or call AI providers. It supports:
- Indonesian and English commands for Python, C and Rust starter projects.
- Versioned JSON plans regenerated and checked server-side, with explicit confirmation.
- Fixed project templates for Python, C (CMake) and Rust (Cargo).
- Python function insertion after parsing the existing source with ast.
- Isolated project directories, workspace path/symlink checks, exclusive file creation and bounded writes.
- Active Code Studio session enforcement and Working SQLite file snapshots.
- Python syntax validation, bounded C compiler/Rust Cargo checks when toolchains are installed.\n- Outbox synchronization with a visible pending flag.

## Supported commands

- buat proyek python kalkulator
- buat proyek c hello
- buat proyek rust hello_world
- tambah fungsi jumlah di app.py dengan param a, b

English equivalents are supported for the same grammar.

## API

POST /api/code/deterministic/ (authenticated and CSRF protected).

Plan:
{"action":"plan","command":"buat proyek python kalkulator"}

Execute a reviewed plan:
{"action":"execute","plan":{...},"session_id":"ACTIVE_SESSION_ID","confirmed":true}

The server regenerates the plan from the original command and compares it with the reviewed plan. Existing files are never overwritten. Projects are created in a new directory named after the project.
Execution requires an active Code Studio coding session. Generated files are
recorded in the existing Working SQLite and synchronized through the existing
three-store outbox.

## Explicit limitations

This milestone does not claim arbitrary natural-language coding, arbitrary
refactoring, compiler-driven repair, or autonomous C/Rust modification.
C and Rust currently have starter templates and optional bounded compiler checks only. Python function insertion
is a bounded AST-validated append operation. No generic error auto-fix is
attempted. These are subsequent milestones and must not be presented as done.

## Verification

Run:
python manage.py test brain_app.test_deterministic_engine brain_app.test_git_orchestration brain_app.test_code_studio
python manage.py check
