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
