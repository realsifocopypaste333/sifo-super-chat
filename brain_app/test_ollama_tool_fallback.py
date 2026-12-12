from unittest.mock import patch

import requests
from django.test import SimpleTestCase

from brain_app.providers import _chat_ollama


class OllamaToolCompatibilityTests(SimpleTestCase):
    def _bad_request(self):
        response = requests.Response()
        response.status_code = 400
        response._content = b"template rejected tool schema"
        return requests.HTTPError("400 Client Error", response=response)

    @patch("brain_app.providers._ollama_post_json")
    def test_retries_without_tools_when_model_rejects_tool_schema(self, post):
        post.side_effect = [
            self._bad_request(),
            {"message": {"content": "I can help with that.", "tool_calls": []}},
        ]
        result = _chat_ollama(
            "hf.co/example/model:Q4_K_M",
            [
                {"role": "user", "content": "Explain this code."},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{"id": "call_1", "name": "read_file", "arguments": {"path": "a.py"}}],
                },
                {"role": "tool", "tool_call_id": "call_1", "content": "print('hello')"},
            ],
            tools=[{"type": "function", "function": {"name": "read_file", "parameters": {"type": "object"}}}],
        )

        self.assertEqual(result["content"], "I can help with that.")
        self.assertEqual(post.call_count, 2)
        self.assertIn("tools", post.call_args_list[0].args[1])
        fallback = post.call_args_list[1].args[1]
        self.assertNotIn("tools", fallback)
        self.assertFalse(any(m.get("role") == "tool" for m in fallback["messages"]))
        self.assertTrue(any("Previous tool result" in m.get("content", "") for m in fallback["messages"]))

    @patch("brain_app.providers._ollama_post_json")
    def test_retries_without_hardware_options_after_plain_chat_400(self, post):
        post.side_effect = [
            self._bad_request(),
            {"message": {"content": "Hello", "tool_calls": []}},
        ]
        result = _chat_ollama(
            "model:latest", [{"role": "user", "content": "Hi"}], tools=None
        )
        self.assertEqual(result["content"], "Hello")
        self.assertEqual(post.call_count, 2)
        self.assertIn("options", post.call_args_list[0].args[1])
        self.assertNotIn("options", post.call_args_list[1].args[1])

    @patch("brain_app.providers._ollama_post_json")
    def test_tool_fallback_retries_with_minimal_payload_if_template_still_rejects(self, post):
        post.side_effect = [
            self._bad_request(),
            self._bad_request(),
            {"message": {"content": "Direct answer", "tool_calls": []}},
        ]
        result = _chat_ollama(
            "hf.co/example/model:Q4_K_M",
            [{"role": "user", "content": "Hi"}],
            tools=[{"type": "function", "function": {"name": "search", "parameters": {"type": "object"}}}],
        )
        self.assertEqual(result["content"], "Direct answer")
        self.assertEqual(post.call_count, 3)
        minimal = post.call_args_list[2].args[1]
        self.assertNotIn("tools", minimal)
        self.assertNotIn("options", minimal)
        self.assertTrue(all(set(message) == {"role", "content"} for message in minimal["messages"]))

    @patch("brain_app.providers.force_ollama_vulkan", return_value=True)
    @patch("brain_app.providers._ollama_post_json")
    def test_default_output_generation_is_unbounded_without_sifo_token_cap(self, post, _force_gpu):
        post.return_value = {"message": {"content": "Unbounded research output", "tool_calls": []}}
        result = _chat_ollama(
            "lfm3-nothink:latest",
            [{"role": "user", "content": "Write a complete source-grounded article."}],
            tools=[],
        )
        self.assertEqual(result["content"], "Unbounded research output")
        options = post.call_args.args[1]["options"]
        self.assertEqual(options["num_predict"], -1)
        self.assertEqual(options["num_gpu"], 999)
        self.assertEqual(options["num_ctx"], 8192)

    @patch("brain_app.providers.force_ollama_vulkan", return_value=True)
    @patch("brain_app.providers._ollama_post_json")
    def test_explicit_output_cap_is_preserved_when_a_caller_supplies_one(self, post, _force_gpu):
        post.return_value = {"message": {"content": "Bounded result", "tool_calls": []}}
        _chat_ollama(
            "lfm3-nothink:latest",
            [{"role": "user", "content": "Short answer"}],
            tools=[],
            max_tokens=256,
        )
        self.assertEqual(post.call_args.args[1]["options"]["num_predict"], 256)

    @patch("brain_app.providers._ollama_post_json")
    def test_reports_actual_ollama_error_after_all_compatibility_retries(self, post):
        post.side_effect = [
            self._bad_request(),
            self._bad_request(),
            self._bad_request(),
        ]
        with self.assertRaisesRegex(RuntimeError, "template rejected tool schema"):
            _chat_ollama("model:latest", [{"role": "user", "content": "Hi"}], tools=None)
        self.assertEqual(post.call_count, 3)
