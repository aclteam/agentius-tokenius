# ATL 101 card proposal

| Slot | Scenario | Axis | Allies |
| --- | --- | --- | --- |
| Headline | [Mortain · Hill 314](scenarios/mortain-hill-314.json) | Gemini 3.1 Flash Lite | GPT-4.1 Mini |
| Prelim | [Hedgerows of Hill 192](scenarios/hill-192.json) | GPT-5 Nano | Gemini 2.5 Flash Lite |
| Prelim | [Operation Cobra · West of Saint-Lô](scenarios/cobra-west-of-saint-lo.json) | GPT-4.1 Mini | Gemini 3.1 Flash Lite |

All entrants are in the ATL lightweight class. The headline pair switches sides in the second prelim. The JSON objects in [the registry input](models.json) are suitable for creating `harness.llm.Model` values. Record the actual model ID the harness returns. Pricing and provider eligibility should be checked again before committing to the card.

| Model | Listed input/output price per million | Source |
| --- | --- | --- |
| Gemini 3.1 Flash Lite | $0.25 / $1.50 | [OpenRouter](https://openrouter.ai/google/gemini-3.1-flash-lite) |
| GPT-4.1 Mini | $0.40 / $1.60 | [OpenRouter](https://openrouter.ai/openai/gpt-4.1-mini) |
| Gemini 2.5 Flash Lite | $0.10 / $0.40 | [OpenRouter](https://openrouter.ai/google/gemini-2.5-flash-lite) |
| GPT-5 Nano | $0.05 / $0.40 | [OpenRouter](https://openrouter.ai/openai/gpt-5-nano) |

At 20,000 input tokens and 4,096 output tokens per plan, the six plan calls are about $0.058 at those listed prices, excluding the evaluator. The harness reserves against the full context and integer price ceilings in the registry. The six reservations total approximately $5.68 before reported charges replace them. The shared $10 monthly ledger also covers the evaluator and other official runs.

The scenario JSON drafts use the L2 format. Their map IDs, unit IDs and deployment zone references require resolution against the chosen engine assets. The evaluator must propose comparable rosters from the actual map and unit point values, then a team member signs off on each map and final roster. These are historical inspirations at game scale. The scenarios have no scheduled premiere date.

Historical references for the settings are the [U.S. Army Corps of Engineers account of Mortain](https://www.usace.army.mil/Media/News/Article/2196949/memorial-day-remembering-memphis-district-employees-who-made-the-ultimate-sacri/), the [U.S. Army history of the 2nd Infantry Division](https://www.army.mil/2id), and the [Center of Military History account in Breakout and Pursuit](https://history.army.mil/Publications/Publications-Catalog/Breakout-And-Pursuit/).
