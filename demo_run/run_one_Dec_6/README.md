# Run one, 2026-12-06: first fight with LLM-written plans

| | Germany | USA |
|---|---|---|
| Model | `anthropic/claude-haiku-5.5` | `openai/gpt-6-luna` |
| Army value at start | 2390 | 2350 |
| Left at 90 s | 2210 (92.4%) | 500 (21.2%) |

**Winner: Germany**, by the time-limit rule: the side with the larger share of its starting army value left wins.
Map `crossroads`, seed 5, host engine. One fight with unequal armies and fixed sides: it does not compare the models.

| File | What |
|---|---|
| `germany.json`, `usa.json` | the plans the models wrote, unedited |
| `prompt-germany.txt`, `prompt-usa.txt` | what each model was asked |
| `scenario.json` | unit ids and named points |
| `result.json`, `strengths.json`, `events.json` | outcome and battle data |
| `replay.orarep`, `map.oramap` | the simulation; both are needed to play it back |
| `fight.mp4` | video of this fight |
