import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from sifo_next.providers import ProviderConfig, ProviderError, ProviderRegistry, ProviderRouter, AnthropicAdapter, GeminiAdapter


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
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/v1/models")
            self.end_headers()
        elif self.path == "/v1/models":
            self._send(200, {"data": [{"id": "mock-model"}]})
        elif self.path == "/api/version":
            self._send(200, {"version": "0.test"})
        elif self.path == "/api/tags":
            self._send(200, {"models": [{"name": "local-model:latest"}]})
        elif self.path == "/anthropic/v1/models":
            self._send(200, {"data": [{"id": "claude-test", "display_name": "Claude Test"}]})
        elif self.path == "/gemini/v1beta/models":
            self._send(200, {"models": [{"name": "models/gemini-test", "displayName": "Gemini Test", "supportedGenerationMethods": ["generateContent"]}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/v1/chat/completions":
            self._send(200, {"choices": [{"message": {"content": "mock response"}}]})
        elif self.path == "/api/chat":
            self._send(200, {"message": {"content": "ollama response"}})
        elif self.path == "/anthropic/v1/messages":
            self._send(200, {"content": [{"type": "text", "text": "anthropic response"}]})
        elif self.path == "/gemini/v1beta/models/gemini-test:generateContent":
            self._send(200, {"candidates": [{"content": {"parts": [{"text": "gemini response"}]}}]})
        elif self.path == "/gemini/v1beta/models/gemini%2Ftest:generateContent":
            self._send(200, {"candidates": [{"content": {"parts": [{"text": "encoded model response"}]}}]})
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

    def test_native_anthropic_adapter(self):
        adapter = AnthropicAdapter(ProviderConfig("anthropic", self.base + "/anthropic/v1", "key"))
        self.assertEqual(adapter.list_models()[0]["id"], "claude-test")
        self.assertEqual(adapter.chat("claude-test", [{"role": "user", "content": "hi"}]),
                         "anthropic response")

    def test_native_gemini_adapter(self):
        adapter = GeminiAdapter(ProviderConfig("gemini", self.base + "/gemini/v1beta", "key"))
        self.assertEqual(adapter.list_models()[0]["id"], "gemini-test")
        self.assertEqual(adapter.chat("gemini-test", [{"role": "user", "content": "hi"}]),
                         "gemini response")

    def test_gemini_model_identifier_cannot_change_url_path(self):
        adapter = GeminiAdapter(ProviderConfig("gemini", self.base + "/gemini/v1beta", "key"))
        result = adapter.chat("gemini/test", [{"role": "user", "content": "hi"}])
        self.assertEqual(result, "encoded model response")

    def test_provider_client_does_not_follow_redirects(self):
        from sifo_next.providers import _request_json
        with self.assertRaises(ProviderError) as caught:
            _request_json(self.base + "/redirect", provider="custom_gateway", operation="redirect")
        self.assertEqual(caught.exception.status, 302)

    def test_provider_config_rejects_non_finite_timeouts(self):
        for timeout in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    ProviderConfig("custom", "http://127.0.0.1:1234/v1", timeout=timeout)

    def test_provider_config_rejects_credentials_embedded_in_url(self):
        with self.assertRaises(ValueError):
            ProviderConfig("custom_bad", "https://user:password@example.test/v1")
        with self.assertRaises(ValueError):
            ProviderConfig("bad id", "https://example.test/v1")

    def test_invalid_empty_chat_input(self):
        registry = ProviderRegistry(ProviderConfig("ollama", self.base))
        with self.assertRaises(ValueError):
            registry.chat("model", [])

    def test_router_selects_local_and_remote_providers_by_id(self):
        router = ProviderRouter([
            ProviderConfig("ollama", self.base),
            ProviderConfig("custom_gateway", self.base + "/v1", "secret"),
            ProviderConfig("lmstudio", self.base + "/v1"),
        ])
        self.assertEqual(router.providers(), ["custom_gateway", "lmstudio", "ollama"])
        self.assertEqual(router.chat("ollama::tiny", [{"role": "user", "content": "hi"}]),
                         "ollama response")
        self.assertEqual(router.chat("custom_gateway::tiny", [{"role": "user", "content": "hi"}]),
                         "mock response")
        self.assertEqual(router.chat("lmstudio::tiny", [{"role": "user", "content": "hi"}]),
                         "mock response")
        with self.assertRaises(ValueError):
            router.chat("tiny", [{"role": "user", "content": "hi"}])


if __name__ == "__main__":
    unittest.main()
