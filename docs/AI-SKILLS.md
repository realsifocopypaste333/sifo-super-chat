# SIFO AI Skills: OpenCode and Python

SIFO discovers project skills from .opencode/skills/<skill-id>/SKILL.md. The directory name is the exact, case-sensitive skill ID. Each file uses OpenCode-compatible YAML frontmatter with a name and description.

## Shared availability

The existing OpenCode skill engine is used by both:
- Standard chat: brain_app/services.py / chat processing.
- AI Collaborator: brain_app/debat.py / collaborator agent turns.

Both modes use the same skill catalogue, permission checks, on-demand loading, and supporting-resource reader. Skills are instructions and reference material; SIFO does not execute scripts bundled inside OpenCode skills.

## Included skills

| Skill ID | Scope |
|---|---|
| lsp-code-intelligence | LSP concepts, diagnostics, symbols, references, safe refactors, capability checks |
| python-foundations | Beginner Python from setup and syntax through files and exceptions |
| python-intermediate | Idiomatic Python, OOP, generators, typing, standard library |
| python-advanced | AsyncIO, concurrency, advanced typing, memory and profiling |
| python-professional | Production architecture, reliability, observability, CI and delivery |
| python-testing-quality | pytest, unittest, mocks, coverage, static analysis |
| python-backend-api | Django, FastAPI, Flask, REST, databases and backend security |
| python-data-ai | NumPy, pandas, ML, PyTorch, RAG and agent evaluation |
| python-security | Secure coding, threat modeling, dependency and supply-chain safety |
| python-learning-coach | Progressive curriculum, exercises, assessment and mastery |

## How to invoke

The model can select a skill when relevant. A user can explicitly request one with its exact ID, for example:

- @python-foundations
- @python-learning-coach
- @python-advanced
- @lsp-code-intelligence

Do not load unrelated skills. If permission is ask, the user must explicitly request the skill. If permission is deny, the skill cannot be loaded.

## Important LSP limitation

A skill provides workflow instructions; it does not install or launch a language server and does not add LSP tools to SIFO. The LSP skill checks actual tool availability and must use repository search, diagnostics, type checkers, and tests as honest fallbacks when no LSP bridge exists.

## Learning resource provenance

The curriculum is original guidance informed by primary or established learning references, not copied course content:
- Python language tutorial: https://docs.python.org/3/tutorial/
- Python standard library: https://docs.python.org/3/library/
- Harvard CS50P: https://cs50.harvard.edu/python/
- Exercism Python track: https://exercism.org/tracks/python
- Real Python: https://realpython.com/
- Python Packaging User Guide: https://packaging.python.org/
- OpenCode Agent Skills: https://opencode.ai/docs/skills/
- OpenCode LSP: https://opencode.ai/docs/lsp/

Third-party material retains its original license. These skill files contain original summaries, workflows, and links.
