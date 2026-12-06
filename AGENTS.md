# Agentius Tokenius League (ATL)

LLMs act as army generals in historical battles. Each side's model is called once and writes one battle plan; the engine plays it out headless and deterministically; viewers read the plans, bet play tokens (Agentius Tokens, never real money) and watch the replay. Settled decisions and open questions: [`docs/atl-plan-draft.md`](docs/atl-plan-draft.md).

## Folder map

| Path | What |
|---|---|
| `docs/` | Plan, plan review, [work split](docs/atl-work-split.md), web stack decision, engine research, learning guide |
| `engine/` | Plan protocol, Lua plan executor, battle runner, replay renderer. The OpenRA fork itself lives outside this repo ([`engine/AGENTS.md`](engine/AGENTS.md)) |
| `harness/` | Python LLM pipeline and replay overlay/upload ([`harness/AGENTS.md`](harness/AGENTS.md)) |
| `web/` | Website and card operations: React/TypeScript on a Cloudflare Worker ([`web/AGENTS.md`](web/AGENTS.md)) |
| `demo/` | Local end-to-end fight and replay-to-MP4 script ([`demo/README.md`](demo/README.md), [renderer bugs](demo/RENDER-BUGS.md)) |
| `demo_run/` | Committed record of the [first fight with LLM-written plans](demo_run/run_one_Dec_6/README.md) |
| `migration/` | Godot migration investigation and proposed work plan. Not decided; OpenRA remains the engine ([`migration/README.md`](migration/README.md)) |
| `skills/`, `.claude-plugin/` | Claude Code plugin shipping the `bo-katan` skill; not part of the league |
| `test/` | Not the project's tests. A local-only folder, excluded from Git through `.git/info/exclude`; do not commit it |

Read the folder's `AGENTS.md` before working in it. `demo/` scripts use the OpenRA fork, so the go-ahead rule in [`engine/AGENTS.md`](engine/AGENTS.md) applies to them.

## Owners

From [`docs/atl-work-split.md`](docs/atl-work-split.md), which also holds task status and dependencies.

| Phases | Owner |
|---|---|
| 1 Engine fork, 2 Plan protocol | Akezhan |
| 3 LLM pipeline, 4 Replays and media | Shamil |
| 5 Website, 6 Ops and first card | Batyr |
| 0 Spike, F1 fixture | shared |

## Tests

Run from the repository root.

| Part | Command | Needs |
|---|---|---|
| Harness | `python3 -m unittest discover -s harness` | Python 3.11+, standard library only. LLM, Telegram and upload calls are mocked |
| Plan protocol | `python3 -I -B engine/plan-protocol/tests/test_all.py` | Python 3 |
| Executor lint | `python3 -I -B engine/plan-protocol/lua_lint.py engine/executor/executor.lua` | Python 3 |
| Runner determinism, host | `python3 -I engine/runner/check_determinism.py` | A built engine fork at `../openra-spike/OpenRA-runner` (or `--engine DIR`) and .NET 10 |
| Runner, full check with Docker | `engine/runner/ci.sh` | The same fork, Docker (colima on macOS), network for the image build |
| Web | `cd web && npm ci && npm run typecheck && npm run build && npm run check:league` | Node 24 LTS (minimum 22.13.0); `npm ci` needs network |

- A bare `python3 -m unittest` at the root finds no harness tests. Use the command above.
- `-B` avoids rewriting a `.pyc` under `engine/plan-protocol/tests/` that is tracked in Git.
- The determinism check runs automatically only on pushes to `p1-runner` in the private engine fork. Changes in this repo do not trigger it: run `engine/runner/ci.sh` by hand. See [`engine/runner/README.md`](engine/runner/README.md).
- `engine/render/` and `demo/` have no automated tests.

## Shared rules

- **Keep the work split current.** When you start a task, set Owner and Status in `docs/atl-work-split.md`; when you finish, set the status and link the commit or PR in Notes. Do not mark a task `done` on mocked or fixture data when its acceptance needs real upstream output.
- **Do not decide open questions silently.** The TBD section of the plan lists Q14, Q15 and Q33-Q36. Flag the question and ask. Placeholder values are not decisions. (Q33's spike has since run and the work split records the OpenRA GO as accepted.)
- **Do not commit** OpenRA engine sources, engine build output or Red Alert content.
- **Do not commit secrets:** API keys, bot tokens, `ATL_OPS_TOKEN`, presigned upload URLs, `.env` or `.dev.vars` files.
- Real LLM calls cost money against a shared USD 10 monthly budget. Do not make them from tests.
- `demo/run_e2e.py run --real` is a paid call. It keeps its own ledger and caps, so the harness ledger does not count that spend.
