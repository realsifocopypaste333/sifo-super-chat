# Copilot Branch Dispatcher — SIFO Code Studio

This repository uses a guarded GitHub Actions dispatcher to request GitHub Copilot Coding Agent work without relying on a manually visible Copilot assignee picker.

## One-time setup

1. Open [Repository Actions secrets](https://github.com/realsifocopypaste333/sifo-super-chat/settings/secrets/actions/new).
2. Create a repository secret named `COPILOT_AGENT_TOKEN`.
3. Use a GitHub user-to-server token authorized to assign Copilot Coding Agent to issues in this repository. The token must have the required issue write access and GitHub Copilot agent-assignment capability for the account/repository. The standard read/write scopes alone do not guarantee this capability; verify against current GitHub Copilot cloud agent API documentation and account entitlement.
4. The documented token permissions for fine-grained PATs are Metadata read and Actions, Contents, Issues, Pull requests read/write. GitHub Docs also specifies this must be a user-to-server token. Copilot must be enabled for the account and repository.
4. Never paste the token into issues, comments, workflow files, or chat.

## Automatic operation

- The dispatcher runs automatically every hour at minute 13 UTC (minute 13 each hour in Asia/Jakarta).
- It also runs automatically when the dispatcher workflow file itself changes on **master**, to validate the wiring without a manual click.
- GitHub scheduled workflows run from the repository default branch, which is **master**. Keep this workflow file on master; it does not need to be copied to coding0studio-fix.
- No manual **Run workflow** action is required or configured. The Copilot work target remains coding0studio-fix.
- Workflow status: [Dispatch SIFO Code Studio Copilot task](https://github.com/realsifocopypaste333/sifo-super-chat/actions/workflows/copilot-code-studio-dispatch.yml).

## Guardrails

- Dispatches only Issue #50.
- Explicitly verifies `coding0studio-fix` exists and is the requested base branch.
- Uses GitHub's documented Issues REST assignment endpoint `POST /issues/{issue_number}/assignees` with `assignees: ["copilot-swe-agent[bot]"]` and `agent_assignment` (target repo, base branch and custom instructions).
- Retries transient network, rate-limit and GitHub 5xx errors up to four times; invalid/expired token and permission/entitlement errors fail visibly for the hourly monitor to report.
- Skips closed issues and already-assigned Copilot tasks.
- Requests a task PR based on `coding0studio-fix`, never `master`.
- Does not merge, approve, force-push, or rewrite history.
- Existing Monaco remains fallback until a real VS Code-compatible workbench/extension-host prototype passes tests.
- All Copilot code is untrusted until reviewed and tested.
- Retries transient network, rate-limit and GitHub 5xx errors up to four times; invalid/expired token and permission/entitlement errors fail visibly for the hourly monitor to report.

## Evidence required

A successful workflow run must show an API response confirming `copilot-swe-agent[bot]` in Issue #50 assignees. Then verify a Copilot agent session / activity indicator and a task branch or PR targeting `coding0studio-fix`. A green dispatcher workflow by itself is not proof that Copilot completed code changes.
