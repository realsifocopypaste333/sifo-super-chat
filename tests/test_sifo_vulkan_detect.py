import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parent.parent / "sifo-vulkan-detect.py"
SPEC = importlib.util.spec_from_file_location("sifo_vulkan_detect", MODULE_PATH)
detector = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(detector)


class MesaVulkanDetectionTests(unittest.TestCase):
    def run_with_output(self, output):
        def runner(*args, **kwargs):
            return SimpleNamespace(returncode=0, stdout=output, stderr="")
        return detector.detect_vulkan("/usr/bin/vulkaninfo", runner=runner)

    def test_radv_selects_vulkan(self):
        result = self.run_with_output("driverName = radv\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "radv")

    def test_anv_selects_vulkan(self):
        result = self.run_with_output("driverName = anv\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "anv")

    def test_nvk_selects_vulkan(self):
        result = self.run_with_output("driverName = nvk\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "nvk")

    def test_integrated_physical_device_selects_vulkan_without_driver_name(self):
        result = self.run_with_output("deviceType = PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "unknown")

    def test_nvidia_hardware_driver_selects_vulkan(self):
        result = self.run_with_output("driverName = nvidia\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["reason"], "hardware-vulkan-driver-detected")

    def test_intel_vendor_driver_name_with_spaces_selects_vulkan(self):
        result = self.run_with_output("driverName = Intel open-source Mesa driver\n")
        self.assertEqual(result["backend"], "vulkan")
        result = self.run_with_output("driverName = Intel open-source Mesa driver\n")

    def test_mixed_mesa_and_vendor_drivers_select_vulkan(self):
        result = self.run_with_output("driverName = radv\ndriverName = nvidia\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["reason"], "hardware-vulkan-driver-detected")

    def test_software_only_vulkan_does_not_claim_gpu(self):
        result = self.run_with_output("driverName = llvmpipe\ndriverName = lavapipe\n")
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "software-vulkan-driver-only")

    def test_cuda_or_rocm_text_does_not_enable_vulkan(self):
        result = self.run_with_output("CUDA available\nROCm available\n")
        self.assertEqual(result["backend"], "cpu")

    def test_missing_vulkaninfo_falls_back_to_cpu(self):
        with patch.object(detector.shutil, "which", return_value=None):
            result = detector.detect_vulkan()
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "vulkaninfo-not-installed")

    def test_failed_vulkan_query_falls_back_to_cpu(self):
        def runner(*args, **kwargs):
            return SimpleNamespace(returncode=1, stdout="", stderr="loader error")
        result = detector.detect_vulkan("/usr/bin/vulkaninfo", runner=runner)
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "vulkan-query-failed")


if __name__ == "__main__":
    unittest.main()
