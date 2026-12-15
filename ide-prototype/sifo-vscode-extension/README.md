# SIFO Code Studio extension-host prototype

This directory is an isolated, non-production VS Code-compatible extension spike. It contributes a real Activity Bar container, a Chat view, and a Command Palette command through the VS Code extension API.

## Current scope

- Node extension entry point using the host-provided `vscode` API.
- Static SIFO Chat view only; no backend request, credentials, workspace reads, terminal, or file writes.
- Webview scripts and local resource access are disabled.
- No production service, Podman container, host package, or live SIFO configuration is changed.

## Local validation

Run `node --check src/extension.js` from this directory. Install and launch only in a disposable VS Code-compatible development host when one is available.

## Required next gates

1. Verify activation in a pinned OpenVSCode Server release and record the exact VS Code API version.
2. Add a mock-only authenticated streaming transport contract with cancellation; do not put provider credentials in the extension or webview.
3. Test workspace isolation, CSP, representative Node and Web extensions, Open VSX installation, resource limits, and rollback.

This prototype does not establish full VSCodium compatibility and must not replace the existing Monaco editor.
