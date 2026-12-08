---
name: Bash and Shell Scripting
description: Write portable, safe, maintainable Bash and POSIX shell scripts for Linux automation, system administration, pipelines, process control, and robust error handling.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: bash-shell
  level: beginner-professional
---

# Bash and Shell Scripting

## Detect the shell and target

Confirm whether the script requires Bash or POSIX sh. Check shebang, minimum Bash version, target distributions, external commands and expected execution context. Do not label Bash-only syntax as POSIX portable.

## Curriculum

1. Shell fundamentals: terminal vs shell, scripts, shebang, executable bit, exit status, stdout/stderr.
2. Quoting and expansion: single/double quotes, parameter expansion, command substitution, globbing, word splitting.
3. Variables and arguments: environment, positional parameters, arrays (Bash), getopts, defaults, validation.
4. Control flow: if, case, loops, functions, return/exit, traps.
5. Files and paths: safe temporary files, mktemp, find, read, permissions, symlinks, atomic replacement.
6. Pipelines and processes: pipes, subshells, process substitution, wait, jobs, signals, stdin.
7. Reliability: errexit/pipefail/nounset behavior and exceptions; explicit status checks; cleanup traps.
8. System integration: package managers, systemd, environment files, logs, cron; distinguish distro-specific behavior.
9. Testing and quality: ShellCheck, shfmt, Bats, mock commands and temporary test directories.
10. Security: privilege boundaries, path validation, command injection, race conditions, secret handling.

## Safety rules

- Quote expansions by default: "$var" and "${array[@]}".
- Use arrays for command construction; never assemble commands for eval.
- Prefer command argument arrays and avoid unsafe eval.
- Treat set -e as a helper, not complete error handling; understand commands in conditionals, pipelines, functions and substitutions.
- Check critical commands explicitly and preserve meaningful exit codes.
- Use mktemp for temporary paths and cleanup traps; avoid predictable temp names.
- Never run destructive commands on a user-supplied path before validating it.
- Require explicit confirmation for destructive or system-wide changes.
- Do not use sudo indiscriminately or silently change system state.
- Avoid parsing ls output; use find/readarray/globs with correct handling.
- Handle filenames containing spaces, newlines, and leading dashes.

## Verification

Run bash -n, ShellCheck, shfmt check and Bats tests when available. Test with unset variables, empty input, paths with spaces, command failures, signals and interrupted cleanup. For portability, test under the declared target shell.

## References

- GNU Bash manual: https://www.gnu.org/software/bash/manual/bash.html
- POSIX shell specification: https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html
- ShellCheck: https://www.shellcheck.net/wiki/
- ShellCheck wiki: https://github.com/koalaman/shellcheck/wiki
- Bats-core: https://bats-core.readthedocs.io/
- Greg's Wiki Bash Guide: https://mywiki.wooledge.org/BashGuide


## SIFO Super Chat compatibility profile

Bash is used by SIFO's Debian/Ubuntu installer and system-management scripts. Treat those scripts as production-critical and preserve existing installation behavior.

- The main installer is install.sh; removal and lifecycle scripts include uninstaller.sh and other sifo-*.sh helpers. Read the whole affected function and its callers before editing. Do not replace the installer with a simplified example.
- SIFO installation uses APT, a project-local Python virtual environment, Node frontend build, systemd service management, existing user data and configuration. Do not assume Arch/Fedora or system-wide pip. Do not change ownership, secrets, service units, ports or persistent directories casually.
- Preserve existing bilingual installer messaging, interactive/noninteractive guards, root/SUDO_USER handling, cleanup traps, idempotency and documented options. Never delete or overwrite .env, .secret_key, venv, vaults, brain.db, db.sqlite3 or existing model data without explicit user scope.
- Keep normal install flow independent of optional C/C++/Rust/Go/Java/.NET/PHP compilers. Optional language tools must never become mandatory SIFO dependencies.
- Use tests/test_installer_safety.py and related regression tests. Run bash -n on changed scripts and ShellCheck if installed. For installer changes, check both language branches/options and safe preservation of existing data; do not claim an installation succeeded unless actually run on a test environment.
- Never use eval or shell concatenation for model/user input. Use arrays, quoted paths, allowlists, safe temporary files and explicit error checks.
