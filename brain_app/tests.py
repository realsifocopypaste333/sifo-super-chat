from unittest.mock import patch
import sqlite3
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, SimpleTestCase
from django.urls import reverse

from brain_app.skills import perintah_izinkan
from brain_app.orchestrator import ensure_repo, atomic_write, commit_repo, create_sqlite_snapshot, run_git


class ModelApiTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="api-admin", password="test-password-strong", is_staff=True
        )
        self.client.defaults["HTTP_HOST"] = "localhost"
        self.client.force_login(user)

    @patch("brain_app.views.konfig_aktif", return_value=("ollama", "qwen2.5:3b"))
    @patch("brain_app.views.daftar_provider", return_value=[{"id": "ollama", "label": "Ollama", "models": ["qwen2.5:3b"]}])
    def test_models_endpoint(self, _providers, _active):
        response = self.client.get(reverse("api_models"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["active"]["provider"], "ollama")
        self.assertEqual(response.json()["providers"][0]["models"], ["qwen2.5:3b"])

    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch("brain_app.views.konfig_aktif", return_value=("ollama", "qwen3:latest"))
    @patch("brain_app.views.daftar_provider", return_value=[
        {"id": "ollama", "label": "Ollama", "models": ["qwen3:latest"]},
        {"id": "openrouter", "label": "OpenRouter", "models": ["any-model"]},
        {"id": "litellm", "label": "LiteLLM", "models": ["custom-model"]},
    ])
    def test_vulkan_mode_keeps_all_provider_choices(self, _providers, _active):
        response = self.client.get(reverse("api_models"))
        self.assertEqual(response.status_code, 200)
        ids = [item["id"] for item in response.json()["providers"]]
        self.assertEqual(ids, ["ollama", "openrouter", "litellm"])

    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch("brain_app.views.simpan_konfig", return_value={"provider": "openrouter", "model": "any-model"})
    def test_vulkan_mode_does_not_block_remote_provider_selection(self, save_config):
        response = self.client.post(
            reverse("api_set_model"),
            data='{"provider":"openrouter","model":"any-model"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        save_config.assert_called_once_with("openrouter", "any-model")

    @patch.dict("os.environ", {"SIFO_FORCE_OLLAMA_VULKAN": "1"})
    @patch("brain_app.views.konfig_aktif", return_value=("openrouter", "any-model"))
    def test_remote_provider_is_not_subject_to_local_vram_gate(self, _active):
        from brain_app.views import _require_full_vulkan_gpu
        self.assertIsNone(_require_full_vulkan_gpu({"jawaban": "remote response"}))

    def test_set_model_rejects_invalid_json(self):
        response = self.client.post(
            reverse("api_set_model"), data="{invalid", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    @patch("brain_app.views.daftar_provider", return_value=[])
    @patch("brain_app.views.konfig_aktif", return_value=("ollama", "qwen2.5:3b"))
    def test_provider_config_rejects_unsupported_http_method(self, _active, _providers):
        response = self.client.put(reverse("api_konfig"), data="{}", content_type="application/json")
        self.assertEqual(response.status_code, 405)

    @patch("brain_app.views.simpan_konfig", return_value={"provider": "ollama", "model": "qwen2.5:3b"})
    def test_set_model_saves_selection(self, save_config):
        response = self.client.post(
            reverse("api_set_model"),
            data='{"provider":"ollama","model":"qwen2.5:3b"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        save_config.assert_called_once_with("ollama", "qwen2.5:3b")

    @patch("brain_app.views.simpan_konfig", return_value={"provider": "ollama", "model": "qwen2.5:3b"})
    def test_set_model_requires_csrf(self, save_config):
        client = Client(enforce_csrf_checks=True)
        client.defaults["HTTP_HOST"] = "localhost"
        client.force_login(get_user_model().objects.get(username="api-admin"))
        client.get(reverse("index"))
        response = client.post(
            reverse("api_set_model"),
            data='{"provider":"ollama","model":"qwen2.5:3b"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        token = client.cookies["csrftoken"].value
        response = client.post(
            reverse("api_set_model"),
            data='{"provider":"ollama","model":"qwen2.5:3b"}',
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200)
        save_config.assert_called_once_with("ollama", "qwen2.5:3b")


class RestrictedCliTests(SimpleTestCase):
    def test_blocks_shell_operators(self):
        with patch("brain_app.skills.CLI_MODE", "restricted"):
            for command in ("ls; id", "echo hi && id", "echo $HOME", "ls | cat", "echo hi > file"):
                allowed, _ = perintah_izinkan(command)
                self.assertFalse(allowed, command)

    def test_allows_single_read_only_command(self):
        with patch("brain_app.skills.CLI_MODE", "restricted"):
            allowed, reason = perintah_izinkan("uname -a")
            self.assertTrue(allowed, reason)

    def test_blocks_arbitrary_file_read(self):
        with patch("brain_app.skills.CLI_MODE", "restricted"):
            allowed, _ = perintah_izinkan("cat /etc/passwd")
            self.assertFalse(allowed)


class GitSqliteOrchestratorTests(SimpleTestCase):
    def test_git_commit_and_clean_worktree(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = ensure_repo(Path(temp) / "vault")
            atomic_write(repo / "note.md", "# note\n")
            self.assertTrue(commit_repo(repo, "test note"))
            self.assertEqual(run_git(repo, "status", "--porcelain").stdout.strip(), "")
            self.assertFalse(commit_repo(repo, "nothing changed"))

    def test_sqlite_online_snapshot_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            db = sqlite3.connect(root / "source.sqlite3")
            db.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, value TEXT)")
            db.execute("INSERT INTO sample(value) VALUES ('snapshot-ok')")
            db.commit()
            metadata = create_sqlite_snapshot(db, root / "snapshot.sqlite3")
            self.assertGreater(metadata["size_bytes"], 0)
            snapshot = sqlite3.connect(root / "snapshot.sqlite3")
            self.assertEqual(snapshot.execute("SELECT value FROM sample").fetchone()[0], "snapshot-ok")
            self.assertEqual(snapshot.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            snapshot.close()
            db.close()
