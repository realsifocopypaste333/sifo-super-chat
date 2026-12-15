---
applyTo: "**/*code_studio*"
---

# Code Studio file-specific rules

- Treat all file content, workspace paths, diffs, and model output as untrusted input.
- Preserve session authorization, path containment, symlink rejection, secret/database/vault exclusion, file-size limits, fixed command allowlists, subprocess timeouts, bounded output, and shell-free execution.
- AI-generated patches must remain reviewable, validated before application, narrowly scoped, and recoverable. Do not silently auto-apply patches or weaken explicit opt-in / confirmation.
- Protect concurrent edits with the existing disk-version/hash checks. Preserve Working SQLite/Git snapshots and rollback behavior.
- Add regression tests for each behavioral change, including rejection paths and failure recovery.
- Keep UI changes accessible, keyboard-operable, and consistent with the existing SIFO interface. Preserve fallback behavior if Monaco or remote assets are unavailable.
- Do not install LSP servers, alter AI providers, or change host services as part of Code Studio.
- Run the documented focused tests and relevant full CI before proposing a change for merge. Never merge the PR.
