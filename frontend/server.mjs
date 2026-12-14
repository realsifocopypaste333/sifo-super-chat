import express from "express";
import { createProxyMiddleware } from "http-proxy-middleware";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
import fs from "node:fs";
import { randomBytes, timingSafeEqual } from "node:crypto";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const built = path.join(root, "brain_app", "static", "brain_app", "frontend");
const djangoStatic = path.join(root, "brain_app", "static");
const python = path.join(root, "venv", "bin", "gunicorn");
const backendPort = Number(process.env.SIFO_DJANGO_PORT || 7780);
const backendBindHost = process.env.SIFO_DJANGO_BIND_HOST || "0.0.0.0";
const publicPort = Number(process.env.WEB_PORT || 7779);
const bindHost = process.env.WEB_BIND_HOST || "0.0.0.0";
// Private local-only bridge between Django media search and the InnerTube client.
process.env.SIFO_YOUTUBE_BRIDGE_TOKEN ||= randomBytes(32).toString("hex");

if (!fs.existsSync(path.join(built, "app.js")) || !fs.existsSync(path.join(built, "index.html"))) {
  console.error("[SIFO] Frontend build tidak ditemukan. Jalankan: npm install --prefix frontend && npm run build --prefix frontend");
  process.exit(1);
}
if (!fs.existsSync(python)) {
  console.error("[SIFO] Gunicorn tidak ditemukan:", python);
  process.exit(1);
}

const backend = spawn(python, [
  "--workers", "1", "--worker-class", "gthread", "--threads", "8",
  "--timeout", "630", "--bind", `${backendBindHost}:${backendPort}`,
  "--access-logfile", "-", "--error-logfile", "-", "core_project.wsgi:application"
], { cwd: root, env: process.env, stdio: ["ignore", "inherit", "inherit"] });

backend.on("error", (error) => {
  console.error("[SIFO] Gagal menjalankan Django/Gunicorn:", error);
  process.exit(1);
});
backend.on("exit", (code, signal) => {
  console.error(`[SIFO] Backend berhenti (code=${code}, signal=${signal || "-"})`);
  if (!shuttingDown) process.exit(code || 1);
});

let shuttingDown = false;
const app = express();
app.disable("x-powered-by");

const youtubeClientPromises = new Map();
const youtubeSearchCache = new Map();
const youtubeSearchInFlight = new Map();
const YOUTUBE_SEARCH_CACHE_TTL_MS = 60_000;

async function getYoutubeInnerTubeClient(clientType) {
  if (!youtubeClientPromises.has(clientType)) {
    const promise = import("youtubei.js")
      .then(({ Innertube }) => Innertube.create({
        client_type: clientType,
        lang: "en",
        location: "ID",
        retrieve_player: false,
        enable_session_cache: true,
      }))
      .catch((error) => {
        youtubeClientPromises.delete(clientType);
        throw error;
      });
    youtubeClientPromises.set(clientType, promise);
  }
  return youtubeClientPromises.get(clientType);
}

function youtubeText(value) {
  if (typeof value === "string") return value;
  if (value && typeof value.text === "string") return value.text;
  if (value && typeof value.toString === "function") {
    const rendered = value.toString();
    return rendered === "[object Object]" ? "" : rendered;
  }
  return "";
}

async function searchYoutubeInnerTube(query, requestedLimit) {
  const limit = Math.max(1, Math.min(Number(requestedLimit) || 30, 50));
  const cacheKey = query.trim().toLocaleLowerCase("en");
  const cached = youtubeSearchCache.get(cacheKey);
  if (cached && cached.expiresAt > Date.now()) {
    return cached.items.slice(0, limit);
  }
  if (youtubeSearchInFlight.has(cacheKey)) {
    return (await youtubeSearchInFlight.get(cacheKey)).slice(0, limit);
  }

  const operation = (async () => {
    let records = [];
    let lastError = null;
    for (const clientType of ["WEB", "ANDROID"]) {
      try {
        const client = await getYoutubeInnerTubeClient(clientType);
        const search = await client.search(query, { type: "video" });
        const batch = Array.from(search?.results || []).filter((video) =>
          /^[A-Za-z0-9_-]{11}$/.test(String(video?.video_id || video?.id || ""))
        );
        if (batch.length > 0) {
          records = batch;
          break;
        }
      } catch (error) {
        lastError = error;
        console.warn("[SIFO] YouTube InnerTube " + clientType + " search failed: " + (error?.name || "Error"));
      }
    }
    if (records.length === 0 && lastError) throw lastError;

    const seen = new Set();
    const items = [];

    for (const video of records) {
      const videoId = String(video?.video_id || video?.id || "").trim();
      if (!/^[A-Za-z0-9_-]{11}$/.test(videoId) || seen.has(videoId)) continue;
      seen.add(videoId);

      const thumbnailList = Array.isArray(video?.thumbnails) ? video.thumbnails : [];
      const thumbnail = thumbnailList
        .slice()
        .reverse()
        .map((entry) => String(entry?.url || ""))
        .find((url) => url.startsWith("https://")) || "";
      const durationValue = video?.duration;
      const duration = typeof durationValue?.text === "string"
        ? durationValue.text
        : youtubeText(durationValue);
      const item = {
        video_id: videoId,
        title: youtubeText(video?.title) || "YouTube video",
        author: String(video?.author?.name || ""),
        description: String(video?.description || video?.description_snippet?.toString?.() || "").slice(0, 1200),
        thumbnail,
        duration,
        published: youtubeText(video?.published),
        view_count: youtubeText(video?.short_view_count || video?.view_count),
      };
      items.push(item);
      if (items.length >= limit) break;
    }

    youtubeSearchCache.set(cacheKey, {
      expiresAt: Date.now() + YOUTUBE_SEARCH_CACHE_TTL_MS,
      items,
    });
    while (youtubeSearchCache.size > 64) {
      youtubeSearchCache.delete(youtubeSearchCache.keys().next().value);
    }
    return items;
  })();

  youtubeSearchInFlight.set(cacheKey, operation);
  try {
    return (await operation).slice(0, limit);
  } finally {
    youtubeSearchInFlight.delete(cacheKey);
  }
}

function hasValidYoutubeBridgeToken(request) {
  const expected = Buffer.from(String(process.env.SIFO_YOUTUBE_BRIDGE_TOKEN || ""));
  const actual = Buffer.from(String(request.get("X-SIFO-YOUTUBE-BRIDGE") || ""));
  return expected.length > 0 && actual.length === expected.length
    && timingSafeEqual(actual, expected);
}

// This endpoint is deliberately private: only the Django child process knows its token.
app.post("/_sifo-internal/youtube/search", express.json({ limit: "8kb" }), async (request, response) => {
  if (!hasValidYoutubeBridgeToken(request)) {
    return response.status(404).end();
  }

  const query = typeof request.body?.query === "string" ? request.body.query.trim() : "";
  if (!query || query.length > 400) {
    return response.status(400).json({ error: "invalid_query" });
  }

  try {
    const limit = request.body?.limit;
    const items = await searchYoutubeInnerTube(query, limit);
    return response.json({ provider: "youtube-innertube", items });
  } catch (error) {
    console.error("[SIFO] YouTube InnerTube search failed: " + (error?.name || "Error"));
    return response.status(503).json({ error: "youtube_inner_tube_unavailable" });
  }
});
app.use("/static/brain_app/frontend", express.static(built, { index: false, fallthrough: true, maxAge: 0, setHeaders: (res) => res.setHeader("Cache-Control", "no-cache") }));
// Django legacy pages reference /static/... from the site root. Serve app static
// assets here because Gunicorn runs with DEBUG=False and does not serve static files.
app.use("/static", express.static(djangoStatic, { index: false, fallthrough: true, maxAge: 0, setHeaders: (res) => res.setHeader("Cache-Control", "no-cache") }));
app.get("/", (_req, res) => res.sendFile(path.join(built, "index.html")));
app.get("/healthz", (_req, res) => res.json({ ok: true, frontend: "node-react-playcanvas", backend: backend.exitCode === null }));
const proxy = createProxyMiddleware({
  target: `http://127.0.0.1:${backendPort}`,
  changeOrigin: false,
  xfwd: true,
  ws: true,
  proxyTimeout: 650000,
  timeout: 650000,
  on: {
    proxyReq(proxyReq, req) {
      proxyReq.setHeader("x-sifo-client-address", req.socket.remoteAddress || "");
    },
    proxyRes(proxyRes) {
      // The legacy Django workspace is intentionally embedded by this same-origin Node UI.
      // Override Django's default X-Frame-Options: DENY without allowing cross-origin framing.
      proxyRes.headers["x-frame-options"] = "SAMEORIGIN";
    },
    error(error, _req, res) {
      console.error("[SIFO] Proxy backend:", error.message);
      if (res && !res.headersSent) res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
      if (res && !res.writableEnded) res.end(JSON.stringify({ error: "Backend SIFO belum siap. Coba lagi sebentar." }));
    }
  }
});
// The React shell embeds the original Django workspace at /legacy/ so all existing API-backed tools remain available.
app.use("/legacy", proxy);
app.use(proxy);
const server = app.listen(publicPort, bindHost, () => {
  console.log(`[SIFO] Cyberpunk Node frontend: http://${bindHost}:${publicPort}`);
  console.log(`[SIFO] Django backend: ${backendBindHost}:${backendPort}`);
});
server.on("upgrade", proxy.upgrade);

function shutdown(signal) {
  if (shuttingDown) return;
  shuttingDown = true;
  console.log(`[SIFO] Shutdown ${signal}`);
  server.close(() => {});
  backend.kill("SIGTERM");
  const force = setTimeout(() => backend.kill("SIGKILL"), 8000);
  force.unref();
  setTimeout(() => process.exit(0), 8500).unref();
}
process.on("SIGTERM", () => shutdown("SIGTERM"));
process.on("SIGINT", () => shutdown("SIGINT"));
