#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Detect hardware Vulkan drivers for SIFO; otherwise reject CPU fallback.

This is a driver-presence preflight, not proof that the installed Ollama build
can execute inference through Vulkan. SIFO must verify the actual Ollama
backend separately after startup.
"""
import argparse
import re
import shutil
import subprocess
import sys

SOFTWARE_DRIVERS = {"llvmpipe", "lavapipe", "swiftshader", "swrast"}


def detect_vulkan(vulkaninfo_path=None, runner=subprocess.run):
    binary = vulkaninfo_path or shutil.which("vulkaninfo")
    if not binary:
        return {"backend": "cpu", "reason": "vulkaninfo-not-installed", "driver": None}
    try:
        result = runner(
            [binary, "--summary"], capture_output=True, text=True, timeout=12, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"backend": "cpu", "reason": "vulkaninfo-unavailable", "driver": None}
    if result.returncode != 0:
        return {"backend": "cpu", "reason": "vulkan-query-failed", "driver": None}

    output = (result.stdout or "") + "\n" + (result.stderr or "")
    drivers = sorted({
        name.strip() for name in re.findall(
            r"(?im)^\s*driverName\s*=\s*(.*?)\s*$", output
        ) if name.strip()
    })
    # Vulkan is the required compute backend regardless of GPU vendor.
    # Accept hardware Vulkan ICDs (AMD RADV, Intel ANV, NVIDIA, NVK, etc.).
    # Software rasterizers must never be mistaken for GPU acceleration.
    device_types = {
        value.upper() for value in re.findall(
            r"(?im)^\s*deviceType\s*=\s*(PHYSICAL_DEVICE_TYPE_[A-Z_]+)\s*$", output
        )
    }
    has_physical_gpu = bool(device_types.intersection({
        "PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU",
        "PHYSICAL_DEVICE_TYPE_DISCRETE_GPU",
    }))
    hardware_drivers = sorted(
        name for name in drivers
        if name.lower().split()[0] not in SOFTWARE_DRIVERS
    )
    if hardware_drivers or has_physical_gpu:
        return {
            "backend": "vulkan",
            "reason": "hardware-vulkan-driver-detected",
            "driver": ",".join(drivers) or "unknown",
        }
    if drivers:
        return {
            "backend": "cpu",
            "reason": "software-vulkan-driver-only",
            "driver": ",".join(drivers),
        }
    return {"backend": "cpu", "reason": "hardware-vulkan-driver-not-detected", "driver": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("text", "shell"), default="text")
    args = parser.parse_args()
    result = detect_vulkan()
    if args.format == "shell":
        print("SIFO_BACKEND=" + result["backend"])
        print("SIFO_VULKAN_DRIVER=" + (result["driver"] or ""))
    else:
        print("Backend: {backend}\nDriver: {driver}\nReason: {reason}".format(
            backend=result["backend"].upper(),
            driver=result["driver"] or "none",
            reason=result["reason"],
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
