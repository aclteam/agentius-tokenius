# ATL website

Phase 5, owned by **Batyr**. This first slice completes **W1** (stack, hosting target, and scaffold) and **W14** (landing page). See [the work split](../docs/atl-work-split.md) for the remaining tasks and [the stack decision](../docs/web-stack.md) for rationale.

## Run locally

Use **Node.js 24 LTS** (minimum `22.13.0`) and npm. Check `node --version` and `npm --version` first; Windows can have multiple Node installations, and `npm.cmd` may use the Node executable beside it rather than the first one on `PATH`.

```sh
cd web
npm ci
npm run dev
```

Open the Local URL printed by the server (normally `http://localhost:5173`). To choose a port: `npm run dev -- --port 5174`. The app requires no credentials, database, or engine installation for this slice.

```sh
npm run typecheck
npm run build
npm start
```

`npm start` previews the built Worker locally; it does not deploy. Stop either preview with Ctrl+C. `GET /api/health` returns `{"status":"ok","service":"atl-web"}`; this checks the web process only, not a database or battle runner.

## What is implemented

- Responsive landing page explaining the one-call format, weekly cards, public plans, play tokens, and benchmark limitations.
- An interactive tactical illustration demonstrating opening orders and a conditional fallback. It is explicitly illustrative, not an F1 fixture or engine replay.
- Keyboard-accessible navigation, order buttons, expandable rules, a skip link, and reduced-motion support.
- Server-rendered app routes, a health endpoint, and a Cloudflare Worker production build.

There are no accounts, token balances, bets, model results, or official fight cards yet. The page does not invent scheduled matchups or premiere dates. W2/W3 are the next independent website tasks; fixture-dependent pages start after F1 is agreed with its owners.

## Project layout

| Path | Purpose |
|---|---|
| `app/page.tsx` | Landing page and league copy |
| `app/components/battle-brief.tsx` | Client-side illustrative order selector and tactical map |
| `app/globals.css` | Responsive visual system |
| `app/api/health/route.ts` | Process health check |
| `worker/index.ts` | Production fetch entrypoint |
| `vite.config.ts` | Vinext, Sites, and Cloudflare build integration |
| `.openai/hosting.json` | Optional hosting bindings; no Site is registered yet |
| `scripts/` | Cross-platform framework/profile helpers from the Sites starter |

The package lock pins the dependency tree. `next` supplies the API/types used by the app; Vinext runs and builds it with Vite. Keep the `sites()` build plugin and its MIT license. Unused component kits, sample data/storage code, auth helpers, and connector integrations have been removed from the starter.

## Hosting and future integration

The initial hosting target is a **Cloudflare Worker via Sites**. No Site, database, paid resource, or public deployment has been created. A future deployment must register the Site and persist its returned ID in `.openai/hosting.json`; do not invent an ID. Keep the null storage bindings until W2 selects and configures its database.

Production output is `dist/server/index.js` plus generated Wrangler configuration and client assets. `dist/`, `.vinext/`, `.wrangler/`, `.sites-runtime/`, `node_modules/`, and local environment files are ignored. Do not commit builds, credentials, or local runtime state.

Before W8/W9, agree on draw handling, empty winning pools, refunds across resets, and atomic/idempotent ledger operations. Authentication and public-site access need their own W3 implementation; the starter's development sign-in middleware is disabled and is not an auth solution for this app.

## Verification for this slice

Checked on Windows with Node `24.22.3`: TypeScript check, production Worker build, HTTP 200 for `/` and `/api/health`, and Chrome desktop/400px responsive preview. The example switches between opening/fallback orders, anchor navigation reaches the rules, and the token explanation opens by click and closes with keyboard Space. Production hosting and engine/pipeline integration have not been exercised.
