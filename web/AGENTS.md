# ATL website — Phase 5

- Owner: **Batyr**. Read `../docs/atl-work-split.md`, `../docs/atl-plan-draft.md`, and `../docs/web-stack.md` before picking a task; update the task's status and notes as work progresses.
- Work inside `web/`. This is a React/TypeScript app using Vinext and Vite, with a Cloudflare Worker hosting target. Use Node 24 LTS (minimum 22.13.0), the committed npm lockfile, and the commands in `README.md`.
- Run `npm run typecheck` and `npm run build` for app changes. Check relevant interactions and narrow/mobile layouts when UI changes. Do not commit generated builds, node_modules, credentials, or tool runtime state.
- The tactical map/order selector is an illustrative landing-page demonstration, not the shared F1 fixture or an engine integration. Do not mark W4/W6/W9/W11/W12 complete using invented data. Coordinate the versioned fixture with its owners.
- The league has play tokens only. Never introduce real-money payments. Do not invent live matches, pools, model results, dates, or benchmark claims.
- Preserve the distinction between public plans and private results/media until their scheduled release. Future betting must close on the server and use a transactional, idempotent ledger; browser-local state is not authoritative.
- No Site or external database is registered yet. Preserve `.openai/hosting.json` and the `sites()` build integration. Do not infer that a working local build authorizes a Git push or public launch.
- Do not alter Phase 1–4 implementation or make their TBD product decisions as part of a website task. Any new backend dependency or hosting change should be documented for the team.
