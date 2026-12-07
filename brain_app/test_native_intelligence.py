from unittest.mock import patch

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
        ddgs.return_value.text.assert_called_once_with("Python docs", max_results=8)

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
        self.assertLessEqual(len(result), 10_000)
