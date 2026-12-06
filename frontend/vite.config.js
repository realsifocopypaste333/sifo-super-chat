import { defineConfig } from "vite";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const PLAYCANVAS_SOURCE_MARKER = "/node_modules/playcanvas/build/playcanvas/src/";

// Split only PlayCanvas subsystems that the decorative scene actually retains.
// Unused package directories stay tree-shaken instead of creating empty chunks.
function manualPlayCanvasChunks(id) {
  const normalizedId = id.replace(/\\/g, "/");
  const markerIndex = normalizedId.lastIndexOf(PLAYCANVAS_SOURCE_MARKER);
  if (markerIndex === -1) return undefined;

  const modulePath = normalizedId.slice(markerIndex + PLAYCANVAS_SOURCE_MARKER.length);

  for (const subsystem of ["webgl", "webgpu", "shader-chunks"]) {
    if (modulePath.startsWith(`platform/graphics/${subsystem}/`)) {
      return `playcanvas-platform-graphics-${subsystem}`;
    }
  }

  const graphicsRemainder = modulePath.slice("platform/graphics/".length);
  if (
    modulePath.startsWith("platform/graphics/") &&
    graphicsRemainder.length > 0 &&
    !graphicsRemainder.includes("/")
  ) {
    return "playcanvas-platform-graphics-core";
  }

  for (const component of ["camera", "light", "render"]) {
    if (modulePath.startsWith(`framework/components/${component}/`)) {
      return `playcanvas-framework-components-${component}`;
    }
  }

  for (const shaderLanguage of ["glsl", "wgsl"]) {
    if (modulePath.startsWith(`scene/shader-lib/${shaderLanguage}/`)) {
      return `playcanvas-scene-shader-lib-${shaderLanguage}`;
    }
  }

  if (modulePath.startsWith("scene/materials/")) return "playcanvas-scene-materials";
  if (modulePath.startsWith("scene/renderer/")) return "playcanvas-scene-renderer";

  // Unmatched PlayCanvas modules stay in the lazy scene entry's normal chunk.
  return undefined;
}

export default defineConfig({
  root: ".",
  base: "/static/brain_app/frontend/",
  build: {
    outDir: resolve(__dirname, "../brain_app/static/brain_app/frontend"),
    emptyOutDir: true,
    sourcemap: false,
    rollupOptions: {
      input: {
        app: resolve(__dirname, "index.html"),
        scene3d: resolve(__dirname, "src/scene3d.js")
      },
      output: {
        entryFileNames: (chunk) => chunk.name === "scene3d" ? "scene3d.js" : "app.js",
        chunkFileNames: "chunks/[name].js",
        assetFileNames: (asset) => asset.name?.endsWith(".css") ? "app.css" : "assets/[name][extname]",
        manualChunks: manualPlayCanvasChunks
      }
    }
  }
});
