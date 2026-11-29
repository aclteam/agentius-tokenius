# Agentius Tokenius League — Plan Review

_Reviewed: 2026-11-29. Source: [plan draft](atl-plan-draft.md) at [repository revision `bed7760`](https://github.com/akezhanmussa/agentius-tokenius/tree/bed7760f9bdc1870e67aff2b15f7a5bf5fe292b8). Cross-checked against [the work split](atl-work-split.md) and [the OpenRA fit report](engine-research/openra-fit.md). This is a design review; no engine, model, or cost measurements were performed._

## Assessment

The one-call-per-side format is a useful constraint: it bounds inference cost, makes plans inspectable before betting, and puts execution in a reproducible engine. Weekly cards, play tokens, and deferring the player game also give v1 a clear shape. A time-boxed OpenRA spike is the right next engineering step.

The draft is ready for that spike, but needs explicit result, execution, and settlement contracts before public betting. The largest issues are correctness and comparability rather than the choice of web stack. The recommendations below are proposals, not changes to the settled decisions.

Priority: **P1** = resolve before the affected production feature is built or public bets open; **P2** = resolve during the spike or before launch. These priorities are separate from the draft's feature-priority labels.

| ID | Priority | Finding | Relevant decisions / tasks |
|---|---|---|---|
| R1 | P1 | The timeout rule does not define every result and can reward avoiding combat | Q20/Q25; M10–M11, R2 |
| R2 | P1 | Battle execution and the scheduled video premiere have incompatible timing | Q1, Q11/Q30, Q31, Q35; L10, V1–V5, W11, O1 |
| R3 | P1 | The token economy lacks settlement and week-boundary rules | Q22, Q29, Q31; W7–W10 |
| R4 | P1 | A single asymmetric fight cannot establish comparative model strength | Q7, Q9, Q19, Q21; W12 |
| R5 | P1 | JSON validity is insufficient to define executable plan behavior | Q6, Q17, Q26, Q34; P1–P10 |
| R6 | P1 | The approved battle inputs and manual-failure policy are not frozen end to end | Q11/Q30, Q26–Q28, Q32; L6–L10, R4 |
| R7 | P2 | The spike can pass isolated checks without proving the product pipeline | Q33; S2, S7–S10, R5 |
| R8 | P2 | The monthly budget has no demonstrated per-card envelope | Q12, Q23; L5, L8, O5 |
| R9 | P2 | Placeholder unit art alone does not establish a launchable asset set | Q36; A1–A5 |

## Findings

### R1 — Complete the result contract and test the incentive to engage

**Evidence:** Q20/Q25 specifies only that the lower percentage of starting army value loses at timeout. It does not define equal values, simultaneous elimination, an early elimination, or how remaining value is calculated. M11 repeats that rule and R2 expects a winner.

**Impact:** Two plans that never engage can finish at 100% each, leaving both the result writer and winner-only betting without an answer. A side that takes a small lead can also be rewarded for hiding until timeout. Counting every surviving unit at full value versus weighting by health changes tactics and outcomes substantially.

**Recommendation:** Specify the remaining-value formula, eligible actors, treatment of damaged units and transports, timeout tick, terminal-condition precedence, and a draw outcome. A possible formula is the sum of fixed point values of surviving roster units divided by the starting total; health weighting is a separate choice. Keep exact comparison separate from rounded percentages shown to viewers. If survival scoring remains settled, explicitly accept its incentives and use hand-written hold/retreat/rush plans to check whether the first map produces watchable battles. Adding territorial objectives would change the settled scoring rule and needs a separate decision.

**Acceptance:** Result fixtures cover no contact, equal nonzero scores, both sides eliminated on the same tick, early elimination, and partial damage. Every case maps to a documented payout or refund policy without inventing a winner.

### R2 — Choose a premiere model and define the fight lifecycle

**Evidence:** The concept promises replays, Q35 suggests MP4, and W11 unlocks an uploaded video at the scheduled fight time. O1 instead starts the battle at that time. Simulation, capture, encoding, and upload all occur before a complete MP4 can be watched. Q31 covers broken plans, but not a runner crash or missing video.

**Impact:** A correct implementation of the current scheduler can still miss every premiere. Precomputing solves media readiness but creates a period when someone or some service knows the outcome while betting is open.

**Recommendation:** Prefer a scheduled prerecorded premiere for the MP4 MVP. Freeze and validate both plans, publish them together, close bets at a published cutoff, run the single authoritative battle, render and verify the private video, then premiere it with a sufficient buffer. Alternatively, allow earlier execution and explicitly restrict access to results and media while betting remains open. If the intended product is a live simulation, schedule the video afterward and change the premiere promise.

Define states such as `scenario-approved`, `plans-frozen`, `betting-open`, `betting-closed`, `running`, `media-ready`, `published`, and `settled`, plus `postponed`/`void`. Record timestamps and allowed transitions. Decide what happens when a valid battle has completed but rendering fails; retrying a render must not silently create another competitive run.

**Acceptance:** A dry-run card handles late media, runner failure, duplicate scheduler delivery, and postponement with one published outcome and one settlement. Publishing the next state cannot reopen betting.

### R3 — Specify the token ledger before implementing payouts

**Evidence:** Q29 defines proportional payouts but not draws, an empty winning pool, integer rounding, or whether winnings include returned stake. Q22 resets balances and the leaderboard weekly; Q31 requires refunds for postponements without defining their interaction with that reset.

**Impact:** If everyone bets on the losing side, proportional payout divides by zero. A refund after a weekly reset can inflate the new week's balance or disappear. Concurrent bets and repeated payout jobs can also spend or credit the same tokens twice unless the persistence contract prevents them.

**Recommendation:** Define integer token units, minimum stake, atomic stake debit and bet creation, an authoritative betting deadline, and a unique settlement per fight. For a no-fee pool with total stake `T`, winning-side stake `W`, and a winner's stake `s`, define the gross credit as `T * s / W`, then specify rounding and any remainder. Explicitly choose policies for `W = 0`, draws, voids, and postponements; refunding all stakes is a simple proposal for these cases.

Assign bets to a card/week identifier. Decide whether the previous week remains open until all bets are resolved or late refunds are recorded against that closed week. Define the leaderboard metric, including whether it counts allowances and refunds. Use ledger entries with stable operation identifiers for allowances, stakes, payouts, and refunds.

**Acceptance:** Ledger checks account for every minted or expired token, conserve value through staking/payout/refund, never produce a negative spendable balance, and give identical balances after repeated settlement/refund/reset requests. Include a postponed fight spanning a weekly reset and two concurrent bets against one balance.

### R4 — Keep exhibition records distinct from claims about model strength

**Evidence:** Each fight is described as a benchmark result. Q9 uses unique armies, Q19 rules out balance pre-simulation, Q21 allows one run, and W12 proposes a model win/loss table. Evaluator review and human sign-off already exist, but provide no measured estimate of side advantage.

**Impact:** A win can reflect the army, terrain, assigned side, or battle randomness. A single run supplies no estimate of that variation. Equal point totals and an evaluator's opinion cannot isolate the model's contribution.

**Recommendation:** Preserve one run per public fight, but publish it as a scenario-specific benchmark observation and label aggregate rankings provisional. Record model/provider/version, generation settings, prompt and protocol version, scenario version, assigned side, and plan-validity outcome. Show sample counts and scenario/side breakdowns alongside win/loss totals. Do not mix engine or rules revisions into an unexplained lifetime score.

Side-swapped fixtures and repeated seeds would strengthen later model comparisons, but are optional future evaluation work, not prerequisites imposed on the settled one-run event format. Describe the evaluator as proposing balance subject to human approval rather than ensuring it.

**Acceptance:** Readers can distinguish an exhibition result from evidence of general superiority, and invalid plans are reported separately from tactical losses.

### R5 — Define bounded plan semantics before compiling plans to Lua

**Evidence:** Q17 lists trigger types, but not their evaluation order or interaction with ongoing orders. P4 validates references and map coordinates; P5 compiles JSON to Lua. Q34 leaves visibility semantics open. The [OpenRA Lua reference](https://docs.openra.net/en/release/lua/) documents queued asynchronous activities, making replacement versus appending an observable behavior; that reference is for `release-20250330`, so verify the chosen fork's API too.

**Impact:** A retreat trigger and an attack trigger can fire together and repeatedly replace each other's orders. A persistent condition can enqueue work every tick. Two otherwise valid executors can interpret the same JSON differently. A global enemy query can also reveal units through fog if visibility filtering is omitted.

**Recommendation:** Version the protocol and specify tick-based timing, trigger cadence, precedence, one-shot/repeat behavior, order interruption, missing/dead targets, squad strength, and area ownership. Make roster ownership and allocation explicit: reject duplicate unit assignment, unauthorized units, and invalid deployment positions. Limit plan size, rules, nesting, and per-tick work. Treat all model output as data; generate only allowlisted operations and serialize strings safely rather than accepting model-authored Lua.

If Q34 adopts fog, define observations after the initial full-information briefing, including last-seen information, and test visibility for every enemy-related primitive.

**Acceptance:** Small examples cover conflicting triggers, an always-true trigger, a dead target, an unreachable destination, and an unseen enemy. They produce documented deterministic traces or a clear validation rejection.

### R6 — Freeze the full battle manifest and bound manual intervention

**Evidence:** Q11/Q30 requires the validated plan to run unchanged. R4 stores a container digest, but there is no single record binding it to the scenario, model response, protocol, executor, seed, and public plan. Q26 permits manual investigation without defining whether anyone may edit or regenerate an invalid plan.

**Impact:** Publishing one plan and executing another can happen through a compiler update or a manual fix even if the JSON filename stays the same. Scenario approval also becomes ambiguous after stats or map changes. Selectively repairing one model's output changes what the benchmark measures.

**Recommendation:** Persist an immutable fight manifest containing the approved scenario/map/rules, engine image digest, executor/compiler/protocol versions, exact prompts and raw model responses, canonical validated plans, and private seed. Hash artifacts and bind public plans and results to the manifest. Approval must cover the same scenario version used in the prompt and runner.

Choose a manual policy consistent with one call per side: investigate infrastructure problems, retain raw invalid responses, and document any purely mechanical normalization in advance. Do not quietly rewrite tactical plans or request a second answer. An input change after publication should create a new fight version and apply the agreed refund/reopening rule. Q28 can remain unchanged: keep the seed private while retaining it for internal reproduction. A pre-run manifest commitment can make later substitution detectable without publishing the seed.

**Acceptance:** The runner rejects a manifest/artifact mismatch. An operator can reproduce a result from retained inputs and explain every invalid-plan disposition without relying on mutable provider aliases or container tags.

### R7 — Make the spike prove one complete path

**Evidence:** Q33 lists headless speed, determinism, and a visible retreat trigger. The work split tests them on different tracks: S8 depends on S6 but not the retreat work in S7; S9 renders the stock match from S2. The fit report explicitly distinguishes the dedicated relay from a simulating client.

**Impact:** All tasks can pass without showing that the final headless runner executes the trigger and produces a replay the renderer can faithfully play. Comparing whole replay files can also confuse metadata differences with simulation divergence.

**Recommendation:** Keep parallel spike tracks, then require one integrated fixture using the same pinned build, map, four-squad plan, seed, and retreat trigger. Run it twice headlessly in Docker; compare canonical result data and a sequence of simulation-state hashes. Render that fixture's replay and verify the retreat and final score against its event log. Define speed as simulated duration divided by wall time on named hardware and a representative unit count. Distinguish verification repetitions from Q21's single competitive run.

**Acceptance:** S10 links the reproducible command, retained artifacts, measured speed, comparison output, and playable video. If the spike fails, time-box diagnosis and estimate a fallback separately; an own simulator is not automatically a cheap substitute.

### R8 — Turn the $10 limit into an admission rule for cards

**Evidence:** Q23 implies 3–4 fights weekly. Across a four- or five-card month that is 12–20 fights and 24–40 contestant calls. If L8 uses one evaluator call per fight, the baseline is 36–60 calls before development experiments or failed requests. These are call-count estimates, not a price quote.

**Impact:** Cheap models alone do not demonstrate that map/capability prompts and long conditional plans fit the budget. L5's hard stop can exhaust funds after only one side has planned, leaving an advertised card unready.

**Recommendation:** Measure prompt size on the first scenario, cap output tokens, and record current provider prices and actual billed usage. Separate contestant, evaluator, and development spending. Reserve the maximum admitted cost of both sides and evaluation before accepting a fight; commit the spend reservation atomically across jobs. Define the policy when insufficient budget remains, without adding repair calls contrary to Q26. Track hosting, video rendering, storage, and egress separately from the stated LLM budget.

**Acceptance:** A cost worksheet fits a five-card month with explicit reserves, and the scheduler refuses an unaffordable fight before partially generating it.

### R9 — Include every distributed and visible asset in launch readiness

**Evidence:** Q36 allows placeholder sprites. A1–A5 cover terrain and unit sprites, while the fit report also identifies UI chrome, cursors, and fonts as replacement work.

**Impact:** A visually complete battle can still depend on undeclared stock assets when packaged or rendered on a clean machine. Calling unit art a placeholder does not identify the source of the rest of the shipped or broadcast content.

**Recommendation:** Add an asset inventory with source, permitted use, attribution, and replacement status for the whole mod and video presentation. Use the research report's proposed own-asset approach as a launch requirement; mark any stock assets used privately in the spike. This review does not independently validate the report's licensing conclusions.

**Acceptance:** The launch image builds and renders on a clean machine using only the inventoried asset set, without downloading unapproved game content.

## Suggested next steps

1. Resolve R1–R3 and select Q33–Q35 policies in a short decision session; give each decision a named owner.
2. Run the integrated OpenRA spike in R7 while drafting the versioned protocol, fight manifest, and result schema from R5–R6.
3. Deliver one private vertical slice: scenario approval → two plans → validation/publication → internal bets → battle → video → settlement. Include failure and week-boundary cases before expanding the content set.
4. Keep the weekly card goal, but open public betting only after the result and ledger acceptance cases pass. Publish benchmark limitations and a measured cost envelope alongside the first card.

The draft and work split should be updated together after these decisions; this review deliberately leaves both source documents unchanged.
