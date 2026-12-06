# harness/ — Python LLM pipeline and replay media (Phases 3-4)

- Owner: **Shamil**. Tasks L1-L10 and V1-V5 in [`../docs/atl-work-split.md`](../docs/atl-work-split.md); read the row before starting and update it when you finish. V1/V2 rendering lives in [`../engine/render/`](../engine/render/README.md), not here.
- Shared rules and the folder map: [`../AGENTS.md`](../AGENTS.md). Usage of each step (budget, scenario files, capabilities, planning, replay media): [`../README.md`](../README.md).

## Run and test

Python 3.11+, standard library only. Run everything **from the repository root**: modules are imported as `harness.*`, and there is no package install.

```sh
python3 -m unittest discover -s harness      # all tests
python3 -m unittest harness.test_llm         # one module
python3 -m harness.capabilities --help
python3 -m harness.replay_overlay --help
python3 -m harness.replay_upload --help
```

## Modules

| File | What |
|---|---|
| `scenario.py` | Version 1 scenario loader (L2); example in `fixtures/scenario-v1.json` |
| `capabilities.py` | Resolved OpenRA rules and map markers to prompt text (L1) |
| `prompt.py` | One planning prompt per side (L3) |
| `llm.py`, `budget.py` | One-shot OpenRouter client, model registry, SQLite budget ledger (L4, L5) |
| `selection.py` | Evaluator roster proposal and human approval (L8, L9) |
| `planning.py` | One call per side, validation, publishing both plans together (L6) |
| `failure.py`, `telegram.py` | Rejected-plan notice and Telegram delivery (L7) |
| `battle_job.py` | Saved battle claim, runner context checks, and verified artifacts (L10) |
| `battle_media.py` | Docker capture, overlay and private premiere staging (V1, V4, V5) |
| `replay_overlay.py`, `replay_upload.py` | ASS overlay and presigned PUT upload (V4, V5) |

## Rules that the code relies on

- **One LLM call per side, no auto-repair.** An invalid plan notifies the team once and aborts; no partial pair is written.
- **Planning needs human approval** of the exact scenario. Any change to it requires a new approval.
- **Budget:** USD 10 per UTC month. Paid calls go through `OpenRouterClient`, and all workers share one ledger file (pass the same absolute `budget_path`; the default `.atl-budget.sqlite3` is relative to the working directory).
- **Secrets** stay out of Git: `OPENROUTER_API_KEY` and `ATL_REPLAY_UPLOAD_URL` come from the environment; the Telegram bot token and chat ID are passed to `TelegramNotifier` by the caller.
- **Tests make no network calls.** Mock OpenRouter, Telegram and uploads.

## Dependencies across folders

- `planning.py` and `selection.py` import the validator and strict JSON loader from [`../engine/plan-protocol/`](../engine/plan-protocol/README.md) (Akezhan). Changes there can break the harness.
- The website has its own copy of the scenario v1 parser (`../web/lib/scenario.ts`), and `web/scripts/check-league.mjs` reads `fixtures/scenario-v1.json`. Coordinate format or fixture changes with Batyr.

## Not connected yet

- **L10 live acceptance is pending.** See [`../engine/runner/HANDOVER-L10.md`](../engine/runner/HANDOVER-L10.md) for asset mismatches and the open roster-ownership decision. The adapter requires approved rosters to match the selected runner map.
- The fixture's map, unit and zone IDs are placeholders and do not run on the engine.
- Nothing here calls the website's job API ([`../web/ops/README.md`](../web/ops/README.md)).
- The runner exports the strength timeline for the overlay. Verify telemetry and video alignment on a live battle.
