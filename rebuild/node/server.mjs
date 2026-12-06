import http from "node:http";
import {spawn} from "node:child_process";
import {fileURLToPath} from "node:url";
import path from "node:path";
import fs from "node:fs";
import {setTimeout as delay} from "node:timers/promises";

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const dist=path.join(root,"frontend","dist");
const assets=path.join(dist,"assets");
const backendPort=Number(process.env.SIFO_NEXT_BACKEND_PORT||8778);
const publicPort=Number(process.env.SIFO_NEXT_PORT||8777);
const bindHost=process.env.SIFO_NEXT_BIND_HOST||"127.0.0.1";
const python=process.env.SIFO_NEXT_PYTHON||(fs.existsSync(path.join(root,".venv","bin","python"))?path.join(root,".venv","bin","python"):"python3");

if(!fs.existsSync(path.join(dist,"index.html"))){
  console.error("[SIFO Next] Frontend dist tidak ditemukan. Build dan commit bundle offline terlebih dahulu.");
  process.exit(1);
}
if(!fs.existsSync(assets)||!fs.statSync(assets).isDirectory()){
  console.error("[SIFO Next] Direktori assets frontend tidak ditemukan.");
  process.exit(1);
}

let stopping=false;
const authCache=new Map();
const backend=spawn(python,["-m","gunicorn","--workers","1","--threads","8","--timeout","600",
  "--bind",`127.0.0.1:${backendPort}`,"sifo_next_project.wsgi:application"],{
  cwd:root,env:{...process.env,PYTHONPATH:path.join(root,"backend"),
  DJANGO_SETTINGS_MODULE:"sifo_next_project.settings"},stdio:["ignore","inherit","inherit"]
});
backend.on("error",error=>{console.error("[SIFO Next] Backend tidak dapat dijalankan:",error.message);process.exit(1);});
backend.on("exit",(code,signal)=>{if(stopping){process.exit(0);}console.error(`[SIFO Next] Backend berhenti (code=${code}, signal=${signal||"-"})`);process.exit(code||1);});
async function waitBackend(){
  for(let attempt=0;attempt<80;attempt++){
    if(backend.exitCode!==null)throw new Error("Gunicorn berhenti saat startup.");
    try{const response=await fetch(`http://127.0.0.1:${backendPort}/accounts/login/`,{redirect:"manual",signal:AbortSignal.timeout(1200)});if(response.status<500)return; }catch{}
    await delay(250);
  }
  throw new Error("Django backend tidak siap dalam 20 detik.");
}
function sendJson(res,status,payload){const body=JSON.stringify(payload);res.writeHead(status,{"Content-Type":"application/json; charset=utf-8","Content-Length":Buffer.byteLength(body),"Cache-Control":"no-store"});res.end(body);}
function mime(file){
 const ext=path.extname(file).toLowerCase();
 return ({".html":"text/html; charset=utf-8",".js":"text/javascript; charset=utf-8",".mjs":"text/javascript; charset=utf-8",".css":"text/css; charset=utf-8",".svg":"image/svg+xml",".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg",".webp":"image/webp",".ico":"image/x-icon",".woff2":"font/woff2",".woff":"font/woff",".ttf":"font/ttf",".json":"application/json"})[ext]||"application/octet-stream";
}
async function authenticated(req){
  const cookie=req.headers.cookie||"";
  if(!cookie)return false;
  const cached=authCache.get(cookie);
  if(cached&&cached.until>Date.now())return cached.ok;
  let ok=false;
  try{
    const response=await fetch(`http://127.0.0.1:${backendPort}/api/next/session/`,{
      headers:{cookie,accept:"application/json"},
      redirect:"manual",signal:AbortSignal.timeout(15000)
    });
    ok=response.status===200;
  }catch{ok=false;}
  authCache.set(cookie,{ok,until:Date.now()+(ok?10000:1000)});
  if(authCache.size>256){const first=authCache.keys().next().value;if(first)authCache.delete(first);}
  return ok;
}
function safeStaticPath(urlPath){
  let decoded;
  try{decoded=decodeURIComponent(urlPath.slice("/assets/".length));}catch{return null;}
  if(!decoded||decoded.includes(String.fromCharCode(0)))return null;
  let target;try{target=path.resolve(assets,decoded);}catch{return null;}
  if(target!==assets&&!target.startsWith(assets+path.sep))return null;
  try{const stat=fs.lstatSync(target);if(stat.isSymbolicLink()||!stat.isFile())return null;}catch{return null;}
  return target;
}
async function serveStatic(req,res,urlPath){
  if(!await authenticated(req)){
    res.writeHead(302,{Location:"/accounts/login/?next=%2F","Cache-Control":"no-store"});res.end();return;
  }
  const file=urlPath==="/"||urlPath==="/index.html"?path.join(dist,"index.html"):safeStaticPath(urlPath);
  if(!file){res.writeHead(404,{"Content-Type":"text/plain; charset=utf-8"});res.end("Not found");return;}
  res.writeHead(200,{"Content-Type":mime(file),"Content-Length":fs.statSync(file).size,
    "Cache-Control":file.endsWith("index.html")?"no-store":"public, max-age=31536000, immutable",
    "X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY"});
  if(req.method==="HEAD"){res.end();return;}
  fs.createReadStream(file).pipe(res);
}
function proxy(req,res){
  const headers={...req.headers,host:req.headers.host||`127.0.0.1:${publicPort}`,
    "x-forwarded-host":req.headers.host||`127.0.0.1:${publicPort}`,
    "x-forwarded-proto":req.headers["x-forwarded-proto"]||"http",
    "x-forwarded-for":[req.headers["x-forwarded-for"],req.socket.remoteAddress].filter(Boolean).join(", ")};
  for(const key of ["connection","proxy-connection","keep-alive","upgrade","proxy-authenticate","proxy-authorization"])delete headers[key];
  const upstream=http.request({hostname:"127.0.0.1",port:backendPort,path:req.url,method:req.method,headers},response=>{
    res.writeHead(response.statusCode||502,response.headers);response.pipe(res);
  });
  upstream.on("error",error=>{console.error("[SIFO Next] API proxy:",error.message);if(!res.headersSent)sendJson(res,502,{error:"Backend SIFO Next belum siap."});else res.destroy(error);});
  req.pipe(upstream);
}
const server=http.createServer(async(req,res)=>{
  const url=new URL(req.url||"/","http://sifo-next.local");
  if(url.pathname==="/healthz"&&req.method==="GET"){sendJson(res,backend.exitCode===null?200:503,{ok:backend.exitCode===null,frontend:"nodejs",backend:backend.exitCode===null});return;}
  if((url.pathname==="/"||url.pathname==="/index.html"||url.pathname.startsWith("/assets/"))&&(req.method==="GET"||req.method==="HEAD")){await serveStatic(req,res,url.pathname);return;}
  proxy(req,res);
});
async function shutdown(signal){
  if(stopping)return;stopping=true;console.log(`[SIFO Next] Shutdown ${signal}`);
  server.close();backend.kill("SIGTERM");
  const force=setTimeout(()=>backend.kill("SIGKILL"),6000);force.unref();
}
process.on("SIGTERM",()=>shutdown("SIGTERM"));
process.on("SIGINT",()=>shutdown("SIGINT"));
try{
  await waitBackend();
  server.listen(publicPort,bindHost,()=>console.log(`[SIFO Next] Node.js gateway http://${bindHost}:${publicPort} → Django 127.0.0.1:${backendPort}`));
}catch(error){console.error("[SIFO Next] Startup gagal:",error.message);backend.kill("SIGTERM");process.exit(1);}
