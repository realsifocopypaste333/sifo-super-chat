---
name: Python Advanced
description: Teach and review advanced Python including async and concurrency, generators, descriptors, metaclasses, advanced typing, memory and performance, profiling, serialization, and CPython behavior.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: advanced
---

# Python Advanced

## Prerequisites

Require comfort with functions, OOP, iterators/generators, exceptions, context managers, packaging, and tests. Explain missing prerequisites or load python-intermediate.

## Topics

1. Concurrency model: distinguish concurrency from parallelism; threads, processes, event loops; explain the GIL for the exact Python implementation/version.
2. AsyncIO: coroutines, async def, await, tasks, cancellation, timeouts, structured concurrency where supported, async context managers and iterators.
3. I/O strategy: async for high-concurrency I/O when libraries support it; threads for blocking I/O integration; processes for CPU-bound Python work when justified.
4. Generators: lazy pipelines, backpressure, lifecycle, send/close only where useful.
5. Advanced object model: descriptors, attribute access hooks, metaclasses, class creation hooks; prefer simpler alternatives.
6. Typing: protocols, generics, variance concepts, overloads, type narrowing, TypeVar, ParamSpec, Self, TypedDict, type checkers.
7. Memory: references, object lifetime, cycles, garbage collection, weak references, slots; measure before optimizing.
8. Performance: cProfile, timeit, tracemalloc, algorithmic complexity, realistic workloads, avoid premature micro-optimization.
9. Serialization: JSON, pickle risks, schema validation, compatibility and versioning, untrusted input.
10. Extensibility: import hooks and plugin architectures only when requirements warrant them.

## Async correctness

- Do not call blocking network/file APIs directly in the event loop; use async-native APIs or an executor.
- Avoid unbounded task groups and queues.
- Propagate cancellation and clean up resources in finally/async context managers.
- Add explicit network timeouts.
- Avoid shared mutable state across tasks without synchronization.
- Test cancellation, timeouts, partial failures, and shutdown.
- Explain event-loop ownership; do not mix sync/async APIs casually.

## Exercise ladder

- Async HTTP client with bounded concurrency, retries with jitter, timeout and cancellation tests.
- Producer/consumer pipeline with bounded asyncio.Queue.
- Multiprocess CPU workload with measurable speedup and safe startup.
- Memory investigation of a streaming parser with tracemalloc.
- Typed plugin system using Protocol and runtime validation.

Explain trade-offs, failure modes, and version compatibility. Show a minimal correct implementation and production considerations. Do not use metaclasses or concurrency merely to appear advanced.

## References

- AsyncIO: https://docs.python.org/3/library/asyncio.html
- Concurrent execution: https://docs.python.org/3/library/concurrent.futures.html
- Threading: https://docs.python.org/3/library/threading.html
- Multiprocessing: https://docs.python.org/3/library/multiprocessing.html
- Profiling: https://docs.python.org/3/library/profile.html
- Typing: https://docs.python.org/3/library/typing.html


## SIFO Super Chat compatibility profile

SIFO's Python runtime is a threaded Django/Gunicorn backend launched by frontend/server.mjs. The current launcher configures one Gunicorn worker with eight gthread threads. Treat shared state, caches, cancellation and SQLite writes as concurrent code.

- The chat pipeline is brain_app/services.py::proses_chat_ai; the collaborator worker and per-agent skill dispatch are in brain_app/debat.py. Both depend on the shared reader brain_app/opencode_skills.py. Changes to shared async/thread/cancellation behavior must account for both paths.
- Provider inference is abstracted in brain_app/providers.py. Use existing chat_llm/generate_llm/provider functions rather than creating direct provider clients or global event loops.
- Existing Ollama cancellation uses request-scoped context and cancellation helpers. Preserve cancellation propagation and response cleanup; do not introduce unbounded tasks or long-lived threads.
- SQLite application data goes through get_db() with WAL and busy timeout. Keep transactions short, close every connection, and do not hold database locks during model/network calls.
- Avoid converting synchronous Django views or the established provider layer to asyncio without a measured requirement and a compatibility plan for Django, ORM, streaming responses and installed libraries.
- Do not mutate module-global collaborator state without the existing locks/persistence model. Test concurrent requests, cancellation, timeouts, worker restart and partial failure.
- Use the existing venv and project dependencies. Never add a runtime dependency or rewrite the service launcher as a side effect of an advanced-language exercise.
