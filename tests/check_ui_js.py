from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
template = ROOT / "brain_app/templates/brain_app/index.html"
html = template.read_text(encoding="utf-8")
scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
if len(scripts) != 1:
    raise SystemExit(f"Expected one inline UI script, found {len(scripts)}")
js = scripts[0].replace('{{ is_staff|yesno:"true,false" }}', "true")

ids = re.findall(r'\bid=["\']([^"\']+)["\']', html)
duplicates = sorted({value for value in ids if ids.count(value) > 1})
if duplicates:
    raise SystemExit("Duplicate HTML IDs: " + ", ".join(duplicates))
id_set = set(ids)
tts_ui_contract = [
    'id="audio-seek"',
    "const lang=$('tts-language').value||'id'",
    "const voiceId=$('tts-voice').value||''",
    "function stopKaraokePlayback(",
    "audioRequestId",
    "URL.revokeObjectURL(audioObjectUrl)",
    "a.currentTime",
    "voiceCatalog.filter(v=>v.language===lang)",
]
missing_tts_ui = [item for item in tts_ui_contract if item not in html and item not in js]
if missing_tts_ui:
    raise SystemExit("TTS UI contract missing: " + ", ".join(missing_tts_ui))
if "subtitle-speed" in html:
    raise SystemExit("Remove independent subtitle speed: karaoke must follow actual audio time.")
refs = set(re.findall(r"""\$\(['"]([^'"]+)['"]\)""", js))
missing = sorted(refs - id_set)
if missing:
    raise SystemExit("Missing DOM IDs: " + ", ".join(missing))

urls = (ROOT / "core_project/urls.py").read_text(encoding="utf-8")
views = (ROOT / "brain_app/views.py").read_text(encoding="utf-8")
routes = set("/" + value for value in re.findall(r"""path\(["']([^"']+)["'],\s*views\.\w+""", urls))
view_names = re.findall(r"""path\(["'][^"']+["'],\s*views\.(\w+)""", urls)
undefined = [name for name in view_names if not re.search(r"\ndef " + re.escape(name) + r"\s*\(", views)]
if undefined:
    raise SystemExit("URL views not defined: " + ", ".join(undefined))

api_paths = set(re.findall(r"""(?:api|json)\(['"](/api/[^'"]+)['"]""", js))
unmatched = sorted(path.split("?", 1)[0] for path in api_paths if path.split("?", 1)[0] not in routes)
if unmatched:
    raise SystemExit("UI API routes not registered: " + ", ".join(unmatched))

result = subprocess.run(["node", "--check", "-"], input=js, text=True, capture_output=True)
if result.returncode:
    sys.stderr.write(result.stderr)
    raise SystemExit(result.returncode)
print(f"UI static checks passed: {len(ids)} unique IDs, {len(refs)} DOM references, {len(routes)} URL routes, {len(api_paths)} UI API paths; JavaScript syntax OK.")
