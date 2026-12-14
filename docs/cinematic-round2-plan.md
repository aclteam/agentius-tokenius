# Cinematic round 2: angle, blood, town, 3D feel, textures

Plan only, written 2026-12-14. Nothing implemented; nothing in the fork was edited (read and inspected only). Base: fork branch `atl-fx-cinematic` @ `af93ca78ba` (worktree `../openra-spike/OpenRA-fxc`). All engine/mod work below happens in new worktrees of the fork and needs the user's go-ahead to **edit** the fork (the current approval covers reading and building). Cosmetic only: the sim must not change (sync hash `226835676`, seed 12345 default plans, see [cinematic-fx.md](cinematic-fx.md)).

## 1. What the code says (findings that drive the plan)

| Finding | Where | Consequence |
|---|---|---|
| World to screen is linear and **orthographic**: `x*TileSize.Width/1024`, `(y-z)*TileSize.Height/1024`. Width and height are independent | `WorldRenderer.ScreenPosition`, `DefaultTerrain.TileSize` (default 24x24, settable in the tileset `General`) | A non-square `TileSize` is a native, sim-neutral **oblique ground squash**. True perspective pitch does not exist |
| A world post-process pass hook exists (`IRenderPostProcessPass`, `RenderPostProcessPassBase`, GLSL in `glsl/postprocess_*.frag`). `AfterActors` runs on terrain+actors, **before** shroud, overlays and the HUD. Source is `GetRenderBufferSnapshot()` | `WorldRenderer.cs` ~l.299, `Traits/World/RenderPostProcessPassBase.cs` | Keystone, tilt-shift blur, haze, bloom can be done in the engine without touching the HUD or the sim. Renderer is GL 3.3 on Mesa llvmpipe: shaders work, speed is the limit |
| Terrain tile sprites are created with scale 1; sequences (units, FX) support `Scale`, per-renderable `Rotation`, `Tint`, `Alpha`, and `BlendMode` (Additive, Multiply, ...) | `DefaultTileCache.cs`, `DefaultSpriteSequence.cs`, `SpriteRenderable.cs` | Hi-res terrain means a bigger `TileSize` (tiles must be exactly cell-sized). Hi-res units/FX can use `Scale` |
| Art generators already paint at **4x** (96 px tiles, 4x supersampled units) and downsample to 24 px | `gen_tiles.py` (`G = 4`), `gen_units.py` | 2x (48 px cell) is mostly a parameter change, not new art. Output is currently thrown away |
| Infantry actors are a **squad** (2-3 soldiers) drawn top-down at 32x32 in a 24 px cell; houses are 2x2 terrain tiles; no building or tree actors; map `Actors:` is empty (units come from Lua) | `de-rifle.png` (512x480, 16 facings), `atl-tiles.png` (504x264), `maps/*/map.yaml` | "Soldiers visible" needs **new unit art drawn at an oblique angle**. No shader can turn a top-down sprite into a side view |
| Blood today: 4 splat frames (40x40), 1 pool (6 frames, 32x32), 1 stain (14x14), random pick only; no random rotation, scale or tint | `fxsplat.png`, `fxpool.png`, `fxstain.png`, `FxBloodOnDamage.cs` | Variation is cheap: it is mostly more art plus per-instance rotation/scale/tint (all supported by `SpriteRenderable`) |
| `Game.TakeScreenshot()` is public static | `Game.cs` l.729 | `ReplayDirector` can write lossless PNG stills at chosen ticks: frame review with no video and no ffmpeg |
| Docker render image has ffmpeg; the host has none (`ffmpeg: not found`), PIL 12.3 and numpy 2.5 exist, colima is stopped, Blender is not installed | this machine | See section 7 |

## 2. Item 1: camera at a slight angle so soldiers are visible

**Honest answer.** A true camera pitch is impossible in OpenRA's 2D sprite renderer (the only pitch the engine knows is its voxel `ModelRenderer`, which needs `.vxl` models and a flat world around them). What works is the classic RTS trick: **oblique projection**, a squashed ground plus sprites drawn for that angle.

| Option | Verdict |
|---|---|
| A. `TileSize` non-square (e.g. 48x36, ground squashed to 0.75, about 49 degree elevation) + all sprites pre-rendered for that angle | **Recommended.** Native, no shader, sim-neutral (WPos is untouched). Soldiers are visible only because the unit art is redrawn (item 5 / WP3) |
| B. Shader keystone on top of A (far rows a bit smaller, near rows bigger) | **Recommended as a subtle add-on** (item 4). Alone it cannot show soldiers |
| C. Warp the finished video in ffmpeg (`perspective`) | Rejected: the HUD is already burned into the capture and would warp too |
| D. Voxel units (`ModelRenderer`) at engine camera pitch | Rejected: needs a `.vxl` generator, terrain stays flat, big unknowns |
| E. Isometric grid (`RectangularIsometric`) | Rejected for round 2: changes cell geometry, the grid type and replays; sim risk (see D4) |
| F. Godot 2.5D/3D viewer | See section 8 |

Decision values (one file, `mods/atl/tools/projection.py`): `CELL_W = 48`, `CELL_H = 36` (`PITCH` 48.6 degrees). The implementer renders three stills at 60/50/40 degrees equivalent and the user picks (D2) before the art is regenerated at scale.

Side effects to handle: effects drawn as ground ellipses (decals, scorch, blood, burning ground, craters) must be authored squashed to 0.75 in y; airborne effects (flash, smoke, debris) stay round. Projectile z-lift uses `TileSize.Height`, so shell arcs get 25 % lower: acceptable. Shroud and fog sheets (24x24 now) must be regenerated at the new cell size. `Viewport` min/max zoom come from the mod's viewport sizes: re-check them (`mods/atl/mod.yaml`).

**Files:** `tilesets/temperate.yaml` (generated, `TileSize:` in `General`), `tools/gen_tiles.py`, `tools/gen_units.py`, `tools/projection.py` (new). **Verify:** stills at three pitches; `check_determinism.py` still `226835676`; `utility.sh atl --check-yaml` 0 errors. **Risk:** the unit and FX look is wrong until all packages have landed: work on branches, merge in order (section 9).

## 3. Item 2: blood variation, liquid look (WP4)

Diagnosis: 4 identical splats, 1 pool, 14 px stain, uniform red, no rotation. Plan, in order of payoff:

1. **Variation by instance (no new art):** random rotation (`WAngle`), scale 0.6 to 1.4, alpha, and a tint in a dark-to-bright crimson range per decal, all through `Game.CosmeticRandom` in `FxBloodOnDamage`/`SpawnFxOnDeath`. Splat orientation follows the hit direction where the damage source is known (spray, not blob).
2. **Many more shapes:** 24 splat shapes (metaball/Worley unions with satellite droplets and trailing droplet streaks), 8 pool shapes each with a 10 frame growth animation (spreading, irregular edge, not a scaled disc), 6 drag streaks for crawling or pinned deaths, 3 sizes of droplet sprays. Generated procedurally (numpy noise + PIL at 4x) by a new `gen_blood.py`, seeded, reproducible.
3. **Liquid look by layering:** (a) dark base layer with `BlendMode: Multiply` so the ground texture shows through; (b) a thin brighter inner layer; (c) a small specular highlight layer (Additive or Screen, offset toward the light, 2 to 4 sharp blobs) so it reads wet; (d) **drying**: over about 12 s the highlight fades first, then the colour shifts toward dark brown (separate dry frames cross-faded with `Alpha`). Pools meniscus: darker rim, lighter centre.
4. All ground layers squashed to the oblique plane (item 1) and honour the existing `fxblood` lobby toggle and `RequiresBlood`.

**Files (WP4 only):** `tools/gen_blood.py` (new), `tools/gen_fx_cinematic.py`, `bits/fx/fx{splat,pool,stain,blood,gib,mist}.png`, `sequences/fx.yaml`, `rules/fx.yaml`, `OpenRA.Mods.ATL/Traits/FxBloodOnDamage.cs`, `SpawnFxOnDeath.cs`, `Warheads/FxDecalWarhead.cs`. **Verify:** one-battle stills at ticks with many deaths: no two adjacent decals identical (a script counts distinct (shape, rotation) pairs among decals in a tick, target 80 % distinct); frames reviewed by eye; `FX.*` caps: decals expire (existing lifetimes), so no unbounded sprite growth. **Risk:** too many alpha layers cost llvmpipe fill rate: cap decals per battle (a counter in the C# traits, cosmetic only).

## 4. Item 3 and 4: town and 3D feel

### Item 3: town (WP2)

Today the map is green grass with a few 2x2 roof tiles. Known limit: `hedgerow-village` and `crossroads` terrain **types** decide movement, so they cannot change without changing battle outcomes, plans, and the approved scenario rosters (Q15, Lua named points).

Recommended (decisive): **restyle, do not re-plan.**
- Both existing maps keep their terrain-type grid **cell for cell** (a new script `tools/check_terrain_types.py` compares `map.bin` terrain types before and after; zero diffs allowed). Everything added is cosmetic.
- New tall, upright **building and prop sprites** (houses with walls and roofs, church, barn, shop fronts, walls, well, market stalls, tree crowns, hay, vehicles wrecks as props) rendered at the oblique angle, placed by a new **render-only world trait** `AtlDecor` (reads `maps/<map>/decor.yaml`, spawns non-`ISync` `IEffect`s that `Render()` sprites; z-sorted with units by base y). It creates **no actors**, so unit ids, the actor id counter and the sync hash cannot shift. It does not run under the Null platform.
- Buildings sit only on cells that are already non-walkable or `Rough` house/ruin/wall/hedge/forest terrain, so units never visibly walk through a wall. Everything else gets ground dressing as terrain tiles: cobbled streets and plazas, kerbs, gardens, fields in rows, ditches, puddles, hedges, worn dirt paths, shadow tiles under decor.
- Optional, **user decision D1**: a third, new map (`riverside-town`) designed as a real town with new terrain types and its own scenario. That changes Q15 and the harness's approved rosters, so it is not in this round.

**Files (WP2):** `tools/gen_tiles.py`, `gen_maps.py`, `gen_decor.py` (new), `artlib.py`, `textures.py` (new), `bits/atl-tiles.png`, `bits/decor/*`, `tilesets/temperate.yaml`, `maps/{crossroads,hedgerow-village,shellmap}/{map.bin,map.png,map.yaml,decor.yaml}`, `rules/decor.yaml`, `sequences/decor.yaml`, `OpenRA.Mods.ATL/Traits/World/AtlDecor.cs`. **Not touched:** `scenario.yaml`, `battle.lua`, per-map `rules.yaml`.

### Item 4: does it feel 3D? (WP1 + WP2 + WP3)

Honest cue list, with what is feasible:

| Cue | Feasible? | Plan |
|---|---|---|
| Oblique angle with upright sprites | yes | Item 1 |
| Consistent light direction, baked shading, soft contact shadows and long cast shadows from tall objects | yes | Shadows baked into decor and unit sprites from one `LIGHT_DIR` in `projection.py`; terrain tiles lit from the same side with a bump-lit height map (numpy) |
| Height: tall buildings and tree crowns occlude what is behind them | yes | `AtlDecor` effects, z-sorted. Cap decor height so a soldier is never hidden fully for long (acceptance check in WP2) |
| Fake perspective (keystone) | yes, subtle | `AfterActors` post pass: horizontal scale goes from 0.92 at the top to 1.0 at the bottom; sampled so every output pixel lies inside the source (no black wedges, no overscan); 4-tap bilinear done with `texelFetch` |
| Tilt-shift depth of field, atmospheric haze toward the top, soft bloom on explosions | yes, mild | Same pass. Focus row follows the director's focus point (uniform fed from `ReplayDirector`; pure function of tick, no RNG). Bloom is optional and must stay inside the perf budget |
| Ambient occlusion | partly | No depth buffer: baked AO under decor and units; screen-space AO rejected |
| Parallax | no | Fixed orthographic camera; lean-by-height would need a change of `combined.vert` used by everything; stretch idea only |
| Real 3D (perspective camera, 3D meshes, real shadows) | not in OpenRA | Godot viewer, section 8 |

**Files (WP1):** `glsl/postprocess_atl_cinematic.frag` (new), `OpenRA.Mods.ATL/Traits/World/AtlCinematicPass.cs` (new, `RenderPostProcessPassBase`, `AfterActors`), `mods/atl/rules/post.yaml` (new), `OpenRA.Game/Support/ReplayDirector.cs` (re-fit framing and feed focus), `LaunchArguments.cs` (new `ReplayFx`, `ReplayStills`), `docker-render/*`. The pass is enabled only by `Launch.ReplayFx`, so battles and the determinism check never run it. **Verify:** stills with the pass on and off (same tick), perf: render wall time at most 1.4x the round 1 time at 1280x720; HUD untouched; no black edges.

## 5. Item 5: higher quality textures

**Resolution.** Move to a 48 px cell (2x), keep 96 px as the generator's internal size. Render at 1920x1080 for finished videos (`RES=1920x1080`), 1280x720 for hillclimb. 4x (96 px cell) only if the 2x stills look soft; cost grows 4x in sheet size and fill rate.

**Source of texture detail (D3, decision for the user, Q36):**

| Source | Quality | Licence | Cost | Verdict |
|---|---|---|---|---|
| Procedural upgrade (numpy fractal noise, Worley, bump-lit height maps, grass blades, per-tile hue drift, edge blending, PIL at 4x) | good for terrain, fair for roofs and walls | ours | free | **Default, always the base** |
| CC0 photographic/PBR textures (ambientCG, Poly Haven; both CC0) as the albedo source for grass, soil, cobble, roof tiles, brick, planks, tinted and blended to the ATL palette | best terrain quality | CC0, no attribution required but logged | free | **Recommended add-on**; tiles stay seamless |
| CC0 3D models (Kenney, Quaternius; per-asset licence on Poly Pizza, Sketchfab) rendered to sprite sheets in Blender | best for units, vehicles, buildings and the correct oblique look | check each asset; CC0 only | free, Blender install | **Recommended for vehicles and buildings** (WP3); soldiers fall back to a self-built puppet |
| AI-generated images (the Higgsfield skills exist on this machine) | high detail, but no seamless tiles, no 16/32 consistent facings | provider terms, uncertain for redistribution | **paid credits** | Not used by default; concept art only if the user approves (D3) |

Rules: no Red Alert or other game-derived art (AGENTS.md); raw downloads live outside both repos (`~/atl-assets/`, never committed); only derived tiles/sprites are committed, with `mods/atl/tools/textures/SOURCES.md` (file, URL, licence, date, sha256). I verified none of these licences online in this session; the implementer confirms each pack's licence page at download time and records it.

**Size budget (fork repo is private and backs up to `atl`):** today `mods/atl` is 4.8 MB. Round 2 cap: **+30 MB of PNG in total** (tiles 2-3 MB, units 12-15 MB, decor 3-4 MB, FX 3-4 MB), PNG optimised (`optipng`/PIL `optimize=True`). Generators are seeded and deterministic, so regenerate-and-commit **at milestones only** (each package at most 3 art commits; every regenerated sheet adds its full size to git history). No art enters the AT repo (existing rule); this repo only gets docs and a small frame-review script. `SheetSize` in the tileset must grow to 2048 (96 px frames, 209 templates).

## 6. Verification, for every package

1. **Determinism** (hard gate): `python3 -I engine/runner/check_determinism.py --engine ../openra-spike/<worktree>`; seed 12345 sync hash stays `226835676` on `crossroads`; WP2 first records the `hedgerow-village` baseline on `af93ca78ba` and keeps it. Also `make`, `make check`, `./utility.sh atl --check-yaml` (0 errors), and `engine/runner/ci.sh` once before merge to `atl-release`.
2. **No sim leakage checklist:** no `ISync`, no actors, no `SharedRandom`, `Game.CosmeticRandom` only, nothing that reads `Game.Renderer` when headless, terrain-type grid diff = 0.
3. **Frames:** stills first (WP1 `ReplayStills`), then the video through the existing `demo/hillclimb.sh run <label> --engine DIR` (contact sheet every 2 s, seeds 7/11/23). Human A/B stays the judge ([rubric](../demo/hillclimb/README.md)); proxies only guide.
4. **Perf:** report wall time per render; capture is x11grab at 25 fps, so a slow frame is a dropped frame.

## 7. Seeing frames without host ffmpeg

- **Easiest:** `brew install ffmpeg` (also needed by `demo/hillclimb.sh`). Needs the user's OK; it is a system change.
- **No install:** the render image (`openra-render:atl-<commit>`) contains ffmpeg: `docker run --rm --entrypoint ffmpeg -v ~/atl-battles/fxc:/w <image> -i /w/replay.mp4 -vf fps=0.5,scale=640:-1,tile=6x4 /w/sheet.png`, after `colima start`. `demo/render.sh` starts and stops colima itself.
- **Best for texture review:** WP1's `Launch.ReplayStills=<ticks>` writes full-resolution lossless PNGs through `Game.TakeScreenshot()` (video compression hides texture detail). Add `ReplayStills` output to `render-replay.sh` so the pngs land in `OUT_DIR`.

## 8. Does the Godot investigation change anything?

No for this round. [migration/04](../migration/04-rendering-and-assets.md) recommends staying 2D and revisiting 2.5D after parity. Real perspective pitch, 3D meshes and real shadows exist only in a **Godot log-driven viewer** that renders a state log exported from the current OpenRA sim (no sim rewrite; untested, migration README decision 1). The runner already writes `events.json` and `strengths.json`, but positions, facings and unit state per tick would be new. Rough estimate: 1 to 2 weeks for a one-map prototype, unverified. Whatever round 2 builds is reusable there (sprite sheets, textures, decor layout, blood shapes). **D5:** do you want a 2-day Godot viewer spike after round 2, or is oblique 2.5D enough?

## 9. Work packages (4, non-overlapping)

Fork worktrees: each package gets its own branch off `atl-fx-cinematic` named `atl-r2-<wp>` and worktree `../openra-spike/OpenRA-r2<wp>`. Integration branch `atl-fx-round2`.

| | WP1 Camera, post-process, review tooling | WP2 Terrain, town, decor, grid | WP3 Unit art (oblique, hi-res) | WP4 Blood, FX, shroud |
|---|---|---|---|---|
| Items | 1, 4 | 3, 4, 5 | 1, 4, 5 | 2, 5 |
| **Owns** | `glsl/postprocess_atl_cinematic.frag`; `OpenRA.Mods.ATL/Traits/World/AtlCinematicPass.cs`; `rules/post.yaml`; `mods/atl/mod.yaml` (registers `rules/post.yaml`, `rules/decor.yaml`, `sequences/decor.yaml`, `sequences/blood.yaml` in its **first** commit, as empty files); `OpenRA.Game/Support/{ReplayDirector,LaunchArguments}.cs`; `docker-render/*`; `demo/frames.sh` (AT repo, new: stills/contact sheet via docker or brew ffmpeg); `ATL-R2-CAM-NOTES.md` | `tools/{projection,textures,gen_tiles,gen_maps,gen_decor,gen_assets,artlib,check_terrain_types}.py`; `bits/atl-tiles.png`, `bits/decor/*`; `atl-shroud.png`, `atl-fog.png`; `tilesets/temperate.yaml`; `maps/*/{map.bin,map.png,map.yaml,decor.yaml}`; `rules/decor.yaml`, `sequences/decor.yaml`; `Traits/World/AtlDecor.cs`; `tools/textures/SOURCES.md`; `ATL-R2-WORLD-NOTES.md` | `tools/{gen_units,blender_units.py,puppet.py}`; `bits/{de,us}-*.png`; `sequences/units.yaml` (generated); the unit-rendering blocks of `rules/defaults.yaml` (`RenderSprites`, `With*Body`, animation wiring only); `ATL-SPRITE-SPEC.md`; `ATL-R2-UNITS-NOTES.md` | `tools/{gen_blood,gen_fx,gen_fx_cinematic}.py`; `bits/fx/*`; `sequences/{fx,misc,blood}.yaml`; `rules/fx.yaml`; `weapons/*.yaml` (FX refs only); `Traits/{FxBloodOnDamage,SpawnFxOnDeath}.cs`; `Effects/*`; `Warheads/*`; `ATL-R2-FX-NOTES.md` |
| **Depends on** | none; its first commit (mod.yaml registrations) goes first | WP2-a (grid switch) is its own first commit, and WP3 and WP4 wait for it | WP2-a; `projection.py` | WP2-a; `projection.py` |
| **Merge order** | 1st (after WP2-a) | WP2-a **first of all**; rest 2nd | 3rd | 4th |

Shared, read-only for others: `projection.py` (WP2 writes, others import). `mod.yaml` and `rules/world.yaml`: nobody but WP1 touches them; WP2-4 add behaviour only through the pre-registered new files. If a package needs a new file registered, it asks WP1.

**WP2-a (half a day, merged first):** `projection.py` (`CELL_W/H`, `PITCH`, `LIGHT_DIR`), tile generator emits 48x36 tiles, `TileSize: 48,36`, `SheetSize: 2048`, shroud/fog regenerated, and a **temporary** `Scale: 2` in the `Defaults` of the unit and FX sequence files so the old art stays the right size until WP3 and WP4 replace it (they remove the `Scale`).

**Acceptance (each package; all include the determinism gate and a 0 error yaml check):**
- **WP1:** `ReplayFx` off gives the same frames as round 1; on gives keystone, tilt-shift and haze, no black edges, HUD pixel-identical; `ReplayStills` writes PNGs; director framing correct at the new cell size (the whole army is in view in the establishing shot); render time at most 1.4x; contact sheets before and after attached.
- **WP2:** terrain-type diff 0 on all three maps; both fight maps visibly town-like in stills (streets, plaza, upright buildings with shadows, props, varied ground, no visible grid or repetition at 1920x1080); `AtlDecor` creates no actors (battle hash unchanged); textures are from procedural or logged CC0 sources only; PNG budget respected.
- **WP3:** all existing sequence names and frame counts kept, so rules stay unchanged; soldiers' faces, helmets and rifles readable at the default zoom; 16/32 facings and shadows consistent with `LIGHT_DIR`; side colours still distinct at distance; every unit sheet under 1.5 MB.
- **WP4:** at least 24 splat and 8 pool variants; blood tint, rotation and scale vary per decal; wet look (highlight, drying) visible in stills; decal cap in place; blood toggle off removes all of it; ground FX squashed, airborne FX round; FX sized for the 48 px cell.

**Integration (after the four merges, by the coordinator, not a package):** merge into `atl-fx-round2`, run the determinism check on both maps, `ci.sh`, three hillclimb seeds, one 1920x1080 render, update [cinematic-fx.md](cinematic-fx.md) and the work split, then show the user the stills.

## 10. Open decisions for the user (not decided here)

- **D1 Town scope:** restyle only (recommended) or also a new town map with new terrain types (touches Q15, rosters, harness).
- **D2 Pitch:** 60, 50 or 40 degrees (ground squash 0.87, 0.77, 0.64); chosen from three stills before art is regenerated.
- **D3 Art source (Q36):** procedural only; procedural + CC0 photo textures + CC0 models (recommended); or paid AI generation.
- **D4 Anything that changes footprints or sim:** isometric grid, terrain-type edits, real building actors, map heights. All rejected here because they change determinism, replays or plans. Say so if you want any of them.
- **D5 Godot viewer spike** after round 2 (section 8).
- **D6 Install ffmpeg** with brew, or use the docker shim.
- **D7 Default render resolution** 1920x1080 for finished videos (about 2.25x the pixels; confirm render time is acceptable).
- **Edit go-ahead** for the fork worktrees; plus the existing note that the fork's upstream `AGENTS.md` bars automated agents from modifying it (do not edit that file).

## 11. Risks

- **Mixed scales until all packages merge:** the shim in WP2-a avoids a broken intermediate look; do not render for judgement before the merge.
- **Blur from the shader pass:** keystone magnifies the bottom by at most 8 %, so use 2x art; keep blur off the focus band; tunable by a launch argument.
- **llvmpipe speed:** 1920x1080 plus post pass could drop frames in x11grab. Mitigate with SPEED<1 or a lower FPS during capture; measure first.
- **Procedural look can still read as "fake":** the CC0 albedo path is the mitigation. Judge on stills at 1:1, not on the contact sheet.
- **Z-sorting of tall decor can hide soldiers:** acceptance checks in WP2; decor height cap.
- **Repo growth:** milestone commits only; budget in section 5.
- **Hillclimb proxies** were calibrated on the old look; re-baseline once (`demo/hillclimb.sh run round2`) and trust human A/B.
