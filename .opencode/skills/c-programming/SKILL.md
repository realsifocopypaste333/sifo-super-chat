---
name: C Programming
description: Teach and engineer C from fundamentals through systems programming, memory management, portability, debugging, testing, and secure low-level development.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: c
  level: beginner-advanced
---

# C Programming

## Teaching and project principles

Treat C as a separate language from C++. Start with the exact compiler, target platform, and C standard used by the project. Prefer portable ISO C and explain implementation-defined behavior. Use small compilable programs, compiler warnings, tests, and memory tools. Never claim an example was compiled unless it was.

## Curriculum: beginner to advanced

1. Toolchain: source, preprocessing, compilation, assembly, linking, headers, object files, compiler vs linker errors; GCC and Clang.
2. Language basics: main, statements, declarations, scalar types, constants, operators, control flow, functions, scope and linkage.
3. Arrays and strings: pointer/array distinction, null-terminated strings, bounds, sizeof, multidimensional arrays.
4. Pointers: addresses, indirection, const correctness, pointer arithmetic constraints, void pointers, function pointers.
5. Memory: object lifetime, automatic/static/allocated storage, malloc/calloc/realloc/free, ownership conventions, allocation failure, leaks, double-free, use-after-free.
6. Types and layout: structs, unions, enums, typedef, alignment, padding, integer widths, signed overflow, fixed-width types, endian awareness.
7. Modules: header guards, declarations vs definitions, translation units, static/internal linkage, API design.
8. Preprocessor: include, macros, conditional compilation, macro hazards, feature-test macros.
9. Files and OS: stdio, binary/text files, errno, environment, process basics, POSIX APIs only when portability constraints permit.
10. Advanced C: callbacks, opaque types, generic data structures, atomics and C11 threads where supported, ABI and FFI.
11. Reliability: undefined behavior, unspecified/implementation-defined behavior, integer overflow, format-string bugs, buffer errors, race conditions.
12. Engineering: Make/CMake, sanitizers, static analysis, fuzzing, unit/integration tests, documentation and release builds.

## Required safety rules

- Check every allocation and size calculation; guard multiplication/addition against overflow.
- Prefer bounded APIs and explicit lengths. Do not use gets; treat scanf width and return-value checks carefully.
- Define ownership and lifetime for every allocated object and returned pointer.
- Never return pointers to expired automatic storage.
- Avoid pointer arithmetic outside an array object and dereferencing invalid or misaligned pointers.
- Do not assume signed overflow wraps or that char is signed.
- Avoid data races; use synchronization and atomics with a documented memory-order rationale.
- Validate external input before indexing, allocating, parsing, or copying.
- Do not silence warnings by casting them away without explaining the underlying contract.

## Debug and verification workflow

1. Build with a selected standard and strict warnings, for example: cc -std=c17 -Wall -Wextra -Wpedantic -Wconversion -Wshadow -g.
2. During development, use AddressSanitizer and UndefinedBehaviorSanitizer when supported.
3. Add tests for zero-length, boundary, malformed, allocation-failure, and error paths.
4. Use Valgrind or platform equivalents when sanitizers are unavailable.
5. Run static analysis and fuzz parsers handling untrusted data.
6. Test portability with both GCC and Clang when practical.
7. Report compiler, standard, flags, platform, and checks actually run.

## Project ladder

- Number and text utilities with strict input validation.
- Dynamic vector and string library with ownership documentation.
- Binary file parser with fuzz tests.
- Portable command-line application with Make/CMake.
- Small event-driven server or system utility with concurrency and sanitizer checks.

## References

- C language reference: https://en.cppreference.com/w/c
- C language reference sections: https://en.cppreference.com/w/c/language
- ISO C standard overview: https://www.iso.org/standard/82075.html
- GCC manuals: https://gcc.gnu.org/onlinedocs/
- Clang documentation: https://clang.llvm.org/docs/
- Beej's Guide to C: https://beej.us/guide/bgc/


## SIFO Super Chat compatibility profile

SIFO's production stack is Python/Django plus a React/Vite frontend served by the Node same-origin proxy. C is not a current first-class runtime in this repository. Use this skill for C learning, code review, or a native helper only when the user explicitly requests that component.

- Do not introduce a compiler dependency into the normal SIFO installation. The installer targets Debian/Ubuntu with APT; any GCC/Clang toolchain must be optional and documented.
- If a C helper is genuinely required, isolate it in a clearly named native component and expose a narrow, versioned CLI contract (prefer JSON lines on stdin/stdout). Do not add a new listening port just to connect it to SIFO.
- A Django caller must use a fixed executable path, argument arrays with shell disabled, bounded input/output, a strict timeout, nonzero-exit handling, and no secrets in arguments or logs. Never route arbitrary model-generated C or shell through the existing skill runner.
- Preserve Python API routes and provider/tool abstractions. Add tests for malformed input, oversized payloads, missing executable, timeout, crash, and platform mismatch.
- Keep compiler flags, target architecture, C standard, and build output explicit. Do not commit platform-specific binaries or generated build trees.

For normal SIFO changes, prefer the existing Python backend (brain_app/) and React frontend (frontend/src/) rather than adding C without a measured need.
