"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const nodeCrypto = require("node:crypto");

function createVscodeMock() {
  const registrations = { views: [], commands: [], executedCommands: [] };
  const vscode = {
    window: {
      registerWebviewViewProvider(id, provider, options) {
        registrations.views.push({ id, provider, options });
        return { dispose() {} };
      },
    },
    commands: {
      registerCommand(id, handler) {
        registrations.commands.push({ id, handler });
        return { dispose() {} };
      },
      async executeCommand(id) {
        registrations.executedCommands.push(id);
      },
    },
  };
  return { vscode, registrations };
}

function loadExtension(entrypoint, hostKind, vscode) {
  const module = { exports: {} };
  const sandbox = {
    module,
    exports: module.exports,
    Uint8Array,
    require(name) {
      if (name === "vscode") return vscode;
      if (hostKind === "node" && name === "crypto") return nodeCrypto;
      throw new Error(`Unexpected ${hostKind} extension dependency: ${name}`);
    },
  };

  if (hostKind === "browser") {
    sandbox.crypto = nodeCrypto.webcrypto;
  }
  sandbox.globalThis = sandbox;

  vm.runInNewContext(fs.readFileSync(entrypoint, "utf8"), sandbox, {
    filename: entrypoint,
  });
  return module.exports;
}

async function smokeHost(hostKind, entrypoint) {
  const { vscode, registrations } = createVscodeMock();
  const extension = loadExtension(entrypoint, hostKind, vscode);

  assert.equal(typeof extension.activate, "function", `${hostKind}: activate export missing`);
  assert.equal(typeof extension.deactivate, "function", `${hostKind}: deactivate export missing`);

  const subscriptions = [];
  extension.activate({ subscriptions });
  assert.equal(registrations.views.length, 1, `${hostKind}: Chat view not registered`);
  assert.equal(registrations.views[0].id, "sifo-code-studio.chat");
  assert.equal(registrations.commands.length, 1, `${hostKind}: command not registered`);
  assert.equal(registrations.commands[0].id, "sifo-code-studio.openChat");
  assert.equal(subscriptions.length, 2, `${hostKind}: disposables not registered`);

  const view = { webview: { options: null, html: "" } };
  registrations.views[0].provider.resolveWebviewView(view);
  assert.equal(view.webview.options.enableScripts, false);
  assert.equal(view.webview.options.localResourceRoots.length, 0);
  assert.match(view.webview.html, /default-src 'none'/);
  assert.match(view.webview.html, /<style nonce="[a-f0-9]+">/);
  assert.doesNotMatch(view.webview.html, /<script\b/i);

  // Each webview document must get a fresh CSP nonce.
  const firstNonce = view.webview.html.match(/<style nonce="([a-f0-9]+)">/)?.[1];
  const secondView = { webview: { options: null, html: "" } };
  registrations.views[0].provider.resolveWebviewView(secondView);
  const secondNonce = secondView.webview.html.match(/<style nonce="([a-f0-9]+)">/)?.[1];
  assert.ok(secondNonce, `${hostKind}: second webview CSP nonce missing`);
  assert.notEqual(secondNonce, firstNonce, `${hostKind}: CSP nonce reused across webviews`);
  assert.equal(secondView.webview.options.enableScripts, false);
  assert.equal(secondView.webview.options.localResourceRoots.length, 0);
  assert.doesNotMatch(secondView.webview.html, /<script\b/i);

  await registrations.commands[0].handler();
  assert.deepEqual(registrations.executedCommands, [
    "workbench.view.extension.sifo-code-studio",
  ]);
  process.stdout.write(`PASS ${hostKind} extension activation and Chat contributions\n`);
}

async function main() {
  const extensionRoot = path.resolve(process.argv[2] || "");
  assert.ok(fs.existsSync(extensionRoot), "Extension root argument is required");
  await smokeHost("node", path.join(extensionRoot, "src", "extension.js"));
  await smokeHost("browser", path.join(extensionRoot, "src", "web-extension.js"));
}

main().catch((error) => {
  process.stderr.write(`${error.stack || error}\n`);
  process.exitCode = 1;
});
