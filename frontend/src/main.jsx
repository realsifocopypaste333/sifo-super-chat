import React,{useEffect,useMemo,useRef,useState} from "react";
import{createRoot}from"react-dom/client";
import*as THREE from"three";
import"./style.css";

const NAV=[
 ["chat","Neural Chat","◈"],["collaborator","AI Collaborator","✧"],["overview","Command Center","▦"],["models","Model Matrix","⬡"],["custom","Custom AI API","◇"],["knowledge","Knowledge Graph","⌘"],["skills","Agent Skills","⌁"],["voice","Voice Studio","♫"],["files","Data Vault","▤"],["terminal","System Terminal","$"],["settings","Preferences","⚙"]
];

const hslHex=(h,s,l)=>{
  s/=100;l/=100;
  const k=n=>(n+h/30)%12;
  const a=s*Math.min(l,1-l);
  const f=n=>Math.round(255*(l-a*Math.max(-1,Math.min(k(n)-3,Math.min(9-k(n),1)))));
  return "#"+[f(0),f(8),f(4)].map(v=>v.toString(16).padStart(2,"0")).join("");
};
const CYBERPUNK_NAMES=["Neon Tokyo","Night City","Chrome Pulse","Synthwave","Quantum Pink","Toxic Circuit","Laser Rain","Holo District","Plasma Drive","Digital Dawn","Arcade Afterdark","Cyber Sakura","Electric Abyss","Ghost Protocol","Violet Grid","Neon Ronin"];
const COLOR_PALETTE=Array.from({length:160},(_,i)=>{
  const family=Math.floor(i/8),variant=i%8;
  const hue=(family*18+(variant%4)*3.5)%360;
  const accent=hslHex(hue,[94,100,88,96][variant%4],[52,58,48,64][Math.floor(variant/2)]);
  const secondary=hslHex((hue+[148,172,205,132][variant%4])%360,[96,100,90,98][(variant+1)%4],[60,54,66,58][Math.floor(variant/2)]);
  return {id:i+1,label:CYBERPUNK_NAMES[family%CYBERPUNK_NAMES.length]+" "+String(i+1).padStart(3,"0"),accent,secondary};
});

const THEME_BASES=[
  {name:"Cyberpunk Neon",mode:"dark",bg:"#080b16",surface:"#0c1323",surface2:"#101b2f",surface3:"#1b3150",text:"#eafaff",muted:"#8ba5bd",line:"#00e5ff",accent:"#00e5ff",secondary:"#ff2bd6"},
  {name:"Dracula",mode:"dark",bg:"#282a36",surface:"#343746",surface2:"#3d4052",surface3:"#44475a",text:"#f8f8f2",muted:"#a6accd",line:"#6272a4",accent:"#bd93f9",secondary:"#ff79c6"},
  {name:"Nord",mode:"dark",bg:"#2e3440",surface:"#3b4252",surface2:"#434c5e",surface3:"#4c566a",text:"#eceff4",muted:"#aeb9ca",line:"#5e81ac",accent:"#88c0d0",secondary:"#81a1c1"},
  {name:"Catppuccin Mocha",mode:"dark",bg:"#1e1e2e",surface:"#242438",surface2:"#313244",surface3:"#45475a",text:"#cdd6f4",muted:"#a6adc8",line:"#585b70",accent:"#cba6f7",secondary:"#f5c2e7"},
  {name:"Catppuccin Latte",mode:"light",bg:"#eff1f5",surface:"#e6e9ef",surface2:"#dce0e8",surface3:"#ccd0da",text:"#4c4f69",muted:"#6c6f85",line:"#9ca0b0",accent:"#8839ef",secondary:"#ea76cb"},
  {name:"Gruvbox Dark",mode:"dark",bg:"#282828",surface:"#32302f",surface2:"#3c3836",surface3:"#504945",text:"#ebdbb2",muted:"#bdae93",line:"#665c54",accent:"#fabd2f",secondary:"#fe8019"},
  {name:"Gruvbox Light",mode:"light",bg:"#fbf1c7",surface:"#f2e5bc",surface2:"#ebdbb2",surface3:"#d5c4a1",text:"#3c3836",muted:"#7c6f64",line:"#bdae93",accent:"#d79921",secondary:"#af3a03"},
  {name:"Tokyo Night",mode:"dark",bg:"#1a1b26",surface:"#202231",surface2:"#24283b",surface3:"#414868",text:"#c0caf5",muted:"#9aa5ce",line:"#565f89",accent:"#7aa2f7",secondary:"#bb9af7"},
  {name:"Solarized Dark",mode:"dark",bg:"#002b36",surface:"#073642",surface2:"#0b3b46",surface3:"#164b56",text:"#fdf6e3",muted:"#93a1a1",line:"#586e75",accent:"#268bd2",secondary:"#2aa198"},
  {name:"Solarized Light",mode:"light",bg:"#fdf6e3",surface:"#eee8d5",surface2:"#e5dfcc",surface3:"#d6cfba",text:"#586e75",muted:"#839496",line:"#93a1a1",accent:"#268bd2",secondary:"#2aa198"},
  {name:"One Dark Pro",mode:"dark",bg:"#282c34",surface:"#303640",surface2:"#353b45",surface3:"#3e4451",text:"#abb2bf",muted:"#828997",line:"#5c6370",accent:"#61afef",secondary:"#c678dd"},
  {name:"Rosé Pine",mode:"dark",bg:"#191724",surface:"#1f1d2e",surface2:"#26233a",surface3:"#403d52",text:"#e0def4",muted:"#908caa",line:"#6e6a86",accent:"#c4a7e7",secondary:"#ebbcba"},
  {name:"Rosé Pine Dawn",mode:"light",bg:"#faf4ed",surface:"#fffaf3",surface2:"#f2e9e1",surface3:"#dfdad9",text:"#575279",muted:"#797593",line:"#cecacd",accent:"#907aa9",secondary:"#d7827e"},
  {name:"Everforest",mode:"dark",bg:"#2d353b",surface:"#343f44",surface2:"#3d484d",surface3:"#475258",text:"#d3c6aa",muted:"#9da9a0",line:"#7fbbb3",accent:"#a7c080",secondary:"#83c092"},
  {name:"Kanagawa",mode:"dark",bg:"#1f1f28",surface:"#2a2a37",surface2:"#363646",surface3:"#54546d",text:"#dcd7ba",muted:"#a6a69c",line:"#727169",accent:"#7e9cd8",secondary:"#957fb8"},
  {name:"Monokai Pro",mode:"dark",bg:"#2d2a2e",surface:"#37343a",surface2:"#403d43",surface3:"#57545a",text:"#fcfcfa",muted:"#a9a6a0",line:"#727072",accent:"#ffd866",secondary:"#ff6188"},
  {name:"Ayu Mirage",mode:"dark",bg:"#1f2430",surface:"#242936",surface2:"#2b3240",surface3:"#3b4252",text:"#cbccc6",muted:"#707a8c",line:"#5c6773",accent:"#ffcc66",secondary:"#d4bfff"},
  {name:"Ayu Light",mode:"light",bg:"#fafafa",surface:"#ffffff",surface2:"#f0f0f0",surface3:"#d9d9d9",text:"#5c6166",muted:"#828c99",line:"#abb0b6",accent:"#f2ae49",secondary:"#55b4d4"},
  {name:"Night Owl",mode:"dark",bg:"#011627",surface:"#082238",surface2:"#0b2942",surface3:"#1d3b53",text:"#d6deeb",muted:"#7e9bb5",line:"#5f7e97",accent:"#82aaff",secondary:"#c792ea"},
  {name:"SynthWave 84",mode:"dark",bg:"#262335",surface:"#2f2b43",surface2:"#393451",surface3:"#50466b",text:"#f8f8f2",muted:"#b6a8c9",line:"#6e5f91",accent:"#ff7edb",secondary:"#36f9f6"},
  {name:"Horizon",mode:"dark",bg:"#1c1e26",surface:"#232530",surface2:"#2b2d3a",surface3:"#414458",text:"#e7e8eb",muted:"#a0a3b1",line:"#6c6f93",accent:"#e95678",secondary:"#fab795"},
  {name:"Material Palenight",mode:"dark",bg:"#292d3e",surface:"#303448",surface2:"#343a50",surface3:"#444a6a",text:"#a6accd",muted:"#8f93b8",line:"#676e95",accent:"#c792ea",secondary:"#89ddff"},
  {name:"GitHub Dark",mode:"dark",bg:"#0d1117",surface:"#161b22",surface2:"#21262d",surface3:"#30363d",text:"#e6edf3",muted:"#8b949e",line:"#484f58",accent:"#58a6ff",secondary:"#bc8cff"},
  {name:"GitHub Light",mode:"light",bg:"#ffffff",surface:"#f6f8fa",surface2:"#eaeef2",surface3:"#d0d7de",text:"#1f2328",muted:"#656d76",line:"#afb8c1",accent:"#0969da",secondary:"#8250df"},
  {name:"Iceberg",mode:"dark",bg:"#161821",surface:"#1e2132",surface2:"#252a3a",surface3:"#3e445e",text:"#c6c8d1",muted:"#8b8e9c",line:"#59607a",accent:"#84a0c6",secondary:"#a093c7"},
  {name:"Zenburn",mode:"dark",bg:"#3f3f3f",surface:"#494949",surface2:"#4f4f4f",surface3:"#5f5f5f",text:"#dcdccc",muted:"#b8b8a8",line:"#7f9f7f",accent:"#8cd0d3",secondary:"#cc9393"}
];
const THEME_VARIANTS=["Classic","Soft","Deep","Contrast","Neon","Dim"];
const THEME_PRESETS=THEME_BASES.flatMap((base,index)=>THEME_VARIANTS.map((variant,v)=>{
  const accentHue=(index*47+v*13)%360;
  const accent=v===0?base.accent:hslHex(accentHue,[72,58,88,96,100,48][v],[58,62,48,66,60,52][v]);
  const secondary=v===0?base.secondary:hslHex((accentHue+145+v*9)%360,88,[66,72,52,70,62,48][v]);
  const mix=(hex,amount)=>{const n=parseInt(hex.slice(1),16),r=n>>16,g=n>>8&255,b=n&255;const target=base.mode==="light"?255:0;const f=x=>Math.round(x+(target-x)*amount).toString(16).padStart(2,"0");return "#"+f(r)+f(g)+f(b)};
  const bg=v===2?mix(base.bg,base.mode==="light"?.08:.12):v===5?mix(base.bg,base.mode==="light"?.025:.035):base.bg;
  return {id:"theme-"+index+"-"+v,name:base.name+" "+variant,mode:base.mode,bg,surface:base.surface,surface2:base.surface2,surface3:base.surface3,text:base.text,muted:base.muted,line:base.line,accent,secondary};
}));
const THEME_BY_ID=Object.fromEntries(THEME_PRESETS.map(t=>[t.id,t]));
const UI_STYLE_OPTIONS=[
 {id:"minimal",label:"Minimal / Clean",desc:"Bersih dan sederhana"},
 {id:"editorial",label:"Editorial / Magazine",desc:"Tipografi editorial dan ruang lega"},
 {id:"material",label:"Material Design",desc:"Komponen berlapis dan elevasi"},
 {id:"glass",label:"Glassmorphism",desc:"Panel kaca transparan"},
 {id:"soft",label:"Soft UI",desc:"Lembut dengan sudut membulat"},
 {id:"brutalist",label:"Neo Brutalist",desc:"Tegas, kontras, geometris"},
 {id:"terminal",label:"Terminal / Console",desc:"Monospace untuk developer"},
 {id:"corporate",label:"Corporate / SaaS",desc:"Profesional dan rapi"},
 {id:"paper",label:"Paper / Notebook",desc:"Hangat seperti halaman buku"},
 {id:"neumorphic",label:"Neumorphic",desc:"Kedalaman bayangan lembut"},
 {id:"flat",label:"Flat Design",desc:"Warna solid tanpa efek berlebih"},
 {id:"aurora",label:"Aurora Gradient",desc:"Gradasi atmosferik"},
 {id:"retro",label:"Retro Pixel",desc:"Nuansa arcade dan pixel"},
 {id:"high-contrast",label:"High Contrast",desc:"Kontras tinggi dan mudah dibaca"},
 {id:"cyberpunk",label:"Cyberpunk / Scanline",desc:"Neon, glow, dan grid futuristik"}
];
const readThemePrefs=()=>{
 try{
  const saved=JSON.parse(localStorage.getItem("sifo-neural-prefs")||"{}");
  const theme=THEME_BY_ID[saved.theme]||THEME_BY_ID["theme-0-0"];
  return {...theme,uiStyle:saved.uiStyle||"minimal",accent:saved.accent||theme.accent,secondary:saved.secondary||theme.secondary};
 }catch{return {...THEME_BY_ID["theme-0-0"],uiStyle:"minimal"}}
};

const API="/api/";
async function request(path,options={}){
 const csrf=document.cookie.split("; ").find(v=>v.startsWith("csrftoken="))?.split("=").slice(1).join("=")||"";
 const headers={...(options.body?{"Content-Type":"application/json"}:{}),...(csrf?{"X-CSRFToken":decodeURIComponent(csrf)}:{}),...(options.headers||{})};
 const response=await fetch(API+path,{credentials:"same-origin",...options,headers});
 const type=response.headers.get("content-type")||"";
 const data=type.includes("json")?await response.json():await response.text();
 if(!response.ok){if(response.status===401)throw new Error("LOGIN_REQUIRED");throw new Error(data?.error||data?.detail||"Request gagal ("+response.status+")");}
 return data;
}
function Scene3D(){
 const mount=useRef(null);
 useEffect(()=>{
  const host=mount.current;if(!host)return;
  let renderer,raf,observer;
  const scene=new THREE.Scene();
  const camera=new THREE.PerspectiveCamera(48,1,.1,160);camera.position.set(0,2.5,16);
  try{renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:"low-power"});}catch{return;}
  renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.5));renderer.setClearColor(0x000000,0);
  host.appendChild(renderer.domElement);
  const group=new THREE.Group();scene.add(group);
  const count=950,positions=new Float32Array(count*3);
  for(let i=0;i<count;i++){positions[i*3]=(Math.random()-.5)*42;positions[i*3+1]=(Math.random()-.5)*25;positions[i*3+2]=(Math.random()-.5)*32;}
  const geometry=new THREE.BufferGeometry();geometry.setAttribute("position",new THREE.BufferAttribute(positions,3));
  const stars=new THREE.Points(geometry,new THREE.PointsMaterial({color:0x66eaff,size:.045,transparent:true,opacity:.72}));group.add(stars);
  const torus=new THREE.Mesh(new THREE.TorusKnotGeometry(2.4,.012,180,8,2,5),new THREE.MeshBasicMaterial({color:0x00d9ff,transparent:true,opacity:.24}));torus.position.set(7,1,-5);group.add(torus);
  const ring=new THREE.Mesh(new THREE.TorusGeometry(3.1,.008,6,180),new THREE.MeshBasicMaterial({color:0xc45dff,transparent:true,opacity:.2}));ring.position.set(-8,-2,-8);ring.rotation.x=1.1;group.add(ring);
  const resize=()=>{const w=Math.max(1,host.clientWidth),h=Math.max(1,host.clientHeight);renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();};
  observer=new ResizeObserver(resize);observer.observe(host);resize();
  let t=0;const animate=()=>{raf=requestAnimationFrame(animate);t+=.002;stars.rotation.y=t*.14;stars.rotation.x=Math.sin(t)*.025;torus.rotation.x+=.001;torus.rotation.y+=.002;ring.rotation.z-=.0008;renderer.render(scene,camera);};animate();
  return()=>{cancelAnimationFrame(raf);observer?.disconnect();geometry.dispose();stars.material.dispose();torus.geometry.dispose();torus.material.dispose();ring.geometry.dispose();ring.material.dispose();renderer.dispose();renderer.domElement.remove();};
 },[]);
 return <div className="scene3d" ref={mount} aria-hidden="true"/>;
}
function App(){
 const[page,setPage]=useState("chat"),[messages,setMessages]=useState([]),[prompt,setPrompt]=useState(""),[busy,setBusy]=useState(false),[error,setError]=useState(""),[models,setModels]=useState([]),[stats,setStats]=useState(null),[history,setHistory]=useState([]),[graph,setGraph]=useState(null),[skills,setSkills]=useState([]),[files,setFiles]=useState([]),[config,setConfig]=useState(null),[sidebar,setSidebar]=useState(true),[prefs,setPrefs]=useState(readThemePrefs),[themeSearch,setThemeSearch]=useState(""),[themeModeFilter,setThemeModeFilter]=useState("all");
 const end=useRef(null);
 const title=useMemo(()=>NAV.find(x=>x[0]===page)?.[1]||"SIFO", [page]);
 useEffect(()=>{const root=document.documentElement;root.dataset.theme=prefs.mode||"dark";root.dataset.uiStyle=prefs.uiStyle||"minimal";root.style.setProperty("--bg",prefs.bg);root.style.setProperty("--panel",prefs.surface);root.style.setProperty("--panel2",prefs.surface2);root.style.setProperty("--text",prefs.text);root.style.setProperty("--muted",prefs.muted);root.style.setProperty("--line","color-mix(in srgb, "+prefs.line+" 32%, transparent)");root.style.setProperty("--cyan",prefs.accent);root.style.setProperty("--violet",prefs.secondary);root.style.setProperty("--pink",prefs.secondary);localStorage.setItem("sifo-neural-prefs",JSON.stringify({...prefs,theme:prefs.id}));},[prefs]);
 useEffect(()=>{end.current?.scrollIntoView({behavior:"smooth"});},[messages,busy]);
 useEffect(()=>{fetch("/accounts/login/",{credentials:"same-origin"}).finally(()=>loadPage("chat"));},[]);
 async function loadPage(target){
  setError("");
  try{
   if(target==="models"){const d=await request("models/");setModels(d.models||d||[]);}
   if(target==="overview"){setStats(await request("stats/"));}
   if(target==="chat"){const d=await request("chat/history/");setHistory(d.conversations||[]);}
   if(target==="knowledge"){setGraph(await request("peta/"));}
   if(target==="skills"){const d=await request("skill/");setSkills(d.skills||d||[]);}
   if(target==="files"){const d=await request("file/");setFiles(d.files||d||[]);}
   if(target==="custom"){setConfig(await request("konfig/"));}
  }catch(e){setError(e.message==="LOGIN_REQUIRED"?"Sesi login diperlukan. Silakan masuk kembali melalui halaman login SIFO.":e.message);}
 }
 function navigate(id){setPage(id);loadPage(id);}
 async function send(){
  const text=prompt.trim();if(!text||busy)return;
  const next=[...messages,{role:"user",content:text}];setMessages(next);setPrompt("");setBusy(true);setError("");
  try{const data=await request("chat/",{method:"POST",body:JSON.stringify({message:text,riwayat:messages.slice(-8)})});setMessages(v=>[...v,{role:"assistant",content:data.response||data.reply||data.answer||data.jawaban||data.message||JSON.stringify(data,null,2)}]);}
  catch(e){setError(e.message==="LOGIN_REQUIRED"?"Sesi login diperlukan. Silakan masuk kembali.":e.message);}
  finally{setBusy(false);}
 }
 const filteredThemes=THEME_PRESETS.filter(t=>(themeModeFilter==="all"||t.mode===themeModeFilter)&&t.name.toLowerCase().includes(themeSearch.toLowerCase()));
 const chooseTheme=t=>setPrefs(p=>({...p,...t,accent:t.accent,secondary:t.secondary}));\n const pageContent=()=>{
  if(page==="chat")return <section className="chat-layout"><div className="chat-top"><div><span className="eyebrow">PRIVATE AI WORKSPACE</span><h2>Neural Chat</h2><p>Hubungkan ide dengan kecerdasan lokal maupun provider API.</p></div><button className="outline" onClick={()=>setMessages([])}>＋ Chat baru</button></div><div className="messages">{messages.length===0?<div className="welcome"><div className="core-orb">S</div><span className="eyebrow">SIFO NEURAL CORE</span><h1>Mulai berpikir<br/><em>tanpa batas.</em></h1><p>Ajukan pertanyaan, pecahkan masalah, atau bangun sesuatu yang baru.</p><div className="suggestions">{["Bantu saya menganalisis masalah ini","Jelaskan konsep teknis dengan rinci","Rancang arsitektur aplikasi baru"].map(x=><button key={x} onClick={()=>setPrompt(x)}>{x} <b>↗</b></button>)}</div></div>:messages.map((m,i)=><article className={"message "+m.role} key={i}><div className="avatar">{m.role==="user"?"YOU":"S"}</div><div className="bubble"><small>{m.role==="user"?"YOU":"SIFO AI"}</small><p>{m.content}</p></div></article>)}{busy&&<article className="message assistant"><div className="avatar">S</div><div className="bubble"><small>SIFO AI</small><p className="typing">Sedang berpikir<span>•••</span></p></div></article>}<div ref={end}/></div><div className="composer"><textarea value={prompt} onChange={e=>setPrompt(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send();}}} placeholder="Tulis pesan untuk SIFO..." rows="2"/><button className="send" onClick={send} disabled={busy||!prompt.trim()}>{busy?"…":"↑"}</button><div className="composer-foot"><span>Enter untuk kirim · Shift + Enter untuk baris baru</span><span>LOCAL-FIRST · PRIVATE</span></div></div></section>;
  if(page==="overview")return <Panel title="Command Center" sub="Status layanan dan ringkasan aktivitas SIFO."><pre>{stats?JSON.stringify(stats,null,2):"Memuat status..."}</pre><button className="outline" onClick={()=>loadPage(page)}>↻ Refresh</button></Panel>;
  if(page==="models")return <Panel title="Model Matrix" sub="Model AI yang tersedia melalui konfigurasi SIFO."><div className="data-list">{(Array.isArray(models)?models:[]).map((m,i)=><div className="data-row" key={i}><b>{typeof m==="string"?m:m.name||m.model||JSON.stringify(m)}</b><span>AVAILABLE</span></div>)}</div><button className="outline" onClick={()=>loadPage(page)}>↻ Muat ulang model</button></Panel>;
  if(page==="knowledge")return <Panel title="Knowledge Graph" sub="Jaringan konsep dan relasi pengetahuan tersimpan."><pre>{graph?JSON.stringify(graph,null,2):"Memuat graph..."}</pre></Panel>;
  if(page==="skills")return <Panel title="Agent Skills" sub="Daftar kemampuan dan workflow agen."><pre>{JSON.stringify(skills,null,2)}</pre></Panel>;
  if(page==="files")return <Panel title="Data Vault" sub="Berkas dan aset pengetahuan SIFO."><pre>{JSON.stringify(files,null,2)}</pre></Panel>;
  if(page==="custom")return <Panel title="Custom AI API" sub="Konfigurasi provider yang tersimpan di backend."><pre>{config?JSON.stringify(config,null,2):"Memuat konfigurasi..."}</pre><p className="muted">Pengelolaan provider lengkap akan dihubungkan ke endpoint profil provider berikutnya.</p></Panel>;
  if(page==="collaborator")return <Panel title="AI Collaborator" sub="Ruang diskusi multi-model untuk memecahkan masalah bersama."><p>Kolaborasi multi-AI menggunakan endpoint debat SIFO. Panel orkestrasi lengkap sedang disiapkan dalam pembangunan ulang UI.</p><button className="outline" onClick={()=>navigate("models")}>Pilih model peserta ↗</button></Panel>;
  if(page==="voice")return <Panel title="Voice Studio" sub="Piper TTS, Whisper STT, dan karaoke."><p>Studio suara terhubung ke layanan suara lokal SIFO.</p><button className="outline" onClick={()=>request("suara/status/").then(d=>setConfig(d)).catch(e=>setError(e.message))}>Periksa layanan suara</button>{config&&<pre>{JSON.stringify(config,null,2)}</pre>}</Panel>;
  if(page==="terminal")return <Panel title="System Terminal" sub="Terminal administratif tersedia sesuai kebijakan backend."><p>Jalankan perintah administratif melalui endpoint CLI yang dilindungi autentikasi dan kebijakan server.</p><p className="muted">Tidak menjalankan shell command langsung dari browser.</p></Panel>;
  return <Panel title="Pengaturan Tampilan" sub="156 tema warna bernama dan 15 gaya antarmuka. Pilihan tersimpan otomatis di browser.">
   <section className="theme-settings">
    <div className="theme-section-head"><div><h3>TEMA WARNA · {THEME_PRESETS.length} PILIHAN</h3><p>Cari tema seperti Dracula, Nord, Catppuccin, Tokyo Night, Gruvbox, dan lainnya.</p></div><button className="outline" onClick={()=>setPrefs({...THEME_BY_ID["theme-0-0"],uiStyle:"minimal"})}>Reset tampilan</button></div>
    <div className="theme-filters"><input value={themeSearch} onChange={e=>setThemeSearch(e.target.value)} placeholder="Cari nama tema..." aria-label="Cari tema warna"/><select value={themeModeFilter} onChange={e=>setThemeModeFilter(e.target.value)}><option value="all">Semua mode</option><option value="dark">Dark</option><option value="light">Light</option></select><span>{filteredThemes.length} tema ditemukan</span></div>
    <div className="theme-grid">{filteredThemes.map(t=><button key={t.id} className={"theme-card "+(prefs.id===t.id?"selected":"")} onClick={()=>chooseTheme(t)} aria-pressed={prefs.id===t.id} style={{"--preview-bg":t.bg,"--preview-surface":t.surface,"--preview-accent":t.accent,"--preview-secondary":t.secondary,"--preview-text":t.text}}><span className="theme-preview"><i/><i/><i/></span><span className="theme-card-copy"><b>{t.name}</b><small>{t.mode==="dark"?"Dark":"Light"}</small></span>{prefs.id===t.id&&<span className="theme-check">✓</span>}</button>)}</div>
   </section>
   <section className="theme-settings neon-palette-settings"><div className="theme-section-head"><div><h3>NEON ACCENT PALETTE · {COLOR_PALETTE.length} PILIHAN</h3><p>160 kombinasi warna neon tambahan. Ini mengganti aksen utama dan sekunder tanpa mengubah latar tema.</p></div></div><div className="neon-palette-grid">{COLOR_PALETTE.map(p=><button key={p.id} className={"neon-palette-card "+(prefs.accent===p.accent&&prefs.secondary===p.secondary?"selected":"")} title={p.label} aria-label={p.label} onClick={()=>setPrefs(v=>({...v,accent:p.accent,secondary:p.secondary}))}><span style={{background:"linear-gradient(135deg,"+p.accent+" 0 48%, "+p.secondary+" 52% 100%)"}}/><b>{p.label}</b></button>)}</div></section>
   <section className="theme-settings ui-style-settings"><div className="theme-section-head"><div><h3>GAYA ANTARMUKA · {UI_STYLE_OPTIONS.length} PILIHAN</h3><p>Gaya mengubah bentuk panel, sudut, bayangan, dan karakter tipografi tanpa mengganti palet warna.</p></div></div><div className="ui-style-grid">{UI_STYLE_OPTIONS.map(s=><button key={s.id} className={"ui-style-card "+(prefs.uiStyle===s.id?"selected":"")} onClick={()=>setPrefs(p=>({...p,uiStyle:s.id}))}><b>{s.label}</b><small>{s.desc}</small></button>)}</div></section>
  </Panel>;
 };
 return <div className="app"><Scene3D/><header className="topbar"><button className="icon-btn" onClick={()=>setSidebar(v=>!v)}>☰</button><div className="brand"><div className="brand-mark">S</div><div><b>SIFO</b><small>NEURAL WORKSPACE</small></div></div><div className="top-status"><i/> SYSTEM ONLINE <span>·</span> NODE INTERFACE</div><div className="top-actions"><button className="icon-btn" onClick={()=>setPrefs(p=>{const next=THEME_PRESETS.find(t=>t.mode!==(p.mode||"dark"));return next?{...p,...next,uiStyle:p.uiStyle}:p;})} title="Ganti tema terang/gelap">{prefs.mode==="dark"?"☼":"☾"}</button><a href="/accounts/logout/">Logout ↗</a></div></header><div className="layout">{sidebar&&<aside className="sidebar"><div className="side-label">WORKSPACE MODULES</div>{NAV.map(([id,label,icon])=><button key={id} className={"nav-item "+(page===id?"active":"")} onClick={()=>navigate(id)}><span>{icon}</span>{label}{page===id&&<b>›</b>}</button>)}<div className="side-bottom"><div className="pulse"/> LOCAL CORE <small>READY</small></div></aside>}<main className="main">{error&&<div className="error">{error}</div>}{pageContent()}</main></div></div>;
}
function Panel({title,sub,children}){return <section className="panel"><div className="panel-head"><div><span className="eyebrow">SYSTEM MODULE</span><h2>{title}</h2><p>{sub}</p></div></div>{children}</section>}
createRoot(document.getElementById("root")).render(<App/>);
