# Phase 5 — Initial web stack

_2026-11-29. Owner: Batyr. Scope: W1 and the W14 landing page._

## Decision

Use a separate `web/` application in this repository, leaving the engine and Python pipeline independent.

| Layer | Initial choice | Reason |
|---|---|---|
| UI | React 19 and TypeScript | Typed components and a small client-side interactive surface |
| Routing/rendering | Vinext with Next.js App Router APIs | Server-rendered pages and route handlers in the supplied Sites starter |
| Build/styles | Vite and Tailwind CSS 4 with authored CSS | A production Worker build and a responsive visual system without a component kit |
| Runtime/hosting | Cloudflare Workers through Sites | Matches the starter's fetch entrypoint and build integration |
| Package management | npm with a committed lockfile; Node 24 LTS | Repeatable installation across Windows, macOS, and Linux |
| Data/auth | Deferred to W2/W3 | Avoid coupling the first page to unagreed identity or ledger rules |

Hosting is selected as a target; there is no registered Site, cloud resource, deployment, or domain in this change. The existing instruction to avoid Git pushes without a request remains in effect.

The [Vinext project](https://github.com/cloudflare/vinext) implements the Next.js API surface on Vite. The selected version is a beta, so keep application code on ordinary App Router interfaces and run both type checking and the Worker build on changes. If compatibility becomes a problem, revisit this choice before investing in database/auth integration. This choice does not settle the engine/pipeline stack in Q14.

## First delivered slice

W1 adds the isolated scaffold, process health endpoint, pinned dependencies, setup instructions, and production build. W14 adds a league landing page with a clearly marked interactive example, format explanation, and rules. No visitor data is collected and no betting or identity functionality is implied.

The illustrative map is original inline SVG and all styling is local. There are no external image/font dependencies, C&C assets, or generated results. Exact match fixtures belong to F1 and are not defined here.

## Original follow-up tasks

1. **W2:** choose and implement the database schema for users, cards, fights, bets, and an auditable token ledger. Cloudflare D1 is an available option, not a configured dependency. Resolve transaction/settlement requirements before committing to the storage design.
2. **W3:** implement a real sign-up/log-in flow and server-side authorization. An anonymous landing page and local preview middleware do not complete this task.
3. **W4/W5/W6:** consume the team-approved F1 fixture for the fight card, scenario, and published plans, then use the real pipeline for acceptance.
4. **W7–W13:** build the allowance, betting, settlement, leaderboard, premiere, results, and admin flows against agreed lifecycle rules and real upstream artifacts.

The current Worker uses D1 for accounts, scheduled fights and the settlement ledger, and private R2 for map and MP4 delivery. See the [website setup](../web/README.md) and [operations contract](../web/ops/README.md) for bindings, internal verification and release gates.
