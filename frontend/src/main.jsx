import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import * as THREE from "three";
import "./style.css";

const NAV = [
  { id:"chat", label:"Neural Chat", group:"CORE", icon:"◈", desc:"Percakapan multi-provider" },
  { id:"debate", label:"AI Debate Lab", group:"CORE", icon:"⚖", desc:"Arena debat multi-model" },
  { id:"mindmap", label:"Knowledge Graph", group:"CORE", icon:"⌘", desc:"Peta pengetahuan" },
  { id:"overview", label:"Command Center", group:"SYSTEM", icon:"▦", desc:"Statistik dan aktivitas" },
  { id:"models", label:"Model Matrix", group:"AI TOOLS", icon:"⬡", desc:"Model lokal dan provider" },
  { id:"skills", label:"Agent Skills", group:"AI TOOLS", icon:"◇", desc:"Skill dan pipeline" },
  { id:"voice", label:"Voice Studio", group:"AI TOOLS", icon:"♫", desc:"TTS, STT dan karaoke" },
  { id:"files", label:"Data Vault", group:"WORKSPACE", icon:"▤", desc:"File dan knowledge" },
  { id:"terminal", label:"System Terminal", group:"WORKSPACE", icon:"⌁", desc:"Terminal administrator" },
  { id:"settings", label:"Preferences", group:"SYSTEM", icon:"⚙", desc:"Pengaturan aplikasi" }
];
const DEFAULTS = { theme:"dark", accent:"#00e5ff", secondary:"#ff2bd6", glow:78, particles:70, grid:65, motion:true, scene:true, glass:82, scanlines:22, compact:false, sidebar:124, hidden:[], order:NAV.map(x=>x.id), layout:"command", font:14 };
const PRESETS = {
  command:{label:"Neural Command",accent:"#00e5ff",secondary:"#ff2bd6",glow:78,particles:70,grid:65,glass:82,scanlines:22},
  matrix:{label:"Emerald Matrix",accent:"#48ff9a",secondary:"#00c8ff",glow:64,particles:52,grid:86,glass:72,scanlines:35},
  synth:{label:"Synthwave",accent:"#ff55cf",secondary:"#8b5cff",glow:92,particles:95,grid:48,glass:90,scanlines:15},
  stealth:{label:"Stealth Ops",accent:"#a4b4c7",secondary:"#4d7b9d",glow:28,particles:18,grid:24,glass:48,scanlines:0}
};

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

const readPrefs=()=>{try{const stored=JSON.parse(localStorage.getItem("sifo-neural-prefs")||"{}");const merged={...DEFAULTS,...stored};if(!stored.sidebarSlimV2){merged.sidebar=124;merged.sidebarSlimV2=true;}return merged}catch{return DEFAULTS}};
function Scene({prefs}) {
  const host=useRef(null);
  useEffect(()=>{
    if(!prefs.scene||!host.current)return;
    let renderer, frame=0, raf=0;
    const scene=new THREE.Scene();
    const camera=new THREE.PerspectiveCamera(54,1,.1,100);
    camera.position.set(0,2.5,12);
    try{renderer=new THREE.WebGLRenderer({alpha:true,antialias:false,powerPreference:"low-power"});}catch{return}
    renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));
    renderer.setSize(host.current.clientWidth,host.current.clientHeight);
    host.current.appendChild(renderer.domElement);
    const group=new THREE.Group();scene.add(group);
    const points=Math.max(12,Math.min(160,Number(prefs.particles)||50));
    const geometry=new THREE.BufferGeometry(), positions=new Float32Array(points*3);
    for(let i=0;i<points;i++){positions[i*3]=(Math.random()-.5)*22;positions[i*3+1]=(Math.random()-.5)*12;positions[i*3+2]=(Math.random()-.5)*12}
    geometry.setAttribute("position",new THREE.BufferAttribute(positions,3));
    const material=new THREE.PointsMaterial({color:prefs.accent,size:.045,transparent:true,opacity:.75,blending:THREE.AdditiveBlending,depthWrite:false});
    group.add(new THREE.Points(geometry,material));
    const ringMat=new THREE.MeshBasicMaterial({color:prefs.secondary,wireframe:true,transparent:true,opacity:.16});
    const orb=new THREE.Mesh(new THREE.IcosahedronGeometry(2.5,2),ringMat);orb.position.set(4,.2,-3);group.add(orb);
    const ring=new THREE.Mesh(new THREE.TorusGeometry(3.5,.009,4,140),new THREE.MeshBasicMaterial({color:prefs.accent,transparent:true,opacity:.24}));
    ring.position.set(4,.2,-3);ring.rotation.x=1.12;group.add(ring);
    const grid=new THREE.GridHelper(40,48,prefs.accent,prefs.accent);grid.position.y=-4.4;grid.material.transparent=true;grid.material.opacity=(Number(prefs.grid)||0)/600;group.add(grid);
    const resize=()=>{if(!host.current)return;const w=host.current.clientWidth,h=host.current.clientHeight;camera.aspect=w/Math.max(h,1);camera.updateProjectionMatrix();renderer.setSize(w,h)};
    const observer=new ResizeObserver(resize);observer.observe(host.current);
    const animate=()=>{raf=requestAnimationFrame(animate);frame+=.004;orb.rotation.x+=.0017;orb.rotation.y+=.0024;ring.rotation.z-=.0008;group.rotation.y=Math.sin(frame*.35)*.045;renderer.render(scene,camera)};
    if(prefs.motion)animate();else renderer.render(scene,camera);
    return()=>{cancelAnimationFrame(raf);observer.disconnect();geometry.dispose();material.dispose();renderer.dispose();renderer.domElement.remove();};
  },[prefs.scene,prefs.particles,prefs.accent,prefs.secondary,prefs.grid,prefs.motion]);
  return <div className="scene-layer" ref={host} aria-hidden="true"/>;
}
function App(){
  const [prefs,setPrefs]=useState(readPrefs),[active,setActive]=useState("chat"),[customOpen,setCustomOpen]=useState(false),[sidebar,setSidebar]=useState(true),[legacyReady,setLegacyReady]=useState(false),[dragId,setDragId]=useState(null),[login,setLogin]=useState(false);
  const frame=useRef(null);
  useEffect(()=>{localStorage.setItem("sifo-neural-prefs",JSON.stringify(prefs));document.documentElement.dataset.theme=prefs.theme;document.documentElement.style.setProperty("--neon",prefs.accent);document.documentElement.style.setProperty("--pink",prefs.secondary);document.documentElement.style.setProperty("--glow",String(prefs.glow/100));document.documentElement.style.setProperty("--sidebar-size",prefs.sidebar+"px");document.documentElement.style.setProperty("--font-size",prefs.font+"px");},[prefs]);
  const update=(key,value)=>setPrefs(p=>({...p,[key]:value}));
  const available=useMemo(()=>prefs.order.map(id=>NAV.find(n=>n.id===id)).filter(Boolean).filter(n=>!prefs.hidden.includes(n.id)),[prefs.order,prefs.hidden]);
  const grouped=useMemo(()=>["CORE","AI TOOLS","WORKSPACE","SYSTEM"].map(group=>({group,items:available.filter(n=>n.group===group)})).filter(g=>g.items.length),[available]);
  const injectLegacy=useCallback(()=>{
    const doc=frame.current?.contentDocument;if(!doc)return;
    const css=doc.createElement("style");css.id="sifo-neural-skin";
    css.textContent=`
      :root{--bg:#080b16!important;--surface:rgba(12,19,35,.92)!important;--surface-2:rgba(16,27,47,.88)!important;--surface-3:#1b3150!important;--text:#eafaff!important;--muted:#8ba5bd!important;--line:rgba(0,229,255,.18)!important;--accent:${prefs.accent}!important;--accent-2:${prefs.secondary}!important;--radius:16px!important;--shadow:0 15px 48px #0009,0 0 24px color-mix(in srgb,${prefs.accent} 9%,transparent)!important;color-scheme:${prefs.theme==="light"?"light":"dark"}!important}
      html,body{background:transparent!important;color:${prefs.theme==="light"?"#14283b":"#eafaff"}!important;font-size:${prefs.font}px!important}.bubble{font-size:${prefs.font}px!important}body{overflow:auto!important;font-family:Inter,ui-sans-serif,system-ui!important}
      .topbar,.sidebar{display:none!important}.app{display:block!important;height:100dvh!important;min-height:0!important;background:transparent!important}
      .workspace{display:block!important;width:100%!important;height:100dvh!important;overflow:auto!important;background:transparent!important}
      .page{padding:clamp(12px,2vw,26px)!important;scrollbar-color:${prefs.accent} #0a1425!important}
      .card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel,.server-card{backdrop-filter:blur(${prefs.glass/10}px)!important;background:rgba(10,20,38,.78)!important;border-color:rgba(0,229,255,.18)!important;box-shadow:0 0 24px #00d9ff0a!important}
      .btn.primary,.send,.welcome-mark{background:linear-gradient(125deg,${prefs.accent},${prefs.secondary})!important;color:#04101c!important;box-shadow:0 0 22px color-mix(in srgb,${prefs.accent} 28%,transparent)!important}
      .nav button.active,.user .bubble{border-color:${prefs.accent}!important}.eyebrow,.nav button.active{color:${prefs.accent}!important}
      input,textarea,select,.field input,.field textarea,.field select{background:rgba(5,12,25,.88)!important;color:#eafaff!important;border-color:rgba(0,229,255,.22)!important}
      #customizer{background:${prefs.theme==="light"?"#f2f8fc":"#0b1425"}!important;color:${prefs.theme==="light"?"#14283b":"#eafaff"}!important}
      ${prefs.theme==="light"?".card,.model-card,.list-item,.composer,.bubble,.usage-strip,.subtitle-panel{background:rgba(239,248,255,.92)!important;color:#17334a!important;border-color:#85c8d7!important}.field input,.field textarea,.field select{background:#f7fcff!important;color:#17334a!important}":""}
      ${prefs.compact?".page{padding:10px!important}.card{--pad:12px!important}.grid{--gap:10px!important}":""}
      ${prefs.motion?"": "*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}"}
      ${prefs.scanlines>0?"body:after{content:'';pointer-events:none;position:fixed;inset:0;z-index:9999;opacity:"+prefs.scanlines/500+";background:repeating-linear-gradient(0deg,transparent 0 2px,#7cecff 3px,transparent 4px)}":""}
      /* Slim the actual left navigation and dock a narrow history rail beside chat. */
      @media(min-width:901px){
        .app{display:grid!important;grid-template-columns:minmax(0,1fr) 148px!important;grid-template-rows:minmax(0,1fr)!important;height:100dvh!important}
        .workspace{grid-column:1!important;grid-row:1!important;min-width:0!important;width:100%!important;height:100dvh!important}
        #chat-history.chat-history-panel{display:grid!important;position:relative!important;inset:auto!important;grid-column:2!important;grid-row:1!important;width:148px!important;min-width:0!important;height:100dvh!important;max-height:none!important;margin:0!important;padding:6px!important;border:0!important;border-left:1px solid var(--line)!important;border-radius:0!important;box-shadow:none!important;overflow:hidden!important}
        body.history-hidden .app{grid-template-columns:minmax(0,1fr)!important}
        body.history-hidden #chat-history{display:none!important}
        #chat-history .chat-history-list{min-height:0!important;max-height:none!important;overflow-y:auto!important}
        .chat-history-heading{padding-inline:3px!important;font-size:8px!important;letter-spacing:.7px!important}
        .chat-history-item{padding:6px!important}
      }
      .chat-layout{width:100%!important;max-width:none!important;padding-inline:5px!important}
      .chat-stream{padding-inline:2px!important}
      .msg-row.ai{width:100%!important;max-width:none!important}
      .msg-row.user{max-width:100%!important}
      #page-chat{height:100dvh!important;min-height:0!important;padding:0!important;overflow:hidden!important}
      #page-chat.active{display:flex!important;min-height:0!important}
      #page-chat .chat-layout{display:flex!important;flex:1 1 auto!important;height:100%!important;min-height:0!important;flex-direction:column!important;padding:0 5px!important}
      #page-chat .chat-stream{flex:1 1 0!important;min-height:0!important}
      #page-chat .composer-wrap{flex:0 0 auto!important}
      #page-chat .subtitle-panel{flex:0 0 auto!important;align-self:stretch!important;width:100%!important;margin:auto 0 0!important;padding:5px 7px!important;border-radius:9px 9px 0 0!important;box-shadow:none!important}
      #page-chat .subtitle-head{margin:0 0 2px!important;font-size:9px!important;gap:6px!important}
      #page-chat .subtitle-live{padding:2px 6px!important;font-size:8px!important}
      #page-chat .karaoke-display{height:30px!important;min-height:30px!important;margin:0 0 3px!important;padding:0 7px!important;border-radius:7px!important;font-size:16px!important}
      #page-chat .audio-controls{gap:4px!important;margin-top:2px!important}
      #page-chat .audio-controls .btn{padding:4px 7px!important;font-size:10px!important}
      #page-chat .audio-controls label{font-size:9px!important}
      #page-chat .audio-controls .select{max-width:72px!important;padding:3px 5px!important;font-size:9px!important}
      #page-chat .audio-controls #audio-seek{width:clamp(80px,11vw,145px)!important;min-width:65px!important}
      /* Compact model picker and New Chat controls to give the conversation more room. */
      #page-chat .chat-toolbar{padding:2px 0 2px!important}
      #page-chat .chat-heading{min-height:28px!important;gap:4px!important}
      #page-chat .chat-toolbar-actions{display:flex!important;flex:0 0 auto!important;flex-wrap:nowrap!important;gap:4px!important;width:auto!important}
      #page-chat .chat-toolbar-actions #model-select{width:100px!important;min-width:0!important;max-width:100px!important;padding:5px 6px!important;font-size:10px!important}
      #page-chat .chat-toolbar-actions #model-refresh{width:26px!important;height:26px!important;flex:0 0 26px!important;font-size:12px!important}
      #page-chat .chat-toolbar-actions #new-chat-btn{width:28px!important;min-width:28px!important;max-width:28px!important;padding:5px 0!important;font-size:12px!important;line-height:1!important;white-space:nowrap!important}
      #page-chat .chat-toolbar-actions #chat-fullscreen{width:26px!important;height:26px!important;flex:0 0 26px!important}
      /* Compact message composer: half-height feel, docked immediately above karaoke/TTS. */
      #page-chat .composer-wrap{padding:2px 0 0!important;margin:0!important;gap:0!important}
      #page-chat .composer{min-height:0!important;gap:5px!important;padding:4px 7px!important;border-radius:12px!important}
      #page-chat .composer textarea{min-height:22px!important;max-height:72px!important;padding:4px 5px!important;line-height:1.35!important;font-size:12px!important}
      #page-chat .composer .icon-btn{width:26px!important;height:26px!important;min-width:26px!important;padding:3px!important;font-size:12px!important}
      #page-chat .composer .send{padding:6px 10px!important;border-radius:9px!important;font-size:10px!important;line-height:1.2!important}
      #page-chat .composer #stop-btn{padding:5px 7px!important;font-size:10px!important}
      #page-chat .composer-wrap .status{min-height:9px!important;padding:1px 4px!important;font-size:9px!important}
      #page-chat .subtitle-panel{margin-top:2px!important}
      #page-chat .chat-stream{padding-top:3px!important;padding-inline:1px!important}
      #page-chat .msg-row.ai{width:100%!important;max-width:100%!important;align-self:stretch!important}
      #page-chat .msg-row.ai .bubble{width:100%!important;max-width:100%!important;box-sizing:border-box!important}
      #page-chat .msg-row.user{width:100%!important;max-width:100%!important}
      #page-chat .msg-row.user .bubble{max-width:100%!important;box-sizing:border-box!important}
      .global-appearance-section .palette-section{margin:0 0 12px!important;padding:10px!important;background:rgba(5,14,28,.42)!important}
      .global-appearance-section .palette-section h3{margin-bottom:9px!important}
      @media(max-width:680px){
        #page-chat .chat-toolbar-actions{gap:3px!important}
        #page-chat .chat-toolbar-actions #model-select{width:82px!important;max-width:82px!important;font-size:9px!important}
        #page-chat .chat-toolbar-actions #new-chat-btn{width:26px!important;max-width:26px!important;min-width:26px!important;padding:4px 0!important;font-size:11px!important}
      }
      @media(max-width:900px){
        .app{display:block!important;height:100dvh!important}
        .workspace{height:100dvh!important}
        #chat-history.chat-history-panel{position:fixed!important;top:0!important;right:0!important;bottom:0!important;left:auto!important;width:min(280px,85vw)!important;height:100dvh!important;z-index:60!important;border-radius:12px 0 0 12px!important;box-shadow:-15px 0 40px #0009!important}
        body.history-hidden #chat-history{display:none!important}
        body:not(.history-hidden) #chat-history{display:grid!important}
        .chat-layout{padding-inline:5px!important}
        #page-chat{height:100dvh!important}
        #page-chat .subtitle-panel{margin-top:auto!important}
      }

    `;
    doc.getElementById("sifo-neural-skin")?.remove();doc.head.appendChild(css);
    const oldNav=doc.querySelectorAll("[data-page]");oldNav.forEach(el=>{if(el.dataset.page===active)el.click()});
    if(!doc.body.dataset.neuralBound){doc.body.dataset.neuralBound="1";doc.addEventListener("click",e=>{const nav=e.target.closest("[data-page]");if(nav)setActive(nav.dataset.page);});}
  },[prefs,active]);
  const onFrameLoad=()=>{setLegacyReady(true);try{const d=frame.current.contentDocument;if(d?.location.pathname.includes("/accounts/login")){setLogin(true);return}setLogin(false);injectLegacy()}catch{setLogin(false)}};
  useEffect(()=>{if(legacyReady)injectLegacy()},[legacyReady,injectLegacy]);
  useEffect(()=>{let cancelled=false;(async()=>{try{const r=await fetch("/api/stats/",{credentials:"same-origin"});if(r.status===401||r.redirected&&r.url.includes("/accounts/login")){if(!cancelled){setLogin(true);window.location.assign("/accounts/login/?next=/")}}}catch{}})();return()=>{cancelled=true}},[]);
  const go=id=>{setActive(id);const d=frame.current?.contentDocument;const target=d?.querySelector('[data-page="'+id+'"]');if(target)target.click();else if(id==="settings")d?.querySelector('[data-page="settings"]')?.click();};
  const reorder=(target)=>{if(!dragId||dragId===target)return;setPrefs(p=>{const a=[...p.order],from=a.indexOf(dragId),to=a.indexOf(target);if(from<0||to<0)return p;a.splice(from,1);a.splice(to,0,dragId);return {...p,order:a}});setDragId(null)};
  const reset=()=>setPrefs({...DEFAULTS,order:NAV.map(x=>x.id)});
  const applyPreset=id=>{const p=PRESETS[id];if(p)setPrefs(v=>({...v,...p,layout:id}))};
  const applyPalette=p=>setPrefs(v=>({...v,accent:p.accent,secondary:p.secondary,layout:"custom"}));
  const toggleHidden=id=>setPrefs(p=>({...p,hidden:p.hidden.includes(id)?p.hidden.filter(x=>x!==id):[...p.hidden,id]}));
  return <div className={"app-shell "+(!prefs.motion?"no-motion":"")}>
    <Scene prefs={prefs}/>
    <div className="ambient ambient-a"/><div className="ambient ambient-b"/><div className="scan-overlay" style={{opacity:prefs.scanlines/180}}/>
    <header className="topbar">
      <button className="hamburger" onClick={()=>setSidebar(v=>!v)} aria-label={sidebar?"Tutup navigasi":"Buka navigasi"} aria-expanded={sidebar} title={sidebar?"Tutup panel kiri":"Buka panel kiri"}>☰</button>
      <div className="brand" aria-label="SIFO"><div className="brand-logo">S</div><div className="brand-wordmark"><strong>SIFO</strong></div></div>
      <div className="top-center"><span className="live-dot"/> SYSTEM ONLINE <i/> NEURAL INTERFACE 3D</div>
      <div className="top-actions"><span className="clock-label">LOCAL AI CORE</span><button className="top-icon" onClick={()=>frame.current?.contentDocument?.getElementById("history-toggle")?.click()} title="Riwayat chat">▤</button><button className="top-icon" onClick={()=>setCustomOpen(true)} title="Kustomisasi bebas">⚙</button><form method="post" action="/accounts/logout/"><input type="hidden" name="csrfmiddlewaretoken" value={document.cookie.match(/csrftoken=([^;]+)/)?.[1]||""}/><button className="top-icon" title="Keluar">⇥</button></form></div>
    </header>
    <div className={"body-grid "+(!sidebar?"sidebar-collapsed":"")}>
      <aside className={"sidebar "+(sidebar?"":"collapsed")}>
        <div className="side-caption">NAVIGATION MATRIX <span>01</span></div>
        {grouped.map(g=><section className="nav-group" key={g.group}><div className="group-label">{g.group}</div>{g.items.map(n=><button key={n.id} draggable onDragStart={()=>setDragId(n.id)} onDragOver={e=>e.preventDefault()} onDrop={()=>reorder(n.id)} onClick={()=>go(n.id)} className={"nav-item "+(active===n.id?"active":"")} title={n.desc}><span className="nav-icon">{n.icon}</span><span className="nav-copy"><b>{n.label}</b><small>{n.desc}</small></span><span className="nav-arrow">›</span></button>)}</section>)}
        <div className="sidebar-bottom"><div className="core-status"><span className="live-dot"/> <span>LOCAL ENGINE</span><b>READY</b></div><small>DRAG ITEMS TO REORDER</small></div>
      </aside>
      <main className={"main-area "+(active==="chat"?"chat-focused":"")}>
        <div className="workspace-heading"><div><div className="overline">SIFO / {active.toUpperCase()} / SESSION</div><h1>{NAV.find(n=>n.id===active)?.label||"Neural Workspace"}</h1><p>{NAV.find(n=>n.id===active)?.desc||"Modular AI workspace"}</p></div><div className="workspace-actions"><span className="secure-pill">⌁ PRIVATE SESSION</span><button className="small-action" onClick={()=>frame.current?.contentDocument?.getElementById("customize-btn")?.click()}>ADVANCED UI</button><button className="small-action bright" onClick={()=>{go("chat");frame.current?.contentDocument?.getElementById("new-chat-btn")?.click()}}>＋ NEW CHAT</button></div></div>
        <div className="legacy-frame-wrap"><iframe ref={frame} title="SIFO full feature workspace" src="/legacy/" onLoad={onFrameLoad} allow="microphone; clipboard-read; clipboard-write" /></div>
        {!legacyReady&&<div className="loading-cover"><div className="loader-orb"/><b>BOOTING NEURAL CORE</b><small>CONNECTING TO LOCAL AI SERVICES</small></div>}
      </main>
    </div>
    {customOpen&&<div className="custom-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setCustomOpen(false)}}><section className="custom-panel">
      <div className="custom-head"><div><span className="overline">PERSONALIZATION ENGINE</span><h2>Customize your universe</h2><p>Atur hampir seluruh tampilan workspace.</p></div><button className="close" onClick={()=>setCustomOpen(false)}>×</button></div>
      <div className="preset-grid">{Object.entries(PRESETS).map(([id,p])=><button key={id} onClick={()=>applyPreset(id)} className={"preset "+(prefs.layout===id?"selected":"")}><span style={{background:p.accent,boxShadow:"0 0 15px "+p.accent}}/><b>{p.label}</b></button>)}</div>
      
      <div className="custom-section global-appearance-section"><h3>GLOBAL APPEARANCE</h3><div className="custom-section palette-section"><h3>160 CYBERPUNK COLOR THEMES</h3><p className="palette-caption">160 kombinasi neon cyberpunk unik: Tokyo night, synthwave, plasma, toxic circuit, holographic violet, dan lainnya. Pilih satu untuk menerapkan dua warna aksen sekaligus.</p><div className="color-palette-grid">{COLOR_PALETTE.map(p=><button key={p.id} type="button" className={"color-swatch "+(prefs.accent===p.accent&&prefs.secondary===p.secondary?"selected":"")} title={p.label+" · "+p.accent+" / "+p.secondary} aria-label={p.label} onClick={()=>applyPalette(p)} style={{background:"linear-gradient(135deg,"+p.accent+" 0 48%, "+p.secondary+" 52% 100%)"}}><span>{p.id}</span></button>)}</div></div><label className="switch-row">Color theme<select value={prefs.theme} onChange={e=>update("theme",e.target.value)}><option value="dark">Dark cyberpunk</option><option value="light">Light holographic</option></select></label><label className="switch-row">Compact layout<input type="checkbox" checked={prefs.compact} onChange={e=>update("compact",e.target.checked)}/></label></div><div className="custom-section"><h3>COLOR DNA</h3><div className="color-row"><label>Primary neon<input type="color" value={prefs.accent} onChange={e=>update("accent",e.target.value)}/></label><label>Secondary neon<input type="color" value={prefs.secondary} onChange={e=>update("secondary",e.target.value)}/></label></div><label className="range-label">Glow intensity <b>{prefs.glow}%</b><input type="range" min="0" max="100" value={prefs.glow} onChange={e=>update("glow",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>3D ENVIRONMENT</h3><label className="switch-row">3D particles / holographic scene<input type="checkbox" checked={prefs.scene} onChange={e=>update("scene",e.target.checked)}/></label><label className="range-label">Particle density <b>{prefs.particles}</b><input type="range" min="12" max="160" value={prefs.particles} onChange={e=>update("particles",+e.target.value)}/></label><label className="range-label">Perspective grid <b>{prefs.grid}%</b><input type="range" min="0" max="100" value={prefs.grid} onChange={e=>update("grid",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>INTERFACE & MOTION</h3><label className="range-label">Glass transparency <b>{prefs.glass}%</b><input type="range" min="0" max="100" value={prefs.glass} onChange={e=>update("glass",+e.target.value)}/></label><label className="range-label">Scanline intensity <b>{prefs.scanlines}%</b><input type="range" min="0" max="80" value={prefs.scanlines} onChange={e=>update("scanlines",+e.target.value)}/></label><label className="switch-row">Animations<input type="checkbox" checked={prefs.motion} onChange={e=>update("motion",e.target.checked)}/></label><label className="switch-row">Compact workspace<input type="checkbox" checked={prefs.compact} onChange={e=>update("compact",e.target.checked)}/></label><label className="range-label">Sidebar width <b>{prefs.sidebar}px</b><input type="range" min="110" max="280" value={prefs.sidebar} onChange={e=>update("sidebar",+e.target.value)}/></label><label className="range-label">Font size <b>{prefs.font}px</b><input type="range" min="12" max="19" value={prefs.font} onChange={e=>update("font",+e.target.value)}/></label></div>
      <div className="custom-section"><h3>MODULE VISIBILITY</h3><div className="visibility-grid">{NAV.map(n=><label key={n.id}><input type="checkbox" checked={!prefs.hidden.includes(n.id)} onChange={()=>toggleHidden(n.id)}/>{n.label}</label>)}</div></div>
      <div className="custom-footer"><button className="small-action" onClick={reset}>RESET DEFAULTS</button><button className="small-action bright" onClick={()=>setCustomOpen(false)}>APPLY CHANGES ✓</button></div>
    </section></div>}
    {login&&<div className="login-cover"><b>AUTHENTICATION REQUIRED</b><a href="/accounts/login/?next=/">OPEN SECURE LOGIN</a></div>}
    
  </div>;
}
createRoot(document.getElementById("root")).render(<App/>);
