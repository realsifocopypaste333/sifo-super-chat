import {defineConfig} from "vite";
import {fileURLToPath} from "node:url";
import {dirname,resolve} from "node:path";
const root=dirname(fileURLToPath(import.meta.url));
export default defineConfig({
  root,
  base:"/",
  build:{
    outDir:resolve(root,"dist"),
    emptyOutDir:true,
    sourcemap:false,
    target:"es2022",
    rollupOptions:{output:{
      entryFileNames:"assets/[name]-[hash].js",
      chunkFileNames:"assets/[name]-[hash].js",
      assetFileNames:"assets/[name]-[hash][extname]"
    }}
  }
});
