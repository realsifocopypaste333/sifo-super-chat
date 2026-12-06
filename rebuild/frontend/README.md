# SIFO Next frontend

This is a standalone, offline-asset Vite frontend. It does not replace the existing production frontend until integration and acceptance testing are complete.

## Build

```sh
npm install --no-audit --no-fund
npm run build
```

The application expects the Django adapter mounted at `/api/next/` and an authenticated session with CSRF cookie support. The Vite development server is for static UI work; configure a same-origin reverse proxy to Django for API calls.

No CDN, remote font, analytics, or external UI runtime is used.
