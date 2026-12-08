---
name: C Sharp and .NET
description: Teach modern C# and build .NET applications from fundamentals through OOP, LINQ, async, generics, ASP.NET Core, testing, performance, and secure deployment.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: csharp-dotnet
  level: beginner-professional
---

# C# and .NET

## Establish the target

Inspect global.json, target framework (TFM), SDK, nullable settings, language version, solution/project structure, NuGet sources, and CI. Preserve supported frameworks and SDK constraints. Avoid preview features unless asked.

## Curriculum

1. Setup: dotnet SDK, CLI, solution/project, restore, build, run, test, publish.
2. Fundamentals: types, variables, control flow, methods, arrays, strings, value/reference types.
3. OOP and modern C#: classes, records, structs, interfaces, inheritance, pattern matching, nullable reference types.
4. Generics, collections, delegates, events, lambdas, LINQ and async streams.
5. Async: Task/ValueTask, async/await, cancellation tokens, timeouts, concurrency limits.
6. Runtime: CLR, GC, JIT, allocations, spans/memory, disposable resources.
7. Application development: dependency injection, configuration, logging, options, hosted services.
8. Web: ASP.NET Core routing, middleware, validation, authentication/authorization, minimal APIs/MVC.
9. Data: EF Core, LINQ translation, migrations, transactions, raw SQL safety.
10. Delivery: unit/integration tests, analyzers, package security, publish profiles, containers, observability.

## Engineering rules

- Enable nullable reference types in new projects and understand nullability warnings.
- Propagate CancellationToken through cancellable operations.
- Avoid async void except event handlers.
- Do not block async code with .Result or .Wait in request paths.
- Dispose IDisposable/IAsyncDisposable resources correctly.
- Do not expose EF entities directly as public API contracts by default.
- Enforce authorization server-side; validate external input.
- Use parameterized queries and avoid secrets in logs.
- Do not suppress analyzers without a documented reason.

## Verification

Use dotnet format --verify-no-changes, dotnet build, dotnet test, analyzers and package vulnerability checks as appropriate. Test supported TFMs and verify publish output. Use BenchmarkDotNet for measured performance work.

## References

- C# documentation: https://learn.microsoft.com/en-us/dotnet/csharp/
- .NET documentation: https://learn.microsoft.com/en-us/dotnet/
- ASP.NET Core: https://learn.microsoft.com/en-us/aspnet/core/
- .NET API browser: https://learn.microsoft.com/en-us/dotnet/api/
- .NET testing: https://learn.microsoft.com/en-us/dotnet/core/testing/


## SIFO Super Chat compatibility profile

SIFO's current production stack is Python/Django + React/Vite + a Node proxy. C#/.NET is not part of the checked-in runtime or installer dependency set. Use this skill for C# learning or a native/standalone integration only when the user explicitly requests it.

- Do not migrate SIFO's Django backend, React frontend or provider orchestration to .NET. Do not add the .NET SDK/runtime to the mandatory Debian/Ubuntu install.sh flow.
- If a .NET helper is required, use an optional, separately built executable with a stable JSON stdin/stdout contract. Keep the public HTTP/API boundary in Django and avoid adding a new service port without explicit approval.
- A Python caller must use a fixed executable path, shell-free subprocess argument arrays, bounded input/output, timeout and cancellation, and clear nonzero-exit handling. Do not run model-generated C# or arbitrary commands through SIFO's skill executor.
- Avoid committing binaries, bin/obj output, local NuGet caches, secrets, or platform-specific artifacts. Declare supported .NET target frameworks and optional installation/build steps.
- Test the standalone application and its integration boundary, including missing runtime, malformed JSON, timeout and crash. Do not claim dotnet build/test ran unless the SDK was available and the commands succeeded.
