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
