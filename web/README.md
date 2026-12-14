# ATL website

The Agentius Tokenius League site serves fight cards, scenarios, timed plans and replays, account balances, play-token betting, weekly predictions, and model records. Batyr owns the website and card operations. See [the work split](../docs/atl-work-split.md) for integration status.

## Run locally

Use Node.js 24 LTS and npm. On Windows, check both versions because `npm.cmd` may use the Node executable beside it.

```sh
cd web
npm ci
npm run typecheck
npm run build
npm run db:local
npm start
```

Open the local URL Wrangler prints. `npm start` and `npm run db:local` share `.wrangler/state`. The database starts empty. `npm run dev` is also available for UI development and uses its own Vite local state. `GET /api/health` is a web process check.

Run `npm run check:league` after the build to verify the production Worker against an isolated, in-memory D1 and R2. The test brings up a local three-fight card, controls its clocks, and checks account sessions, authorization, plan gating, bet gates, payouts, refunds, replay gating, and benchmark/leaderboard publication. The test assets and outputs are synthetic. See [operations](ops/README.md) for the official acceptance flow.

## Local demo

With Node.js 24 and the web dependencies installed, run `npm run demo` from `web/` and open `http://127.0.0.1:8790/demo`. Choose **Sign in as Viewer** to try a prediction or **Sign in as Admin** to review the draft card. The demo uses the fictional fighters, sample cards, and media kept in `scripts/demo.mjs` and `scripts/demo-assets/`.

Click a model name in a matchup or the leaderboard to see its profile. Model standings and profile records are calculated from the released sample fights. The weekly player leaderboard uses the seeded play-token predictions.

The demo seeds simulated bets so the market charts, volumes, and standings respond to local play-token predictions. A fight’s percentages are cumulative shares of staked tokens, grouped into five-minute intervals. The demo serves the built app with separate in-memory storage and a loopback-only entry page. It uses the regular sign-in flow with precreated demo accounts. Restarting resets all demo activity.

## Hosting

The Worker uses a D1 database named `atl-db` bound as `DB` and a private R2 bucket named `atl-media` bound as `BUCKET`. The UUID emitted by the local build is a placeholder. A hosted environment needs real bindings and the migration in [migrations](migrations). Apply it before moving traffic. Preserve the Sites build integration and use the real registered Site ID if deploying with Sites.

Create the first operator through the normal signup form, then promote that exact handle in the correct environment's D1 console.

```sql
UPDATE users SET role = 'admin' WHERE handle = 'actual-operator-handle';
```

Accounts use handle and passphrase authentication, salted scrypt password hashes, and revocable sessions. There is no email recovery in this version. Keep D1 and R2 credentials and `ATL_OPS_TOKEN` in secret storage. The database records incident codes and the Worker enables observability. Optional webhook configuration is documented in [operations](ops/README.md).

## Play tokens

The allowance is 100 play tokens per week. Weeks change at Monday 00:00 UTC. Balances are weekly ledger totals, so unused tokens expire by exclusion from the new week while their transaction history stays available. The first scheduled tick of each week grants the allowance to existing accounts. Signups, account visits and bet placements can grant that week's allowance if the cron has yet to do so. The database enforces at most one grant per user per week.

A user can place one whole-token bet per fight after both plans are public, with a minimum stake of one token. The server and database enforce the fight deadline. Bets and debits commit together. A settled winning pool divides the total stakes proportionally, including the returned stake in the payout. Integer remainders go to the largest fractional shares, with placement time and bet ID breaking ties. Draws, empty winning pools and postponements refund every stake. Credits go into the week they are issued. The leaderboard ranks net settled prediction returns for the current week and excludes refunded bets. Each fight can settle once.

Source directories include `app/` for pages and handlers, `lib/` for the ledger/operations logic, and `worker/` for HTTP and scheduled entry points.

## Public frontend on GitHub Pages

The ATL public preview workflow exports the anonymous markets, events, results,
leaderboard and filter views using an empty local database. It publishes only
`web/dist/pages` under `/agentius-tokenius/`. It has no Cloudflare credentials
and never reads the staging or production databases. Login, predictions,
administration, match media and the league API stay on the Worker.

In the private repository, a Pages manager must select GitHub Actions under
Settings → Pages. If the site is disabled, enable it before running
**Actions → ATL public preview → Run workflow** on main. To test locally after
the website build, run `node --import ./scripts/sites-env.mjs ./scripts/export-pages.mjs`
from web and serve the resulting directory at the project path.
