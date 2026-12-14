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
js = scripts[0]
for template_expression in (
    '{{ is_staff|yesno:"true,false" }}',
    '{{ can_manage_provider_keys|yesno:"true,false" }}',
):
    js = js.replace(template_expression, "true")

ids = re.findall(r'\bid=["\']([^"\']+)["\']', html)
duplicates = sorted({value for value in ids if ids.count(value) > 1})
if duplicates:
    raise SystemExit("Duplicate HTML IDs: " + ", ".join(duplicates))
id_set = set(ids)
tts_ui_contract = [
    'id="audio-seek"',
    'id="subtitle-text" type="hidden"',
    'Menampilkan frasa yang sedang diucapkan saja',
    'id="karaoke-engine"',
    'id="karaoke-model"',
    "function renderKaraokeEngineOptions(engines)",
    "function renderKaraokeModelOptions(engine)",
    "karaokeModelCatalog[engine.id]=Array.isArray(engine.models)?engine.models:[]",
    "const lang=activeModel.language",
    "const voiceId=activeModel.id",
    "voice_id:voiceId,engine",
    "sifo-karaoke-model-",
    "function stopKaraokePlayback(",
    "audioRequestId",
    "URL.revokeObjectURL(audioObjectUrl)",
    "a.currentTime",
    "voiceCatalog.filter(v=>v.language===lang)",
    "new AbortController()",
    "karaokeSynthesisController=controller",
    "karaokeSynthesisController.abort()",
    "Membuat audio TTS per kata…",
    "removeAttribute('aria-busy')",
]
missing_tts_ui = [item for item in tts_ui_contract if item not in html and item not in js]
if missing_tts_ui:
    raise SystemExit("TTS UI contract missing: " + ", ".join(missing_tts_ui))
cloudflare_ui_contract = [
    'id="universal-ai-account-id"',
    'id="custom-provider-account-id"',
    'value="cloudflare_workers_ai"',
    "/^cfut_/i,'cloudflare_workers_ai'",
    "account_id:accountId",
]
missing_cloudflare_ui = [item for item in cloudflare_ui_contract if item not in html and item not in js]
if missing_cloudflare_ui:
    raise SystemExit("Cloudflare Workers AI detector contract missing: " + ", ".join(missing_cloudflare_ui))

cloudflare_model_display_contract = [
    "function providerModelDisplayName(providerId,modelId,metadata={})",
    "function providerModelCatalogueEntry(profile,modelId)",
    "title.textContent=providerModelDisplayName(providerId,model.id,model)",
    "const modelName=providerModelDisplayName(p.provider_id,model,providerModelCatalogueEntry(p,model))",
    "const technicalId=p.provider_id==='cloudflare_workers_ai'?'  ·  ID: '+model:''",
    "autoOption.textContent='Auto · '+displayName",
    "detail.textContent=technicalId+tier",
]
missing_cloudflare_display = [
    item for item in cloudflare_model_display_contract
    if item not in html and item not in js
]
if missing_cloudflare_display:
    raise SystemExit(
        "Cloudflare model display-name UI contract missing: "
        + ", ".join(missing_cloudflare_display)
    )
if "title.textContent=model.id" in js:
    raise SystemExit("Cloudflare detection results must not render technical model IDs as their titles.")

if "setTimeout(()=>controller.abort(),300000)" in html:
    raise SystemExit("Karaoke TTS must not enforce a fixed five-minute synthesis timeout.")
if '<textarea id="subtitle-text"' in html:
    raise SystemExit("Full AI answer must not be exposed as an editable subtitle field.")
if "subtitle-speed" in html:
    raise SystemExit("Remove independent subtitle speed: karaoke must follow actual audio time.")
history_hide_contract = [
    'id="history-toggle"',
    'id="history-panel-close"',
    'id="chat-history"',
    'chatHistoryHidden:false',
    "prefs.chatHistoryHidden=!open",
    "syncChatHistoryPanel(p.chatHistoryHidden===true)",
    "window.parent.postMessage",
    'body.history-hidden #chat-history{display:none!important}',
    "aria-expanded",
]
missing_history_hide = [item for item in history_hide_contract if item not in html]
if missing_history_hide:
    raise SystemExit("Legacy chat history visibility contract missing: " + ", ".join(missing_history_hide))

react_shell = ROOT / "frontend/src/main.jsx"
react_js = react_shell.read_text(encoding="utf-8")
react_history_contract = [
    "historyHidden",
    "setHistoryHidden",
    "toggleLegacyHistory",
    'data?.type==="chat-history-visibility"',
    "event.source!==frame.current?.contentWindow",
    "#chat-history[hidden],body.history-hidden #chat-history{display:none!important}",
    "width:min(320px,88vw)",
    "aria-pressed={!historyHidden}",
]
missing_react_history = [item for item in react_history_contract if item not in react_js]
if missing_react_history:
    raise SystemExit(
        "React shell chat history contract missing: " + ", ".join(missing_react_history)
    )
for forbidden in (
    "width:148px!important",
    "body:not(.history-hidden) #chat-history{display:grid!important}",
):
    if forbidden in react_js:
        raise SystemExit("React shell must not force the history drawer open: " + forbidden)

article_table_contract = [
    "function renderMarkdownArticle(container,raw)",
    "const tableSeparator=x=>",
    "const normalizedCells=rowCells.length<headerCells.length",
    "rowCells.length>headerCells.length",
    "min-width:540px",
    "overscroll-behavior-x:contain",
]
missing_article_table = [
    item for item in article_table_contract
    if item not in html and item not in js
]
if missing_article_table:
    raise SystemExit(
        "Chat article Markdown table contract missing: "
        + ", ".join(missing_article_table)
    )

source_chat_contract = [
    "sourceLabel.className='sifo-source-origin'",
    "container.append(sourceLabel,sourceAnchor)",
    "sourceAnchor.className='sifo-source-loading'",
    "loadOriginalSourceInline(sourceAnchor,sourceMarker[1],safeSourceUrl||sourceUrl)",
    "const response=await fetch('/api/web-reader/?source_id='+encodeURIComponent(sourceToken),",
    "new DOMParser().parseFromString",
    "function renderOriginalSourceMarkup(anchor,markup,sourceUrl)",
    "anchor.replaceWith(fragment)",
    "sanitizeOriginalSourceNode",
    "Array.from(parsed.body.childNodes).forEach",
    "fragment.appendChild(safeNode)",
    "name.startsWith('on')",
    "['SCRIPT','OBJECT','EMBED','APPLET','PORTAL','FOREIGNOBJECT','STYLE','LINK']",
    "sanitizeOriginalSourceInlineStyle(value,baseUrl)",
    "clone.setAttribute('data-sifo-source-content','true')",
    "name.startsWith('on')",
    "clone.setAttribute('loading','lazy')",
    "clone.setAttribute('decoding','async')",
    "clone.setAttribute('fetchpriority','auto')",
    "clone.addEventListener('error',()=>",
    "clone.dataset.sifoFallbackTried='true'",
    "'data-hi-res-src','data-image-url','data-url'",
    "'data-hi-res-srcset','data-image-srcset'",
    "#page-chat .article-body [data-sifo-source-content] img{display:inline-block;",
    "#page-chat .article-body [data-sifo-source-content] figure{display:block;",
    "#page-chat .article-body [data-sifo-source-content] figcaption{display:block;",
    "#page-chat .article-body [data-sifo-source-content] .thumbinner>img",
    "#page-chat .sifo-source-table-wrap>table th,#page-chat .sifo-source-table-wrap>table td{max-width:min(72vw,440px)",
    "#page-chat .sifo-source-table-wrap>table caption{",
    "#page-chat .article-body [data-sifo-source-content] .mw-parser-output>p",
    "font-family','font-variant','line-height','letter-spacing','text-decoration'",

    "'data-original','data-src','data-lazy-src','data-original-src'",
    "'background-image','background-size',",
    "'background-repeat','background-position'",
    "name==='style'",
    "sourceTables.forEach(table=>",
    "className='sifo-source-table-wrap'",
    "table.parentElement?.closest('table')",
    "embedded.className='sifo-embedded-resource-link'",
    "#page-chat .article-body [data-sifo-source-content]",
    "#page-chat .article-body [data-sifo-source-content] .thumb.tright",
    "#page-chat .article-body [data-sifo-source-content] .infobox",
    "#page-chat .article-body [data-sifo-source-content] .portable-infobox",
    "#page-chat .article-body [data-sifo-source-content] .wds-gallery",
    "#page-chat .article-body [data-sifo-source-content] .gallerybox",
    "#page-chat .sifo-source-table-wrap>table",
    "raw=raw.replace(/url",
    "safeOriginalResourceUrl(doubleQuoted??singleQuoted??unquoted??'',baseUrl,'image')",
    "color:var(--text)!important",
    "background-color:transparent!important",
]

missing_source_chat = [
    item for item in source_chat_contract
    if item not in html and item not in js
]
if missing_source_chat:
    raise SystemExit(
        "Inline source-in-chat contract missing: "
        + ", ".join(missing_source_chat)
    )
source_renderer_start = html.find("function renderMarkdownArticle(container,raw){")
source_renderer_end = html.find("\nfunction addMessage(", source_renderer_start)
source_renderer = html[source_renderer_start:source_renderer_end]
if "frame.src='/api/web-reader/" in source_renderer or "frame.contentDocument" in source_renderer or "createElement('iframe')" in source_renderer:
    raise SystemExit("Source pages must be direct-flow content in the existing AI message bubble; source windows and iframes are forbidden.")
for forbidden in ("sifo-sources-stack", "sifo-source-card", "sifo-source-inline-host", "sourceGroup.append", "card.append(head,sourceHost)", "#page-chat .sifo-source-card{", "attachShadow({mode:'open'})", "attachShadow("):
    if forbidden in html or forbidden in js:
        raise SystemExit("Separate source host/window or Shadow DOM is forbidden: " + forbidden)
message_contract = (
    "const c=document.createElement('div');c.className='message-content';",
    "if(role==='ai')renderMarkdownArticle(c,text);",
    "bubble.append(c);",
)
if not all(item in js for item in message_contract):
    raise SystemExit("Source content must remain inside the existing AI .bubble/.message-content DOM.")

chat_network_recovery_contract = [
    "error.code='SIFO_NETWORK_ERROR'",
    "const readApiJson=async response=>",
    "const createChatConversationId=()=>",
    "data.append('conversation_id',requestConversationId)",
    "retry_of_request_id",
    "detail.generation_status==='processing'",
    "detail.generation_status==='complete'",
    "detail.last_request_id!==lastAi.dataset.requestId",
    "d.generation_retryable",
    "pending.row.dataset.networkUncertain='1'",
    "pending.row.dataset.requestId=requestId",
    "const CHAT_RECOVERY_MAX_MS=640000",
    "async function reconcileInterruptedChat(",
    "while(Date.now()-started<CHAT_RECOVERY_MAX_MS)",
    "detail.generation_status==='processing'",
    "detail.generation_status==='retryable'",
    "latestRequestId&&latestRequestId!==requestId",
    "await reconcileInterruptedChat(requestConversationId,requestId,pending,isEnglishUi)",
    "api('/api/chat/history/'+encodeURIComponent(targetConversationId)+'/')",
    "await new Promise(resolve=>setTimeout(resolve,delay))",
    "await readApiJson(r)",
]
missing_chat_recovery = [
    item for item in chat_network_recovery_contract
    if item not in html and item not in js
]
if missing_chat_recovery:
    raise SystemExit(
        "Chat network recovery contract missing: "
        + ", ".join(missing_chat_recovery)
    )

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

karaoke_selection_contract = [
    "function extractSelectedSpeechText(content)",
    "function extractSelectedAiSpeechText()",
    "const selection=window.getSelection?.()",
    "selection.isCollapsed",
    "range.startContainer",
    "range.endContainer",
    "range.cloneContents()",
    "return extractSpeechText(holder)",
    "element?.closest?.('.msg-row.ai .message-content')||null",
    'id="audio-play-selection"',
    "audioSelectionButton.textContent=uiLanguage()==='en'?'♫ Play Selected':'♫ Baca Blok'",
    "document.addEventListener('selectionchange',syncSelectedKaraokeText)",
    "document.addEventListener('pointerdown',event=>",
    "target.closest('#audio-play-selection')",
    "const selectedText=cachedSelectedKaraokeText||extractSelectedAiSpeechText()",
    "playKaraoke(selectedText)",
    "play.onclick=()=>playKaraoke('',c)",
]
missing_karaoke_selection = [item for item in karaoke_selection_contract if item not in html and item not in js]
if missing_karaoke_selection:
    raise SystemExit("AI selected-text karaoke contract missing: " + ", ".join(missing_karaoke_selection))

karaoke_stable_lines_contract = [
    "grid-template-rows:repeat(2,minmax(0,1fr))",
    "function buildKaraokeLayout(",
    "Only the actual karaoke viewport width and explicit source line breaks",
    "const horizontalPadding=(parseFloat(computed.paddingLeft)||0)+(parseFloat(computed.paddingRight)||0)",
    "const available=Math.max(48,display.clientWidth-horizontalPadding)",
    "const lines=[]",
    "const explicitLineBreak=Boolean(previous&&",
    "textWidth(candidate)>available",
    "function setKaraokeActiveWord(",
    "function renderKaraokeWindow(",
    "Number(display.dataset.karaokeCurrentLine)===currentLine",
    "appendKaraokeLine(activeLine,layout.lines[currentLine]||[],layout)",
    "appendKaraokeLine(upcomingLine,layout.lines[currentLine+1]||[],layout)",
    "requestAnimationFrame(animate)",
    "var(--karaoke-word-progress,0%)",
    "subtitleTimeline.findIndex",
]
missing_stable_lines = [item for item in karaoke_stable_lines_contract if item not in html and item not in js]
if missing_stable_lines:
    raise SystemExit("Stable two-line karaoke contract missing: " + ", ".join(missing_stable_lines))
if "const hasMultiwordTimeline" in html:
    raise SystemExit("Karaoke visual rows must not follow TTS synthesis chunk boundaries")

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

# Code Studio is a separately served Django iframe application, so validate its
# DOM contract and JavaScript syntax independently from the React shell.
studio_template = ROOT / "brain_app/templates/brain_app/code_studio.html"
studio_html = studio_template.read_text(encoding="utf-8")
studio_js_path = ROOT / "brain_app/static/brain_app/code_studio.js"
studio_js = studio_js_path.read_text(encoding="utf-8")
studio_ids = set(re.findall(r'\bid=["\']([^"\']+)["\']', studio_html))
studio_refs = set(re.findall(r"""\$\(['"]([^'"]+)['"]\)""", studio_js))
studio_missing = sorted(studio_refs - studio_ids)
if studio_missing:
    raise SystemExit("Code Studio missing DOM IDs: " + ", ".join(studio_missing))
studio_result = subprocess.run(["node", "--check", "-"], input=studio_js, text=True, capture_output=True)
if studio_result.returncode:
    sys.stderr.write(studio_result.stderr)
    raise SystemExit(studio_result.returncode)

studio_monaco_path = ROOT / "brain_app/static/brain_app/code_studio_monaco.js"
studio_monaco_js = studio_monaco_path.read_text(encoding="utf-8")
monaco_result = subprocess.run(["node", "--check", "-"], input=studio_monaco_js, text=True, capture_output=True)
if monaco_result.returncode:
    sys.stderr.write(monaco_result.stderr)
    raise SystemExit(monaco_result.returncode)
monaco_contract = [
    "monaco-editor@0.52.2",
    "automaticLayout: true",
    "minimap: { enabled: true",
    "bracketPairColorization: { enabled: true }",
    "editor.onDidChangeModelContent",
    "textarea.dispatchEvent(new Event(",
    "window.sifoMonacoReady = ready",
    "loader.onerror = () => resolve(false)",
]
missing_monaco = [item for item in monaco_contract if item not in studio_monaco_js]
if missing_monaco:
    raise SystemExit("Monaco editor contract missing: " + ", ".join(missing_monaco))
studio_lsp_marker_contract = [
    "setDiagnostics: diagnostics =>",
    'monaco.editor.setModelMarkers(model(), "sifo-lsp", markers)',
    'clearDiagnostics: () => monaco.editor.setModelMarkers(model(), "sifo-lsp", [])',
]
missing_lsp_markers = [item for item in studio_lsp_marker_contract if item not in studio_monaco_js]
if missing_lsp_markers or "window.sifoMonaco?.setDiagnostics(state.diagnostics.diagnostics || [])" not in studio_js:
    raise SystemExit("Monaco LSP marker integration missing: " + ", ".join(missing_lsp_markers))
monaco_script = '<script src="{% static \'brain_app/code_studio_monaco.js\' %}" defer></script>'
studio_script = '<script src="{% static \'brain_app/code_studio.js\' %}" defer></script>'
if monaco_script not in studio_html or studio_script not in studio_html or studio_html.index(monaco_script) > studio_html.index(studio_script):
    raise SystemExit("Monaco adapter must load before the Code Studio controller.")
studio_api_paths = set(re.findall(r"""(?:api|post)\(['"](/api/[^'"]+)['"]""", studio_js))
studio_unmatched = sorted(path.split("?", 1)[0] for path in studio_api_paths if path.split("?", 1)[0] not in routes)
if studio_unmatched:
    raise SystemExit("Code Studio API routes not registered: " + ", ".join(studio_unmatched))
studio_contract = [
    'id="code-studio"',
    'id="patch-input"',
    'id="use-agent-patch"',
    'id="run-task"',
    'id="run-diagnostics"',
    'id="status-lsp"',
]
studio_missing_contract = [item for item in studio_contract if item not in studio_html]
if studio_missing_contract:
    raise SystemExit("Code Studio template contract missing: " + ", ".join(studio_missing_contract))
studio_service = (ROOT / "brain_app/code_studio.py").read_text(encoding="utf-8")
for item in (
    "def create_file(",
    "def search_source(",
    "def run_task(",
    "def validate_patch(",
    "def apply_patch(",
    "shell=False",
    "work_session_status",
    "orchestration_sync_pending",
):
    if item not in studio_service:
        raise SystemExit("Code Studio safety/service contract missing: " + item)
print(f"Code Studio static checks passed: {len(studio_ids)} unique IDs, {len(studio_refs)} DOM references, {len(studio_api_paths)} API paths; JavaScript syntax OK.")

main_js = (ROOT / "frontend/src/main.jsx").read_text(encoding="utf-8")
font_catalog = __import__("json").loads((ROOT / "frontend/src/tts-fonts.json").read_text(encoding="utf-8"))
font_css = (ROOT / "frontend/src/style.css").read_text(encoding="utf-8")
font_generator = (ROOT / "frontend/scripts/prepare-offline-fonts.mjs").read_text(encoding="utf-8")
font_contract = [
    'fontFamily:"\'Space Grotesk\', Inter, system-ui, sans-serif"',
    'headingFont:"\'Rajdhani\', \'Arial Narrow\', sans-serif"',
    'monoFont:"\'JetBrains Mono\', \'Fira Code\', monospace"',
    'fontWeight:500',
    'font-weight:${prefs.fontWeight||500}!important',
    'font-style:${prefs.fontStyle||"normal"}!important',
    'headingWeight:700',
    'lineHeight:1.45',
    'letterSpacing:0',
    'document.documentElement.style.setProperty("--sifo-paragraph-spacing",String(prefs.paragraphSpacing??0.65))',
    'body :is(p,li,td,th,.bubble,.article-body,.chat-stream,.message,.field,.hint,.description,.muted){font-size:${prefs.font}px!important;',
    'GLOBAL TYPOGRAPHY / TIPOGRAFI GLOBAL',
    '["Font utama workspace","Main workspace font"]',
    '["Font judul / heading","Heading font"]',
    '["Font kode / terminal","Code / terminal font"]',
    '["Tinggi baris TTS","TTS line height"]',
    '100 katalog font lokal',
    'Font judul / heading',
    'Font kode / terminal',
    'Tinggi baris / line height',
    'Jarak antar huruf',
    'Jarak antar paragraf',
    'sifo-offline-font-faces',
    'body *{font-family:',
    'body :is(code,pre,kbd,samp,.mono)',
    'I18N_MIXED_PAIRS',
    'I18N_INDONESIAN_MARKERS',
    'buildI18nMaps',
    'const {idToEn:I18N_ID_TO_EN,enToId:I18N_EN_TO_ID}=buildI18nMaps();',
    'Ganti tema',
    'Navigasi utama',
    'Tempel API key di sini',
    'Ollama Model Center',
    'Model compressor',
    '__sifoLastSeen',
    'translateAttribute',
    'Model compressor',
    'Tulis pesan untuk SIFO…',
    'PRIVATE SESSION',
    'Chat baru',
    'AI CONTEXT ENGINE · HERMES',
    'UI Customizer 2.0',
    'Advanced Layout & Visibility',
    'Ready',
    'Pesan lama dipadatkan',
    'aria-description',
    'aria-valuetext',
    'aria-roledescription',
    'data-tooltip',
    'data-bs-title',
    'data-original-title',
    'label',
    'Language / Bahasa',
    'BAHASA ANTARMUKA / UI LANGUAGE',
    'NEURAL INTERFACE 3D',
    'GLOBAL TYPOGRAPHY / TIPOGRAFI GLOBAL',
    'SIFO full feature workspace',
    'doc.documentElement.lang=language==="en"?"en":"id"',
    'Tampilkan panel TTS',
    'Sembunyikan status token dan compressor',
    'Tarik batas bawah untuk mengubah tinggi header',
    'Keluar',
    'ttsLetterSpacing',
    'ttsLineHeight',
]
if main_js.count("const {idToEn:I18N_ID_TO_EN,enToId:I18N_EN_TO_ID}=buildI18nMaps();") != 1:
    raise SystemExit("Expected exactly one normalized English/Indonesian map declaration")
if "const I18N_EN_TO_ID=new Map" in main_js:
    raise SystemExit("A stale English-to-Indonesian map would override the normalized map")
legacy_ui_contract = [
    "SIFO AGENT FABRIC · MULTI-MODEL REASONING",
    "LOCAL MODEL LIBRARY · OLLAMA",
]
missing_legacy_ui = [item for item in legacy_ui_contract if item not in html]
if missing_legacy_ui:
    raise SystemExit("Legacy interface localization contract missing: " + ", ".join(missing_legacy_ui))
missing_fonts = [item for item in font_contract if item not in main_js]
if missing_fonts:
    raise SystemExit("Global font UI contract missing: " + ", ".join(missing_fonts))
if 'id="lang-select"' in html or "$('lang-select')" in js:
    raise SystemExit("The chat toolbar must not expose a separate speech-language selector")
if "fd.append('bahasa','auto')" not in js:
    raise SystemExit("Speech recognition must use automatic language detection after removing its toolbar selector")
if 'className="language-switch"' in main_js:
    raise SystemExit("The top header must not show the interface language switch.")
if "const uiLanguage=()=>" not in html or "saved.language==='en'" not in html:
    raise SystemExit("The legacy frame must read the saved SIFO UI language for dynamic status messages.")
for item in (
    "SIFO is thinking…",
    "SIFO sedang berpikir…",
    "Waiting for karaoke…",
    "translateDynamicText",
    "I18N_DYNAMIC_PREFIXES",
):
    if item not in main_js and item not in js:
        raise SystemExit("English runtime UI localization missing: " + item)
for item in (
    "Kompresi berhasil",
    "Compression completed",
    "Transkripsi selesai.",
    "Transcription complete.",
    "models ready",
    "findings saved",
):
    if item not in main_js:
        raise SystemExit("English dynamic compressor/voice status localization missing: " + item)
for item in (
    "Model available",
    "Model unavailable",
    "Built-in",
    "Debate ",
    "Indonesian",
):
    if item not in main_js and item not in js:
        raise SystemExit("Remaining English UI translation contract missing: " + item)
for item in (
    "Preparing AI Collaborator...",
    "An orchestration error occurred. The last valid result is preserved.",
    "Preparing TTS text…",
    "Preparing audio…",
    "No AI answer succeeded. No conclusion was fabricated.",
    "Recovery conclusion from the latest successful AI answer:",
    "Collaboration round",
    "saving findings and evaluating consensus...",
):
    if item not in main_js:
        raise SystemExit("AI Collaborator English status coverage missing: " + item)
for item in (
    "The moderator is preparing the conclusion and reviewing the evidence...",
    "Consensus reached after ",
    "Collaboration completed after ",
    "Session stopped. An interim conclusion was saved.",
    "A partial conclusion was saved; unanimous consensus was not reached.",
    "I18N_PASSTHROUGH_PREFIXES",
    "NO UNANIMOUS CONSENSUS.",
):
    if item not in main_js:
        raise SystemExit("AI Collaborator final status or synthesis translation missing: " + item)
if "translated=target+value.slice(source.length)" not in main_js:
    raise SystemExit("Dynamic English prefixes must keep translating the rest of combined status text")
if "return target+value.slice(source.length)" not in main_js:
    raise SystemExit("English synthesis wrappers must preserve the model-generated body")
if "toLocaleString(locale)" not in js:
    raise SystemExit("Token usage numbers must follow the active UI language locale")
if r"(\d+\/\d+) model siap" not in main_js:
    raise SystemExit("Voice status ratio translation regex must match numeric ratios")
if r"(\\d+\\/\\d+)" in main_js:
    raise SystemExit("Voice status ratio translation regex contains doubled escapes")

translation_contract = [
    '["Language / Bahasa","Bahasa","Language"]',
    '["SIFO full feature workspace","Ruang kerja SIFO dengan fitur lengkap","SIFO full-featured workspace"]',
    '["🇮🇩 Bahasa Indonesia","🇮🇩 Bahasa Indonesia","🇮🇩 Indonesian"]',
    '["🇬🇧 English","🇬🇧 Inggris","🇬🇧 English"]',
    '["Monospace fonts","Font monospace","Monospace fonts"]',
    '["System Monospace","Monospace Sistem","System Monospace"]',
]
missing_translation = [item for item in translation_contract if item not in main_js]
if missing_translation:
    raise SystemExit("UI translation coverage missing: " + ", ".join(missing_translation))

if len(font_catalog) < 100:
    raise SystemExit(f"Expected at least 100 font choices, found {len(font_catalog)}")
for item in (
    "--sifo-font-family",
    "--sifo-paragraph-spacing",
    "font-size:var(--font-size,14px)!important",
    ".app-shell p{margin-bottom:calc(var(--sifo-paragraph-spacing,.65)*1em)!important",
    "--sifo-heading-font",
    "--sifo-mono-font",
    "--sifo-font-weight",
    "--sifo-heading-weight",
    "--sifo-line-height",
    "--sifo-letter-spacing",
    ".font-preview",
):
    if item not in font_css:
        raise SystemExit("Font CSS contract missing: " + item)

if 'url("/static/brain_app/frontend/fonts/tts/${file}")' not in font_generator:
    raise SystemExit("Offline font generator does not use the Vite static asset base path")
if 'url("/fonts/tts/' in font_generator:
    raise SystemExit("Offline font generator still points to the incorrect root font path")
if '.app-shell *{font-family:var(--sifo-font-family' not in font_css:
    raise SystemExit("Global shell font rule is missing or does not allow heading/code overrides")
if 'body *{font-family:${prefs.fontFamily' not in main_js:
    raise SystemExit("Legacy workspace font-family base rule is missing")
if 'body :not(svg):not(path){font-family:' in main_js:
    raise SystemExit("Over-specific base font selector would override heading and monospace settings")
if '.app-shell .font-preview>b{font-family:var(--sifo-heading-font' not in font_css:
    raise SystemExit("Heading font preview is overridden by the global font-family rule")
if '.app-shell .tts-font-preview{font-family:var(--sifo-preview-tts-font' not in font_css:
    raise SystemExit("TTS font preview is overridden by the global font-family rule")
if 'doc.getElementById("sifo-neural-skin")?.remove()' not in main_js:
    raise SystemExit("Legacy typography skin is not replaced when preferences change")
if '--sifo-preview-tts-font' not in main_js:
    raise SystemExit("TTS typography preview is not wired to its independent preferences")
media_gallery_contract = [
    "function safeVideoEmbedUrl(raw)",
    "alt.match(/^video:\\s*(.*)$/i)",
    "audio=alt.match(/^audio:\\s*(.*)$/i)",
    "sifo-audio-embed",
    "odysee.com",
    "videos/embed",
    "n=document.createElement('iframe')",
    "n.allowFullscreen=true",
    "function groupStandaloneMedia(container)",
    "sifo-media-gallery",
    "sifo-image-gallery",
    "sifo-video-gallery",
    "sifo-media-card",
]
missing_media_renderer = [item for item in media_gallery_contract if item not in js]
if missing_media_renderer:
    raise SystemExit("Media gallery renderer contract missing: " + ", ".join(missing_media_renderer))
for item in (
    ".sifo-media-gallery{display:grid",
    ".sifo-image-gallery",
    ".sifo-video-gallery",
    ".sifo-video-embed{display:block",
    ".sifo-audio-gallery",
    ".sifo-audio-embed{display:block",
):
    if item not in html:
        raise SystemExit("Media gallery style contract missing: " + item)


compression_monitor_contract = [
    "const routineSkipReasons=new Set([",
    "'compression_not_run'",
    "'below_compression_threshold'",
    "'insufficient_middle_window'",
    "'no_compressible_middle'",
    "if(routineSkipReasons.has(reason)||String(stats.mode||'').toLowerCase()==='not_run'){",
    "setCompressionMonitorVisible(false,false);",
    "else setCompressionMonitorVisible(false,false);",
]
missing_compression_monitor = [
    item for item in compression_monitor_contract
    if item not in html and item not in js
]
if missing_compression_monitor:
    raise SystemExit(
        "Compression monitor visibility contract missing: "
        + ", ".join(missing_compression_monitor)
    )
if "setCompressionRunning()" in js or "evaluating_context_and_vulkan" in js:
    raise SystemExit(
        "Hermes CHECKING must not be triggered unconditionally for every chat request."
    )

print(f"UI static checks passed: {len(ids)} unique IDs, {len(refs)} DOM references, {len(routes)} URL routes, {len(api_paths)} UI API paths; JavaScript syntax OK.")
