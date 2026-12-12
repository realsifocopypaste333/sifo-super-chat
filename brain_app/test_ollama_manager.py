import unittest
from unittest.mock import Mock, patch

from brain_app import ollama_manager as manager


class OllamaModelManagerTests(unittest.TestCase):
    def test_rejects_invalid_model_identifier(self):
        with self.assertRaises(ValueError):
            manager._validate_model("../../etc/passwd")
        with self.assertRaises(ValueError):
            manager._validate_model("model name with spaces")

    @patch.object(manager.requests, "get")
    def test_health_reports_version(self, get):
        response = Mock()
        response.json.return_value = {"version": "0.30.0"}
        response.raise_for_status.return_value = None
        get.return_value = response
        result = manager.ollama_health()
        self.assertTrue(result["online"])
        self.assertEqual(result["version"], "0.30.0")

    @patch.object(manager.requests, "get")
    def test_list_models_uses_tags_endpoint(self, get):
        response = Mock()
        response.json.return_value = {"models": [{"name": "tiny-model:latest"}]}
        response.raise_for_status.return_value = None
        get.return_value = response
        result = manager.list_models()
        self.assertEqual(result[0]["name"], "tiny-model:latest")
        self.assertTrue(get.call_args.args[0].endswith("/api/tags"))

    @patch.object(manager, "running_models")
    def test_vulkan_status_verifies_full_gpu_residency(self, running):
        running.return_value = [{
            "name": "fm3-nothink:latest", "size": 1700, "size_vram": 1700,
        }]
        status = manager.vulkan_status("fm3-nothink:latest")
        self.assertTrue(status["loaded"])
        self.assertTrue(status["full_gpu"])
        self.assertEqual(status["selected"]["gpu_percent"], 100)

    @patch.object(manager, "running_models")
    def test_vulkan_status_rejects_cpu_only_model(self, running):
        running.return_value = [{
            "name": "fm3-nothink:latest", "size": 1700, "size_vram": 0,
        }]
        status = manager.vulkan_status("fm3-nothink:latest")
        self.assertFalse(status["full_gpu"])
        self.assertEqual(status["selected"]["gpu_percent"], 0)

    @patch.object(manager, "running_models")
    def test_vulkan_status_accepts_partial_gpu_offload_as_acceleration(self, running):
        running.return_value = [{
            "name": "lfm3-nothink:latest", "size": 1700, "size_vram": 900,
        }]
        status = manager.vulkan_status("lfm3-nothink:latest")
        self.assertTrue(status["loaded"])
        self.assertTrue(status["gpu_active"])
        self.assertTrue(status["partial_gpu"])
        self.assertFalse(status["full_gpu"])
        self.assertEqual(status["selected"]["gpu_percent"], 53)
        self.assertTrue(manager.gpu_acceleration_active(status))

    @patch.object(manager, "running_models")
    def test_vulkan_status_matches_implicit_latest_model_tag(self, running):
        running.return_value = [{
            "name": "lfm3-nothink", "size": 1700, "size_vram": 400,
        }]
        status = manager.vulkan_status("lfm3-nothink:latest")
        self.assertTrue(status["loaded"])
        self.assertTrue(status["gpu_active"])
        self.assertTrue(manager.gpu_acceleration_active(status))

    def test_gpu_acceleration_gate_rejects_cpu_only_and_missing_status(self):
        self.assertFalse(manager.gpu_acceleration_active(None))
        self.assertFalse(manager.gpu_acceleration_active({"online": False}))
        self.assertFalse(manager.gpu_acceleration_active({
            "selected": {"size": 1700, "size_vram": 0, "gpu_percent": 0}
        }))

    @patch.object(manager.requests, "request")
    def test_delete_uses_ollama_api_not_shell(self, request):
        response = Mock()
        response.raise_for_status.return_value = None
        request.return_value = response
        result = manager.delete_model("tiny-model:latest")
        self.assertEqual(result, {"deleted": "tiny-model:latest"})
        self.assertEqual(request.call_args.args[0], "DELETE")
        self.assertTrue(request.call_args.args[1].endswith("/api/delete"))


if __name__ == "__main__":
    unittest.main()
