import { defineConfig } from "vite";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));

// Keep Rollup's native PlayCanvas dependency graph intact. The 3D scene is
// already lazy-loaded from main.jsx; manual subsystem chunks introduce circular
// dependencies between graphics core/backends and renderer/material modules.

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
        assetFileNames: (asset) => asset.name?.endsWith(".css") ? "app.css" : "assets/[name][extname]"
      }
    }
  }
});
