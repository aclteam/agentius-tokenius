# ATL card operations

## Worker and upstream contract

The Worker ticks once per minute. It queues planning between 48 and 24 hours before an approved fight on a published card. Both validated plans must arrive at least 24 hours before the start. The Worker makes them public at the 24-hour boundary and queues the private battle. Require the production runner to execute the published plans, store the run's provenance in the pipeline, and put its MP4 in private R2 before reporting completion.

The upstream harness adapter uses `POST /api/ops` with `Authorization: Bearer <ATL_OPS_TOKEN>`. Store the token as a Worker secret and a runner secret. Use the same endpoint on an isolated environment for internal fights.

| Action | Request | Response |
| --- | --- | --- |
| Claim next job | `POST /api/ops?action=claim` | `null` if idle, or version 1 with `id`, `phase`, L2 `scenario` JSON text, the two model IDs, `starts_at` in UTC epoch seconds and the exact validated `axis` and `allies` plan JSON text for a battle job |
| Submit validated plans | JSON with `fight`, `phase: "plans"`, `axis` and `allies` plan objects | Accepts the pair once after the claim and by the publication deadline |
| Submit the official result | JSON with `fight`, `phase: "battle"`, `winner` (`axis`, `allies` or `draw`), `axis_remaining` and `allies_remaining` percentages, integer `duration_s`, and `replay_key` equal to `replays/<fight>.mp4` | Accepts staging after the claim and by premiere if the nonempty R2 object is present |
| Report an upstream failure | JSON with `fight`, `phase` and a short, redacted `error` string | Records a failed job and an incident |

A job claim is one-time. Persist the run record before making paid provider calls or starting an official run. For timeouts, reconcile upstream state and resubmit a known result if it completed. Claims without an output or a failure report are flagged after an hour. Identical output retries succeed. A conflicting retry returns HTTP 409 and leaves the stored output intact. Automatic repair or replay of ambiguous paid calls would violate the one-call and one-official-run rules.

Upload map previews to `maps/<scenario.map_id>.png` before sign-off. Use a private bucket with stable object keys for each map revision and official replay. The website serves map PNGs after card publication, and applies the premiere gate to video requests, including range reads. The scheduled Worker releases result, benchmark and replay access when it settles the fight. A missed premiere records an incident and refunds bets. The scheduler assigns the fight to the next eligible draft with room. If there is no eligible draft, it opens the first free weekly slot. The operator reviews and publishes that draft. A failed move appears in the admin incident list. Original cards retain their postponement history.

## Monitoring

`/admin` lists failed and stalled jobs, missed releases, and unresolved reschedules. The Worker writes structured incident codes to its logs. Configure the optional `ATL_ALERT_WEBHOOK` secret with the team's HTTPS receiver to get incident delivery. The receiver gets `service`, `fight`, `code` and `opened_at`, along with an `Idempotency-Key` header. Unsuccessful deliveries retry on later scheduled ticks. The receiver should deduplicate by that key. Confirm a test alert reaches the on-call team on staging before launch.

## Official acceptance

1. Configure isolated D1 and private R2 on an access-controlled staging Worker. Verify signup and login against the configured Worker CPU budget using the production scrypt settings. Set `ATL_INTERNAL=1` there to permit a single-headline card. Agree the shared F1 artifact format with the engine and harness owners and connect the production adapter to the version 1 Worker contract above.
2. Import a real L2 scenario with the resolved map and evaluator-approved rosters. Upload the PNG, then have an operator sign off in the admin UI. Give the Worker enough lead time for the day-before gate.
3. Verify both real L6 validated plans publish together, use those exact plans in the single official L10 run, and verify the V5 MP4 and official result remain inaccessible until release.
4. Place internal bets with more than one account. At the premiere verify the server rejects new bets, the MP4 is playable, the result and benchmark agree, the pool is conserved, and retries leave credits unchanged. Check draw, empty winning pool and a postponement across Monday's reset using the refund policy documented in [the website README](../README.md).
5. Use the [ATL 101 proposal](atl-101/README.md) to stage the full headline and prelims only after the single-fight run passes. Repeat with internal bets. Select the public premiere and production environment after accepting the full card.
