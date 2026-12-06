import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from sifo_next import model_matrix


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def _send(self, value):
        body = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/version":
            self._send({"version": "test"})
        elif self.path == "/api/tags":
            self._send({"models": [{"name": "tiny:latest", "size": 1000}]})
        elif self.path == "/api/ps":
            self._send({"models": [{"name": "tiny:latest", "size": 1000, "size_vram": 750}]})
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/show":
            self._send({"modelinfo": {"name": payload.get("model"), "family": "mock"}})
        elif self.path == "/api/pull":
            body = (
                b'{"status":"downloading","completed":1,"total":2}\\n'
                b'{"status":"success","completed":2,"total":2}\\n'
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_DELETE(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/delete":
            self._send({"deleted": payload.get("model")})
        else:
            self.send_error(404)


class ModelMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_summary_reports_actual_vram_ratio(self):
        with patch.object(model_matrix, "_URL", self.url), patch.object(
            model_matrix, "vulkan_probe", return_value={"available": False, "devices": []}
        ):
            result = model_matrix.summary()
        self.assertTrue(result["ollama"]["online"])
        self.assertEqual(result["models"][0]["name"], "tiny:latest")
        self.assertEqual(result["gpu_residency"][0]["gpu_percent"], 75)
        self.assertFalse(result["gpu_residency"][0]["full_gpu"])

    def test_model_show_and_delete_lifecycle(self):
        with patch.object(model_matrix, "_URL", self.url):
            shown = model_matrix.show("tiny:latest")
            deleted = model_matrix.delete("tiny:latest")
        self.assertEqual(shown["modelinfo"]["name"], "tiny:latest")
        self.assertEqual(deleted, {"deleted": "tiny:latest"})

    def test_model_pull_tracks_streamed_progress_to_success(self):
        with model_matrix._LOCK:
            model_matrix._PULL.update(running=False, model=None, status="idle",
                                      completed=0, total=0, error=None, updated_at=None)
        with patch.object(model_matrix, "_URL", self.url):
            model_matrix.pull("tiny:latest")
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                with model_matrix._LOCK:
                    result = dict(model_matrix._PULL)
                if not result["running"]:
                    break
                time.sleep(0.01)
        self.assertFalse(result["running"])
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["completed"], 2)
        self.assertEqual(result["total"], 2)

    def test_model_identifier_rejects_path_traversal(self):
        with self.assertRaises(ValueError):
            model_matrix.show("../secrets")

    def test_vulkan_probe_reads_host_snapshot_for_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "vulkan-summary.txt"
            snapshot.write_text(
                "Devices:\n========\nGPU0:\n  deviceName = AMD Radeon Graphics\n  driverName = radv\n",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"SIFO_NEXT_VULKAN_SUMMARY_FILE": str(snapshot)}), patch.object(
                model_matrix.shutil, "which", return_value=None
            ):
                result = model_matrix.vulkan_probe()
        self.assertTrue(result["available"])
        self.assertEqual(result["source"], "host-snapshot")
        self.assertEqual(result["devices"][0]["driverName"], "radv")

    def test_vulkan_probe_parses_device_and_driver_fields(self):
        fake = type("Completed", (), {
            "returncode": 0,
            "stdout": "Devices:\n========\nGPU0:\n  deviceName = AMD Radeon Graphics\n  driverName = radv\n  driverInfo = Mesa 25\n",
        })()
        with patch.object(model_matrix.shutil, "which", return_value="/usr/bin/vulkaninfo"), patch.object(
            model_matrix.subprocess, "run", return_value=fake
        ):
            result = model_matrix.vulkan_probe()
        self.assertTrue(result["available"])
        self.assertEqual(result["devices"][0]["deviceName"], "AMD Radeon Graphics")
        self.assertEqual(result["devices"][0]["driverName"], "radv")


if __name__ == "__main__":
    unittest.main()
