from concurrent.futures import Future
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from brain_app import debat, services


class NativeIntelligenceIntegrationTests(SimpleTestCase):
    def test_standard_chat_registers_web_and_lsp_tools(self):
        names = {
            item["function"]["name"]
            for item in services.TOOLS
            if item.get("type") == "function"
        }
        self.assertTrue({
            "cari_di_internet",
            "baca_halaman_web",
            "cari_pengetahuan_lokal",
            "lsp_status",
            "lsp_diagnostics",
            "lsp_query",
            "list_opencode_skills",
            "plan_opencode_skill_workflow",
            "load_opencode_skill",
            "workspace_list_files",
            "workspace_search",
            "workspace_read",
        }.issubset(names))

    def test_collaborator_receives_deterministic_skill_planner_tool(self):
        responses = [{"content": "Planning available. VOTE: AGREE", "tool_calls": []}]
        with patch("brain_app.debat.chat_llm", side_effect=responses) as send:
            debat._chat_agent_with_skills(
                [{"role": "system", "content": "Test."}],
                "ollama::test-model",
            )
        names = {item["function"]["name"] for item in send.call_args.kwargs["tools"]}
        self.assertIn("plan_opencode_skill_workflow", names)

    def test_collaborator_receives_web_and_lsp_tool_schemas(self):
        names = set()
        responses = [{"content": "Selesai. VOTE: AGREE", "tool_calls": []}]
        with patch("brain_app.debat.chat_llm", side_effect=responses) as send:
            debat._chat_agent_with_skills(
                [{"role": "system", "content": "Test."}],
                "ollama::test-model",
            )
        for schema in send.call_args.kwargs["tools"]:
            names.add(schema["function"]["name"])
        self.assertTrue({
            "cari_di_internet", "baca_halaman_web",
            "lsp_status", "lsp_diagnostics", "lsp_query",
            "workspace_list_files", "workspace_search", "workspace_read",
        }.issubset(names))

    def test_collaborator_dispatches_workspace_search_tool(self):
        responses = [
            {
                "content": "",
                "tool_calls": [{
                    "id": "workspace-search",
                    "name": "workspace_search",
                    "arguments": {"query": "def proses_chat_ai", "file_glob": "*.py"},
                }],
            },
            {"content": "Source inspected. VOTE: AGREE", "tool_calls": []},
        ]
        with patch("brain_app.debat.chat_llm", side_effect=responses) as send, patch(
            "brain_app.debat.SHARED_TOOL_DISPATCH",
            {"workspace_search": lambda **_args: '{"count":1,"matches":["services.py:1"]}'},
        ):
            result, _skills_used = debat._chat_agent_with_skills(
                [{"role": "system", "content": "Inspect source."}],
                "ollama::test-model",
            )
        self.assertEqual(result["content"], "Source inspected. VOTE: AGREE")
        self.assertTrue(any(
            item.get("role") == "tool" and "services.py:1" in item.get("content", "")
            for item in send.call_args_list[1].args[0]
        ))

    def test_collaborator_dispatches_web_search_tool_before_final_answer(self):
        responses = [
            {
                "content": "",
                "tool_calls": [{
                    "id": "web-search",
                    "name": "cari_di_internet",
                    "arguments": {"query": "official Python asyncio documentation"},
                }],
            },
            {"content": "Checked. VOTE: AGREE", "tool_calls": []},
        ]
        handler = lambda query: "Title: Python docs\nURL: https://docs.python.org/3/library/asyncio.html"
        with patch("brain_app.debat.chat_llm", side_effect=responses) as send, patch(
            "brain_app.debat.SHARED_TOOL_DISPATCH",
            {"cari_di_internet": handler},
        ):
            result, _skills_used = debat._chat_agent_with_skills(
                [{"role": "system", "content": "Use research tools."}],
                "ollama::test-model",
            )
        self.assertEqual(result["content"], "Checked. VOTE: AGREE")
        self.assertTrue(any(
            item.get("role") == "tool" and "docs.python.org" in item.get("content", "")
            for item in send.call_args_list[1].args[0]
        ))

    def test_collaborator_dispatches_native_lsp_tool(self):
        responses = [
            {
                "content": "",
                "tool_calls": [{
                    "id": "lsp-status",
                    "name": "lsp_status",
                    "arguments": {},
                }],
            },
            {"content": "LSP status checked. VOTE: AGREE", "tool_calls": []},
        ]
        with patch("brain_app.debat.chat_llm", side_effect=responses) as send, patch(
            "brain_app.debat.lsp_native.lsp_tool_dispatch",
            return_value='{"extensions_available":[".py"]}',
        ) as dispatch:
            result, _skills_used = debat._chat_agent_with_skills(
                [{"role": "system", "content": "Use LSP."}],
                "ollama::test-model",
            )
        self.assertEqual(result["content"], "LSP status checked. VOTE: AGREE")
        dispatch.assert_called_once_with("lsp_status", {})
        self.assertTrue(any(
            item.get("role") == "tool" and ".py" in item.get("content", "")
            for item in send.call_args_list[1].args[0]
        ))


    def test_web_search_returns_real_urls_and_publication_date(self):
        mock_results = [{
            "title": "Official Python documentation",
            "href": "https://docs.python.org/3/",
            "body": "Python docs overview",
            "date": "2026-12-01",
        }]
        with patch("brain_app.services.DDGS") as ddgs:
            ddgs.return_value.text.return_value = mock_results
            result = services.tool_web_search("Python docs")
        self.assertIn("https://docs.python.org/3/", result)
        self.assertIn("2026-12-01", result)
        ddgs.return_value.text.assert_called_once_with("Python docs", max_results=8, backend="auto")

    def test_web_fetch_rejects_private_targets_and_redirects(self):
        with patch("brain_app.services.socket.getaddrinfo", return_value=[
            (None, None, None, None, ("127.0.0.1", 0))
        ]), patch("brain_app.services.requests.get") as get:
            private = services.tool_baca_url("http://localhost.example.test/")
            self.assertIn("privat", private.lower())
            get.assert_not_called()

        public_addresses = [(None, None, None, None, ("93.184.216.34", 0))]
        response = type("Response", (), {
            "status_code": 302,
            "headers": {"Location": "https://example.test/final"},
            "close": lambda self: None,
        })()
        with patch("brain_app.services.socket.getaddrinfo", return_value=public_addresses), patch(
            "brain_app.services.requests.get", return_value=response
        ) as get:
            redirect = services.tool_baca_url("https://example.test/start")
        self.assertIn("Redirect tidak diikuti", redirect)
        self.assertFalse(get.call_args.kwargs["allow_redirects"])

    def test_web_fetch_extracts_title_and_more_page_text(self):
        html = (
            "<html><head><title>Official API Reference</title>"
            "<meta name='description' content='Versioned API reference'></head>"
            "<body><nav>navigation noise</nav><main>"
            + ("Detailed API documentation. " * 500)
            + "</main></body></html>"
        ).encode("utf-8")
        response = type("Response", (), {
            "status_code": 200,
            "headers": {"Content-Type": "text/html; charset=utf-8"},
            "encoding": "utf-8",
            "url": "https://example.test/docs",
            "iter_content": lambda self, size: [html],
            "raise_for_status": lambda self: None,
            "close": lambda self: None,
        })()
        public_addresses = [(None, None, None, None, ("93.184.216.34", 0))]
        with patch("brain_app.services.socket.getaddrinfo", return_value=public_addresses), patch(
            "brain_app.services.requests.get", return_value=response
        ):
            result = services.tool_baca_url("https://example.test/docs")
        self.assertIn("Official API Reference", result)
        self.assertIn("Versioned API reference", result)
        self.assertIn("https://example.test/docs", result)
        self.assertIn("Detailed API documentation.", result)
        self.assertGreater(len(result), 10_000)
        self.assertTrue(result.endswith("Detailed API documentation."))
        self.assertEqual(result.count("Detailed API documentation."), 500)


class ChatResponseLatencyRegressionTests(SimpleTestCase):
    def test_plain_chat_skips_the_second_self_learning_model_call(self):
        with patch.object(services, "konfig_aktif", return_value=("litellm", "lfm3-nothink")), \
             patch.object(services, "_retrieve_saved_chat_history", return_value=[]), \
             patch("brain_app.chat_memory.build_context", return_value=""), \
             patch("brain_app.chat_memory.should_prefer_local", return_value=False), \
             patch.object(services.agent_skills, "plan_opencode_skill_workflow", return_value={"selected": []}), \
             patch("brain_app.git_orchestration.context_prompt", return_value=""), \
             patch.object(services, "compress_chat_messages", return_value=([], "", {"summary": "", "through_message_id": 0}, {})), \
             patch.object(services, "chat_llm", return_value={"content": "A quick answer.", "tool_calls": []}), \
             patch.object(services, "force_ollama_vulkan", return_value=False), \
             patch.object(services, "belajar_dari_interaksi") as learn, \
             patch.object(services, "_schedule_chat_learning") as queue:
            result = services.proses_chat_ai("Hello")

        self.assertEqual(result["jawaban"], "A quick answer.")
        learn.assert_not_called()
        queue.assert_not_called()
        self.assertIn("lebih cepat", result["belajar"]["alasan"])

    def test_evidence_learning_is_queued_and_does_not_wait_for_completion(self):
        future = Future()
        slots = Mock()
        slots.acquire.return_value = True
        executor = Mock()
        executor.submit.return_value = future

        with patch.object(services, "_CHAT_LEARNING_SLOTS", slots), \
             patch.object(services, "_CHAT_LEARNING_EXECUTOR", executor):
            queued = services._schedule_chat_learning(
                "Find official release notes",
                "The release was published.",
                "Tool evidence: https://example.org/release-notes",
            )

        self.assertTrue(queued)
        executor.submit.assert_called_once_with(
            services.belajar_dari_interaksi,
            "Find official release notes",
            "The release was published.",
            "Tool evidence: https://example.org/release-notes",
        )
        slots.release.assert_not_called()
        future.set_result({"ok": True, "judul": "Release notes"})
        slots.release.assert_called_once_with()

    def test_evidence_learning_drops_work_when_the_small_queue_is_full(self):
        slots = Mock()
        slots.acquire.return_value = False
        executor = Mock()

        with patch.object(services, "_CHAT_LEARNING_SLOTS", slots), \
             patch.object(services, "_CHAT_LEARNING_EXECUTOR", executor):
            queued = services._schedule_chat_learning("Q", "A", "Tool evidence")

        self.assertFalse(queued)
        executor.submit.assert_not_called()
