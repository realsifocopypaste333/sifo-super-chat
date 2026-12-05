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
        self.assertEqual(result["reason"], "mesa-hardware-driver-detected")

    def test_radv_wins_over_coexisting_llvmpipe(self):
        result = self.run_with_output("driverName = llvmpipe\ndriverName = radv\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "radv")

    def test_amd_driver_list_is_normalized(self):
        result = self.run_with_output("driverName = llvmpipe\ndriverName = RADV\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "radv")

    def test_llvmpipe_alone_is_cpu_not_gpu(self):
        result = self.run_with_output("driverName = llvmpipe\n")
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "mesa-software-driver-only")

    def test_lavapipe_alone_is_cpu_not_gpu(self):
        result = self.run_with_output("driverName = lavapipe\n")
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "mesa-software-driver-only")

    def test_anv_selects_vulkan(self):
        result = self.run_with_output("driverName = anv\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "anv")

    def test_nvk_selects_vulkan(self):
        result = self.run_with_output("driverName = nvk\n")
        self.assertEqual(result["backend"], "vulkan")
        self.assertEqual(result["driver"], "nvk")

    def test_non_mesa_driver_falls_back_to_cpu(self):
        result = self.run_with_output("driverName = nvidia\n")
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "non-mesa-or-mixed-vulkan-drivers")

    def test_mixed_mesa_hardware_and_vendor_driver_falls_back_to_cpu(self):
        result = self.run_with_output("driverName = radv\ndriverName = nvidia\n")
        self.assertEqual(result["backend"], "cpu")
        self.assertEqual(result["reason"], "non-mesa-or-mixed-vulkan-drivers")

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
