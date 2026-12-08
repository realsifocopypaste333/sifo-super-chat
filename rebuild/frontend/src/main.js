import "./style.css";
const API = "/api/next";
const nav = [
  ["chat","Neural Chat","◈"],["collaborator","AI Collaborator","✧"],
  ["models","Model Matrix","⬡"],["providers","Provider Hub","◇"],
  ["knowledge","Knowledge Base","⌘"],["skills","Agent Skills","⌁"],
  ["files","Data Vault","▤"],["voice","Voice Studio","♫"],
  ["system","System Center","▦"],["settings","Settings","⚙"]
];
const state = {page:"chat",sidebar:true,theme:"dark",providers:[],selectedConversation:null,
  messages:[],busy:false,selectedSkill:"",collabId:null,collabTimer:null,collabStatus:null,modelTimer:null,files:[],skills:[],knowledge:[],providerProfiles:[],canManageProviders:false,enable3d:localStorage.getItem("sifo-next-3d")!=="off",sceneDispose:null};
const $ = (s,root=document)=>root.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pretty = v => JSON.stringify(v,null,2);
const modelId = model => model?.id || model?.name || model?.model || "";
function csrf(){const m=document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);return m?decodeURIComponent(m[1]):"";}
async function api(path, options={}) {
  const isFormData=typeof FormData!=="undefined"&&options.body instanceof FormData;
  const headers={...(options.body&&!isFormData?{"Content-Type":"application/json"}:{}),...(csrf()?{"X-CSRFToken":csrf()}:{}),...(options.headers||{})};
  const response=await fetch(API+path,{credentials:"same-origin",...options,headers});
  const type=response.headers.get("content-type")||"";
  if(response.redirected||response.url.includes("/accounts/login/")) throw new Error("Sesi login berakhir. Silakan masuk kembali.");
  if(!type.includes("json")){
    const body=await response.text();
    if(!response.ok) throw new Error("Permintaan gagal (HTTP "+response.status+").");
    throw new Error("Server mengembalikan respons non-JSON; periksa login dan log backend.");
  }
  const data=await response.json();
  if(!response.ok) throw new Error(data?.error||data?.detail||("HTTP "+response.status));
  return data;
}
const post=(path,data)=>api(path,{method:"POST",body:JSON.stringify(data)});
function notify(message,type="ok"){
  const box=$("#toast");if(!box)return;box.textContent=message;box.dataset.type=type;box.classList.add("show");
  clearTimeout(notify.timer);notify.timer=setTimeout(()=>box.classList.remove("show"),3600);
}
function setPage(page){state.page=page;render();loadPage(page);}
function shell(){
 return `<div class="shell ${state.sidebar?"":"collapsed"}" data-theme="${state.theme}">
  <aside class="sidebar"><div class="brand"><div class="brand-mark">S</div><div><b>SIFO</b><small>SUPER CHAT · NEXT</small></div><button class="icon-btn mobile-nav-close" id="close-nav" aria-label="Tutup menu">×</button></div>
   <div class="nav-label">WORKSPACE</div><nav>${nav.map(([id,label,ico])=>`<button class="nav-item ${state.page===id?"active":""}" data-page="${id}"><i>${ico}</i><span>${label}</span></button>`).join("")}</nav>
   <div class="side-foot"><span class="pulse"></span> ISOLATED REBUILD <small>0.1</small></div>
  </aside>
  <main class="main"><header class="topbar"><button class="icon-btn" id="toggle-nav" aria-label="Toggle sidebar">☰</button><div class="crumb">SIFO <span>/</span> ${nav.find(x=>x[0]===state.page)?.[1]}</div><div class="top-actions"><span class="privacy"><i></i> LOCAL-FIRST</span><button class="icon-btn" id="theme-toggle" title="Ganti tema">◐</button><button class="icon-btn" id="logout" title="Keluar">↪</button></div></header>
   <div class="content"><div id="page-content"></div></div>
  </main><div id="toast" class="toast"></div></div>`;
}
function pageHead(kicker,title,sub,action=""){return `<div class="page-head"><div><div class="kicker">${kicker}</div><h1>${title}</h1><p>${sub}</p></div>${action}</div>`;}
function panel(title,body,extra=""){return `<section class="panel"><div class="panel-title"><h2>${title}</h2>${extra}</div>${body}</section>`;}
function errorBox(e){return `<div class="error-box">⚠ ${esc(e?.message||e)}</div>`;}
function render(){ $("#app").innerHTML=shell(); $("#page-content").innerHTML=renderPage(); bind(); }
function renderPage(){
 const page=state.page;
 if(page==="chat") return renderChat();
 if(page==="collaborator") return renderCollaborator();
 if(page==="models") return renderModels();
 if(page==="providers") return renderProviders();
 if(page==="knowledge") return renderKnowledge();
 if(page==="skills") return renderSkills();
 if(page==="files") return renderFiles();
 if(page==="voice") return renderVoice();
 if(page==="system") return renderSystem();
 return renderSettings();
}
function renderChat(){
 const options=state.providers.flatMap(p=>(p.models||[]).map(m=>({id:p.id+"::"+modelId(m),label:p.id+" · "+(m.name||m.id)})));
 return pageHead("PRIVATE AI WORKSPACE","Neural Chat","Percakapan dengan model lokal atau provider API yang dikonfigurasi.")+
 `<section class="chat-workspace"><div class="chat-toolbar"><select id="chat-model">${options.map(o=>`<option value="${esc(o.id)}">${esc(o.label)}</option>`).join("")}</select><select id="chat-skill"><option value="">Tanpa Skill</option>${state.skills.map(s=>`<option value="${esc(s.name)}" ${state.selectedSkill===s.name?"selected":""}>${esc(s.name)}</option>`).join("")}</select><button class="btn ghost" id="new-chat">＋ Percakapan baru</button><select id="history-select"><option value="">Riwayat percakapan</option></select></div>
 <div class="chat-stream" id="chat-stream">${state.messages.length?state.messages.map(m=>`<article class="msg ${m.role}"><div class="msg-avatar">${m.role==="user"?"YOU":"SIFO"}</div><div class="msg-body"><small>${m.role==="user"?"ANDA":"ASSISTANT"}</small><p>${esc(m.content)}</p></div></article>`).join(""):`<div class="welcome"><div class="orb">S</div><div class="kicker">SIFO NEURAL CORE</div><h2>Berpikir lebih jauh.<br><em>Bekerja bersama.</em></h2><p>Mulai percakapan dengan AI lokal maupun online.</p></div>`}</div>
 <form class="composer" id="chat-form"><textarea id="chat-input" rows="2" placeholder="Tulis pesan… (Enter untuk kirim, Shift+Enter untuk baris baru)"></textarea><button class="btn primary" type="submit" ${state.busy?"disabled":""}>${state.busy?"Memproses…":"Kirim ↑"}</button></form></section>
 <div id="chat-error"></div>`;
}
function renderCollaborator(){
 const opts=state.providers.flatMap(p=>(p.models||[]).map(m=>({value:p.id+"::"+modelId(m),label:p.id+" · "+(m.name||m.id)})));
 return pageHead("MULTI-MODEL REASONING","AI Collaborator","Pilih beberapa model. Setiap peserta menyampaikan analisis secara bergiliran.")+
 `<div class="two-col"><section class="panel"><div class="panel-title"><h2>Konfigurasi diskusi</h2><span class="tag">2–8 AI</span></div><form id="collab-form" class="stack"><label>Masalah / topik<textarea name="topic" rows="4" required placeholder="Jelaskan masalah yang perlu dipecahkan…"></textarea></label><label>Peserta AI <span class="muted">Pilih minimal dua model</span></label><div class="model-checks">${opts.map(o=>`<label class="check-row"><input type="checkbox" name="participant" value="${esc(o.value)}"><span>${esc(o.label)}</span></label>`).join("")||"<p class=muted>Provider belum tersedia. Konfigurasikan provider terlebih dahulu.</p>"}</div><label>Jumlah ronde<input name="rounds" type="number" min="1" max="10" value="2"></label><button class="btn primary" type="submit">Mulai kolaborasi ↗</button></form></section>
 <section class="panel"><div class="panel-title"><h2>Ruang diskusi</h2><span id="collab-state" class="tag">${state.collabStatus?.status||"IDLE"}</span></div><div class="control-row"><button class="btn ghost" id="collab-pause" ${!state.collabId?"disabled":""}>Ⅱ Pause</button><button class="btn ghost" id="collab-resume" ${!state.collabId?"disabled":""}>▶ Resume</button><button class="btn danger" id="collab-stop" ${!state.collabId?"disabled":""}>■ Stop</button><button class="btn ghost" id="collab-reset">↺ Reset</button></div><div id="collab-output" class="discussion"><p class="muted">Hasil diskusi akan muncul di sini setelah sesi dimulai.</p></div></section></div>
 <section class="panel session-panel"><div class="panel-title"><h2>Riwayat sesi</h2><button class="btn ghost" id="refresh-collab-sessions">↻ Refresh</button></div><div id="collab-sessions" class="data-list"></div></section>`;
}
function renderModels(){return pageHead("LOCAL MODEL LIFECYCLE","Model Matrix","Kelola model Ollama. Informasi GPU berasal dari /api/ps, bukan tebakan.")+
 `<section class="panel"><div class="panel-title"><h2>Ollama</h2><button class="btn ghost" id="refresh-models">↻ Refresh</button></div><div id="ollama-health" class="status-line">Memeriksa Ollama…</div><form id="pull-form" class="inline-form"><input name="model" placeholder="Contoh: qwen2.5:7b" required><button class="btn primary">Download model</button></form><div id="pull-progress"></div><div id="model-list" class="model-grid"></div><p class="footnote" id="gpu-note"></p></section>`;}
function renderProviders(){
 return pageHead("PROVIDER REGISTRY","Provider Hub","Kelola endpoint AI lokal maupun online. API key dienkripsi di server dan tidak pernah dikirim kembali ke browser.")+
 '<section class="panel"><div class="panel-title"><h2>Provider dan model aktif</h2><button class="btn ghost" id="refresh-providers">↻ Refresh</button></div><div id="provider-list" class="provider-grid">Memuat provider…</div></section>'+
 '<section class="panel" id="provider-admin" hidden><div class="panel-title"><h2>Tambah / ubah provider</h2><span class="tag">ADMIN</span></div><form id="provider-form" class="provider-form">'+
 '<label>Provider ID<input name="provider_id" required maxlength="80" pattern="[A-Za-z0-9][A-Za-z0-9_.-]*" placeholder="contoh: lmstudio-local"></label>'+
 '<label>Nama tampilan<input name="label" required maxlength="100" placeholder="Local LM Studio"></label>'+
 '<label>Protocol<select name="protocol"><option value="ollama">Ollama</option><option value="openai" selected>OpenAI-compatible</option><option value="anthropic">Anthropic</option><option value="gemini">Google Gemini</option><option value="auto">Auto</option></select></label>'+
 '<label>Base URL<input name="base_url" type="url" required maxlength="1000" placeholder="http://127.0.0.1:1234/v1"></label>'+
 '<label>API key<input name="api_key" type="password" autocomplete="new-password" maxlength="10000" placeholder="Kosongkan saat edit untuk mempertahankan key"></label>'+
 '<label>Timeout (detik)<input name="timeout" type="number" min="1" max="3600" value="30" required></label>'+
 '<label class="provider-enabled"><input name="enabled" type="checkbox" checked> Aktifkan provider</label>'+
 '<button class="btn primary" type="submit">Simpan profil terenkripsi</button></form><p class="muted">Hanya administrator yang dapat mengubah profil. Credential disimpan terenkripsi di database baru dengan kunci file mode 0600 pada direktori data privat.</p></section>'+
 '<section class="panel"><div class="panel-title"><h2>Profil tersimpan</h2><span class="tag">SECRET REDACTED</span></div><div id="provider-profile-list" class="data-list"><p class="muted">Memuat profil…</p></div></section>';
}
function renderKnowledge(){return pageHead("PRIVATE MEMORY","Knowledge Base","Simpan catatan dan cari konteks lokal untuk digunakan saat bekerja.")+
 `<div class="two-col"><section class="panel"><h2>Tambah pengetahuan</h2><form id="knowledge-form" class="stack"><label>Judul<input name="title" required maxlength="200"></label><label>Isi<textarea name="content" rows="7" required></textarea></label><label>Tag, pisahkan koma<input name="tags"></label><button class="btn primary">Simpan pengetahuan</button></form></section><section class="panel"><div class="panel-title"><h2>Pengetahuan tersimpan</h2><button class="btn ghost" id="refresh-knowledge">↻</button></div><form id="knowledge-search" class="inline-form"><input name="query" placeholder="Cari kata kunci…"><button class="btn ghost">Cari</button></form><div id="knowledge-list" class="data-list"></div></section></div>`;}
function renderSkills(){return pageHead("PROMPT WORKFLOWS","Agent Skills","Buat dan kelola prompt skill. Skill tahap ini tidak mengeksekusi shell atau kode arbitrer.")+
 `<div class="two-col"><section class="panel"><h2>Buat skill</h2><form id="skill-form" class="stack"><label>Nama<input name="name" required maxlength="80"></label><label>Deskripsi<input name="description" maxlength="500"></label><label>Instruksi prompt<textarea name="prompt" rows="8" required></textarea></label><button class="btn primary">Simpan skill</button></form></section><section class="panel"><div class="panel-title"><h2>Skill tersimpan</h2><button class="btn ghost" id="refresh-skills">↻</button></div><div id="skill-list" class="data-list"></div></section></div>`;}
function renderFiles(){return pageHead("PRIVATE FILE STORAGE","Data Vault","Simpan teks hingga 2 MB atau unggah file biner hingga 20 MB per file.")+
 `<div class="two-col"><div class="stack"><section class="panel"><h2>Buat file teks</h2><form id="file-form" class="stack"><label>Nama file<input name="name" required placeholder="catatan.md"></label><label>Konten<textarea name="content" rows="8" required></textarea></label><button class="btn primary">Simpan teks</button></form></section><section class="panel"><h2>Upload file</h2><form id="file-upload-form" class="stack"><label>Pilih file (maksimal 20 MB)<input name="file" type="file" required></label><button class="btn primary">Unggah file</button></form></section></div><section class="panel"><div class="panel-title"><h2>File vault</h2><button class="btn ghost" id="refresh-files">↻</button></div><div id="file-list" class="data-list"></div></section></div>`;}
function renderVoice(){return pageHead("OFFLINE SPEECH","Voice Studio","Piper TTS dan Faster-Whisper STT dengan model lokal tanpa unduhan otomatis.")+
 `<section class="panel"><div class="panel-title"><h2>Engine suara</h2><button class="btn ghost" id="refresh-voice">↻ Periksa</button></div><div id="voice-status" class="status-line">Memeriksa executable dan model…</div></section>
 <div class="two-col voice-tools"><section class="panel"><h2>Text to Speech · Piper</h2><form id="tts-form" class="stack"><label>Teks untuk dibacakan<textarea name="text" rows="7" maxlength="12000" required placeholder="Tulis teks Bahasa Indonesia atau bahasa lain…"></textarea></label><button class="btn primary">Buat audio WAV</button></form><audio id="tts-audio" controls hidden></audio></section>
 <section class="panel"><h2>Speech to Text · Whisper</h2><form id="stt-form" class="stack"><label>File audio (maksimal 25 MB)<input name="audio" type="file" accept="audio/*" required></label><button class="btn primary">Transkripsikan audio</button></form><div id="stt-result" class="data-row" hidden></div></section></div>
 <div class="callout">Piper dan Faster-Whisper hanya berjalan jika executable/paket dan model lokal sudah dikonfigurasi. Model tidak diunduh otomatis. Status perangkat bukan bukti inferensi berhasil.</div>`;}
function renderSystem(){return pageHead("HOST TELEMETRY","System Center","Informasi host yang dibaca secara aman tanpa menjalankan perintah shell dari browser.")+
 `<section class="panel"><div class="panel-title"><h2>Diagnostik host</h2><button class="btn ghost" id="refresh-system">↻ Refresh</button></div><div id="system-status" class="data-grid">Memeriksa host…</div></section>`;}
function renderSettings(){
 return pageHead("APPLICATION SETTINGS","Settings","Pengaturan antarmuka, performa 3D, dan konfigurasi server.")+
 '<section class="panel stack"><h2>Preferensi tampilan</h2><div class="control-row"><button class="btn ghost" id="theme-dark">Mode gelap</button><button class="btn ghost" id="theme-light">Mode terang</button><button class="btn ghost" id="sidebar-toggle">Tampilkan / sembunyikan sidebar</button></div><label class="scene-toggle"><input type="checkbox" id="scene3d-toggle" '+(state.enable3d?"checked":"")+'><span><b>Lingkungan 3D PlayCanvas Engine</b><small>Matikan untuk mengurangi beban GPU atau menghemat daya.</small></span></label><h2>Konfigurasi backend</h2><p>API prefix: <code>/api/next/</code></p><p>Database baru terpisah dari database lama. Provider API key disimpan pada environment / secret store server. Frontend tidak menerima maupun menampilkan key.</p><p class="muted">Bahasa UI: Indonesia. Aset UI dan PlayCanvas dibundel lokal tanpa CDN atau font eksternal.</p></section>';
}
async function loadProviders(){try{const d=await api("/providers/");state.providers=d.providers||[];return state.providers;}catch(e){state.providers=[];throw e;}}
async function loadPage(page){
 try{
  if(["chat","collaborator","providers"].includes(page)){await loadProviders();if(state.page!==page)return;render();if(page==="providers")loadProviderPanel();if(page==="chat"){await loadSkills();if(state.page!==page)return;render();loadHistory();}if(page==="collaborator")loadCollaboratorSessions();}
  if(page==="models")loadModels();
  if(page==="knowledge")loadKnowledge();
  if(page==="skills")loadSkills();
  if(page==="files")loadFiles();
  if(page==="voice")loadVoice();
  if(page==="system")loadSystem();
 }catch(e){notify(e.message,"error");}
}
async function loadHistory(){
 try{const d=await api("/conversations/");const s=$("#history-select");if(!s)return;s.innerHTML='<option value="">Riwayat percakapan</option>'+d.conversations.map(x=>`<option value="${esc(x.id)}">${esc(x.title)} · ${x.message_count}</option>`).join("");}catch(e){notify(e.message,"error");}
}
async function loadConversation(id){try{const d=await api("/conversations/"+encodeURIComponent(id)+"/");state.selectedConversation=id;state.messages=d.messages||[];render();}catch(e){notify(e.message,"error");}}
async function loadModels(){
 try{const d=await api("/models/");const h=$("#ollama-health");if(h)h.innerHTML=d.ollama?.online?`<span class="pulse"></span> ONLINE · Ollama ${esc(d.ollama.version||"")}`:`<span class="dot red"></span> OFFLINE · ${esc(d.ollama?.error||"Tidak terhubung")}`;
 const list=$("#model-list");if(list)list.innerHTML=(d.models||[]).map(m=>{const run=(d.gpu_residency||[]).find(x=>x.name===(m.name||m.model));return `<article class="model-card"><div class="model-card-top"><b>${esc(m.name||m.model)}</b><span class="tag">${run?"RUNNING":"INSTALLED"}</span></div><p>${esc(m.details?.parameter_size||"")}${m.size?" · "+(m.size/1e9).toFixed(1)+" GB":""}</p><div class="gpu-line">GPU VRAM: ${run?esc(run.gpu_percent??"unknown")+"%":"not resident"} ${run?.full_gpu?"· full VRAM":""}</div><div class="control-row"><button class="btn ghost small" data-model-show="${esc(m.name||m.model)}">Detail</button><button class="btn danger small" data-model-delete="${esc(m.name||m.model)}">Hapus</button></div></article>`}).join("")||'<p class="muted">Belum ada model terpasang atau Ollama offline.</p>';
 const p=$("#pull-progress");if(p&&d.pull)p.innerHTML=`<div class="progress-box"><b>${esc(d.pull.status)}</b> · ${esc(d.pull.model||"")} ${d.pull.total?"· "+Math.round(d.pull.completed*100/d.pull.total)+"%":""} ${d.pull.error?"· "+esc(d.pull.error):""}</div>`;
 const note=$("#gpu-note");if(note){const vk=d.vulkan||{};const names=(vk.devices||[]).map(x=>x.deviceName+(x.driverName?" · "+x.driverName:"")).join("; ");note.textContent=(d.gpu_note||"")+" Vulkan loader: "+(vk.available?"device terdeteksi":"tidak terverifikasi")+(vk.source?" · "+vk.source:"")+(vk.captured_at?" · snapshot "+new Date(vk.captured_at*1000).toLocaleString():"")+(names?" · "+names:"");}
 if(d.pull?.running){if(!state.modelTimer)state.modelTimer=setInterval(()=>{if(state.page==="models")loadModels();},1800);}else if(state.modelTimer){clearInterval(state.modelTimer);state.modelTimer=null;}
 }catch(e){notify(e.message,"error");}
}
async function loadProviderPanel(){
 try{
  const data=await api("/provider-profiles/");
  state.providerProfiles=data.profiles||[];state.canManageProviders=Boolean(data.can_manage);
  const root=$("#provider-list");
  if(root)root.innerHTML=state.providers.map(p=>'<article class="provider-card"><div class="model-card-top"><b>'+esc(p.id)+'</b><span class="tag '+(p.available?"":"bad")+'">'+(p.available?"AVAILABLE":"OFFLINE")+'</span></div><p>'+(p.available?(p.models||[]).length+" model ditemukan":esc(p.error||"Tidak tersedia"))+'</p><div class="chips">'+(p.models||[]).slice(0,12).map(m=>'<span>'+esc(m.name||m.id)+'</span>').join("")+'</div></article>').join("")||'<p class="muted">Tidak ada provider dikonfigurasi.</p>';
  const admin=$("#provider-admin");if(admin)admin.hidden=!state.canManageProviders;
  const list=$("#provider-profile-list");
  if(list)list.innerHTML=state.providerProfiles.map(p=>'<article class="data-row provider-profile"><div><b>'+esc(p.label)+'</b><p>'+esc(p.provider_id)+' · '+esc(p.protocol)+' · '+esc(p.base_url)+'</p><small>'+(p.enabled?"Enabled":"Disabled")+' · API key: '+(p.has_api_key?"tersimpan":"tidak ada")+' · timeout '+esc(p.timeout)+'s</small></div>'+(state.canManageProviders?'<div class="actions"><button class="btn ghost small" data-provider-edit="'+esc(p.provider_id)+'">Edit</button><button class="btn ghost small" data-provider-test="'+esc(p.provider_id)+'">Test</button><button class="btn danger small" data-provider-delete="'+esc(p.provider_id)+'">Hapus</button></div>':"")+'</article>').join("")||'<p class="muted">Belum ada profil provider tersimpan. Provider environment tetap dapat digunakan.</p>';
 }catch(e){notify(e.message,"error");}
}

async function loadKnowledge(){try{const d=await api("/knowledge/");state.knowledge=d.items||[];drawKnowledge(state.knowledge);}catch(e){notify(e.message,"error");}}
function drawKnowledge(items){const el=$("#knowledge-list");if(!el)return;el.innerHTML=items.map(x=>`<article class="data-row"><div><b>${esc(x.title)}</b><p>${esc(x.excerpt)}</p><small>${esc((x.tags||[]).join(", "))}</small></div><button class="btn danger small" data-knowledge-delete="${esc(x.id)}">Hapus</button></article>`).join("")||'<p class="muted">Belum ada pengetahuan tersimpan.</p>';}
async function loadSkills(){try{const d=await api("/skills/");state.skills=d.skills||[];const el=$("#skill-list");if(el)el.innerHTML=state.skills.map(s=>`<article class="data-row"><div><b>${esc(s.name)}</b><p>${esc(s.description)}</p><small>${esc(s.prompt.slice(0,180))}</small></div><button class="btn danger small" data-skill-delete="${esc(s.name)}">Hapus</button></article>`).join("")||'<p class="muted">Belum ada skill.</p>';}catch(e){notify(e.message,"error");}}
async function loadFiles(){try{const d=await api("/files/");state.files=d.files||[];const el=$("#file-list");if(el)el.innerHTML=state.files.map(f=>`<article class="data-row"><div><b>${esc(f.name)}</b><p>${(f.size/1024).toFixed(1)} KB · ${esc(f.content_type||"file")}</p></div><div class="control-row">${f.is_text?`<button class="btn ghost small" data-file-read="${esc(f.name)}">Buka</button>`:""}<button class="btn ghost small" data-file-download="${esc(f.name)}">Download</button><button class="btn danger small" data-file-delete="${esc(f.name)}">Hapus</button></div></article>`).join("")||'<p class="muted">Vault masih kosong.</p>';}catch(e){notify(e.message,"error");}}
async function loadVoice(){try{const d=await api("/voice/");const el=$("#voice-status");if(el)el.innerHTML=[["Piper TTS",d.tts],["Faster-Whisper STT",d.stt]].map(([n,v])=>`<div class="data-row"><div><b>${n}</b><p>${esc(v.executable||v.engine||"Engine belum ditemukan")}</p><small>Path model tersedia: ${v.model_exists?"Ya":"Tidak"} ${v.device?"· "+esc(v.device):""}</small></div><span class="tag ${v.available?"":"bad"}">${v.available?"READY":"NOT READY"}</span></div>`).join("")+`<p class="muted">${esc(d.note)}</p>`;}catch(e){notify(e.message,"error");}}
async function loadSystem(){try{const d=await api("/system/");const el=$("#system-status");if(!el)return;el.innerHTML=[["Platform",d.platform],["Python",d.python],["CPU cores",d.cpu_count],["Memory",d.memory?((d.memory.available/1e9).toFixed(1)+" / "+(d.memory.total/1e9).toFixed(1)+" GB available / total"):"unknown"],["Disk free",(d.disk.free/1e9).toFixed(1)+" GB"],["Data directory",d.data_dir],...Object.entries(d.tools||{}).map(([k,v])=>[k,v||"not installed"])].map(([k,v])=>`<article class="metric"><small>${esc(k)}</small><b>${esc(v)}</b></article>`).join("");}catch(e){notify(e.message,"error");}}
async function sendChat(form){
 const input=$("#chat-input"),message=input.value.trim(),model=$("#chat-model")?.value;if(!message||!model)return notify("Pilih model dan isi pesan.","error");
 state.busy=true;state.messages.push({role:"user",content:message});render();const stream=$("#chat-stream");if(stream)stream.scrollTop=stream.scrollHeight;
 try{const d=await post("/chat/",{message,provider_model:model,conversation_id:state.selectedConversation,skill_name:state.selectedSkill||""});state.selectedConversation=d.conversation_id;state.messages.push({role:"assistant",content:d.response});}
 catch(e){state.messages.push({role:"assistant",content:"Permintaan gagal: "+e.message});}
 finally{state.busy=false;render();loadHistory();}
}
async function loadCollaboratorSessions(){
 try{
  const d=await api("/collaborator/sessions/");const el=$("#collab-sessions");if(!el)return;
  el.innerHTML=(d.sessions||[]).map(s=>`<article class="data-row"><div><b>${esc(s.topic)}</b><p>${esc(s.status)} · ${s.rounds} ronde · ${s.consensus?"unanimous":"no consensus"}</p><small>${esc(s.updated_at)}</small></div><div class="control-row"><button class="btn ghost small" data-collab-open="${esc(s.id)}">Buka</button>${s.status==="interrupted"?`<button class="btn primary small" data-collab-resume="${esc(s.id)}">Lanjutkan</button>`:""}</div></article>`).join("")||'<p class="muted">Belum ada sesi kolaborasi.</p>';
 }catch(e){notify(e.message,"error");}
}
async function pollCollaborator(){if(!state.collabId)return;try{const d=await api("/collaborator/"+state.collabId+"/");state.collabStatus=d;const badge=$("#collab-state"),out=$("#collab-output");if(badge)badge.textContent=d.status+(d.consensus?" · UNANIMOUS":" · NO CONSENSUS");if(out)out.innerHTML=(d.transcript||[]).map(x=>`<article class="discussion-entry"><div><b>${esc(x.provider)} · ${esc(x.model)}</b><small>RONDE ${x.round} · ${esc(x.status)}</small></div><p>${esc(x.content||x.error||"Tidak ada respons")}</p></article>`).join("")+(d.synthesis?`<h3>Rangkuman hasil</h3><pre>${esc(d.synthesis)}</pre>`:"")+(d.error?errorBox(d.error):"")+(d.synthesis_mode?`<p class="muted">Synthesis: ${esc(d.synthesis_mode)} · Consensus: ${d.consensus?"yes":"no"}</p>`:"");if(["completed","failed","stopped","interrupted"].includes(d.status)){clearInterval(state.collabTimer);state.collabTimer=null;loadCollaboratorSessions();}}catch(e){notify(e.message,"error");clearInterval(state.collabTimer);}}
function bind(){
 $("#toggle-nav")?.addEventListener("click",()=>{state.sidebar=!state.sidebar;$(".shell").classList.toggle("collapsed",!state.sidebar);});
 $("#theme-toggle")?.addEventListener("click",()=>{state.theme=state.theme==="dark"?"light":"dark";render();});
 $("#provider-form")?.addEventListener("submit",async event=>{
  event.preventDefault();const form=event.currentTarget;const values=Object.fromEntries(new FormData(form).entries());
  values.timeout=Number(values.timeout);values.enabled=form.elements.enabled.checked;
  try{await post("/provider-profiles/save/",values);form.reset();form.elements.provider_id.readOnly=false;form.elements.timeout.value="30";form.elements.enabled.checked=true;form.elements.api_key.placeholder="Kosongkan saat edit untuk mempertahankan key";form.querySelector("button[type=submit]").textContent="Simpan profil terenkripsi";await loadProviders();await loadProviderPanel();notify("Profil provider tersimpan terenkripsi.");}
  catch(error){notify(error.message,"error");}
 });

 $("#logout")?.addEventListener("click",async()=>{
  try{
   const response=await fetch("/accounts/logout/",{method:"POST",credentials:"same-origin",headers:{"X-CSRFToken":csrf(),"Accept":"text/html"}});
   if(!response.ok)throw new Error("Logout gagal (HTTP "+response.status+").");
   window.location.assign("/accounts/login/");
  }catch(error){notify(error.message,"error");}
 });
 $("#sidebar-toggle")?.addEventListener("click",()=>{$(".shell").classList.toggle("collapsed");});
 $("#theme-dark")?.addEventListener("click",()=>{state.theme="dark";render();});
 $("#theme-light")?.addEventListener("click",()=>{state.theme="light";render();});
 document.querySelectorAll("[data-page]").forEach(b=>b.addEventListener("click",()=>setPage(b.dataset.page)));
 $("#chat-form")?.addEventListener("submit",e=>{e.preventDefault();sendChat(e.currentTarget);});
 $("#new-chat")?.addEventListener("click",()=>{state.selectedConversation=null;state.messages=[];render();});
 $("#history-select")?.addEventListener("change",e=>{if(e.target.value)loadConversation(e.target.value);});
 $("#chat-skill")?.addEventListener("change",e=>{state.selectedSkill=e.target.value;});
 $("#collab-form")?.addEventListener("submit",async e=>{e.preventDefault();const fd=new FormData(e.currentTarget);const participants=fd.getAll("participant").map(v=>{const [provider,...model]=v.split("::");return {provider,model:model.join("::")};});try{const d=await post("/collaborator/",{topic:fd.get("topic"),participants,rounds:Number(fd.get("rounds"))});state.collabId=d.session_id;notify("Sesi kolaborasi dimulai.");clearInterval(state.collabTimer);state.collabTimer=setInterval(pollCollaborator,1200);pollCollaborator();render();}catch(err){notify(err.message,"error");}});
 for(const [id,action] of [["collab-pause","pause"],["collab-resume","resume"],["collab-stop","stop"]])$("#"+id)?.addEventListener("click",async()=>{if(!state.collabId)return;try{await post("/collaborator/"+state.collabId+"/"+action+"/",{});pollCollaborator();}catch(e){notify(e.message,"error");}});
 $("#collab-reset")?.addEventListener("click",async()=>{
  if(state.collabId){
   try{
    const current=await api("/collaborator/"+state.collabId+"/");
    if(["queued","running","paused","interrupted"].includes(current.status))await post("/collaborator/"+state.collabId+"/stop/",{});
   }catch(error){notify(error.message,"error");return;}
  }
  clearInterval(state.collabTimer);state.collabTimer=null;state.collabId=null;state.collabStatus=null;
  render();loadCollaboratorSessions();notify("Panel diskusi direset. Riwayat sesi tetap tersimpan.");
 });
 $("#refresh-collab-sessions")?.addEventListener("click",loadCollaboratorSessions);
 $("#pull-form")?.addEventListener("submit",async e=>{e.preventDefault();const model=new FormData(e.currentTarget).get("model");try{await post("/models/pull/",{model});notify("Download dimulai.");loadModels();}catch(err){notify(err.message,"error");}});
 $("#refresh-models")?.addEventListener("click",loadModels);
 $("#refresh-providers")?.addEventListener("click",async()=>{try{await loadProviders();loadProviderPanel();}catch(e){notify(e.message,"error");}});
 $("#refresh-knowledge")?.addEventListener("click",loadKnowledge);
 $("#refresh-skills")?.addEventListener("click",loadSkills);
 $("#refresh-files")?.addEventListener("click",loadFiles);
 $("#refresh-voice")?.addEventListener("click",loadVoice);
 $("#tts-form")?.addEventListener("submit",async e=>{e.preventDefault();const textValue=new FormData(e.currentTarget).get("text");try{const d=await post("/voice/tts/",{text:textValue});const audio=$("#tts-audio");audio.src=d.url;audio.hidden=false;audio.load();notify("Audio WAV berhasil dibuat.");}catch(err){notify(err.message,"error");}});
 $("#stt-form")?.addEventListener("submit",async e=>{e.preventDefault();const form=new FormData(e.currentTarget);const file=form.get("audio");if(!file||!file.size)return notify("Pilih file audio.","error");const payload=new FormData();payload.append("audio",file);try{const d=await api("/voice/stt/",{method:"POST",body:payload});const out=$("#stt-result");out.hidden=false;out.innerHTML=`<div><b>Hasil transkripsi</b><p>${esc(d.text||"(Tidak ada ucapan terdeteksi)")}</p><small>Bahasa: ${esc(d.language||"unknown")}</small></div><button class="btn ghost small" id="copy-transcript">Salin</button>`;$("#copy-transcript")?.addEventListener("click",()=>navigator.clipboard?.writeText(d.text||""));}catch(err){notify(err.message,"error");}});

 $("#refresh-system")?.addEventListener("click",loadSystem);
 $("#knowledge-form")?.addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{await post("/knowledge/add/",{title:f.get("title"),content:f.get("content"),tags:String(f.get("tags")||"").split(",").map(x=>x.trim()).filter(Boolean)});e.currentTarget.reset();loadKnowledge();notify("Pengetahuan disimpan.");}catch(err){notify(err.message,"error");}});
 $("#knowledge-search")?.addEventListener("submit",async e=>{e.preventDefault();try{const d=await post("/knowledge/search/",{query:new FormData(e.currentTarget).get("query")});drawKnowledge(d.results);}catch(err){notify(err.message,"error");}});
 $("#skill-form")?.addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{await post("/skills/save/",{name:f.get("name"),description:f.get("description"),prompt:f.get("prompt")});e.currentTarget.reset();loadSkills();notify("Skill disimpan.");}catch(err){notify(err.message,"error");}});
 $("#file-form")?.addEventListener("submit",async e=>{e.preventDefault();const f=new FormData(e.currentTarget);try{await post("/files/write/",{name:f.get("name"),content:f.get("content")});e.currentTarget.reset();loadFiles();notify("File disimpan.");}catch(err){notify(err.message,"error");}});
 $("#file-upload-form")?.addEventListener("submit",async e=>{e.preventDefault();const file=new FormData(e.currentTarget).get("file");if(!file||!file.size)return notify("Pilih file.","error");const payload=new FormData();payload.append("file",file);try{await api("/files/upload/",{method:"POST",body:payload});e.currentTarget.reset();loadFiles();notify("File berhasil diunggah.");}catch(err){notify(err.message,"error");}});
}
function bindDelegated(){
 document.addEventListener("change",event=>{if(event.target?.id==="scene3d-toggle")setScene3d(event.target.checked);});
 document.addEventListener("click",async event=>{
  const button=event.target.closest?.("button");
  if(!button)return;
  try{
   if(button.dataset.providerEdit!==undefined){
    const profile=state.providerProfiles.find(item=>item.provider_id===button.dataset.providerEdit);
    const form=$("#provider-form");
    if(!profile||!form)return;
    form.elements.provider_id.value=profile.provider_id;
    form.elements.provider_id.readOnly=true;
    form.elements.label.value=profile.label;
    form.elements.protocol.value=profile.protocol;
    form.elements.base_url.value=profile.base_url;
    form.elements.api_key.value="";
    form.elements.api_key.placeholder=profile.has_api_key?"Key tersimpan — kosongkan untuk mempertahankan":"Masukkan API key (opsional)";
    form.elements.timeout.value=profile.timeout;
    form.elements.enabled.checked=profile.enabled;
    form.querySelector("button[type=submit]").textContent="Perbarui profil terenkripsi";
    form.scrollIntoView({behavior:"smooth",block:"center"});return;
   }
   if(button.dataset.providerTest!==undefined){
    const id=button.dataset.providerTest;const result=await post("/provider-profiles/"+encodeURIComponent(id)+"/test/",{});
    alert(id+": "+result.model_count+" model ditemukan\\n"+(result.models||[]).map(m=>m.name||m.id).join("\\n"));return;
   }
   if(button.dataset.providerDelete!==undefined){
    const id=button.dataset.providerDelete;if(!confirm("Hapus profil provider "+id+"?"))return;
    await post("/provider-profiles/"+encodeURIComponent(id)+"/delete/",{});await loadProviders();await loadProviderPanel();notify("Profil provider dihapus.");return;
   }
   if(button.dataset.modelDelete!==undefined){
    const model=button.dataset.modelDelete;
    if(!confirm("Hapus model "+model+" dari Ollama?"))return;
    await post("/models/delete/",{model});loadModels();notify("Model dihapus.");return;
   }
   if(button.dataset.modelShow!==undefined){
    const data=await post("/models/show/",{model:button.dataset.modelShow});alert(pretty(data));return;
   }
   if(button.dataset.knowledgeDelete!==undefined){
    await post("/knowledge/"+button.dataset.knowledgeDelete+"/delete/",{});loadKnowledge();return;
   }
   if(button.dataset.skillDelete!==undefined){
    await post("/skills/delete/",{name:button.dataset.skillDelete});loadSkills();return;
   }
   if(button.dataset.fileDelete!==undefined){
    await post("/files/delete/",{name:button.dataset.fileDelete});loadFiles();return;
   }
   if(button.dataset.fileRead!==undefined){
    const data=await post("/files/read/",{name:button.dataset.fileRead});alert(data.content);return;
   }
   if(button.dataset.fileDownload!==undefined){
    const link=document.createElement("a");link.href=API+"/files/download/"+encodeURIComponent(button.dataset.fileDownload)+"/";link.download=button.dataset.fileDownload;document.body.appendChild(link);link.click();link.remove();return;
   }
   if(button.dataset.collabOpen!==undefined){
    state.collabId=button.dataset.collabOpen;render();pollCollaborator();return;
   }
   if(button.dataset.collabResume!==undefined){
    state.collabId=button.dataset.collabResume;
    await post("/collaborator/"+state.collabId+"/resume/",{});
    render();clearInterval(state.collabTimer);
    state.collabTimer=setInterval(pollCollaborator,1200);pollCollaborator();return;
   }
  }catch(error){notify(error.message,"error");}
 });
}
async function setScene3d(enabled){
 state.enable3d=Boolean(enabled);
 localStorage.setItem("sifo-next-3d",state.enable3d?"on":"off");
 if(!state.enable3d){state.sceneDispose?.();state.sceneDispose=null;const canvas=$("#sifo-playcanvas-bg");if(canvas)canvas.hidden=true;return;}
 try{
  const module=await import("./scene3d.js");
  const dispose=await module.initScene();
  if(!state.enable3d){dispose?.();return;}
  state.sceneDispose=dispose;
 }catch(error){
  console.warn("[SIFO 3D] PlayCanvas scene unavailable:",error);
  notify("Scene 3D tidak tersedia; workspace tetap berfungsi.","error");
 }
}
function start(){bindDelegated();render();setScene3d(state.enable3d);loadPage("chat");}
document.addEventListener("DOMContentLoaded",start);
