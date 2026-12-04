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
