import React,{useEffect,useMemo,useRef,useState} from "react";
import{createRoot}from"react-dom/client";
import*as THREE from"three";
import"./style.css";

const NAV=[
 ["chat","Neural Chat","◈"],["collaborator","AI Collaborator","✧"],["overview","Command Center","▦"],["models","Model Matrix","⬡"],["custom","Custom AI API","◇"],["knowledge","Knowledge Graph","⌘"],["skills","Agent Skills","⌁"],["voice","Voice Studio","♫"],["files","Data Vault","▤"],["terminal","System Terminal","$"],["settings","Preferences","⚙"]
];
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
 const[page,setPage]=useState("chat"),[messages,setMessages]=useState([]),[prompt,setPrompt]=useState(""),[busy,setBusy]=useState(false),[error,setError]=useState(""),[models,setModels]=useState([]),[stats,setStats]=useState(null),[history,setHistory]=useState([]),[graph,setGraph]=useState(null),[skills,setSkills]=useState([]),[files,setFiles]=useState([]),[config,setConfig]=useState(null),[sidebar,setSidebar]=useState(true),[dark,setDark]=useState(true);
 const end=useRef(null);
 const title=useMemo(()=>NAV.find(x=>x[0]===page)?.[1]||"SIFO", [page]);
 useEffect(()=>{document.documentElement.dataset.theme=dark?"dark":"light";},[dark]);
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
 const pageContent=()=>{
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
  return <Panel title="Preferences" sub="Preferensi tampilan lokal."><button className="outline" onClick={()=>setDark(v=>!v)}>Mode {dark?"gelap":"terang"} · Ubah tema</button><p className="muted">Preferensi visual disimpan pada browser ini.</p></Panel>;
 };
 return <div className="app"><Scene3D/><header className="topbar"><button className="icon-btn" onClick={()=>setSidebar(v=>!v)}>☰</button><div className="brand"><div className="brand-mark">S</div><div><b>SIFO</b><small>NEURAL WORKSPACE</small></div></div><div className="top-status"><i/> SYSTEM ONLINE <span>·</span> NODE INTERFACE</div><div className="top-actions"><button className="icon-btn" onClick={()=>setDark(v=>!v)}>{dark?"☼":"☾"}</button><a href="/accounts/logout/">Logout ↗</a></div></header><div className="layout">{sidebar&&<aside className="sidebar"><div className="side-label">WORKSPACE MODULES</div>{NAV.map(([id,label,icon])=><button key={id} className={"nav-item "+(page===id?"active":"")} onClick={()=>navigate(id)}><span>{icon}</span>{label}{page===id&&<b>›</b>}</button>)}<div className="side-bottom"><div className="pulse"/> LOCAL CORE <small>READY</small></div></aside>}<main className="main">{page!=="chat"&&<div className="page-head"><div><span className="eyebrow">SIFO / {page.toUpperCase()}</span><h1>{title}</h1></div><div className="head-chip">✧ &nbsp; INTELLIGENCE SYSTEM</div></div>}{error&&<div className="error">{error}</div>}{pageContent()}</main></div></div>;
}
function Panel({title,sub,children}){return <section className="panel"><div className="panel-head"><div><span className="eyebrow">SYSTEM MODULE</span><h2>{title}</h2><p>{sub}</p></div></div>{children}</section>}
createRoot(document.getElementById("root")).render(<App/>);
