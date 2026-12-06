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
    'id="subtitle-text" type="hidden"',
    'Menampilkan frasa yang sedang diucapkan saja',
    "let lang=$('tts-language').value||'id'",
    "let voiceId=$('tts-voice').value||''",
    "function stopKaraokePlayback(",
    "audioRequestId",
    "URL.revokeObjectURL(audioObjectUrl)",
    "a.currentTime",
    "voiceCatalog.filter(v=>v.language===lang)",
]
missing_tts_ui = [item for item in tts_ui_contract if item not in html and item not in js]
if missing_tts_ui:
    raise SystemExit("TTS UI contract missing: " + ", ".join(missing_tts_ui))
if '<textarea id="subtitle-text"' in html:
    raise SystemExit("Full AI answer must not be exposed as an editable subtitle field.")
if "subtitle-speed" in html:
    raise SystemExit("Remove independent subtitle speed: karaoke must follow actual audio time.")
history_hide_contract = [
    'id="history-toggle"',
    'id="chat-history"',
    'chatHistoryHidden:false',
    "p.chatHistoryHidden===true",
    "prefs.chatHistoryHidden=!(prefs.chatHistoryHidden===true)",
    'body.history-hidden #chat-history{display:none!important}',
    "aria-pressed",
]
missing_history_hide = [item for item in history_hide_contract if item not in html]
if missing_history_hide:
    raise SystemExit("Chat history hard-hide contract missing: " + ", ".join(missing_history_hide))

chat_first_layout_contract = [
    ":root{--sidebar-width:224px}",
    "sidebarWidth:224,messageWidth:96",
    "if(prefs.messageWidth===82)prefs.messageWidth=96",
    ".app{grid-template-rows:56px minmax(0,1fr)}",
    ".page#page-chat.active{display:flex;min-height:0}",
    "#page-chat .chat-heading>div:first-child{display:none}",
    "#page-chat .msg-row.ai{width:min(var(--message-width,96%),1500px);max-width:100%}",
    "#page-chat .composer-wrap{flex:0 0 auto;padding:4px 0 0}",
    "#page-chat .subtitle-head>div .muted{display:none}",
    "@media(max-width:680px)",
]
missing_chat_first = [item for item in chat_first_layout_contract if item not in html]
if missing_chat_first:
    raise SystemExit("Chat-first layout contract missing: " + ", ".join(missing_chat_first))

karaoke_canvas_contract = [
    'class="tts-karaoke-panel subtitle-panel"',
    'id="tts-karaoke-stage"',
    'id="tts-karaoke-canvas"',
    'id="tts-karaoke-dragbar"',
    'id="tts-panel-height"',
    'id="karaoke-display"',
    "function drawKaraokeCanvas(",
    "canvas.getContext('2d')",
    "display.clientWidth-30",
    "karaokeCanvasObserver",
    "function renderKaraokeLine(",
    "renderKaraokeWords(display,words,wordIndex)",
    "renderKaraokeLine(display,'Karaoke selesai. Tekan Dengarkan untuk memutar lagi.')",
    "subtitleTimeline.findIndex",
]
missing_karaoke_canvas = [item for item in karaoke_canvas_contract if item not in html and item not in js]
if missing_karaoke_canvas:
    raise SystemExit("Karaoke canvas contract missing: " + ", ".join(missing_karaoke_canvas))

floating_karaoke_contract = [
    'class="tts-karaoke-panel subtitle-panel"',
    'class="tts-karaoke-dragbar"',
    'id="tts-karaoke-canvas"',
    "installFloatingKaraokeCanvas",
    "const directions=['n','s','e','w','ne','nw','se','sw']",
    "kind:resizeTarget?'resize':'move'",
    "window.addEventListener('pointermove',moveDrag,true)",
    "window.addEventListener('pointerup',endDrag,true)",
    "sifo-floating-karaoke-canvas-v1",
    "panel.style.setProperty('width',width+'px','important')",
    "panel.style.setProperty('height',height+'px','important')",
]
missing_floating_karaoke = [item for item in floating_karaoke_contract if item not in html]
if missing_floating_karaoke:
    raise SystemExit("Floating Karaoke canvas contract missing: " + ", ".join(missing_floating_karaoke))

main_shell = (ROOT / "frontend/src/main.jsx").read_text(encoding="utf-8")
main_canvas_contract = [
    'className={"app-shell ui-"',
    "#page-chat .chat-toolbar{flex:0 0 auto!important}",
    "#page-chat .chat-stream{flex:1 1 0!important;min-height:0!important}",
    "#page-chat .composer-wrap{flex:0 0 auto!important}",
]
missing_main_canvas = [item for item in main_canvas_contract if item not in main_shell]
if missing_main_canvas:
    raise SystemExit("Main canvas preservation contract missing: " + ", ".join(missing_main_canvas))
if "tts-only-mode" in main_shell:
    raise SystemExit("Main application must not be hidden by TTS-only mode.")

collaborator_contract = [
    'id="debate-pause"',
    'id="debate-stop"',
    'id="debate-reset"',
    'id="debate-progress-bar"',
    'id="debate-synthesis"',
    'id="debate-model-search"',
    'id="debate-model-more"',
    'id="debate-model-selected-count"',
    'value="consensus"',
    "activeDebatePaused",
    "/api/debat/jeda/",
    "/api/debat/lanjutkan/",
    "renderKaraokeWords(display,words,wordIndex)",
]
missing_collaborator = [item for item in collaborator_contract if item not in html and item not in js]
if missing_collaborator:
    raise SystemExit("AI Collaborator UI contract missing: " + ", ".join(missing_collaborator))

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
