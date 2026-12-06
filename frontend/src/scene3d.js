/* PlayCanvas renderer is imported by main.jsx and bundled into app.js.
 * Kept as a source module so the scene lifecycle remains isolated from React UI.
 */
import * as pc from "playcanvas";

/* SIFO procedural 3D environment — PlayCanvas Engine 2.24.3.
 * Locally bundled; tries WebGPU first and falls back to WebGL2.
 * No CDN, remote texture, or runtime asset dependency.
 */
let activeDispose=null;

function hexColor(value,fallback){
  const raw=String(value||fallback||"#00e5ff").replace("#","");
  const full=raw.length===3?raw.split("").map(c=>c+c).join(""):raw;
  const n=Number.parseInt(full,16);
  if(!Number.isFinite(n))return new pc.Color(.02,.55,.72);
  return new pc.Color(((n>>16)&255)/255,((n>>8)&255)/255,(n&255)/255);
}

export async function initScene(canvas,prefs={}){
  if(!canvas)return()=>{};
  activeDispose?.();activeDispose=null;
  const reduced=window.matchMedia?.("(prefers-reduced-motion: reduce)").matches??false;
  // Firefox currently uses the conservative WebGL2 path for this decorative scene.
  // Avoid experimental WebGPU device creation and keep its GPU workload deliberately small.
  const isFirefox=/firefox/i.test(navigator.userAgent||"");
  const lowPower=Boolean(isFirefox||reduced||window.innerWidth<760||(navigator.deviceMemory&&navigator.deviceMemory<=4));
  let device=null,app=null,disposed=false,resizeObserver=null;
  try{
    device=await pc.createGraphicsDevice(canvas,{
      deviceTypes:isFirefox?[pc.DEVICETYPE_WEBGL2]:[pc.DEVICETYPE_WEBGPU,pc.DEVICETYPE_WEBGL2],
      antialias:!lowPower,alpha:true,depth:true,stencil:false,powerPreference:"low-power"
    });
    device.maxPixelRatio=Math.min(window.devicePixelRatio||1,lowPower?1:1.6);
    const options=new pc.AppOptions();
    options.graphicsDevice=device;
    options.componentSystems=[pc.RenderComponentSystem,pc.CameraComponentSystem,pc.LightComponentSystem];
    app=new pc.AppBase(canvas);
    app.init(options);
    app.setCanvasFillMode(pc.FILLMODE_FILL_WINDOW);
    app.setCanvasResolution(pc.RESOLUTION_AUTO);
    app.scene.ambientLight=new pc.Color(.18,.22,.32);

    const camera=new pc.Entity("sifo-camera");
    camera.addComponent("camera",{clearColor:new pc.Color(.008,.016,.034,0),fov:47,nearClip:.1,farClip:100,priority:-1});
    camera.setPosition(0,2.4,18);camera.lookAt(0,0,0);app.root.addChild(camera);

    const light=(name,color,intensity,angles)=>{
      const e=new pc.Entity(name);
      e.addComponent("light",{type:"directional",color:new pc.Color(...color),intensity,castShadows:false});
      e.setEulerAngles(...angles);app.root.addChild(e);
    };
    light("sifo-key-light",[.38,.82,1],1.35,[42,28,0]);
    light("sifo-fill-light",[.48,.28,1],.55,[-28,-138,0]);

    const accent=hexColor(prefs.accent,"#00e5ff");
    const secondary=hexColor(prefs.secondary,"#ff2bd6");
    const blend=(a,b,t)=>new pc.Color(a.r*(1-t)+b.r*t,a.g*(1-t)+b.g*t,a.b*(1-t)+b.b*t);
    const mat=(name,diffuse,emissive,metalness=.55,gloss=.72)=>{
      const m=new pc.StandardMaterial();m.name=name;m.diffuse=diffuse;m.emissive=emissive;
      m.metalness=metalness;m.gloss=gloss;m.useMetalness=true;m.update();return m;
    };
    const cyan=mat("SIFO accent alloy",blend(accent,new pc.Color(.02,.16,.22),.68),blend(accent,new pc.Color(.01,.34,.48),.38),.8);
    const ice=mat("SIFO energy core",blend(accent,new pc.Color(.08,.24,.34),.55),blend(accent,new pc.Color(.08,.62,.92),.28),.45,.9);
    const violet=mat("SIFO secondary alloy",blend(secondary,new pc.Color(.12,.055,.25),.68),blend(secondary,new pc.Color(.25,.06,.56),.38),.72);
    const blue=mat("SIFO deep alloy",[.025,.07,.2],[.025,.16,.5],.8);
    const dark=mat("SIFO graphite",[.012,.025,.045],[.004,.018,.03],.5,.4);
    const gridMat=mat("SIFO floor grid",[.012,.028,.045],[.008,.045,.075],.25,.4);
    const add=(name,type,material,pos,scale,parent=app.root)=>{
      const e=new pc.Entity(name);e.addComponent("render",{type,material});
      e.setLocalPosition(...pos);e.setLocalScale(...scale);parent.addChild(e);return e;
    };

    add("sifo-arena-floor","plane",dark,[0,-2.65,-1],[34,1,34]);
    const gridPower=Math.max(0,Math.min(100,Number(prefs.grid??65)))/100;
    const gridSteps=Math.round(8+gridPower*16);
    for(let i=-gridSteps;i<=gridSteps;i++){
      const n=i*(30/(gridSteps*2));
      const material=i%4===0?cyan:gridMat;
      const alphaScale=Math.max(.18,gridPower);
      const x=add("grid-x-"+i,"box",material,[n,-2.62,-1],[.009*alphaScale,.008,30]);
      const z=add("grid-z-"+i,"box",material,[0,-2.62,n-1],[30,.008,.009*alphaScale]);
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
    const requested=Math.max(12,Math.min(180,Number(prefs.particles)||70));
    const starCount=lowPower?Math.max(18,Math.round(requested*.48)):requested;
    const stars=[];
    for(let i=0;i<starCount;i++){
      const size=.018+random()*.025,y=(random()-.5)*15;
      const e=add("sifo-star-"+i,"sphere",i%5===0?violet:(i%3===0?ice:blue),
        [(random()-.5)*34,y,-5-random()*28],[size,size,size]);
      stars.push({entity:e,phase:random()*Math.PI*2,baseY:y});
    }

    let elapsed=0;
    const update=dt=>{
      if(disposed||document.hidden||reduced||prefs.motion===false)return;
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
    };
    app.on("update",update);
    app.start();canvas.hidden=false;app.resizeCanvas();
    const resize=()=>app?.resizeCanvas();
    resizeObserver=new ResizeObserver(resize);
    if(canvas.parentElement)resizeObserver.observe(canvas.parentElement);
    window.addEventListener("resize",resize,{passive:true});
    const dispose=()=>{
      if(disposed)return;disposed=true;window.removeEventListener("resize",resize);
      resizeObserver?.disconnect();app?.off("update",update);app?.destroy();activeDispose=null;
    };
    activeDispose=dispose;return dispose;
  }catch(error){
    console.warn("[SIFO 3D] PlayCanvas initialization failed; UI remains available:",error);
    canvas.hidden=true;
    try{app?.destroy();if(!app)device?.destroy();}catch{}
    return()=>{};
  }
}
