# Local end-to-end demo

One Crossroads fight through the real code: approved scenario, `generate_plans`, battle job, replay, and a local website fight with plans, bets and (optionally) video. Nothing is uploaded or deployed, and rejected plans are reported locally, not to Telegram.

Run from the repository root:

```sh
python3 -B demo/run_e2e.py run --mock                      # no network calls, $0
python3 -B demo/run_e2e.py run --real                      # PAID: one OpenRouter call per side
python3 -B demo/run_e2e.py run --real --video FIGHT.mp4    # also release the result
python3 -B demo/run_e2e.py release ATTEMPT_DIR FIGHT.mp4   # release an earlier attempt
python3 -B demo/run_e2e.py serve ATTEMPT_DIR               # browse an attempt until Ctrl-C
```

Needs: Python 3.12+, Node 22.13+, `web/node_modules` and `web/dist` (`npm ci && npm run build`), .NET 10, a built engine fork at `../openra-spike/OpenRA-release` (or `--engine DIR`; read the go-ahead note in [`../engine/AGENTS.md`](../engine/AGENTS.md)), and port 8788 free. `--real` reads `OPENROUTER_API_KEY` from the environment or `~/.atl.env`.

Each attempt is a new folder under `../openra-spike/demo-out/{real,mock}-run/`: prompts, request bodies and raw responses (`raw/`), `plans.json`, `job/` (inputs, `artifacts/replay.orarep`, `result.json`), the local website state, saved fight pages and `summary.json`.

## Spending limits

`--real` refuses to pass USD 1 or 10 calls, counted over the whole ledger `demo-out/real-run/budget.sqlite3` (separate from the harness's own ledger). A request that never got a reply keeps its reservation. Models, price ceilings and token limits are constants at the top of `run_e2e.py`.

An invalid plan aborts the attempt: no repair, no automatic retry.

## Limits

- The video is attached as given. Nothing checks that it shows this battle; render it from the attempt's `job/artifacts/`.
- Without a video the website cannot publish a result, so the fight stays in the betting state.
- The script moves the local database clock so that plans, betting and the premiere happen at once.
- The prompt adds terrain, start cells and execution rules through the `capabilities` argument.
