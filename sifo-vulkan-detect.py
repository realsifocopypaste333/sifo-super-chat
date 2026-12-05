#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Detect hardware-accelerated Mesa Vulkan drivers for SIFO.

Mesa can expose multiple Vulkan ICDs at once. In particular, llvmpipe is a
Mesa software renderer and may appear beside RADV on AMD systems. It must not
invalidate a real RADV device. Prefer hardware Mesa drivers; use CPU mode only
when no hardware Mesa driver is available.
"""
import argparse
import re
import shutil
import subprocess
import sys

MESA_HARDWARE_DRIVERS = {"radv", "anv", "nvk"}
MESA_SOFTWARE_DRIVERS = {"llvmpipe", "lavapipe", "swrast"}
MESA_DRIVERS = MESA_HARDWARE_DRIVERS | MESA_SOFTWARE_DRIVERS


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
    drivers = {
        name.lower()
        for name in re.findall(r"(?im)^\s*driverName\s*=\s*([a-z0-9_-]+)\s*$", output)
    }
    hardware = sorted(drivers & MESA_HARDWARE_DRIVERS)
    software = sorted(drivers & MESA_SOFTWARE_DRIVERS)
    unknown = sorted(drivers - MESA_DRIVERS)

    # A software ICD may coexist with a real GPU ICD. It is not a reason to
    # disable Vulkan when RADV/ANV/NVK is also present.
    if hardware and not unknown:
        return {
            "backend": "vulkan",
            "reason": "mesa-hardware-driver-detected",
            "driver": ",".join(hardware),
        }
    if hardware and unknown:
        return {
            "backend": "cpu",
            "reason": "non-mesa-or-mixed-vulkan-drivers",
            "driver": ",".join(sorted(drivers)),
        }
    if software and not unknown:
        return {
            "backend": "cpu",
            "reason": "mesa-software-driver-only",
            "driver": ",".join(software),
        }
    if unknown:
        return {
            "backend": "cpu",
            "reason": "non-mesa-or-mixed-vulkan-drivers",
            "driver": ",".join(sorted(drivers)),
        }
    return {"backend": "cpu", "reason": "mesa-driver-not-detected", "driver": None}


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
