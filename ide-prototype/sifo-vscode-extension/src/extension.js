"use strict";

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
    const nonce = createNonce();
    return `<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta
    http-equiv="Content-Security-Policy"
    content="default-src 'none'; style-src 'nonce-${nonce}';"
  >
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style nonce="${nonce}">
    body { padding: 12px; color: var(--vscode-foreground); font-family: var(--vscode-font-family); }
    .muted { color: var(--vscode-descriptionForeground); }
  </style>
  <title>SIFO Coding Chat</title>
</head>
<body>
  <h2>SIFO Coding Chat</h2>
  <p class="muted">Workbench extension-host prototype.</p>
  <p>Chat transport is intentionally mocked until the authenticated SIFO API contract is reviewed.</p>
</body>
</html>`;
  }
}

function createNonce() {
  const crypto = require("crypto");
  return crypto.randomBytes(16).toString("hex");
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

module.exports = { activate, deactivate };
