# Vulkan / Ollama verification

SIFO Next deliberately separates three facts:

1. `vulkaninfo --summary` reports Vulkan loader and physical devices visible to the host.
2. Ollama `/api/ps` reports model residency and `size_vram`.
3. Ollama's service configuration and runner logs determine whether its Vulkan backend was enabled and selected.

The first fact is not proof of the second or third. VRAM use alone does not prove Vulkan; other GPU backends can use VRAM.

For an Ollama systemd deployment, create an override (do not replace the unit):

```sh
sudo systemctl edit ollama
```

Add:

```ini
[Service]
Environment="OLLAMA_VULKAN=1"
```

Then:

```sh
sudo systemctl daemon-reload
sudo systemctl restart ollama
vulkaninfo --summary
ollama ps
sudo journalctl -u ollama -b --no-pager | grep -iE 'vulkan|runner|gpu'
```

Inspect the physical device and driver reported by Vulkan (for AMD Mesa, typically RADV) and Ollama runner logs. Do not infer a missing Vulkan device from `llvmpipe` alone; inspect all physical devices. Model Matrix reports Vulkan loader/device visibility and Ollama VRAM residency separately.

The SIFO Next installer does not alter the existing Ollama service. Vulkan configuration is host-level and must be verified on the target machine.
