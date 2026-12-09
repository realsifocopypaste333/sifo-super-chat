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
    def test_does_not_retry_without_tools_when_no_tools_were_sent(self, post):
        error = self._bad_request()
        post.side_effect = error
        with self.assertRaises(requests.HTTPError):
            _chat_ollama("model:latest", [{"role": "user", "content": "Hi"}], tools=None)
        post.assert_called_once()
