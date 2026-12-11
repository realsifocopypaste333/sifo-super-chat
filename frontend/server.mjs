import express from "express";
import { createProxyMiddleware } from "http-proxy-middleware";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
import fs from "node:fs";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const built = path.join(root, "brain_app", "static", "brain_app", "frontend");
const djangoStatic = path.join(root, "brain_app", "static");
const python = path.join(root, "venv", "bin", "gunicorn");
const backendPort = Number(process.env.SIFO_DJANGO_PORT || 7780);
const backendBindHost = process.env.SIFO_DJANGO_BIND_HOST || "0.0.0.0";
const publicPort = Number(process.env.WEB_PORT || 7779);
const bindHost = process.env.WEB_BIND_HOST || "0.0.0.0";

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
  "--timeout", "1800", "--bind", `${backendBindHost}:${backendPort}`,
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
  proxyTimeout: 1800000,
  timeout: 1800000,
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
