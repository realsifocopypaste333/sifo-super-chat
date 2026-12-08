---
name: JavaScript and TypeScript
description: Teach and engineer JavaScript and TypeScript for browser and Node.js environments, from fundamentals through async programming, type systems, frontend/backend architecture, testing, performance, and web security.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: javascript-typescript
  level: beginner-professional
---

# JavaScript and TypeScript

## Detect the runtime first

Determine browser vs Node.js vs other runtime, package manager, module system (ESM/CommonJS), framework, JavaScript target, TypeScript version, tsconfig, lockfile, and test/build commands. Never assume browser APIs exist in Node or vice versa. Respect project package manager and lockfile.

## JavaScript curriculum

- Values, primitives, objects, coercion, equality, operators, scope, closures, functions, prototypes, classes.
- Arrays, maps, sets, destructuring, spread/rest, iteration, generators.
- Modules, ESM, CommonJS interoperability, package resolution.
- Promises, async/await, event loop, microtasks, timers, cancellation patterns.
- Browser DOM, events, forms, accessibility, fetch, storage and security boundaries.
- Node.js streams, filesystem, processes, networking and lifecycle.
- Errors, debugging, source maps, memory and performance profiling.

## TypeScript curriculum

- Type annotations, inference, structural typing, interfaces, aliases, unions and intersections.
- Narrowing, discriminated unions, unknown vs any, never, nullability and strict mode.
- Generics, constraints, utility types, mapped and conditional types, template literal types.
- Functions, overloads, classes, modules, declaration files and type augmentation.
- Runtime validation: compile-time types do not validate untrusted JSON or HTTP input.
- tsconfig, compiler options, project references, build pipelines and JS interoperability.

## Engineering and security

- Prefer strict TypeScript for new typed projects; do not convert an existing project wholesale without migration plan.
- Avoid any; isolate unavoidable unsafe typing and validate at boundaries.
- Treat DOM HTML, URLs, messages, JSON, local storage, environment values and user input as untrusted.
- Prevent XSS with safe DOM APIs and framework escaping; avoid eval and unsafe HTML injection.
- Validate authorization on the server; never trust client-side checks.
- Avoid prototype-pollution-prone merges and unsafe object traversal.
- Handle rejected promises and abortable requests; prevent stale-response UI races.
- Clean up listeners, observers, timers, subscriptions, and resources.
- Avoid unbounded concurrency and memory-retaining closures.
- Keep accessibility, keyboard interaction, focus management and reduced-motion behavior in scope for UI work.

## Verification

Use repository scripts first. Typical checks are eslint, prettier --check, tsc --noEmit, unit/component tests, browser integration tests, and production build. Test supported browsers and Node versions when the project specifies them. Do not claim tests passed if not executed.

## Project ladder

Build a browser interaction, typed reusable library, accessible frontend component, Node CLI, REST API client/server, and tested application with CI.

## References

- MDN JavaScript Guide: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide
- JavaScript reference: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference
- TypeScript Handbook: https://www.typescriptlang.org/docs/handbook/intro.html
- TypeScript docs: https://www.typescriptlang.org/docs/
- Node.js documentation: https://nodejs.org/docs/latest/api/
- ECMAScript specification: https://tc39.es/ecma262/


## SIFO Super Chat compatibility profile

JavaScript is part of SIFO's actual runtime. The current frontend uses React 19, Vite 6, and PlayCanvas 2.24.x in frontend/src/; frontend/server.mjs runs Express 5 and proxies same-origin requests to Django/Gunicorn. frontend/package.json currently declares JavaScript/JSX and does not declare TypeScript or a TypeScript compiler.

- Keep the primary interface in the existing React/Vite app. Do not revive a second legacy frontend or add another server/port. The legacy Django UI is intentionally proxied under /legacy.
- Inspect frontend/src/main.jsx, scene3d.js, style.css, package scripts and lockfile before editing. Preserve React state conventions, PlayCanvas lifecycle/cleanup, accessible controls, and existing visual language.
- Use same-origin API paths and preserve the existing Django endpoint contracts. Chat uses /api/chat/; Collaborator operations are under /api/debat/. Do not hard-code backend port 7780 or public port 7779; frontend/server.mjs supports environment overrides.
- Do not introduce TypeScript, a new UI framework, router, state library, or dependency just for preference. A TS migration requires an explicit scope, compatible Vite config, typecheck/build scripts, tests, and lockfile changes.
- Do not put provider API keys, server secrets, or privileged actions in browser code. Authorization must be enforced by Django, not by hiding frontend controls.
- Validate async requests, cancellation, stale responses, cleanup of listeners/observers, and error states. Verify with npm run build --prefix frontend; do not claim this was run unless it was.

SIFO's Node server is a transport/proxy layer, not a second source of business logic. Keep orchestration, skill permissions and persistence in Django unless the architecture is explicitly changed.
