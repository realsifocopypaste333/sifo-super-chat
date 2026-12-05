#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Detect Mesa Vulkan drivers for SIFO; otherwise select CPU.

This is a driver-presence preflight, not proof that the installed Ollama build
can execute inference through Vulkan. SIFO must verify the actual Ollama
backend separately after startup.
"""
import argparse
import re
import shutil
import subprocess
import sys

MESA_DRIVERS = {"radv", "anv", "nvk"}
SOFTWARE_DRIVERS = {"llvmpipe", "lavapipe", "swiftshader"}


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
    drivers = sorted(set(re.findall(
        r"(?im)^\s*driverName\s*=\s*([a-z0-9_-]+)\s*$", output
    )))
    # Vulkan may enumerate a software adapter (llvmpipe/lavapipe) alongside
    # the real AMD GPU (RADV). Software adapters must not veto supported Mesa
    # hardware, but an unrelated vendor driver makes the device set ambiguous.
    hardware_drivers = sorted(name for name in drivers if name.lower() in MESA_DRIVERS)
    unsupported_drivers = sorted(
        name for name in drivers
        if name.lower() not in MESA_DRIVERS and name.lower() not in SOFTWARE_DRIVERS
    )
    if unsupported_drivers:
        return {
            "backend": "cpu",
            "reason": "non-mesa-or-mixed-vulkan-drivers",
            "driver": ",".join(drivers),
        }
    if hardware_drivers:
        return {
            "backend": "vulkan",
            "reason": "hardware-mesa-driver-detected",
            "driver": ",".join(drivers),
        }
    if drivers:
        return {
            "backend": "cpu",
            "reason": "software-or-unsupported-vulkan-driver-only",
            "driver": ",".join(drivers),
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
