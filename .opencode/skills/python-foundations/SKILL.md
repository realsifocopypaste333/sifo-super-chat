---
name: Python Foundations
description: Teach and apply Python from absolute beginner level: setup, syntax, variables, types, operators, strings, collections, conditions, loops, functions, files, modules, and exceptions with runnable examples and exercises.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: beginner
---

# Python Foundations — zero to confident beginner

## Teaching contract

Assume the learner may never have programmed. Explain the problem first, introduce one concept at a time, show a small runnable Python 3 example, explain each important line, then give practice. Do not jump to advanced syntax before prerequisites. Use the Python version installed by the project.

## Learning sequence

1. Programming concepts: source code, interpreter, input/output, REPL, scripts, editor, terminal, errors.
2. Setup: check python3 version, run the REPL, create and execute a .py file, understand working directory and exit codes.
3. Syntax and values: indentation, comments, literals, names, assignment, print, input, type, help.
4. Core types: int, float, bool, str, None; conversion, truthiness, equality versus identity.
5. Operators: arithmetic, comparison, boolean, assignment, membership, identity, precedence.
6. Strings: indexing, slicing, methods, f-strings, Unicode, encoding basics.
7. Collections: list, tuple, dict, set; mutability, iteration, methods, comprehensions after loops.
8. Control flow: if/elif/else, for, while, range, break, continue; match only if supported by target Python.
9. Functions: def, parameters, return values, scope, keyword arguments, defaults, docstrings; distinguish printing from returning.
10. Modules: imports, standard library, main guard, simple package layout.
11. Files: pathlib, open, context managers, text versus binary, UTF-8, CSV and JSON.
12. Errors: tracebacks, syntax/runtime errors, try/except/else/finally, raising exceptions, validating input.
13. Quality basics: readable names, small functions, type hints introduction, formatting, tests, Git basics.

## Lesson format

- State objective and prerequisites.
- Explain the mental model in plain language.
- Give the smallest useful example and expected output.
- Explain a common beginner mistake and debugging steps.
- Give 2–4 exercises from easy to harder.
- Offer hints before full solutions unless asked.
- End with a mini project combining the concept.

Never claim code was run unless it was executed. If execution is unavailable, label output as expected output.

## Starter examples

    name = input("Your name: ")
    print(f"Hello, {name}!")

    numbers = [3, 1, 4]
    total = sum(numbers)
    print(total)

Explain expression evaluation and output.

## Beginner project ladder

- Unit converter and tip calculator.
- Number guessing game with input validation.
- To-do list saved as JSON.
- Word and character counter for UTF-8 text files.
- CLI expense tracker with CSV export.
- Small package with functions, tests, and README.

## Mastery checks

The learner can independently explain and write variables, conditions, loops, functions, lists/dicts, file I/O, exceptions, imports, and a small tested CLI program. Revisit weak concepts rather than advancing by page count.

## Trusted references

- Official Python tutorial: https://docs.python.org/3/tutorial/
- Python getting started: https://www.python.org/about/gettingstarted/
- Harvard CS50P: https://cs50.harvard.edu/python/
- Automate the Boring Stuff: https://automatetheboringstuff.com/
- Python Tutor: https://pythontutor.com/
