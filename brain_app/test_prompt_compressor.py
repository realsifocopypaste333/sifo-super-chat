# -*- coding: utf-8 -*-
"""Tests for Hermes-style prompt compaction and Vulkan-only safety."""
from unittest.mock import patch

from django.test import SimpleTestCase

from . import prompt_compressor
from .providers import OllamaRequestCancelled


class HermesVulkanPromptCompressionTests(SimpleTestCase):
    @staticmethod
    def _history(count=60):
        user_text = (
            "The user requires the existing project branch and original application behavior to remain intact. "
            "The user explicitly forbids unrelated edits and requests that every technical decision be preserved. "
            "The conversation records verified progress, current blockers, and the next implementation action. "
        )
        assistant_text = (
            "The assistant inspected the project and confirmed the current state without modifying unrelated files. "
            "The implementation must preserve exact requirements and must not claim an unverified result. "
            "The remaining work is described separately from work that has already been completed. "
        )
        return [
            {
                "id": index + 1,
                "role": "user" if index % 2 == 0 else "assistant",
                "content": user_text if index % 2 == 0 else assistant_text,
            }
            for index in range(count)
        ]

    @patch.dict("os.environ", {
        "SIFO_PROMPT_COMPRESSION": "hermes",
        "SIFO_PROMPT_COMPRESSION_CONTEXT_TOKENS": "8192",
        "SIFO_PROMPT_COMPRESSION_THRESHOLD": "0.50",
    })
    def test_does_not_compress_below_threshold(self):
        history = self._history(6)
        compressed, summary, state, stats = prompt_compressor.compress_chat_messages(
            history, query="Continue the current task"
        )
        self.assertEqual(compressed, history)
        self.assertEqual(summary, "")
        self.assertIsNone(state)
        self.assertEqual(stats["reason"], "below_compression_threshold")

    @patch.dict("os.environ", {
        "SIFO_PROMPT_COMPRESSION": "hermes_vulkan",
        "SIFO_PROMPT_COMPRESSION_CONTEXT_TOKENS": "8192",
        "SIFO_PROMPT_COMPRESSION_THRESHOLD": "0.50",
    })
    def test_hermes_vulkan_mode_alias_is_accepted(self):
        _, _, state, stats = prompt_compressor.compress_chat_messages(
            self._history(6), query="Continue the current task"
        )
        self.assertIsNone(state)
        self.assertEqual(stats["reason"], "below_compression_threshold")
        self.assertNotIn("configured_mode", stats)

    @patch.dict("os.environ", {
        "SIFO_PROMPT_COMPRESSION": "unknown_future_mode",
        "SIFO_PROMPT_COMPRESSION_CONTEXT_TOKENS": "8192",
        "SIFO_PROMPT_COMPRESSION_THRESHOLD": "0.50",
    })
    def test_unknown_mode_returns_a_stable_diagnostic_code(self):
        _, _, state, stats = prompt_compressor.compress_chat_messages(
            self._history(6), query="Continue the current task"
        )
        self.assertIsNone(state)
        self.assertEqual(stats["reason"], "unknown_mode_safe_default_applied")
        self.assertEqual(stats["configured_mode"], "unknown_future_mode")

    @patch.dict("os.environ", {
        "SIFO_PROMPT_COMPRESSION": "hermes",
        "SIFO_PROMPT_COMPRESSION_CONTEXT_TOKENS": "8192",
        "SIFO_PROMPT_COMPRESSION_THRESHOLD": "0.50",
    })
    @patch("brain_app.prompt_compressor._running_vulkan_model", return_value=(None, None))
    def test_no_fully_resident_vulkan_model_preserves_full_history(self, _gpu):
        history = self._history()
        compressed, summary, state, stats = prompt_compressor.compress_chat_messages(
            history, query="Continue the current task"
        )
        self.assertEqual(compressed, history)
        self.assertEqual(summary, "")
        self.assertIsNone(state)
        self.assertEqual(stats["reason"], "no_fully_resident_vulkan_compressor_model")

    @patch.dict("os.environ", {
        "SIFO_PROMPT_COMPRESSION": "hermes",
        "SIFO_PROMPT_COMPRESSION_CONTEXT_TOKENS": "8192",
        "SIFO_PROMPT_COMPRESSION_THRESHOLD": "0.50",
    })
    @patch(
        "brain_app.prompt_compressor._call_summary_model",
        return_value=(
            "## Goal\nPreserve the user's project objective.\n\n"
            "## Constraints & Preferences\nKeep all verified requirements.\n\n"
            "## Critical Context\nKeep exact technical details.",
            {"gpu_percent": 100, "full_gpu": True},
        ),
    )
    @patch(
        "brain_app.prompt_compressor._running_vulkan_model",
        return_value=("lfm3-fast:latest", {"gpu_percent": 100, "full_gpu": True}),
    )
    def test_compaction_saves_tokens_and_keeps_original_transcript_unchanged(self, _gpu, _summary):
        history = self._history()
        original = [dict(message) for message in history]
        compressed, summary, state, stats = prompt_compressor.compress_chat_messages(
            history, query="Continue the current project"
        )
        self.assertIsNotNone(state)
        self.assertTrue(stats["estimated_tokens_saved"] > 0)
        self.assertEqual(stats["backend"], "Ollama Vulkan")
        self.assertEqual(stats["gpu_percent"], 100)
        self.assertEqual(history, original)
        self.assertTrue(summary.startswith("## Goal"))
        omitted_ids = {message["id"] for message in history} - {
            message["id"] for message in compressed
        }
        self.assertEqual(state["through_message_id"], max(omitted_ids))
        self.assertIn(1, {message["id"] for message in compressed})
        self.assertIn(60, {message["id"] for message in compressed})

    @patch.dict("os.environ", {
        "SIFO_PROMPT_COMPRESSION": "hermes",
        "SIFO_PROMPT_COMPRESSION_CONTEXT_TOKENS": "8192",
        "SIFO_PROMPT_COMPRESSION_THRESHOLD": "0.50",
    })
    @patch(
        "brain_app.prompt_compressor._call_summary_model",
        side_effect=OllamaRequestCancelled("Generasi dihentikan."),
    )
    @patch(
        "brain_app.prompt_compressor._running_vulkan_model",
        return_value=("lfm3-fast:latest", {"gpu_percent": 100, "full_gpu": True}),
    )
    def test_stop_cancellation_is_not_swallowed(self, _gpu, _summary):
        with self.assertRaises(OllamaRequestCancelled):
            prompt_compressor.compress_chat_messages(
                self._history(), query="Continue the current project"
            )

    def test_previous_verbatim_user_requirements_survive_next_compaction(self):
        previous = (
            "## Goal\nCurrent goal.\n\n"
            "## User Requirements Retained Verbatim\n"
            "> Do not change the installer.\n\n"
            "> Preserve Vulkan-only inference."
        )
        quotes = prompt_compressor._previous_user_quotes(previous)
        self.assertEqual(quotes, [
            "Do not change the installer.",
            "Preserve Vulkan-only inference.",
        ])
