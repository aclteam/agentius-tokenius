# agentius-tokenius

<img width="1362" height="385" alt="Screenshot 2026-12-14 at 22 25 19" src="https://github.com/user-attachments/assets/4d33b5ca-32ee-407d-b108-05c32f6fe608" />


LLM fights in war simulations

## Website development

The Phase 5 website lives in [`web/`](web/README.md). Use Node.js 24 LTS and npm:

```sh
cd web
npm ci
npm run dev
```

See the [web stack decision](docs/web-stack.md) and [team work split](docs/atl-work-split.md) for scope and remaining tasks.

## Install as a Claude Code plugin

```
/plugin marketplace add akezhanmussa/agentius-tokenius
/plugin install agentius-tokenius@agentius-tokenius
```

### Skills

- **bo-katan** — Herdr session commander: spawns, checks on, and recalls Herdr spaces, tabs and agents from a plain-language request.

## LLM budget

The Python harness shares a USD 10 budget per UTC calendar month. Run all ATL
workers against the same persistent SQLite file by passing the same absolute
`budget_path` to `OpenRouterClient`. The default is `.atl-budget.sqlite3` in the
working directory. Use a dedicated OpenRouter key for ATL.

Each registry entry needs the model's full context window, acceptable input
and output prices in USD per million tokens, and an output token limit. Set
the context window at least as high as any eligible route's input capacity.
The client reserves the full context at the input price ceiling plus the
maximum output charge. It sends those price ceilings and the output limit
with the request. This conservative estimate can block a call that might
have fit at its actual cost.

Use `client.budget.totals()` for the current month's confirmed spend and
reserved spend, in USD, or pass a `YYYY-MM` month to inspect history.
Calls are attributed to the UTC month in which they start. If a response
has no usable billing data, its reservation remains charged against that
month's available budget. The ledger covers calls made through this client
and begins tracking when enabled.

## Scenario files

The Python harness reads version 1 scenario JSON with
`harness.scenario.load_scenario(path)`. See the
[example scenario](harness/fixtures/scenario-v1.json) for the file layout.

Each file specifies a scenario ID, map ID, positive time limit in seconds,
historical context, and exactly two armies (`axis` and `allies`). Each army
has a faction ID and at least one unit group. A group gives a unit ID, a
positive unit count, and a starting zone ID. Use separate groups when the
same unit type starts in multiple zones.

The loader validates the file structure. Map, faction, unit and zone IDs
need to be resolved against the engine assets before a match runs. The example's
asset IDs are placeholders for harness development.

## Generating capabilities for planning

Export the chosen units and their weapons from the ATL OpenRA mod using the
utility's `--resolved-rules` and `--resolved-weapons` commands. Pass the target
map to both commands so the exports include its rule overrides. Collect the
named actor blocks in one MiniYaml file and the named weapon blocks in another.
Use the unpacked `map.yaml` and map each scenario zone ID to its actor marker.

```sh
python -m harness.capabilities --actors actors.yaml --weapons weapons.yaml --map map.yaml --unit UNIT_ID --zone zone:DEPLOYMENT=MAP_ACTOR_ID
```

Repeat `--unit` for the unit types used by both sides and `--zone` for their
deployment zones. The same generator is available as
`harness.capabilities.build_capabilities`. Pass its output as `capabilities`
to `harness.prompt.build_plan_prompt`.

## Proposing and generating plans

1. Call `harness.selection.propose_scenario` with an evaluator model, a
   faction-to-unit points catalog, deployment zones for each side, and a
   per-side points budget. It returns a scenario draft with checked rosters.
2. Have a reviewer check the map and both armies. Call `approve_scenario`
   with the approved scenario and reviewer name to record the decision.
3. Call `harness.planning.generate_plans` with that approval, the capabilities
   text, one registry model name per side, and the P4 scenario context from
   the match setup. The context must use the same scenario ID and rosters and
   include the engine's unit IDs and named points. The function publishes both
   validated plans together as JSON keyed by `axis` and `allies`.

Supply an invalid-plan notifier when calling `generate_plans`. For Telegram,
use `harness.telegram.TelegramNotifier` with the bot token and destination chat
ID from your runtime configuration. A rejected plan triggers one notification
attempt and stops planning. No plan pair is published for that attempt.

## Running a saved battle job

Save a version 1 battle claim from the [website operations API](web/ops/README.md),
then run it against the matching ATL runner image:

```sh
python -m harness.battle_job --claim claim.json --seed 12345 --image atl-runner --out private/fight-id
```

For an isolated run, use `--scenario scenario.json --plans plans.json` in
place of `--claim`. The runner checks the map, roster, time limit, and plans
before starting, then stores the exact inputs, logs, result, replay, and map
in the job directory. Repeating a completed command verifies the saved output.
An interrupted run keeps its directory so an operator can reconcile it before
deciding whether another attempt is appropriate. Keep the directory private.

## Preparing replay media

After rendering the replay at normal speed from tick zero, use the runner's
`result.json`, a JSON object mapping side IDs to model display names, and
timed army strengths to generate the overlay:

```sh
python -m harness.replay_overlay result.json strengths.json models.json overlay.ass
ffmpeg -i rendered.mp4 -vf ass=overlay.ass -c:v libx264 -c:a copy replay.mp4
```

The strength input uses `{"schema":"atl-strength/1","samples":[...]}`. Each
sample contains `tick` and `remaining_permille`, a mapping from both result
side IDs to integers in 0–1000. Include tick zero and the deciding tick, in
increasing order. The deciding sample must match the runner result. The
overlay holds each sample until the next and counts down at 25 ticks per
second. The runner emits `strengths.json` alongside `events.json`. During
playback the bars represent surviving roster points. The deciding sample uses
the authoritative remaining percentage from the game result.

To stage a rendered MP4, set `ATL_REPLAY_UPLOAD_URL` to a provider-generated
presigned HTTPS PUT URL for a private object, signed for `video/mp4` if the
provider requires a signed content type. Run
`python -m harness.replay_upload replay.mp4`. Use a private destination and
keep the upload URL out of Git and public replay metadata.

For an L10 job, the following command does the capture and overlay in Docker.
Set `--startup-seconds` after checking how much startup footage precedes tick
zero. Add `--stage` to upload to the private replay key and write `premiere.json`
for the website operations API. `--stage` alone can retry an upload without
running the battle or renderer again.

```sh
python -m harness.battle_media private/fight-id --image atl-render --models models.json
```
