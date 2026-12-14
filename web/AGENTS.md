# ATL website — Phases 5 and 6

- Owner: **Batyr**. Read `../docs/atl-work-split.md`, `../docs/atl-plan-draft.md`, `../docs/web-stack.md`, and (for O1–O7) `ops/README.md` before picking a task; update the task's status and notes as work progresses.
- Work inside `web/`. This is a React/TypeScript app using Vinext and Vite, with a Cloudflare Worker hosting target. Use Node 24 LTS (minimum 22.13.0), the committed npm lockfile, and the commands in `README.md`.
- Run `npm run typecheck`, `npm run build`, and then `npm run check:league` (tests the built Worker with in-memory D1/R2) for app changes. That check reads `../harness/fixtures/scenario-v1.json`, and `lib/scenario.ts` mirrors `../harness/scenario.py`. Check relevant interactions and narrow/mobile layouts when UI changes. Do not commit generated builds, node_modules, credentials, or tool runtime state.
- `npm run demo` (builds, then `scripts/demo.mjs` on port 8790; media in `scripts/demo-assets/`) serves **synthetic** fights with real model names (Claude Haiku, Gemini Flash, Mistral Small) but made-up bets, records and results, including finished ones. Do not present them as real performance. It is not the shared F1 fixture or an engine integration. Do not mark W4/W6/W9/W11/W12 complete using invented data. Coordinate the versioned fixture with its owners.
- The league has play tokens only. Never introduce real-money payments. Do not invent live matches, pools, model results, dates, or benchmark claims.
- Preserve the distinction between public plans and private results/media until their scheduled release (market cards and the home page show a winner only once the fight has a `result` settlement and its start has passed; `check:league` asserts this). Betting is implemented: it must keep closing on the server and using a transactional, idempotent ledger; browser-local state is not authoritative.
- No Site or external database is registered yet. Preserve `.openai/hosting.json` and the `sites()` build integration. Do not infer that a working local build authorizes a Git push or public launch.
- Do not alter Phase 1–4 implementation or make their TBD product decisions as part of a website task. Any new backend dependency or hosting change should be documented for the team.
- Styling: color and font variables are in `app/globals.css`, with the dark palette written twice (system preference and `data-theme="dark"`). The `/demo` entry page in `scripts/demo.mjs` hardcodes its own copy of the colors.
- `check:league` and `npm run demo` apply only the migrations listed in `migrateLocal` in `scripts/local-worker.mjs` (currently `0001_league.sql` and `0002_models.sql`). A new migration must be added there. Its splitter breaks statements at blank lines before `CREATE ` or `INSERT `, so keep trigger bodies free of blank lines.
- Models are first-class: the `models` table (migration 0002) is filled by triggers on `fights.axis_model`/`allies_model`, and `/models/[slug]` profiles plus the leaderboard's model standings read it. Keep model identifiers stable: fight IDs and records key on them.

## Repository-root demo

[`../demo/run_e2e.py`](../demo/README.md) runs this site under `wrangler dev` from `dist/` (rebuild after changes) on port 8788, with `ATL_INTERNAL=1` (single-fight card), a dummy ops token and its own D1/R2 state outside the repo. No test covers it. It depends on:

- the `/api/account`, `/api/admin`, `/api/bets`, `/api/ops`, `/api/media` and `/api/health` contracts, the `DB` binding, the `atl-media` bucket and the `maps/` and `replays/` keys;
- direct SQL on its local database: it makes an admin (`users.role`), finds the fight, and moves `fights.starts_at`, `cards.starts_at` and `plans.published_at` to skip the waiting periods (it reads `staged_results` and `settlements`). It calls the claim endpoint to run the scheduler tick.

The website steps are the same in `--mock` and `--real`. Schema, route or form changes can break the script.
