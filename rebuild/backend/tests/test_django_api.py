import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings

if not settings.configured:
    settings.configure(
        SECRET_KEY="sifo-next-test-secret-key-not-for-production",
        DEFAULT_CHARSET="utf-8",
        ALLOWED_HOSTS=["testserver"],
        LOGIN_URL="/accounts/login/",
    )
import django
django.setup()

from django.test import RequestFactory
from django.core.files.uploadedfile import SimpleUploadedFile
from sifo_next import django_views
from sifo_next.storage import Store
from sifo_next.workbench import Workbench


class FakeRouter:
    def providers(self):
        return ["ollama", "custom_gateway"]

    def list_models(self, provider):
        return [{"name": provider + "-model"}]

    def chat(self, provider_model, messages):
        return "response for " + provider_model


class DjangoApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.store = Store(root / "next.sqlite3")
        self.workbench = Workbench(root / "next.sqlite3", root / "data")
        self.factory = RequestFactory()
        self.user = SimpleNamespace(pk=17, is_authenticated=True, is_staff=False, is_superuser=False)

    def request(self, method, path, data=None):
        if method == "POST":
            request = self.factory.post(path, data=json.dumps(data or {}),
                                        content_type="application/json")
        else:
            request = self.factory.get(path)
        request.user = self.user
        return request

    def test_chat_persists_messages_and_returns_provider_response(self):
        with patch.object(django_views, "_get_store", return_value=self.store), \
             patch.object(django_views, "_get_workbench", return_value=self.workbench), \
             patch.object(django_views, "_get_router", return_value=FakeRouter()):
            response = django_views.chat(self.request("POST", "/api/next/chat/", {
                "message": "hello", "provider_model": "ollama::tiny",
            }))
            payload = json.loads(response.content)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(payload["response"], "response for ollama::tiny")
            history = self.store.history("17", payload["conversation_id"])
            self.assertEqual([x["role"] for x in history], ["user", "assistant"])

    def test_chat_applies_selected_prompt_skill(self):
        self.workbench.save_skill("17", "Concise", "Keep replies short", "Answer in three bullet points.")
        class CapturingRouter(FakeRouter):
            captured = None
            def chat(self, provider_model, messages):
                self.captured = messages
                return "skill-aware response"
        router = CapturingRouter()
        with patch.object(django_views, "_get_store", return_value=self.store), \
             patch.object(django_views, "_get_workbench", return_value=self.workbench), \
             patch.object(django_views, "_get_router", return_value=router):
            response = django_views.chat(self.request("POST", "/api/next/chat/", {
                "message": "Explain this", "provider_model": "ollama::tiny",
                "skill_name": "Concise",
            }))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any("Answer in three bullet points." in item["content"]
                            for item in router.captured if item["role"] == "system"))

    def test_chat_rejects_missing_provider_model(self):
        with patch.object(django_views, "_get_store", return_value=self.store):
            response = django_views.chat(self.request("POST", "/api/next/chat/", {
                "message": "hello",
            }))
        self.assertEqual(response.status_code, 400)

    def test_session_probe_reports_authenticated_user_for_node_gateway(self):
        response = django_views.session_status(self.request("GET", "/api/next/session/"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {"authenticated": True})

    def test_provider_profile_management_is_admin_only(self):
        request = self.request("POST", "/api/next/provider-profiles/save/", {
            "provider_id": "private-gateway", "label": "Private Gateway",
            "protocol": "openai", "base_url": "http://127.0.0.1:1234/v1",
            "api_key": "secret-provider-key", "timeout": 30, "enabled": True,
        })
        with patch.object(django_views, "_get_provider_vault") as vault:
            response = django_views.provider_profile_save(request)
        self.assertEqual(response.status_code, 403)
        vault.return_value.save.assert_not_called()

    def test_admin_provider_profile_api_never_returns_secret(self):
        from sifo_next.provider_vault import ProviderVault
        vault = ProviderVault(self.store.database, Path(self.tmp.name) / "provider-vault.key")
        self.user.is_staff = True
        request = self.request("POST", "/api/next/provider-profiles/save/", {
            "provider_id": "private-gateway", "label": "Private Gateway",
            "protocol": "openai", "base_url": "http://127.0.0.1:1234/v1",
            "api_key": "secret-provider-key", "timeout": 30, "enabled": True,
        })
        with patch.object(django_views, "_get_provider_vault", return_value=vault):
            response = django_views.provider_profile_save(request)
        self.assertEqual(response.status_code, 201)
        self.assertNotIn(b"secret-provider-key", response.content)
        self.assertEqual(vault.get_config("private-gateway").api_key, "secret-provider-key")

    def test_provider_profiles_list_never_exposes_ciphertext_or_key(self):
        from sifo_next.provider_vault import ProviderVault
        vault = ProviderVault(self.store.database, Path(self.tmp.name) / "provider-vault.key")
        vault.save("private", "Private Gateway", "openai",
                   "http://127.0.0.1:1234/v1", "never-return-this-key")
        with patch.object(django_views, "_get_provider_vault", return_value=vault):
            response = django_views.provider_profiles(self.request("GET", "/api/next/provider-profiles/"))
        payload = json.loads(response.content)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(payload["can_manage"])
        self.assertTrue(payload["profiles"][0]["has_api_key"])
        self.assertNotIn("never-return-this-key", response.content.decode())
        self.assertNotIn("api_key_encrypted", response.content.decode())

    def test_admin_provider_profile_test_returns_model_catalogue(self):
        from sifo_next.provider_vault import ProviderVault
        from sifo_next.providers import ProviderConfig
        vault = ProviderVault(self.store.database, Path(self.tmp.name) / "provider-vault.key")
        vault.save("gateway", "Gateway", "openai", "http://127.0.0.1:1234/v1", "secret")
        self.user.is_staff = True
        with patch.object(django_views, "_get_provider_vault", return_value=vault), \
             patch.object(django_views, "ProviderRouter") as router:
            router.return_value.list_models.return_value = [{"id": "model-a", "name": "Model A"}]
            response = django_views.provider_profile_test(
                self.request("POST", "/api/next/provider-profiles/gateway/test/"), "gateway"
            )
        payload = json.loads(response.content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["model_count"], 1)
        self.assertEqual(payload["models"][0]["id"], "model-a")
        router.assert_called_once()

    def test_admin_provider_profile_delete_removes_profile(self):
        from sifo_next.provider_vault import ProviderVault
        vault = ProviderVault(self.store.database, Path(self.tmp.name) / "provider-vault.key")
        vault.save("remove-me", "Remove Me", "ollama", "http://127.0.0.1:11434")
        self.user.is_staff = True
        with patch.object(django_views, "_get_provider_vault", return_value=vault):
            response = django_views.provider_profile_delete(
                self.request("POST", "/api/next/provider-profiles/remove-me/delete/"), "remove-me"
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(vault.list_public(), [])

    def test_provider_endpoint_never_serializes_config_objects(self):
        with patch.object(django_views, "_get_router", return_value=FakeRouter()):
            response = django_views.providers(self.request("GET", "/api/next/providers/"))
        payload = json.loads(response.content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([x["id"] for x in payload["providers"]], ["ollama", "custom_gateway"])
        self.assertNotIn("api_key", response.content.decode())

    def test_binary_file_upload_and_download_api(self):
        request = self.factory.post("/api/next/files/upload/", {
            "file": SimpleUploadedFile("test.bin", b"binary-data", content_type="application/octet-stream")
        })
        request.user = self.user
        with patch.object(django_views, "_get_workbench", return_value=self.workbench):
            response = django_views.files_upload(request)
            payload = json.loads(response.content)
            self.assertEqual(response.status_code, 201)
            download_request = self.request("GET", "/api/next/files/download/test.bin/")
            download = django_views.files_download(download_request, "test.bin")
        self.assertEqual(b"".join(download.streaming_content), b"binary-data")
        download.close()
        self.assertEqual(payload["name"], "test.bin")

    def test_voice_tts_endpoint_returns_private_audio_url(self):
        class FakeVoice:
            def synthesize(self, owner, text):
                self.owner, self.text = owner, text
                return {"audio_id": "a" * 32, "filename": "a.wav", "size": 128}
        fake = FakeVoice()
        with patch.object(django_views, "_get_voice", return_value=fake):
            response = django_views.voice_tts(self.request("POST", "/api/next/voice/tts/", {
                "text": "Halo",
            }))
        payload = json.loads(response.content)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(fake.owner, "17")
        self.assertEqual(payload["url"], "/api/next/voice/audio/" + ("a" * 32) + "/")

    def test_knowledge_endpoint_is_owner_scoped(self):
        item = self.workbench.add_knowledge("17", "private", "user-specific note")
        with patch.object(django_views, "_get_workbench", return_value=self.workbench):
            response = django_views.knowledge_list(self.request("GET", "/api/next/knowledge/"))
        self.assertEqual(json.loads(response.content)["items"][0]["id"], item)

    def test_skill_save_api_passes_authenticated_owner(self):
        with patch.object(django_views, "_get_workbench", return_value=self.workbench):
            response = django_views.skills_save(self.request("POST", "/api/next/skills/save/", {
                "name": "Private Skill", "description": "Only my prompt",
                "prompt": "Respond carefully.",
            }))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.workbench.list_skills("17")), 1)
        self.assertEqual(self.workbench.list_skills("18"), [])


if __name__ == "__main__":
    unittest.main()
