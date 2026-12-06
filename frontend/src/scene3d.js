import { ArcRotateCamera } from "@babylonjs/core/Cameras/arcRotateCamera.js";
import { Engine } from "@babylonjs/core/Engines/engine.js";
import { Scene } from "@babylonjs/core/scene.js";
import { GlowLayer } from "@babylonjs/core/Layers/glowLayer.js";
import { HemisphericLight } from "@babylonjs/core/Lights/hemisphericLight.js";
import { DirectionalLight } from "@babylonjs/core/Lights/directionalLight.js";
import { Color3, Color4 } from "@babylonjs/core/Maths/math.color.js";
import { Vector3 } from "@babylonjs/core/Maths/math.vector.js";
import { MeshBuilder } from "@babylonjs/core/Meshes/meshBuilder.js";
import { TransformNode } from "@babylonjs/core/Meshes/transformNode.js";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial.js";
import "@babylonjs/core/Meshes/Builders/groundBuilder.js";
import "@babylonjs/core/Meshes/Builders/sphereBuilder.js";
import "@babylonjs/core/Meshes/Builders/torusBuilder.js";
import "@babylonjs/core/Meshes/Builders/torusKnotBuilder.js";
import "@babylonjs/core/Meshes/Builders/polyhedronBuilder.js";
import "@babylonjs/core/Meshes/Builders/boxBuilder.js";
import "@babylonjs/core/Meshes/Builders/linesBuilder.js";

/*
 * SIFO Babylon.js scene.
 * A lightweight real-time 3D game-engine environment, bundled locally by Vite.
 * No CDN, remote textures, or external runtime assets are used.
 */
(() => {
  const canvas = document.getElementById("sifo-babylon-bg");
  if (!canvas || !Engine.isSupported()) {
    if (canvas) canvas.hidden = true;
    return;
  }

  let engine;
  try {
    engine = new Engine(canvas, true, {
      alpha: true,
      antialias: true,
      stencil: true,
      preserveDrawingBuffer: false,
      powerPreference: "high-performance"
    });
  } catch (error) {
    console.warn("SIFO Babylon.js engine unavailable:", error);
    canvas.hidden = true;
    return;
  }

  const scene = new Scene(engine);
  scene.clearColor = new Color4(0.008, 0.014, 0.032, 0);
  scene.ambientColor = new Color3(0.18, 0.24, 0.38);

  const camera = new ArcRotateCamera(
    "sifo-camera",
    -Math.PI / 2.2,
    1.18,
    18,
    new Vector3(0, 0.15, 0),
    scene
  );
  camera.lowerRadiusLimit = 15;
  camera.upperRadiusLimit = 22;
  camera.wheelPrecision = 80;
  camera.panningSensibility = 0;
  camera.inputs.clear();

  const hemi = new HemisphericLight("sifo-hemi", new Vector3(0, 1, 0), scene);
  hemi.intensity = 0.72;
  const key = new DirectionalLight("sifo-key", new Vector3(-0.4, -1, 0.55), scene);
  key.position = new Vector3(8, 12, -8);
  key.intensity = 0.8;

  const glow = new GlowLayer("sifo-glow", scene, { blurKernelSize: 48 });
  glow.intensity = 0.62;

  function material(name, color, emissive = color, alpha = 1) {
    const m = new StandardMaterial(name, scene);
    m.diffuseColor = color;
    m.emissiveColor = emissive;
    m.specularColor = new Color3(0.7, 0.85, 1);
    m.alpha = alpha;
    return m;
  }

  const cyan = material("sifo-cyan", new Color3(0.025, 0.34, 0.48), new Color3(0.02, 0.78, 1));
  const violet = material("sifo-violet", new Color3(0.22, 0.08, 0.48), new Color3(0.46, 0.18, 1));
  const blue = material("sifo-blue", new Color3(0.035, 0.15, 0.4), new Color3(0.08, 0.38, 1));
  const coreMat = material("sifo-core", new Color3(0.025, 0.1, 0.17), new Color3(0.12, 0.82, 1));
  const gridMat = material("sifo-grid", new Color3(0.025, 0.08, 0.13), new Color3(0.025, 0.17, 0.28), 0.48);

  const world = new TransformNode("sifo-world", scene);
  const orbital = new TransformNode("sifo-orbital-system", scene);
  orbital.parent = world;

  // A real 3D arena floor with a generated grid (no image texture).
  const floor = MeshBuilder.CreateGround("sifo-arena", { width: 54, height: 54, subdivisions: 1 }, scene);
  floor.position.y = -2.8;
  floor.material = gridMat;
  floor.parent = world;

  const gridLines = [];
  for (let i = -18; i <= 18; i++) {
    const n = i * 1.5;
    gridLines.push([new Vector3(n, -2.77, -27), new Vector3(n, -2.77, 27)]);
    gridLines.push([new Vector3(-27, -2.77, n), new Vector3(27, -2.77, n)]);
  }
  const grid = MeshBuilder.CreateLineSystem("sifo-grid-lines", { lines: gridLines }, scene);
  grid.color = new Color3(0.025, 0.3, 0.43);
  grid.alpha = 0.34;
  grid.parent = world;

  // Central reactor: nested geometry, metallic shell, and animated energy rings.
  const reactor = new TransformNode("sifo-reactor", scene);
  reactor.parent = world;
  const shell = MeshBuilder.CreateSphere("sifo-reactor-shell", { diameter: 2.15, segments: 48 }, scene);
  shell.material = coreMat;
  shell.parent = reactor;
  const core = MeshBuilder.CreateSphere("sifo-reactor-light", { diameter: 0.82, segments: 32 }, scene);
  core.material = cyan;
  core.parent = reactor;

  const knot = MeshBuilder.CreateTorusKnot("sifo-reactor-knot", {
    radius: 1.58,
    tube: 0.045,
    radialSegments: 160,
    tubularSegments: 12,
    p: 2,
    q: 3
  }, scene);
  knot.material = cyan;
  knot.parent = reactor;

  const ringA = MeshBuilder.CreateTorus("sifo-ring-a", { diameter: 5.1, thickness: 0.035, tessellation: 144 }, scene);
  ringA.material = violet;
  ringA.rotation.x = Math.PI * 0.37;
  ringA.parent = reactor;
  const ringB = MeshBuilder.CreateTorus("sifo-ring-b", { diameter: 6.3, thickness: 0.022, tessellation: 160 }, scene);
  ringB.material = blue;
  ringB.rotation.x = Math.PI * 0.62;
  ringB.rotation.y = Math.PI * 0.12;
  ringB.parent = reactor;

  // Six orbital drones with animated 3D movement.
  const drones = [];
  for (let i = 0; i < 6; i++) {
    const pivot = new TransformNode("sifo-drone-orbit-" + i, scene);
    pivot.parent = orbital;
    const drone = MeshBuilder.CreatePolyhedron("sifo-drone-" + i, { type: 2, size: 0.24 }, scene);
    drone.material = i % 2 ? violet : cyan;
    drone.position.x = 4.4 + (i % 2) * 0.7;
    drone.position.y = Math.sin(i * 1.7) * 0.7;
    drone.parent = pivot;
    const beacon = MeshBuilder.CreateSphere("sifo-drone-beacon-" + i, { diameter: 0.09, segments: 12 }, scene);
    beacon.material = blue;
    beacon.position.copyFrom(drone.position);
    beacon.position.y += 0.32;
    beacon.parent = pivot;
    drones.push({ pivot, drone, phase: i * Math.PI / 3 });
  }

  // Procedural starfield made from native Babylon meshes.
  let seed = 741;
  const random = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
  const stars = [];
  for (let i = 0; i < 150; i++) {
    const star = MeshBuilder.CreateSphere("sifo-star-" + i, {
      diameter: 0.025 + random() * 0.045,
      segments: 6
    }, scene);
    star.position.set((random() - 0.5) * 38, (random() - 0.5) * 19, -5 - random() * 24);
    star.material = i % 4 === 0 ? violet : (i % 3 === 0 ? blue : cyan);
    stars.push({ mesh: star, phase: random() * Math.PI * 2 });
  }

  // Distant architectural pylons make the scene read like a game environment.
  const pylons = [];
  for (let i = 0; i < 10; i++) {
    const angle = (i / 10) * Math.PI * 2;
    const pylon = MeshBuilder.CreateBox("sifo-pylon-" + i, {
      width: 0.16,
      height: 1.2 + (i % 3) * 0.45,
      depth: 0.16
    }, scene);
    pylon.position.set(Math.cos(angle) * 10.5, -1.8 + (i % 2) * 0.18, Math.sin(angle) * 10.5 - 2);
    pylon.material = i % 2 ? violet : blue;
    pylons.push(pylon);
  }

  const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  const resize = () => engine.resize();
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  window.addEventListener("resize", resize, { passive: true });

  scene.onBeforeRenderObservable.add(() => {
    if (reducedMotion || document.hidden) return;
    const t = performance.now() * 0.00035;
    reactor.rotation.y = t * 0.42;
    reactor.rotation.x = Math.sin(t * 0.8) * 0.08;
    knot.rotation.z = -t * 0.8;
    ringA.rotation.z = t * 0.24;
    ringB.rotation.y = t * 0.19;
    orbital.rotation.y = -t * 0.18;
    drones.forEach(({ pivot, drone, phase }) => {
      pivot.rotation.y = t * 0.42 + phase;
      drone.rotation.x = t * 1.4 + phase;
      drone.rotation.z = t * 0.9;
    });
    stars.forEach(({ mesh, phase }) => {
      mesh.position.y += Math.sin(t * 3 + phase) * 0.0007;
    });
    pylons.forEach((pylon, i) => {
      pylon.scaling.y = 0.82 + (Math.sin(t * 2 + i) + 1) * 0.12;
    });
  });

  engine.runRenderLoop(() => {
    if (!document.hidden) scene.render();
  });

  const dispose = () => {
    observer.disconnect();
    window.removeEventListener("resize", resize);
    engine.stopRenderLoop();
    scene.dispose();
    engine.dispose();
  };
  window.addEventListener("pagehide", dispose, { once: true });
})();
