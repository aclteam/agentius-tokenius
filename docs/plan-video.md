# Crossroads plan to video

This is an isolated rehearsal. The default uses the saved Germany and USA plans
in `engine/runner/examples`. It has no website claim, does not upload to R2 and
does not spend LLM credits. The [scenario](../demo/crossroads.json) is based on
the roster in the December 6 recording. It is not an approved league match.

## GitHub Actions

Run this workflow only from the private `akezhanmussa/agentius-tokenius`
repository. The feature branch `atl-plan-video` is used for the initial
build. Once the workflow is on the default branch, run the following on a
trusted workstation with Git Credential Manager, Python 3.12+, PyNaCl and
access to both private repositories.

```sh
python3 -B ci/start-video.py --seed 5
```

The launcher requests a temporary download link for the pinned engine revision,
encrypts the link for the repository and starts the workflow. The login stays
local. The launcher removes the temporary secret once the run starts. If the
launcher is interrupted, check the job and delete only its temporary
`ATL_RELEASE_ARCHIVE` secret. A new run requires a fresh link. Do not paste
download links in logs or use the Re-run button with an expired link.

The default plans come from the two handwritten examples. To substitute a
generated pair, configure a repository secret called `ATL_PLANS` with the exact
contents of plans.json, then remove it after the run. Only trusted workflows
and maintainers should have access to this repository. Keep actual league
claims separate from these rehearsals. The job does not use an LLM key.

The runner builds the two images locally from the same release archive,
executes the battle and checks the rendered result. Images and source
archives are discarded with the runner. No container registry is required.
The private `crossroads-video` artifact includes fight.mp4, video.json and
result.json. Anyone with repository read access can download it for one day.
Check the GitHub Actions allowance before running. The timeout is 30 minutes.

Cloudflare Workers, D1 and private R2 continue to host the site independently.
This job has read-only repository permissions and cannot deploy the site.


## Local full run

Use a Linux host with Python 3.12+, Docker, sh, FFmpeg and ffprobe. Preload
the authorized images and set ATL_RUNNER_IMAGE and ATL_RENDER_IMAGE or use the default
local tags atl-runner:release and openra-render:atl-c059326dbe30.

```sh
python3 -B -m harness.plan_video --out private/example
python3 -B -m harness.plan_video --plans private/input/plans.json --out private/custom
```

A pair has two keys, `axis` containing the complete Germany plan object and
`allies` containing the USA plan object. Both are validated against the actual
runner context. Output directories must be new. Never overwrite a failed run.
If only rendering failed, use the saved battle without generating more plans.

```sh
python3 -B -m harness.plan_video --render-only --out private/example
```

## Paid planning

Use the existing shared SQLite ledger, an environment-provided OPENROUTER_API_KEY,
capability text for this exact map and an approval file created after human review
of demo/crossroads.json. The file is the JSON serialization of the existing
ScenarioApproval dataclass with reviewer and scenario_digest. Example model names
come from the project registry. Confirm availability and price limits before use.

```sh
python3 -B -m harness.plan_video --out private/generated \
  --models "Gemini 3.1 Flash Lite" "GPT-4.1 Mini" \
  --ledger .atl-budget.sqlite3 --approval private/approval.json \
  --capabilities private/capabilities.txt
```

To prepare plans on a machine without Docker, add `--context private/scenario.json`
using the raw JSON output of the matching runner's --print-scenario command for
Crossroads with a 90 second limit. This stops at plans.json for either source.
The later video job checks the pair against its own runner. A rejected response
aborts generation. Do not auto-retry.

## Verification

The harness checks engine revision and plan digests. The monorepo demo/render.sh
from 40491f6 checks for desync, replay completion, winner and remaining strength.
The final file appears only after a successful H.264 probe and full video decode.
A human should verify camera movement and HUD readability before release.
