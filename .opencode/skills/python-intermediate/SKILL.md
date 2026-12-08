---
name: Python Intermediate
description: Build intermediate Python ability with idiomatic data structures, comprehensions, iterators, generators, decorators, context managers, modules, typing, exceptions, standard library, and maintainable object-oriented design.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: intermediate
---

# Python Intermediate

## Prerequisite

The learner can independently write functions, use core collections, loops, imports, and file I/O. If not, load python-foundations first.

## Curriculum

### Data model and collections
- Mutability, aliasing, shallow/deep copies, hashability, equality and identity.
- Lists, tuples, dictionaries, sets; complexity intuition for common operations.
- Comprehensions and generator expressions; avoid dense nested comprehensions.
- Sorting with key functions, stable sorting, collections helpers.

### Functions and abstraction
- Positional-only, keyword-only, variadic parameters, defaults, mutable-default pitfalls.
- Closures, scope, LEGB, first-class and higher-order functions.
- Iterables, iterators, generators, yield, yield from, lazy evaluation.
- Decorators with functools.wraps; parameterized decorators after simple ones.
- Context managers, with, contextlib, resource cleanup.

### Object-oriented Python
- Classes, instances, attributes, methods, properties, class/static methods.
- Composition versus inheritance; protocols and duck typing.
- Dataclasses, enums, abstract base classes, descriptors introduction.
- Dunder methods and the data model; avoid magic methods without a real need.

### Robust programs
- Exception hierarchy, custom exceptions, exception chaining, narrow catches.
- Logging instead of scattered prints in applications.
- pathlib, datetime, json, csv, argparse, subprocess, sqlite3.
- Environment configuration; never commit secrets.
- Type hints: built-in generics, unions, TypedDict, Protocol, and generics basics.

### Engineering workflow
- Virtual environments with python -m venv .venv.
- Install dependencies through the project's chosen tool; pin intentionally.
- Package layout, imports, pyproject.toml, entry points.
- Git branches, small commits, code review, reproducible commands.

## Practice projects

1. Log parser streaming a large file without loading it all into memory.
2. Plugin registry using callables and protocols.
3. CLI backup index using pathlib, hashlib, JSON, and argparse.
4. SQLite repository layer with transactions and parameterized SQL.
5. Context-managed temporary workspace with guaranteed cleanup.

## Review checklist

Are functions cohesive? Are mutable defaults avoided? Are exceptions caught at the right boundary? Are resources closed with context managers? Are type hints accurate? Are public APIs documented? Do tests verify behavior?

## References

- Python standard library: https://docs.python.org/3/library/
- Python data model: https://docs.python.org/3/reference/datamodel.html
- Typing: https://docs.python.org/3/library/typing.html
- Python Packaging User Guide: https://packaging.python.org/
- Real Python: https://realpython.com/
- Exercism Python: https://exercism.org/tracks/python


## SIFO Super Chat compatibility profile

When applying intermediate Python to SIFO, follow the real repository boundaries: Django project core_project/, application modules brain_app/, React/Vite frontend frontend/src/, and shared OpenCode skills under .opencode/skills/.

- Prefer the project's established Python standard-library and Django patterns. Check requirements.txt and the installed venv before suggesting third-party packages; do not introduce FastAPI, Flask, Poetry, or a second package manager into the existing Django app.
- Existing application data is accessed through brain_app/services.py::get_db(), which opens brain.db with SQLite WAL, busy timeout, foreign keys and sqlite-vec. Use the established helper and parameterized SQL for existing application tables; do not silently switch those tables to Django ORM or create a second database.
- Django auth/session models and app data in brain.db are different storage concerns. Inspect settings and services before writing a query or migration.
- Reuse brain_app/providers.py for model calls; brain_app/services.py for standard chat; brain_app/debat.py for AI Collaborator; brain_app/opencode_skills.py for OpenCode skill discovery/permissions.
- Keep reusable behavior in a focused module and test it with temporary data/mocks. Never place secrets, runtime database files, generated model data, or user vault contents in source control.
- The separate user-authored JSON skill engine in brain_app/skills.py is not the OpenCode SKILL.md loader. Do not mix its shell/python/pipeline execution semantics with read-only OpenCode skills.
