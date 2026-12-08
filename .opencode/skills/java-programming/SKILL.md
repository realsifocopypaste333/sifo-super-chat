---
name: Java Programming
description: Teach modern Java and build reliable JVM applications from fundamentals through OOP, collections, generics, streams, concurrency, modules, testing, performance, and secure backend development.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: java
  level: beginner-professional
---

# Java Programming

## Establish compatibility

Inspect JDK version, build tool (Maven/Gradle), source/target release, module usage, frameworks, dependency lock/version catalogs, and CI. Do not use APIs newer than the configured runtime.

## Curriculum

1. Setup: JDK/JRE/JVM distinction, javac/java/jshell, classpath, packages, source layout.
2. Fundamentals: primitives, references, variables, operators, control flow, methods, arrays.
3. OOP: classes, objects, constructors, encapsulation, inheritance, composition, interfaces, records and sealed types when supported.
4. Core APIs: strings, collections, generics, Optional, equals/hashCode, comparators, exceptions.
5. Functional features: lambdas, method references, streams, collectors, functional interfaces.
6. Runtime: garbage collection, memory model, class loading, JIT basics, heap/thread dumps.
7. Concurrency: executors, futures, synchronization, locks, atomics, virtual threads only on compatible JDKs, structured concurrency only when supported by the selected release.
8. I/O and services: NIO, networking, serialization risks, HTTP client, JDBC, transactions.
9. Architecture: dependency injection, layered/domain boundaries, modularity, API compatibility.
10. Delivery: Maven/Gradle, tests, packaging, containers, observability, profiling and security updates.

## Quality and safety rules

- Prefer composition over inheritance when it clarifies behavior.
- Use generics safely; avoid raw types and unchecked casts without justification.
- Do not use Optional as a field/parameter convention without project reason; use it intentionally for return values.
- Close files, streams, JDBC resources and locks using try-with-resources/finally.
- Preserve interruption and cancellation semantics.
- Avoid Java native serialization for untrusted data.
- Use parameterized SQL and validate authorization at the service boundary.
- Avoid logging secrets and personal information.
- Understand equality/hashCode contracts before using objects as map/set keys.

## Verification

Use the project's Maven/Gradle wrapper and configured JDK. Run formatter, compiler warnings, unit/integration tests, static analysis and dependency audit as configured. Check compatibility across supported JDK versions. Use JFR/JMH only when performance questions justify them.

## Exercises

Build a tested CLI, immutable domain model, concurrent task executor, JDBC repository with transaction rollback, and a small REST service.

## References

- Dev.java learning: https://dev.java/learn/
- Java documentation: https://docs.oracle.com/en/java/
- Java language specification: https://docs.oracle.com/javase/specs/
- JUnit 5: https://junit.org/junit5/docs/current/user-guide/
- Maven: https://maven.apache.org/guides/


## SIFO Super Chat compatibility profile

Java is not part of SIFO's current runtime. The checked-in backend is Python/Django, the primary frontend is React/Vite, and frontend/server.mjs provides the Node same-origin proxy. Apply this skill to Java learning or a specifically requested JVM helper—not as a reason to re-platform SIFO.

- Do not add a mandatory JDK/JRE, Maven or Gradle to install.sh. Keep any Java component optional and document its exact runtime requirement.
- If an integration is justified, prefer a CLI/JAR with a stable JSON stdin/stdout contract. Keep authentication, user-facing HTTP routes, chat orchestration and provider configuration in Django; do not add an extra listening port without explicit need.
- Invoke from Python through a fixed, trusted executable/JAR path, shell-free subprocess arguments, strict timeouts, bounded payloads and explicit exit handling. Never execute model-authored Java source.
- Do not let Java independently mutate brain.db, db.sqlite3 or vaults/. Keep persistence behind the SIFO service/orchestrator boundary.
- Exclude class files, target/build directories, local Gradle/Maven caches, credentials and platform binaries from source control.
- Run Maven/Gradle tests only when the corresponding project files and JDK are present; report the checks as unavailable otherwise.
