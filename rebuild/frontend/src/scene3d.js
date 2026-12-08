import * as pc from "playcanvas";

/* SIFO Next procedural 3D environment — PlayCanvas Engine 2.24.3.
   Locally bundled; prefers WebGPU and falls back to WebGL2. */
let activeDispose=null;

export async function initScene(){
 const canvas=document.getElementById("sifo-playcanvas-bg");
 if(!canvas)return()=>{};
 activeDispose?.();activeDispose=null;
 const reduced=window.matchMedia?.("(prefers-reduced-motion: reduce)").matches??false;
 const lowPower=Boolean(reduced||window.innerWidth<760||(navigator.deviceMemory&&navigator.deviceMemory<=4));
 let device=null,app=null,disposed=false;
 try{
  device=await pc.createGraphicsDevice(canvas,{
   deviceTypes:[pc.DEVICETYPE_WEBGPU,pc.DEVICETYPE_WEBGL2],
   antialias:!lowPower,alpha:true,depth:true,stencil:false,powerPreference:"high-performance"
  });
  device.maxPixelRatio=Math.min(window.devicePixelRatio||1,lowPower?1:1.6);
  const options=new pc.AppOptions();
  options.graphicsDevice=device;
  options.componentSystems=[pc.RenderComponentSystem,pc.CameraComponentSystem,pc.LightComponentSystem];
  app=new pc.AppBase(canvas);app.init(options);
  app.setCanvasFillMode(pc.FILLMODE_FILL_WINDOW);app.setCanvasResolution(pc.RESOLUTION_AUTO);
  app.scene.ambientLight=new pc.Color(.18,.22,.32);

  const camera=new pc.Entity("sifo-camera");
  camera.addComponent("camera",{clearColor:new pc.Color(.008,.016,.034,0),fov:47,nearClip:.1,farClip:100,priority:-1});
  camera.setPosition(0,2.4,18);camera.lookAt(0,0,0);app.root.addChild(camera);

  const light=(name,color,intensity,angles)=>{
   const e=new pc.Entity(name);e.addComponent("light",{type:"directional",color:new pc.Color(...color),intensity,castShadows:false});
   e.setEulerAngles(...angles);app.root.addChild(e);
  };
  light("sifo-key-light",[.38,.82,1],1.35,[42,28,0]);
  light("sifo-fill-light",[.48,.28,1],.55,[-28,-138,0]);

  const mat=(name,diffuse,emissive,metalness=.55,gloss=.72)=>{
   const m=new pc.StandardMaterial();m.name=name;m.diffuse=new pc.Color(...diffuse);m.emissive=new pc.Color(...emissive);
   m.metalness=metalness;m.gloss=gloss;m.useMetalness=true;m.update();return m;
  };
  const cyan=mat("SIFO cyan alloy",[.025,.16,.22],[.015,.34,.48],.8);
  const ice=mat("SIFO ice core",[.08,.24,.34],[.08,.62,.92],.45,.9);
  const violet=mat("SIFO violet alloy",[.12,.055,.25],[.25,.06,.56],.72);
  const blue=mat("SIFO deep blue alloy",[.025,.07,.2],[.025,.16,.5],.8);
  const dark=mat("SIFO graphite",[.012,.025,.045],[.004,.018,.03],.5,.4);
  const gridMat=mat("SIFO floor grid",[.012,.028,.045],[.008,.045,.075],.25,.4);
  const add=(name,type,material,pos,scale,parent=app.root)=>{
   const e=new pc.Entity(name);e.addComponent("render",{type,material});e.setLocalPosition(...pos);e.setLocalScale(...scale);parent.addChild(e);return e;
  };

  add("sifo-arena-floor","plane",dark,[0,-2.65,-1],[34,1,34]);
  for(let i=-12;i<=12;i++){
   const m=i%4===0?cyan:gridMat;
   add("grid-x-"+i,"box",m,[i*1.25,-2.62,-1],[.012,.008,30]);
   add("grid-z-"+i,"box",m,[0,-2.62,i*1.25-1],[30,.008,.012]);
  }

  const reactor=new pc.Entity("sifo-reactor");reactor.setLocalPosition(0,.1,-.5);app.root.addChild(reactor);
  add("reactor-shell","sphere",dark,[0,0,0],[2.35,2.35,2.35],reactor);
  add("reactor-inner-core","sphere",ice,[0,0,0],[.76,.76,.76],reactor);
  add("reactor-shell-ring","torus",cyan,[0,0,0],[2.95,2.95,2.95],reactor);
  const ringA=add("reactor-orbit-a","torus",violet,[0,0,0],[4.25,4.25,4.25],reactor);ringA.setLocalEulerAngles(42,0,18);
  const ringB=add("reactor-orbit-b","torus",blue,[0,0,0],[5.05,5.05,5.05],reactor);ringB.setLocalEulerAngles(72,24,0);
  const ringC=add("reactor-orbit-c","torus",ice,[0,0,0],[5.75,5.75,5.75],reactor);ringC.setLocalEulerAngles(12,64,42);

  const orbiters=[],count=lowPower?4:7;
  for(let i=0;i<count;i++){
   const pivot=new pc.Entity("sifo-orbit-pivot-"+i);app.root.addChild(pivot);
   const angle=Math.PI*2*i/count,radius=4.7+(i%3)*.62;
   const drone=add("sifo-drone-"+i,i%2?"box":"sphere",i%2?violet:cyan,
    [Math.cos(angle)*radius,Math.sin(i*1.8)*1.05,Math.sin(angle)*radius-.5],
    i%2?[.34,.34,.34]:[.24,.24,.24],pivot);
   orbiters.push({pivot,drone,angle,radius});
  }

  const monoliths=[],pylonCount=lowPower?5:9;
  for(let i=0;i<pylonCount;i++){
   const a=Math.PI*2*i/pylonCount,h=1.25+(i%3)*.48;
   const p=add("sifo-monolith-"+i,"box",i%2?blue:violet,[Math.cos(a)*10.8,-1.85+h*.5,Math.sin(a)*10.8-1],[.16,h,.16]);
   p.setLocalEulerAngles(0,-a*57.2958,0);monoliths.push({entity:p,height:h});
  }

  let seed=918273;const random=()=>{seed=seed*16807%2147483647;return(seed-1)/2147483646;};
  const stars=[],starCount=lowPower?34:88;
  for(let i=0;i<starCount;i++){
   const size=.018+random()*.025,y=(random()-.5)*15;
   const e=add("sifo-star-"+i,"sphere",i%5===0?violet:(i%3===0?ice:blue),
    [(random()-.5)*34,y,-5-random()*28],[size,size,size]);
   stars.push({entity:e,phase:random()*Math.PI*2,baseY:y});
  }

  let elapsed=0;
  app.on("update",dt=>{
   if(disposed||document.hidden||reduced)return;
   elapsed+=Math.min(dt,.05);reactor.rotate(0,dt*7.5,dt*1.1);
   ringA.rotate(dt*2.4,dt*3.1,0);ringB.rotate(-dt*1.4,dt*2.1,dt*.7);ringC.rotate(dt*.8,-dt*1.7,dt*1.3);
   orbiters.forEach(({pivot,drone,angle,radius},i)=>{
    const a=angle+elapsed*(.18+i*.012);pivot.setLocalPosition(0,0,0);
    drone.setLocalPosition(Math.cos(a)*radius,Math.sin(elapsed*.8+i)*1.2,Math.sin(a)*radius-.5);
    drone.rotate(dt*24,dt*31,dt*18);
   });
   if(!lowPower)stars.forEach(({entity,phase,baseY})=>{
    const p=entity.getLocalPosition();entity.setLocalPosition(p.x,baseY+Math.sin(elapsed*1.25+phase)*.16,p.z);
   });
   monoliths.forEach(({entity,height},i)=>entity.setLocalScale(.16,height*(.92+(Math.sin(elapsed*1.35+i)+1)*.05),.16));
  });

  app.start();canvas.hidden=false;app.resizeCanvas();
  const resize=()=>app.resizeCanvas();window.addEventListener("resize",resize,{passive:true});
  const dispose=()=>{
   if(disposed)return;disposed=true;window.removeEventListener("resize",resize);
   app.off("update");app.destroy();activeDispose=null;
  };
  activeDispose=dispose;return dispose;
 }catch(error){
  console.warn("[SIFO 3D] PlayCanvas initialization failed; UI remains available:",error);
  canvas.hidden=true;try{app?.destroy();if(!app)device?.destroy();}catch{}
  return()=>{};
 }
}
