---
name: web-app-qa
description: Test web application flows, usability, accessibility, and browser regressions.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [web-development, qa, accessibility, frontend]
    category: web-development
    related_skills: [code-review, systematic-debugging]
  sifo:
    domain: web-development
---

# Web Application QA

## When to use
Use for frontend changes, regressions, forms, navigation, chat interfaces, authentication flows, responsive behavior, browser compatibility, and user-reported UI problems.

## Procedure
1. Identify the changed user journeys and define expected states, keyboard behavior, empty/loading/error states, and responsive layouts.
2. Inspect the real component tree, state ownership, API requests, styles, and build configuration before changing or testing behavior.
3. Test the main path and meaningful alternatives: invalid input, empty results, slow/failing API, refresh, navigation, session expiry, and repeated interaction.
4. Check keyboard-only operation, visible focus, labels, accessible names, contrast, semantic controls, and reduced-motion behavior where relevant.
5. Check common viewport sizes and avoid assumptions about a single desktop resolution. Look for clipping, overflow, focus traps, and controls that cannot be resized or reached.
6. Verify loading, cancellation, and error feedback. Ensure UI state matches server-side authorization and persistence; never treat hidden UI controls as security controls.
7. Use browser automation or live browser tools only when they are actually available. Otherwise perform source/build/test review and label manual browser verification as not performed.
8. Capture concise reproduction steps and evidence for each defect. Fix the root cause and add a regression test when the project supports it.

## SIFO-specific checks
For SIFO, inspect React/Vite/PlayCanvas integration, same-origin API and CSRF behavior, frontend proxy routing, chat history, model/tool selectors, language consistency, and the existing single-Web-UI architecture. Do not launch a second UI or backend to work around a frontend defect.

## Pitfalls
- Do not claim a browser test based only on a successful build.
- Do not invent screenshots or UI observations.
- Do not fix visual issues by breaking keyboard, mobile, or localization behavior.

## Verification
Separate build/unit-test evidence from actual browser/device checks. List tested viewport, flow, and browser only when they were genuinely tested.
