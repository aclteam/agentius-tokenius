# How the ATL battle engine works

_A beginner's guide, written 2026-12-06. The same content with a map drawing is in [`atl-engine-explained.html`](atl-engine-explained.html) (download it and open it in a browser)._

A game engine is a program that keeps a little world (map, soldiers, tanks) and moves it forward step by step. [OpenRA](https://www.openra.net/) is an open-source engine for classic strategy games. We took a copy (a fork) and changed it.

In the diagrams, **yellow** is built or changed by us and **dashed** is not connected to the runner yet.

## 1. What changed

```mermaid
flowchart LR
  subgraph N[Normal OpenRA]
    direction TB
    H[Human with a mouse] -->|clicks| E1[Game engine<br/>build base, make units, fight] -->|draws| S[Screen and sound]
  end
  subgraph A[Our ATL version]
    direction TB
    P[Two written plans] -->|read once| E2[Game engine<br/>fixed armies, fight only] -->|writes| R[Result and replay files]
  end
  classDef ours fill:#ffe3a8,stroke:#a86b00,color:#000
  class P,E2,R ours
```

## 2. One battle, start to finish

```mermaid
flowchart TD
  L[LLM A and LLM B<br/>one call each] -.-> J[2 plan files<br/>JSON: squads, orders, ifs]
  J --> V[Validator<br/>unknown unit? off the map?]
  V --> C[Compiler<br/>JSON becomes Lua]
  C --> M[Map package<br/>terrain + armies + plans]
  M --> G[Engine runs it<br/>no screen, plus a seed]
  G --> O[result.json + replay]
  O -.-> MP4[MP4 video]
  MP4 -.-> W[Website and bets]
  classDef ours fill:#ffe3a8,stroke:#a86b00,color:#000
  classDef todo stroke-dasharray:6 4
  class J,V,C,M,G,O ours
  class L,MP4,W todo
```

## 3. What is inside the engine

Each layer uses the one under it.

```mermaid
flowchart TD
  X["executor.lua: the sergeant<br/>reads the plan, tells units where to go (Lua)"]
  B["AtlBattle: the referee<br/>places armies, keeps score, picks the winner (C#)"]
  D["ATL mod: the rulebook<br/>12 unit types, weapons, armour, suppression, map (YAML, PNG)"]
  CM["OpenRA common parts<br/>walking, path finding, shooting, fog (C#)"]
  CO["OpenRA core<br/>clock, world, replays, Lua support (C#), with our headless patches"]
  PL["Null platform<br/>replaces window, graphics and audio with nothing"]
  X --> B --> D --> CM --> CO --> PL
  classDef ours fill:#ffe3a8,stroke:#a86b00,color:#000
  classDef mixed stroke:#a86b00,stroke-width:3px
  class X,B,D,PL ours
  class CO mixed
```

We added about 1,000 lines of C# on top of OpenRA, plus the mod's data files and the Lua sergeant.

## 4. How time passes

25 ticks make 1 second of game time. With no screen, the computer runs them as fast as it can.

```mermaid
flowchart LR
  T[World moves 1 tick<br/>units walk, aim, shoot] --> S[Every 10th tick<br/>sergeant checks each squad] --> R{Referee:<br/>army wiped out<br/>or time up?}
  R -->|no| T
  R -->|yes| E[End]
```

## 5. How a plan becomes movement

The LLM never controls units live. It writes instructions like these, from our German example plan:

```
squad "armour": 1 heavy + 3 medium tanks
  1. attack-move to WestBank
  2. attack-move to EastVillage
  3. hunt
  IF strength drops below 40%  THEN move to the rally point
```

```mermaid
stateDiagram-v2
  [*] --> Waiting
  Waiting --> Following: start delay passed
  Following --> Done: order list finished
  Following --> Triggered: an if comes true
  Done --> Triggered: an if comes true
  Triggered --> Holding: arrives
```

A trigger fires once and takes the squad over for good. A squad whose units all die is destroyed.

**Fog of war:** an "enemy spotted" trigger only counts enemies that side can see. The exception is the `hunt` order, which still finds hidden enemies.

## 6. The battlefield and the armies

The first map, Crossroads, is 80 by 64 cells. Germany starts in the west, the USA in the east, with a river between them and two bridges (main and north).

| Unit | Germany (count × points) | USA (count × points) |
|---|---|---|
| Rifle squad | 6 × 60 | 7 × 60 |
| Machine-gun team | 3 × 100 | 3 × 100 |
| Anti-tank team | 2 × 90 | 3 × 90 |
| Medium tank | 3 × 250 | 3 × 220 |
| Heavy tank | 1 × 500 | 1 × 400 |
| Howitzer | 1 × 300 | 1 × 300 |
| **Total (limit 2400)** | **2390** | **2350** |

**Who wins:** a wiped-out side loses at once. Otherwise, when time runs out, the side with the smaller share of its starting points left loses.

**Suppression:** infantry under fire slow down and shoot worse. Under heavier fire they cannot move.

## 7. Why a battle always replays the same

```mermaid
flowchart LR
  I[Same map, plans,<br/>seed and engine] --> A[Run 1]
  I --> B[Run 2]
  A --> S[Same winner and<br/>same sync hash]
  B --> S
```

The sync hash is a fingerprint of the game state. This is why a replay can be a small recording that the engine plays again.

## 8. What we did, in order

| Step | What it gave us |
|---|---|
| Spike (S1–S9) | Proved OpenRA can run with no screen, much faster than real time, repeatably, in Docker, and turn a replay into video |
| Mod (M1–M12, A1–A5) | WW2 units, weapons, armour, suppression, fog, win rule, first map, placeholder art |
| Plans (P1–P11) | Plan format, validator, compiler, Lua executor with triggers |
| Runner (R1–R5) | One command: map + 2 plans + seed gives result and replay |

## 9. Not finished

- The LLM pipeline does not feed the runner yet.
- The video script (`engine/render/`) and the website have not been run on a real battle.
- Better art, camera and combat effects sit on separate local branches.
- Balance numbers, art and the 50-second time limit are placeholders.
- The determinism check is run by hand.
- The engine fork exists only on one laptop.
