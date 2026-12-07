# SIFO AI Skills: OpenCode and Programming Languages

SIFO discovers project skills from .opencode/skills/<skill-id>/SKILL.md. The directory name is the exact, case-sensitive skill ID. Each file uses OpenCode-compatible YAML frontmatter with a name and description.

## SIFO project-specific compatibility\n\nEvery language skill now contains a SIFO integration profile. The shared project skill documents the actual Django/React/Node stack, the two separate SQLite stores, provider abstraction, vault persistence, installer constraints, and the distinction between read-only OpenCode SKILL.md files and the separate JSON custom-skill executor. Load @sifo-super-chat-project alongside the relevant language skill when changing this repository.\n\nThe project skill catalogue is discovered from the repository-root .opencode/skills directory. frontend/server.mjs resolves the repository root and launches Gunicorn with that root as its working directory.\n\n## Shared availability

The existing OpenCode skill engine is used by both:
- Standard chat: brain_app/services.py / chat processing.
- AI Collaborator: brain_app/debat.py / collaborator agent turns.

Both modes use the same skill catalogue, permission checks, on-demand loading, and supporting-resource reader. Skills are instructions and reference material; SIFO does not execute scripts bundled inside OpenCode skills.

## Included skills

| Skill ID | Scope |
|---|---|
| sifo-super-chat-project | Mandatory architecture, compatibility, security, storage, provider and verification contract for this repository |\n| lsp-code-intelligence | LSP workflow, diagnostics, symbols, references, safe refactors and actual capability checks |
| python-foundations | Beginner Python setup, syntax, variables, functions, files and exceptions |
| python-intermediate | Idiomatic Python, OOP, generators, typing and standard library |
| python-advanced | AsyncIO, concurrency, advanced typing, memory and profiling |
| python-professional | Production architecture, reliability, observability, CI and delivery |
| python-testing-quality | pytest, unittest, mocks, coverage and static analysis |
| python-backend-api | Django, FastAPI, Flask, REST, databases and backend security |
| python-data-ai | NumPy, pandas, ML, PyTorch, RAG and agent evaluation |
| python-security | Secure coding, threat modeling, dependency and supply-chain safety |
| python-learning-coach | Progressive Python curriculum, exercises, assessment and mastery |
| c-programming | C fundamentals, pointers, allocation, undefined behavior, systems and secure development |
| cpp-programming | Modern C++, RAII, STL, templates, concurrency, CMake and testing |
| rust-programming | Ownership, borrowing, lifetimes, traits, Cargo, async and safe systems programming |
| go-programming | Go fundamentals, packages, interfaces, concurrency, services and testing |
| javascript-typescript | Browser/Node JavaScript, TypeScript, async, web architecture and security |
| java-programming | Modern Java, JVM, collections, concurrency, backend and testing |
| csharp-dotnet | C#, .NET, async, LINQ, ASP.NET Core, EF Core and delivery |
| php-programming | Modern PHP, Composer, databases, frameworks and web security |
| bash-shell-scripting | Bash/POSIX shell automation, safe scripting, Linux tools and testing |
| sql-databases | SQL fundamentals, dialects, schema design, transactions and query tuning |

## How to invoke

The model can select a skill when relevant. A user can explicitly request one with its exact ID, for example:
- @c-programming
- @cpp-programming
- @rust-programming
- @go-programming
- @javascript-typescript
- @java-programming
- @csharp-dotnet
- @php-programming
- @bash-shell-scripting
- @sql-databases
- @python-foundations
- @python-learning-coach
- @sifo-super-chat-project\n- @lsp-code-intelligence

Do not load unrelated skills. If permission is ask, the user must explicitly request the skill. If permission is deny, the skill cannot be loaded.

## LSP capability limitation

A skill provides workflow instructions; it does not install or launch a language server and does not add LSP tools to SIFO. The LSP skill checks actual tool availability and must use repository search, compiler diagnostics, static analyzers and tests as honest fallbacks when no LSP bridge exists. Server suggestions in the LSP skill are candidates to check, not proof that a server is installed or connected.

## Sources and learning references

The skill content is original instructional material informed by official language documentation and established learning resources. It is not copied course content:
- Python: https://docs.python.org/3/tutorial/
- Harvard CS50P: https://cs50.harvard.edu/python/
- C reference: https://en.cppreference.com/w/c
- C++ learning: https://www.learncpp.com/
- C++ Core Guidelines: https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines
- Rust Book: https://doc.rust-lang.org/book/
- Rustlings: https://github.com/rust-lang/rustlings
- Go documentation and tutorials: https://go.dev/doc/
- JavaScript Guide: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide
- TypeScript Handbook: https://www.typescriptlang.org/docs/handbook/intro.html
- Java learning: https://dev.java/learn/
- C# documentation: https://learn.microsoft.com/en-us/dotnet/csharp/
- PHP manual: https://www.php.net/manual/en/
- GNU Bash manual: https://www.gnu.org/software/bash/manual/bash.html
- PostgreSQL SQL documentation: https://www.postgresql.org/docs/current/sql.html
- SQLite documentation: https://www.sqlite.org/docs.html
- OpenCode Agent Skills: https://opencode.ai/docs/skills/
- OpenCode LSP: https://opencode.ai/docs/lsp/

Third-party material retains its original license. These skill files contain original summaries, workflows, safety rules and links.
\n\n## Runtime compatibility boundaries\n\nPython/Django and JavaScript/JSX are the current application runtimes. C, C++, Rust, Go, Java, C#, and PHP are language/learning skills and optional integration guidance only; they do not install or enable those runtimes. The LSP skill is an honest workflow guide; SIFO does not yet provide its own live LSP client/JSON-RPC bridge.\n