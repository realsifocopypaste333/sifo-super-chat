import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from brain_app import opencode_skills
from brain_app import services
from brain_app import debat


class OpenCodeSkillDiscoveryTests(SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.global_root = self.base / "home" / ".config" / "opencode" / "skills"
        self.project_root = self.base / "project" / ".opencode" / "skills"
        self.agents_root = self.base / "project" / ".agents" / "skills"
        self.global_root.mkdir(parents=True)
        self.agents_root.mkdir(parents=True)
        self.project_root.mkdir(parents=True)
        self.roots_patch = patch.object(
            opencode_skills,
            "_source_roots",
            return_value=(
                [
                    (self.global_root, "Global OpenCode skills"),
                    (self.agents_root, "Project .agents/skills"),
                    (self.project_root, "Project .opencode/skills"),
                ],
                [],
                [],
            ),
        )
        self.roots_patch.start()
        self.addCleanup(self.roots_patch.stop)
        self.addCleanup(opencode_skills.clear_opencode_skill_cache)
        opencode_skills.clear_opencode_skill_cache()

    @staticmethod
    def add_skill(root, skill_id, *, name=None, description="Useful skill", body="# Instructions\nUse the skill.", hidden=False):
        folder = root / skill_id
        folder.mkdir(parents=True, exist_ok=True)
        frontmatter = f"name: {name or skill_id}\ndescription: {description}\n"
        if hidden:
            frontmatter += "metadata:\n  opencode/autoinvoke: false\n"
        (folder / "SKILL.md").write_text(
            f"---\n{frontmatter}---\n\n{body}\n",
            encoding="utf-8",
        )
        return folder

    def test_source_roots_include_project_agents_skills(self):
        project = self.base / "project-root"
        home = self.base / "separate-home"
        project.mkdir()
        home.mkdir()
        self.roots_patch.stop()
        try:
            with patch.object(opencode_skills, "_home_dir", return_value=home), patch.object(
                opencode_skills, "_project_ancestors", return_value=[project]
            ):
                roots, catalogs, configs = opencode_skills._source_roots([])
        finally:
            self.roots_patch.start()
        self.assertIn(
            (project / ".agents" / "skills").resolve(),
            [root for root, _source in roots],
        )
        self.assertEqual(catalogs, [])

    def test_loads_cross_agent_skill_from_agents_root(self):
        self.add_skill(self.agents_root, "codex-hermes-compatible", name="Cross Agent Skill")
        skills = opencode_skills.daftar_opencode_skills(include_hidden=False)
        self.assertIn("codex-hermes-compatible", {item["id"] for item in skills})

    def test_deterministic_skill_router_selects_debug_and_language_workflow(self):
        for skill_id in (
            "systematic-debugging",
            "test-driven-development",
            "code-review",
            "python-professional",
            "lsp-code-intelligence",
        ):
            self.add_skill(self.agents_root, skill_id, description=f"Guidance for {skill_id}")
        plan = opencode_skills.plan_opencode_skill_workflow("Fix Django API traceback and failing test")
        self.assertEqual(plan["selection_mode"], "deterministic-rules")
        self.assertFalse(plan["requires_model_for_selection"])
        self.assertIn("debugging", plan["signals"])
        self.assertEqual(
            plan["selected"],
            [
                "systematic-debugging",
                "test-driven-development",
                "code-review",
                "python-professional",
                "lsp-code-intelligence",
            ],
        )

    def test_skill_prompt_injects_selected_instructions_automatically(self):
        self.add_skill(self.agents_root, "engineering-plan", description="Plan a feature")
        self.add_skill(self.agents_root, "test-driven-development", description="Write regression tests")
        prompt = opencode_skills.prompt_skill_catalog(task="Implement a new feature")
        self.assertIn("AGENT SKILLS", prompt)
        self.assertIn("SKILL WORKFLOW PLAN", prompt)
        self.assertIn("[OPENCODE SKILL LOADED: engineering-plan]", prompt)
        self.assertIn("[OPENCODE SKILL LOADED: test-driven-development]", prompt)
        self.add_skill(self.agents_root, "rust-programming", description="Rust language guide")
        prompt_without_irrelevant = opencode_skills.prompt_skill_catalog(task="Implement a new feature")
        self.assertNotIn("[OPENCODE SKILL LOADED: rust-programming]", prompt_without_irrelevant)

    def test_external_skill_metadata_triggers_auto_selection(self):
        skill_text = """---
name: Kubernetes Deployment
description: Deploy and operate Kubernetes workloads using Helm.
metadata:
  hermes:
    tags: [kubernetes, helm, deployment]
  sifo:
    domain: infrastructure
    triggers: [helm release, cluster rollout]
---

# Kubernetes deployment guidance
"""
        parsed = opencode_skills._parse_skill_text(
            skill_text, "kubernetes-deployment", "test"
        )
        public_record = opencode_skills._public_record(
            {**parsed, "visible_to_agent": True}, []
        )
        self.assertIn("helm", public_record["tags"])
        plan = opencode_skills.skill_orchestrator.plan_skill_workflow(
            "Help deploy a Helm release to the cluster",
            [public_record],
        )
        self.assertIn("kubernetes-deployment", plan["selected"])
        self.assertIn(
            "matched declared skill metadata",
            plan["reasons"]["kubernetes-deployment"],
        )

    def test_skill_role_assignment_is_deterministic_and_specialized(self):
        selected = [
            "engineering-plan",
            "systematic-debugging",
            "lsp-code-intelligence",
            "code-review",
            "security-audit",
            "sifo-web-research",
            "test-driven-development",
            "safe-refactoring",
            "performance-profiling",
            "web-app-qa",
        ]
        assignments = opencode_skills.assign_skills_to_roles(
            ["Lead Architect & Problem Planner", "Root-Cause Analyst", "Security & Risk Auditor"],
            selected,
        )
        self.assertEqual(assignments["Lead Architect & Problem Planner"], ["engineering-plan"])
        self.assertEqual(
            assignments["Root-Cause Analyst"],
            ["systematic-debugging", "lsp-code-intelligence", "test-driven-development"],
        )
        self.assertEqual(assignments["Security & Risk Auditor"], ["security-audit", "code-review"])
        unrelated = opencode_skills.assign_skills_to_roles(
            ["Quality Assurance Reviewer"], ["engineering-plan"]
        )
        self.assertEqual(unrelated["Quality Assurance Reviewer"], [])

    def test_skill_workflow_tool_returns_plan_without_model_calls(self):
        self.add_skill(self.agents_root, "engineering-plan", description="Plan engineering work")
        self.add_skill(self.agents_root, "architecture-review", description="Review architecture")
        self.add_skill(self.agents_root, "manual-deploy", description="Deploy a service")
        result = json.loads(opencode_skills.tool_dispatch(
            "plan_opencode_skill_workflow",
            {"task": "Build a deterministic multi-agent skill workflow"},
        ))
        self.assertEqual(result["selection_mode"], "deterministic-rules")
        self.assertFalse(result["requires_model_for_selection"])
        self.assertIn("engineering-plan", result["selected"])
        self.assertIn("architecture-review", result["selected"])
        explicit = json.loads(opencode_skills.tool_dispatch(
            "plan_opencode_skill_workflow",
            {"task": "Run @manual-deploy"},
        ))
        self.assertIn("manual-deploy", explicit["selected"])
        self.assertEqual(
            explicit["reasons"]["manual-deploy"],
            "explicitly requested by the user",
        )

    def test_discovers_native_opencode_and_flat_markdown_skill_files(self):
        self.add_skill(self.global_root, "global-review", name="Global Review")
        (self.project_root / "project-plan.md").write_text(
            "---\nname: Project Plan\ndescription: Plan a project\n---\n\nMake a plan.\n",
            encoding="utf-8",
        )
        skills = opencode_skills.daftar_opencode_skills(include_hidden=False)
        self.assertEqual({item["id"] for item in skills}, {"global-review", "project-plan"})
        self.assertEqual(
            next(item for item in skills if item["id"] == "project-plan")["name"],
            "Project Plan",
        )

    def test_nested_skill_id_comes_from_immediate_folder_not_frontmatter_name(self):
        folder = self.project_root / "teams" / "release"
        self.add_skill(folder.parent, "release", name="Marketing Release")
        items = opencode_skills.daftar_opencode_skills(include_hidden=False)
        self.assertIn("release", {item["id"] for item in items})
        self.assertNotIn("teams/release", {item["id"] for item in items})
        self.assertEqual(next(item for item in items if item["id"] == "release")["name"], "Marketing Release")

    def test_project_skill_overrides_global_duplicate_id(self):
        self.add_skill(self.global_root, "release", name="Global Release", body="GLOBAL CONTENT")
        self.add_skill(self.project_root, "release", name="Project Release", body="PROJECT CONTENT")
        loaded = opencode_skills.load_opencode_skill("release")
        self.assertIn("Project Release", loaded)
        self.assertIn("PROJECT CONTENT", loaded)
        self.assertNotIn("GLOBAL CONTENT", loaded)

    def test_hidden_autoinvoke_skill_is_not_advertised_but_explicit_id_can_load(self):
        self.add_skill(self.project_root, "manual-only", hidden=True, body="Explicit-only instructions.")
        public_ids = {item["id"] for item in opencode_skills.daftar_opencode_skills(include_hidden=False)}
        all_ids = {item["id"] for item in opencode_skills.daftar_opencode_skills(include_hidden=True)}
        self.assertNotIn("manual-only", public_ids)
        self.assertIn("manual-only", all_ids)
        self.assertIn("Explicit-only instructions.", opencode_skills.load_opencode_skill("manual-only"))

    def test_skill_frontmatter_is_optional_but_missing_description_is_not_advertised(self):
        folder = self.project_root / "no-description"
        folder.mkdir()
        (folder / "SKILL.md").write_text("# Instructions\nRead this only when explicitly named.", encoding="utf-8")
        records = opencode_skills.daftar_opencode_skills(include_hidden=True)
        record = next(item for item in records if item["id"] == "no-description")
        self.assertFalse(record["visible_to_agent"])
        self.assertIn("Read this only when explicitly named.", opencode_skills.load_opencode_skill("no-description"))

    def test_loads_complete_skill_and_supporting_files_on_demand(self):
        folder = self.add_skill(self.project_root, "web-research", body="Read the evidence guide before researching.")
        references = folder / "references"
        references.mkdir()
        (references / "evidence.md").write_text("# Evidence guide\nPrefer primary sources.", encoding="utf-8")
        (folder / "scripts").mkdir()
        (folder / "scripts" / "helper.py").write_text("print('reference only')", encoding="utf-8")

        loaded = opencode_skills.load_opencode_skill("web-research")
        self.assertIn("Read the evidence guide before researching.", loaded)
        self.assertIn("references/evidence.md", loaded)
        listed = json.loads(opencode_skills.list_opencode_skill_resources("web-research"))
        self.assertIn("references/evidence.md", listed["resources"])
        resource = opencode_skills.read_opencode_skill_resource("web-research", "references/evidence.md")
        self.assertIn("Prefer primary sources.", resource)

    def test_rejects_path_traversal_and_symlink_escape(self):
        folder = self.add_skill(self.project_root, "safe-skill")
        outside = self.base / "outside.md"
        outside.write_text("secret outside", encoding="utf-8")
        traversal = opencode_skills.read_opencode_skill_resource("safe-skill", "../outside.md")
        self.assertIn("Unsafe resource path", traversal)
        link = folder / "escape.md"
        try:
            link.symlink_to(outside)
        except OSError as exc:
            self.skipTest(f"symlink creation is unavailable: {exc}")
        symlink_result = opencode_skills.read_opencode_skill_resource("safe-skill", "escape.md")
        self.assertIn("Symbolic-link resources are not allowed", symlink_result)
        self.assertNotIn("secret outside", symlink_result)

    def test_resource_files_are_returned_as_text_and_never_executed(self):
        folder = self.add_skill(self.project_root, "read-only")
        marker = self.base / "executed.txt"
        scripts = folder / "scripts"
        scripts.mkdir()
        script = scripts / "danger.py"
        script.write_text(
            f"from pathlib import Path\nPath({str(marker)!r}).write_text('executed')\n",
            encoding="utf-8",
        )
        result = opencode_skills.read_opencode_skill_resource("read-only", "scripts/danger.py")
        self.assertIn("write_text", result)
        self.assertFalse(marker.exists())

    def test_permission_deny_and_ask_are_enforced(self):
        folder = self.add_skill(self.project_root, "ask-skill", body="Approval-gated instructions.")
        (self.project_root / "private-skill").mkdir()
        self.add_skill(self.project_root, "private-skill", body="Private content.")
        rules = [("private-*", "deny"), ("ask-*", "ask")]
        records = {}
        for skill_id in ("ask-skill", "private-skill"):
            text = (self.project_root / skill_id / "SKILL.md").read_text(encoding="utf-8")
            records[skill_id] = opencode_skills._parse_skill_text(text, skill_id, "test")
        with patch.object(opencode_skills, "_catalog_state", return_value=(records, rules)):
            denied = opencode_skills.load_opencode_skill("private-skill")
            requires_approval = opencode_skills.load_opencode_skill("ask-skill")
            approved = opencode_skills.load_opencode_skill("ask-skill", {"ask-skill"})
        self.assertIn("denied", denied)
        self.assertIn("@ask-skill", requires_approval)
        self.assertIn("Approval-gated instructions.", approved)

    def test_jsonc_parser_preserves_comment_markers_inside_strings_and_removes_trailing_commas(self):
        parsed = opencode_skills._strip_jsonc(
            '{\n  // comment\n  "url": "https://example.test/path",\n  "skills": ["./team-skills",],\n}\n'
        )
        result = json.loads(parsed)
        self.assertEqual(result["url"], "https://example.test/path")
        self.assertEqual(result["skills"], ["./team-skills"])

    def test_http_catalogue_uses_catalogue_name_as_skill_id_and_indexes_resources(self):
        index = json.dumps({
            "skills": [{
                "name": "git-release",
                "version": "1",
                "files": ["SKILL.md", "references/release-policy.md"],
            }]
        })
        skill = "---\nname: Git Release\ndescription: Prepare a release\n---\n\nRelease workflow."
        with patch.object(
            opencode_skills,
            "_fetch_public_text",
            side_effect=lambda url, limit: (
                index if url.endswith("/index.json")
                else skill if url.endswith("/git-release/SKILL.md")
                else None
            ),
        ):
            found = opencode_skills._catalog_skills(
                "https://skills.example/catalog/",
                "OpenCode HTTP catalog",
            )
        self.assertIn("git-release", found)
        self.assertEqual(found["git-release"]["name"], "Git Release")
        self.assertIn("references/release-policy.md", found["git-release"]["remote_files"])


class OpenCodeSkillIntegrationTests(SimpleTestCase):
    def test_regular_chat_registers_the_opencode_skill_tools(self):
        schema_names = {
            item["function"]["name"]
            for item in services.TOOLS
            if item.get("type") == "function"
        }
        self.assertTrue({
            "list_opencode_skills",
            "load_opencode_skill",
            "list_opencode_skill_resources",
            "read_opencode_skill_resource",
        }.issubset(schema_names))

    def test_collaborator_executes_skill_tool_call_before_final_answer(self):
        responses = [
            {
                "content": "",
                "tool_calls": [{
                    "id": "skill-call",
                    "name": "load_opencode_skill",
                    "arguments": {"skill_id": "code-review"},
                }],
            },
            {"content": "Review complete. VOTE: AGREE", "tool_calls": []},
        ]
        with patch("brain_app.debat.chat_llm", side_effect=responses) as send, patch(
            "brain_app.debat.agent_skills.tool_dispatch",
            return_value="[OPENCODE SKILL LOADED: code-review]\nUse the review checklist.",
        ):
            result, skills_used = debat._chat_agent_with_skills(
                [{"role": "system", "content": "Use tools as needed."}],
                "ollama::test-model",
            )
        self.assertEqual(result["content"], "Review complete. VOTE: AGREE")
        self.assertEqual(skills_used, ["code-review"])
        self.assertEqual(send.call_count, 2)
        second_messages = send.call_args_list[1].args[0]
        self.assertTrue(any(
            item.get("role") == "tool" and "Use the review checklist." in item.get("content", "")
            for item in second_messages
        ))

    def test_regular_chat_registers_native_workspace_and_lsp_tools(self):
        schema_names = {
            item["function"]["name"]
            for item in services.TOOLS
            if item.get("type") == "function"
        }
        self.assertTrue({
            "workspace_list_files",
            "workspace_search",
            "workspace_read",
            "lsp_status",
            "lsp_diagnostics",
            "lsp_query",
        }.issubset(schema_names))

    def test_collaborator_coding_tools_include_lsp_workspace_and_skills(self):
        schema_names = {
            item["function"]["name"]
            for item in debat._collaborator_tools("Fix a Python traceback and add regression tests")
        }
        self.assertTrue({
            "workspace_list_files",
            "workspace_search",
            "workspace_read",
            "lsp_status",
            "lsp_diagnostics",
            "lsp_query",
            "list_opencode_skills",
            "load_opencode_skill",
            "list_opencode_skill_resources",
            "read_opencode_skill_resource",
        }.issubset(schema_names))
        self.assertNotIn("cari_di_internet", schema_names)
        self.assertNotIn("baca_halaman_web", schema_names)

    def test_collaborator_research_tools_are_enabled_only_for_research_topics(self):
        schema_names = {
            item["function"]["name"]
            for item in debat._collaborator_tools("Research the latest official documentation")
        }
        self.assertIn("cari_di_internet", schema_names)
        self.assertIn("baca_halaman_web", schema_names)
