---
name: git-pr-workflow
description: Manage repository changes with safe branches, commits, and pull-request hygiene.
version: 1.0.0
author: SIFO Super Chat contributors
license: CC-BY-SA-4.0
metadata:
  hermes:
    tags: [git, pull-request, repository]
    category: software-development
    related_skills: [engineering-plan, code-review, test-driven-development]
  sifo:
    domain: engineering
---

# Git and Pull Request Workflow

## When to use
Use when preparing repository changes, creating a reviewable commit, opening/updating a pull request, or checking branch and working-tree state.

## Procedure
1. Confirm repository, current branch, base branch, and working-tree status before editing or staging.
2. Preserve unrelated user changes. Never reset, clean, checkout over, or discard user work to make the tree look tidy.
3. Use a focused branch and small logical change set. Inspect the diff before staging and after staging.
4. Check for accidental secrets, credentials, private data, generated bundles, caches, virtual environments, databases, and local model files.
5. Run relevant tests, linters, type checks, builds, and security checks. Record skipped checks and their reasons.
6. Write commit messages that describe the change and avoid claiming tests that were not run.
7. For a pull request, include the problem, approach, user-visible behavior, compatibility/migration notes, test evidence, and known limitations.
8. Review the final diff and branch ancestry. Confirm only intended files changed.
9. Push or create/update a remote pull request only when explicitly requested or clearly authorized by the current task. Never force-push or rewrite shared history without explicit instruction and a verified recovery plan.

## Pitfalls
- Do not assume the default branch is the user's target branch.
- Do not stage the entire repository blindly.
- Do not commit .env, tokens, user vaults, database files, build outputs, or downloaded model payloads.
- Do not hide a failed check in the PR summary.

## Verification
Report branch, base, commit/PR reference, changed-file scope, checks run, and any remote action actually completed.
