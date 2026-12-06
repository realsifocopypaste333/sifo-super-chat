import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from sifo_next.providers import ProviderConfig, ProviderError, ProviderRegistry, ProviderRouter


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def _send(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/v1/models":
            self._send(200, {"data": [{"id": "mock-model"}]})
        elif self.path == "/api/version":
            self._send(200, {"version": "0.test"})
        elif self.path == "/api/tags":
            self._send(200, {"models": [{"name": "local-model:latest"}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/v1/chat/completions":
            self._send(200, {"choices": [{"message": {"content": "mock response"}}]})
        elif self.path == "/api/chat":
            self._send(200, {"message": {"content": "ollama response"}})
        elif self.path == "/v1/fail":
            self._send(401, {"error": "secret-response-body-must-not-leak"})
        else:
            self._send(404, {"error": "not found"})


class ProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_openai_compatible_discovery_and_chat(self):
        registry = ProviderRegistry(ProviderConfig("custom_openai", self.base + "/v1", "test-key"))
        self.assertEqual(registry.list_models()[0]["id"], "mock-model")
        self.assertEqual(registry.chat("mock-model", [{"role": "user", "content": "hello"}]),
                         "mock response")

    def test_ollama_health_models_and_chat(self):
        registry = ProviderRegistry(ProviderConfig("ollama", self.base))
        self.assertTrue(registry.adapter.health()["online"])
        self.assertEqual(registry.list_models()[0]["name"], "local-model:latest")
        self.assertEqual(registry.chat("local-model:latest", [{"role": "user", "content": "hello"}]),
                         "ollama response")

    def test_provider_http_error_is_sanitized(self):
        registry = ProviderRegistry(ProviderConfig("custom_openai", self.base + "/v1", "super-secret"))
        # Exercise the common request helper through a deliberately failing model endpoint.
        from sifo_next.providers import _request_json
        with self.assertRaises(ProviderError) as caught:
            _request_json(self.base + "/v1/fail", provider="custom_openai", operation="test")
        self.assertNotIn("secret-response-body", str(caught.exception))
        self.assertNotIn("super-secret", str(caught.exception))

    def test_invalid_empty_chat_input(self):
        registry = ProviderRegistry(ProviderConfig("ollama", self.base))
        with self.assertRaises(ValueError):
            registry.chat("model", [])

    def test_router_selects_local_and_remote_providers_by_id(self):
        router = ProviderRouter([
            ProviderConfig("ollama", self.base),
            ProviderConfig("custom_gateway", self.base + "/v1", "secret"),
        ])
        self.assertEqual(router.providers(), ["custom_gateway", "ollama"])
        self.assertEqual(router.chat("ollama::tiny", [{"role": "user", "content": "hi"}]),
                         "ollama response")
        self.assertEqual(router.chat("custom_gateway::tiny", [{"role": "user", "content": "hi"}]),
                         "mock response")
        with self.assertRaises(ValueError):
            router.chat("tiny", [{"role": "user", "content": "hi"}])


if __name__ == "__main__":
    unittest.main()
