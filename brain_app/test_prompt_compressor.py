# -*- coding: utf-8 -*-
"""Tests for safe prompt compression boundaries and fallback behavior."""
from unittest.mock import patch

from django.test import SimpleTestCase

from . import prompt_compressor


class PromptCompressionTests(SimpleTestCase):
    def test_system_latest_user_and_tool_messages_are_never_changed(self):
        system = {"role": "system", "content": "SYSTEM " * 100}
        old = {"role": "user", "content": ("Context paragraph.\\n\\n" * 80)}
        tool = {"role": "tool", "content": "TOOL " * 100}
        latest = {"role": "user", "content": "Latest exact request " * 100}
        result, stats = prompt_compressor.compress_chat_messages([system, old, tool, latest])
        self.assertEqual(result[0], system)
        self.assertEqual(result[2], tool)
        self.assertEqual(result[3], latest)
        self.assertLessEqual(len(result[1]["content"]), len(old["content"]))
        self.assertGreaterEqual(stats["estimated_tokens_saved"], 0)

    def test_off_mode_returns_unchanged_copy(self):
        messages = [{"role": "user", "content": "Original"}]
        with patch.dict("os.environ", {"SIFO_PROMPT_COMPRESSION": "off"}):
            result, stats = prompt_compressor.compress_chat_messages(messages)
        self.assertEqual(result, messages)
        self.assertIsNot(result, messages)
        self.assertFalse(stats["enabled"])

    def test_llmlingua_unavailable_falls_back_without_network_or_failure(self):
        text = "Repeated paragraph.\\n\\n" * 80
        with patch.dict("os.environ", {"SIFO_PROMPT_COMPRESSION": "llmlingua2"}), patch.object(
            prompt_compressor, "_get_local_llmlingua", return_value=None
        ):
            result, stats = prompt_compressor.compress_chat_messages([
                {"role": "assistant", "content": text},
                {"role": "user", "content": "Do this"},
            ])
        self.assertEqual(result[-1]["content"], "Do this")
        self.assertLess(len(result[0]["content"]), len(text))
        self.assertIn("llmlingua_unavailable_safe_fallback", stats["methods"])
