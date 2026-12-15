"use strict";

// VS Code's browser extension host provides a restricted require shim for
// exactly the "vscode" module. Keep this file self-contained and browser-safe.
const vscode = require("vscode");

class SifoChatViewProvider {
  resolveWebviewView(webviewView) {
    webviewView.webview.options = {
      enableScripts: false,
      localResourceRoots: [],
    };
    webviewView.webview.html = this.render();
  }

  render() {
    const bytes = new Uint8Array(16);
    globalThis.crypto.getRandomValues(bytes);
    const nonce = Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
    return `<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'nonce-${nonce}';">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style nonce="${nonce}">
    body { padding: 12px; color: var(--vscode-foreground); font-family: var(--vscode-font-family); }
    .muted { color: var(--vscode-descriptionForeground); }
  </style>
  <title>SIFO Coding Chat</title>
</head>
<body>
  <h2>SIFO Coding Chat</h2>
  <p class="muted">Browser extension-host prototype.</p>
  <p>Chat transport remains mocked pending the authenticated SIFO API contract.</p>
</body>
</html>`;
  }
}

function activate(context) {
  const provider = new SifoChatViewProvider();
  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider("sifo-code-studio.chat", provider, {
      webviewOptions: { retainContextWhenHidden: false },
    }),
  );
  context.subscriptions.push(
    vscode.commands.registerCommand("sifo-code-studio.openChat", async () => {
      await vscode.commands.executeCommand("workbench.view.extension.sifo-code-studio");
    }),
  );
}

function deactivate() {}

exports.activate = activate;
exports.deactivate = deactivate;
