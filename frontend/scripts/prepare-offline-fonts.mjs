import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const catalogPath = path.join(root, "src", "tts-fonts.json");
const outputDir = path.join(root, "public", "fonts", "tts");
const cssPath = path.join(root, "src", "generated-tts-fonts.css");
const fonts = JSON.parse(await fs.readFile(catalogPath, "utf8"));
await fs.mkdir(outputDir, { recursive: true });

const slug = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const cssRules = [];
let downloaded = 0;
let available = 0;
let cursor = 0;

async function prepareFont(family) {
  const file = \`\${slug(family)}.woff2\`;
  const destination = path.join(outputDir, file);
  try {
    let exists = false;
    try { const st = await fs.stat(destination); exists = st.size > 1000; } catch {}
    if (!exists) {
      const query = encodeURIComponent(family).replace(/%20/g, "+");
      const cssUrl = \`https://fonts.googleapis.com/css2?family=\${query}:wght@400&display=swap\`;
      const cssResponse = await fetch(cssUrl, {
        headers: { "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36" }
      });
      if (!cssResponse.ok) throw new Error(\`Google Fonts CSS HTTP \${cssResponse.status}\`);
      const remoteCss = await cssResponse.text();
      const blocks = [...remoteCss.matchAll(/@font-face\s*\{([^}]+)\}/g)].map(m => m[1]);
      const latin = blocks.find(block => /U\+0000-00FF/i.test(block)) || blocks[blocks.length - 1];
      const source = latin?.match(/src:\s*url\((https:\/\/[^)]+)\)\s*format\(['"]woff2['"]\)/i)?.[1]
        || latin?.match(/src:\s*url\((https:\/\/[^)]+)\)/i)?.[1];
      if (!source) throw new Error("URL font Latin WOFF2 tidak ditemukan");
      const fontResponse = await fetch(source);
      if (!fontResponse.ok) throw new Error(\`Font HTTP \${fontResponse.status}\`);
      const bytes = Buffer.from(await fontResponse.arrayBuffer());
      if (bytes.length < 1000) throw new Error("File font kosong/tidak valid");
      await fs.writeFile(destination, bytes);
      downloaded++;
    }
    cssRules.push(\`@font-face{font-family:"\${family.replace(/["\\]/g, "")}";src:url("/static/brain_app/frontend/fonts/tts/\${file}") format("woff2");font-style:normal;font-weight:400;font-display:swap}\`);
    available++;
  } catch (error) {
    console.warn(\`[offline-fonts] \${family}: \${error.message}\`);
  }
}

async function worker() {
  while (cursor < fonts.length) {
    const index = cursor++;
    await prepareFont(fonts[index]);
  }
}
await Promise.all(Array.from({ length: 6 }, worker));
await fs.writeFile(cssPath, cssRules.join("\n") + "\n");
console.log(\`[offline-fonts] \${available}/\${fonts.length} font lokal tersedia; \${downloaded} font baru diunduh.\`);
if (available === 0) {
  console.warn("[offline-fonts] Tidak ada font lokal. Pilihan font memakai system-font fallback; jalankan perintah ini sekali saat internet tersedia untuk mengunduh font.");
}
