import { defineConfig } from "vite";
import { resolve } from "node:path";

export default defineConfig({
  root: ".",
  base: "/static/brain_app/frontend/",
  build: {
    outDir: resolve(__dirname, "../brain_app/static/brain_app/frontend"),
    emptyOutDir: true,
    sourcemap: false,
    rollupOptions: {
      output: {
        entryFileNames: "app.js",
        chunkFileNames: "chunks/[name].js",
        assetFileNames: (asset) => asset.name?.endsWith(".css") ? "app.css" : "assets/[name][extname]"
      }
    }
  }
});
