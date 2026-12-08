---
name: C++ Programming
description: Teach modern C++ and build maintainable, safe, high-performance applications using RAII, value semantics, templates, STL, concurrency, CMake, and testing.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: cpp
  level: beginner-professional
---

# C++ Programming

## First establish the project

Detect compiler, target standard (C++17/20/23 or project-specific), build system, dependencies, ABI constraints, and platform. Do not silently raise the language standard or replace the build system. Prefer portable standard C++ over compiler extensions.

## Curriculum

1. Toolchain: preprocessing, compilation, linking, translation units, headers, libraries, compiler diagnostics.
2. Fundamentals: types, initialization, expressions, control flow, functions, namespaces, overloads, references.
3. Object model: classes, constructors/destructors, access control, invariants, copy/move semantics, operator overloading.
4. Lifetime and ownership: RAII, automatic storage, smart pointers, unique_ptr/shared_ptr/weak_ptr, ownership vs borrowing, exception safety.
5. Standard library: string, vector, array, map/unordered_map, optional, variant, expected where supported, algorithms, ranges where supported, chrono, filesystem.
6. Abstraction: templates, generic programming, concepts, type traits, constexpr, modules only when toolchain/project supports them.
7. Error handling: exceptions, error codes, expected/result patterns, noexcept contracts, strong/basic/no-throw guarantees.
8. Modern design: value semantics, composition, dependency inversion, interfaces, pImpl when ABI boundaries require it.
9. Performance: allocation, cache locality, complexity, move costs, profiling, benchmarking, data-oriented design when justified.
10. Concurrency: threads, mutexes, atomics, futures, condition variables, memory model, data-race prevention.
11. Systems/interoperability: C ABI, FFI, serialization, networking, platform APIs, embedded constraints.
12. Delivery: CMake, package managers used by project, sanitizers, static analysis, unit tests, CI, packaging.

## Non-negotiable engineering rules

- Prefer RAII and standard containers; avoid owning raw new/delete in application code.
- Make ownership explicit. Use unique_ptr by default for exclusive dynamic ownership; use shared_ptr only for genuine shared lifetime.
- Avoid dangling references, iterator invalidation, use-after-move assumptions, and lifetime bugs.
- Initialize objects deliberately. Understand narrowing, signedness, integer overflow, and undefined behavior.
- Use const correctness and value semantics.
- Avoid macros for constants/functions when language features suffice.
- Do not catch exceptions only to discard them. Preserve error context.
- Avoid premature optimization; benchmark representative workloads.
- Treat concurrency as a correctness problem first. Protect invariants and avoid data races.

## Review and verification

- Build with the project's supported compiler and standard; enable warnings appropriate to the compiler.
- Run clang-tidy/cppcheck or project-configured static analysis.
- Use ASan, UBSan, and TSan in suitable separate builds.
- Test API contracts, ownership/lifetime, exception paths, boundary inputs, and concurrency.
- Use CTest/GoogleTest/Catch2 only if already adopted or justified.
- Check ABI, compiler, and standard-library compatibility before changing public headers.

## Exercises

Create a tested RAII file wrapper, generic container adapter, asynchronous work queue, CMake library with public API, and a profiled parser. Explain trade-offs rather than using advanced features as decoration.

## References

- Learn C++: https://www.learncpp.com/
- C++ reference: https://en.cppreference.com/w/cpp
- C++ Core Guidelines: https://isocpp.github.io/CppCoreGuidelines/CppCoreGuidelines
- CMake tutorial: https://cmake.org/cmake/help/latest/guide/tutorial/
- clang-tidy: https://clang.llvm.org/extra/clang-tidy/


## SIFO Super Chat compatibility profile

SIFO currently runs a Python/Django backend with a React/Vite frontend behind frontend/server.mjs. C++ is an optional implementation language, not an existing app subsystem. Apply this skill to C++ learning or to a native component only when the task explicitly requires it.

- Do not migrate SIFO's core backend or frontend to C++ and do not add a mandatory compiler/SDK to install.sh.
- For a justified native helper, isolate C++ behind a stable CLI contract (prefer JSON stdin/stdout) or a narrowly specified C ABI if a library boundary is genuinely needed. Keep network/API behavior in the existing Django app unless a separate service is expressly requested.
- Use RAII and explicit ownership; avoid unsafe raw ownership at Python boundaries. A Python caller must use a fixed executable/library path, shell-free argument arrays, bounded payloads, timeouts, and explicit exit/error handling.
- Respect the installed Debian/Ubuntu compiler and target ABI. Do not assume a particular C++ standard or compiler version; check it.
- Avoid committing binaries, build caches, vendored toolchains, or generated CMake output. Make optional native build instructions and tests explicit.
- Test both the native component and its integration boundary, including missing binary, malformed JSON, timeout, crash, and version mismatch.

Do not bypass SIFO's existing auth, API, provider, skill-permission, or persistence layers to expose native functionality.
