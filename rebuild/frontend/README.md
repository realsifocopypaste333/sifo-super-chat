# SIFO Next frontend

The frontend uses vanilla JavaScript/CSS and the locally bundled PlayCanvas Engine. No CDN, remote font, analytics, or network-loaded UI component is used at runtime.

## Build

Node.js 18+ and npm are required for the build. The pinned dependency lockfile is used by `npm ci`.

```sh
sh build.sh
```

The generated `dist/` directory contains the complete browser bundle, including PlayCanvas. The Node.js gateway serves this directory and does not need npm packages at runtime.

The application expects the Django adapter at `/api/next/` and an authenticated same-origin Django session with CSRF cookie support. Page logic and API actions remain in `src/main.js`; the PlayCanvas scene is an independent decorative layer and does not intercept workspace input.

All ten workspace sections retain their existing API operations. Modules without an implemented backend operation remain explicitly labeled as status/diagnostic-only.
