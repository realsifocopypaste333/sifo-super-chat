# SIFO Next frontend

This frontend is plain JavaScript and CSS with no runtime or build dependencies. It uses no CDN, remote font, analytics, external UI framework, or network-loaded component.

## Build completely offline

```sh
sh build.sh
```

The build copies the checked-in UI assets into `dist/`; Node.js, npm, Vite, and internet access are not required. The application expects the Django adapter mounted at `/api/next/` and an authenticated same-origin Django session with CSRF cookie support.

All page controls call the SIFO Next API. Modules without an implemented backend operation are deliberately labeled as status/diagnostic-only rather than presented as working features.
