import { defineConfig } from "vite";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const PLAYCANVAS_SOURCE_MARKER = "/node_modules/playcanvas/build/playcanvas/src/";

// PlayCanvas publishes an ESM module tree. Split it by source subsystem so the
// decorative 3D renderer remains lazy-loaded and no generated JS chunk exceeds
// Vite's default 500 kB warning threshold.
function manualPlayCanvasChunks(id) {
  const normalizedId = id.replace(/\\/g, "/");
  const markerIndex = normalizedId.lastIndexOf(PLAYCANVAS_SOURCE_MARKER);
  if (markerIndex === -1) return undefined;

  const relativePath = normalizedId.slice(markerIndex + PLAYCANVAS_SOURCE_MARKER.length);
  const pathParts = relativePath.split("/").filter(Boolean);
  const directories = pathParts.slice(0, -1);
  const bucket = directories.length >= 3
    ? directories.slice(0, 3)
    : directories.length > 0
      ? [...directories, "root"]
      : ["root"];

  return `playcanvas-${bucket.join("-")}`;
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
