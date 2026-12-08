import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from brain_app import lsp_native


_FAKE_LANGUAGE_SERVER = r"""
import json
import sys

def read_message():
    headers = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        key, value = line.decode("ascii").split(":", 1)
        headers[key.strip().lower()] = value.strip()
    length = int(headers.get("content-length", "0"))
    body = sys.stdin.buffer.read(length)
    return json.loads(body.decode("utf-8"))

def send(message):
    body = json.dumps(message).encode("utf-8")
    sys.stdout.buffer.write(("Content-Length: %d\r\n\r\n" % len(body)).encode("ascii") + body)
    sys.stdout.buffer.flush()

while True:
    message = read_message()
    if message is None:
        break
    method = message.get("method")
    request_id = message.get("id")
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": request_id, "result": {"capabilities": {"hoverProvider": True, "diagnosticProvider": True}}})
    elif method == "textDocument/didOpen":
        uri = message.get("params", {}).get("textDocument", {}).get("uri", "")
        send({
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {
                "uri": uri,
                "diagnostics": [{
                    "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 1}},
                    "severity": 1,
                    "message": "Fake diagnostic from test language server",
                    "source": "sifo-test-lsp"
                }]
            }
        })
    elif method == "textDocument/hover":
        send({"jsonrpc": "2.0", "id": request_id, "result": {"contents": {"kind": "markdown", "value": "Fake hover from test language server"}}})
    elif method == "textDocument/diagnostic":
        send({"jsonrpc": "2.0", "id": request_id, "result": {"kind": "full", "items": []}})
    elif method == "shutdown":
        send({"jsonrpc": "2.0", "id": request_id, "result": None})
    elif method == "exit":
        break
    elif request_id is not None:
        send({"jsonrpc": "2.0", "id": request_id, "result": None})
"""


class NativeLspBridgeTests(SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "sample.py"
        self.source.write_text("def example():\n    return 42\n", encoding="utf-8")
        self.vault = self.root / "vaults"
        self.vault.mkdir()
        (self.vault / "private.py").write_text("secret = True\n", encoding="utf-8")
        self.root_patch = patch.object(lsp_native, "_project_root", return_value=self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.fake_server = self.root / "fake_lsp_server.py"
        self.fake_server.write_text(_FAKE_LANGUAGE_SERVER, encoding="utf-8")
        config = {
            "test-python": {
                "command": [sys.executable, "-u", str(self.fake_server)],
                "extensions": [".py"],
                "language_id": "python",
            }
        }
        self.env_patch = patch.dict(os.environ, {"SIFO_LSP_SERVERS": json.dumps(config)}, clear=False)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def test_status_detects_configured_language_server_without_starting_it(self):
        result = json.loads(lsp_native.tool_lsp_status())
        self.assertIn(".py", result["extensions_available"])
        self.assertTrue(any(item["id"] == "test-python" for item in result["servers_available"]))

    def test_diagnostics_are_returned_from_real_json_rpc_server(self):
        result = lsp_native.tool_lsp_diagnostics("sample.py")
        self.assertIn("Fake diagnostic from test language server", result)
        self.assertIn("textDocument/publishDiagnostics", result)

    def test_hover_uses_lsp_request_and_returns_server_result(self):
        result = lsp_native.tool_lsp_query(
            operation="hover",
            file_path="sample.py",
            line=0,
            character=3,
        )
        self.assertIn("Fake hover from test language server", result)

    def test_paths_outside_workspace_and_vault_data_are_rejected(self):
        outside = lsp_native.tool_lsp_diagnostics("../outside.py")
        private = lsp_native.tool_lsp_diagnostics("vaults/private.py")
        self.assertIn("error", json.loads(outside))
        self.assertIn("error", json.loads(private))

    def test_tool_dispatch_rejects_unknown_operations(self):
        result = json.loads(lsp_native.lsp_tool_dispatch("lsp_query", {"operation": "rename"}))
        self.assertIn("error", result)
