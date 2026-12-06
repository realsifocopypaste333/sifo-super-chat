import {ArcRotateCamera} from "@babylonjs/core/Cameras/arcRotateCamera.js";
import {Engine} from "@babylonjs/core/Engines/engine.js";
import {Scene} from "@babylonjs/core/scene.js";
import {GlowLayer} from "@babylonjs/core/Layers/glowLayer.js";
import {HemisphericLight} from "@babylonjs/core/Lights/hemisphericLight.js";
import {DirectionalLight} from "@babylonjs/core/Lights/directionalLight.js";
import {Color3,Color4} from "@babylonjs/core/Maths/math.color.js";
import {Vector3} from "@babylonjs/core/Maths/math.vector.js";
import {MeshBuilder} from "@babylonjs/core/Meshes/meshBuilder.js";
import {TransformNode} from "@babylonjs/core/Meshes/transformNode.js";
import {StandardMaterial} from "@babylonjs/core/Materials/standardMaterial.js";
import "@babylonjs/core/Meshes/Builders/groundBuilder.js";
import "@babylonjs/core/Meshes/Builders/sphereBuilder.js";
import "@babylonjs/core/Meshes/Builders/torusBuilder.js";
import "@babylonjs/core/Meshes/Builders/torusKnotBuilder.js";
import "@babylonjs/core/Meshes/Builders/polyhedronBuilder.js";
import "@babylonjs/core/Meshes/Builders/boxBuilder.js";
import "@babylonjs/core/Meshes/Builders/linesBuilder.js";

/* Babylon.js 8 local bundle: generated geometry only, no CDN or remote textures. */
let activeDispose=null;
export function initScene(){
 const canvas=document.getElementById("sifo-babylon-bg");
 if(!canvas||!Engine.isSupported())return()=>{};
 if(activeDispose){activeDispose();activeDispose=null;}
 const reduced=window.matchMedia?.("(prefers-reduced-motion: reduce)").matches??false;
 const lowPower=Boolean(reduced||window.innerWidth<700||(navigator.deviceMemory&&navigator.deviceMemory<=4));
 let engine;
 try{engine=new Engine(canvas,!lowPower,{alpha:true,antialias:!lowPower,stencil:false,preserveDrawingBuffer:false,powerPreference:"high-performance",adaptToDeviceRatio:true});}
 catch(error){console.warn("[SIFO 3D] Babylon engine unavailable:",error);canvas.hidden=true;return()=>{};}
 canvas.hidden=false;
 const scene=new Scene(engine);scene.clearColor=new Color4(.006,.012,.027,0);
 const camera=new ArcRotateCamera("sifo-camera",-Math.PI/2.25,1.18,18,new Vector3(0,.1,0),scene);
 camera.lowerRadiusLimit=15;camera.upperRadiusLimit=22;camera.inputs.clear();
 const hemi=new HemisphericLight("sifo-hemi",new Vector3(0,1,0),scene);hemi.intensity=.75;
 const key=new DirectionalLight("sifo-key",new Vector3(-.4,-1,.55),scene);key.position=new Vector3(8,12,-8);key.intensity=.7;
 if(!lowPower){const glow=new GlowLayer("sifo-glow",scene,{blurKernelSize:32});glow.intensity=.48;}
 const mat=(name,diffuse,emissive,alpha=1)=>{const m=new StandardMaterial(name,scene);m.diffuseColor=diffuse;m.emissiveColor=emissive;m.specularColor=new Color3(.6,.8,1);m.alpha=alpha;return m;};
 const cyan=mat("reactor-cyan",new Color3(.02,.24,.34),new Color3(.02,.62,.82));
 const violet=mat("reactor-violet",new Color3(.16,.07,.34),new Color3(.36,.13,.8));
 const blue=mat("reactor-blue",new Color3(.02,.1,.27),new Color3(.04,.26,.72));
 const gridMat=mat("arena-grid",new Color3(.015,.04,.07),new Color3(.015,.09,.15),.36);
 const world=new TransformNode("sifo-world",scene);
 const floor=MeshBuilder.CreateGround("sifo-ground",{width:48,height:48,subdivisions:1},scene);floor.position.y=-2.7;floor.material=gridMat;floor.parent=world;
 const lines=[];for(let i=-16;i<=16;i++){const n=i*1.5;lines.push([new Vector3(n,-2.68,-24),new Vector3(n,-2.68,24)],[new Vector3(-24,-2.68,n),new Vector3(24,-2.68,n)]);}
 const grid=MeshBuilder.CreateLineSystem("sifo-grid",{lines},scene);grid.color=new Color3(.02,.23,.34);grid.alpha=.3;grid.parent=world;
 const reactor=new TransformNode("sifo-reactor",scene);reactor.parent=world;
 const shell=MeshBuilder.CreateSphere("reactor-shell",{diameter:2.05,segments:lowPower?20:40},scene);shell.material=mat("shell-material",new Color3(.015,.07,.12),new Color3(.02,.18,.25));shell.parent=reactor;
 const core=MeshBuilder.CreateSphere("reactor-core",{diameter:.78,segments:lowPower?12:28},scene);core.material=cyan;core.parent=reactor;
 const knot=MeshBuilder.CreateTorusKnot("reactor-knot",{radius:1.55,tube:.04,radialSegments:lowPower?48:120,tubularSegments:10,p:2,q:3},scene);knot.material=cyan;knot.parent=reactor;
 const ringA=MeshBuilder.CreateTorus("ring-a",{diameter:5.1,thickness:.03,tessellation:96},scene);ringA.material=violet;ringA.rotation.x=Math.PI*.37;ringA.parent=reactor;
 const ringB=MeshBuilder.CreateTorus("ring-b",{diameter:6.2,thickness:.02,tessellation:112},scene);ringB.material=blue;ringB.rotation.x=Math.PI*.62;ringB.rotation.y=.38;ringB.parent=reactor;
 const drones=[];const droneCount=lowPower?3:6;
 for(let i=0;i<droneCount;i++){const pivot=new TransformNode("drone-orbit-"+i,scene);pivot.parent=world;const drone=MeshBuilder.CreatePolyhedron("drone-"+i,{type:2,size:.22},scene);drone.material=i%2?violet:cyan;drone.position.set(4.4,Math.sin(i*1.7)*.6,0);drone.parent=pivot;drones.push({pivot,drone,phase:i*Math.PI*2/droneCount});}
 let seed=741;const random=()=>{seed=(seed*16807)%2147483647;return(seed-1)/2147483646;};
 const stars=[];const starCount=lowPower?45:120;
 for(let i=0;i<starCount;i++){const star=MeshBuilder.CreateSphere("star-"+i,{diameter:.025+random()*.035,segments:6},scene);star.position.set((random()-.5)*36,(random()-.5)*18,-5-random()*22);star.material=i%4===0?violet:(i%3===0?blue:cyan);stars.push({mesh:star,phase:random()*6.28});}
 const pylons=[];for(let i=0;i<(lowPower?5:10);i++){const a=i/(lowPower?5:10)*Math.PI*2;const p=MeshBuilder.CreateBox("pylon-"+i,{width:.13,height:1.1+(i%3)*.35,depth:.13},scene);p.position.set(Math.cos(a)*10.2,-1.9,Math.sin(a)*10.2-2);p.material=i%2?violet:blue;pylons.push(p);}
 const resize=()=>engine.resize();const observer=typeof ResizeObserver!=="undefined"?new ResizeObserver(resize):null;observer?.observe(canvas);window.addEventListener("resize",resize,{passive:true});
 let frame=0;scene.onBeforeRenderObservable.add(()=>{if(reduced||document.hidden)return;const t=performance.now()*.00032;reactor.rotation.y=t*.42;reactor.rotation.x=Math.sin(t)*.06;knot.rotation.z=-t*.75;ringA.rotation.z=t*.22;ringB.rotation.y=t*.18;drones.forEach(({pivot,drone,phase})=>{pivot.rotation.y=t*.38+phase;drone.rotation.x=t+phase;drone.rotation.z=t*.7;});if(!lowPower)stars.forEach(({mesh,phase})=>{mesh.position.y+=Math.sin(t*2+phase)*.0005;});pylons.forEach((p,i)=>{p.scaling.y=.85+(Math.sin(t*2+i)+1)*.1;});});
 const render=()=>{if(!document.hidden){scene.render();frame++;}};
 engine.runRenderLoop(render);
 const visibility=()=>{if(document.hidden)engine.stopRenderLoop(render);else engine.runRenderLoop(render);};
 document.addEventListener("visibilitychange",visibility);
 const dispose=()=>{observer?.disconnect();window.removeEventListener("resize",resize);document.removeEventListener("visibilitychange",visibility);engine.stopRenderLoop();scene.dispose();engine.dispose();};
 activeDispose=dispose;return dispose;
}
