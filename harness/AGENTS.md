# harness/ — Python LLM pipeline and replay media (Phases 3-4)

- Owner: **Shamil**. Tasks L1-L10 and V1-V5 in [`../docs/atl-work-split.md`](../docs/atl-work-split.md); read the row before starting and update it when you finish. V1/V2 rendering lives in [`../engine/render/`](../engine/render/README.md), not here.
- Shared rules and the folder map: [`../AGENTS.md`](../AGENTS.md). Usage of each step (budget, scenario files, capabilities, planning, battle jobs, replay media): [`../README.md`](../README.md). Local end-to-end run: [`../demo/README.md`](../demo/README.md).

## Run and test

Python 3.11+, standard library only. Run everything **from the repository root**: modules are imported as `harness.*`, and there is no package install.

```sh
python3 -m unittest discover -s harness      # all tests
python3 -m unittest harness.test_llm         # one module
python3 -m harness.capabilities --help
python3 -m harness.battle_job --help
python3 -m harness.battle_media --help
python3 -m harness.replay_overlay --help
python3 -m harness.replay_upload --help
```

**Known failure on macOS:** `test_media_resumes_from_existing_battle_and_stages_website_payload` (`test_battle_job.py`) fails on a `/var` vs `/private/var` path comparison: `prepare_media` resolves the job path, `stage_replay` does not. It passes with `TMPDIR=/private/tmp`.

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
- **A battle job directory is a one-run reservation.** A completed job re-verifies and returns its saved result; a failed or interrupted one stays blocked for manual reconciliation. `battle_media` never overwrites `replay.mp4`; `--stage` alone retries the upload.
- **Tests make no network calls.** Mock OpenRouter, Telegram, uploads, the runner and Docker.

## Real calls

- Register the **undated** OpenRouter model ID: `llm.py` rejects a reply whose `model` differs from the requested one, after the cost has been recorded.
- python.org Python on macOS may have no CA bundle. `demo/run_e2e.py` then sets `SSL_CERT_FILE=/etc/ssl/cert.pem`; the harness does not, so set it yourself.

## Dependencies across folders

- `planning.py` and `selection.py` import the validator and strict JSON loader from [`../engine/plan-protocol/`](../engine/plan-protocol/README.md) (Akezhan). Changes there can break the harness.
- `battle_job.py` runs [`../engine/runner/run_battle.py`](../engine/runner/README.md) as a subprocess and checks its output against `result.schema.json`; `battle_media.py` runs the [`../engine/render/`](../engine/render/README.md) image.
- [`../demo/run_e2e.py`](../demo/run_e2e.py) drives `generate_plans`, `battle_job` and `battle_media.stage_replay`. It patches `llm.urlopen` (records requests; `--mock` answers from the runner's example plans) and `battle_media.upload_replay` (skipped), so renaming those breaks it. No test covers the script. `--real` is paid, with its own caps and ledger. Both modes need a built engine fork: read the go-ahead rule in [`../engine/AGENTS.md`](../engine/AGENTS.md).
- The website has its own copy of the scenario v1 parser (`../web/lib/scenario.ts`), and `web/scripts/check-league.mjs` reads `fixtures/scenario-v1.json`. Coordinate format or fixture changes with Batyr.

## Not connected yet

- **L10 is still `review` in the work split** (live acceptance pending). [`../demo_run/run_one_Dec_6/`](../demo_run/run_one_Dec_6/README.md) records a first fight with LLM-written plans on a host engine. See [`../engine/runner/HANDOVER-L10.md`](../engine/runner/HANDOVER-L10.md) for asset mismatches and the open roster-ownership decision. The adapter requires approved rosters to match the selected runner map.
- The fixture's map, unit and zone IDs are placeholders and do not run on the engine.
- Nothing in `harness/` calls the website's job API ([`../web/ops/README.md`](../web/ops/README.md)): `battle_job` reads a saved claim and `battle_media` writes `premiere.json`. Apart from the web checks, only the local demo posts to it. There is no command that turns a plans claim into `generate_plans` input.
- **The `battle_media` render step has open bugs** with `engine/render/`: read-only `/battle` mount, headless base image, HUD overlapping the overlay, overlay running ahead of the game. See [`../demo/RENDER-BUGS.md`](../demo/RENDER-BUGS.md); `demo/render.sh` is the workaround.
