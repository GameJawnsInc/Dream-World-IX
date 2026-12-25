# Overworld (WorldMap / "WM") engine mechanics — Memoria/FF9

The engine-level reference for FF9's world map: the update tick, the actor/position model, the 13 world
states, the minimap/place-name subsystems, and the encounter machinery — plus the `world-*` authoring
commands those mechanics enable. It is for anyone doing overworld authoring or debugging world-map
behavior. The page has two halves: the mechanics reference comes first; per-command recipes run from
"Authoring a new overworld entrance" down. Everything here is C# in the Memoria engine (built from FF9's
own game bytes), so every mechanic is ultimately traceable to source. Companion: the debug menu lives in
`Ff9mkDebugMenu.cs`; `ff9mapkit world-locate` decodes the entrance dispatch.

**In the Workspace:** most recipes below have a tool on **Maps ▸ World** → **Edit the map**, which runs the
same `world-*` verb and shows its verdict: *Add a prefab* (`world-prefab`), *Add forest* (`world-forest`),
*Add mountain* (`world-mountain`), *Add a hill* (`world-hill`), *Add an island* (`world-island`), *Reshape
the ground* (`world-terrain`), *Change with the story*, *Add a landmark* (`world-landmark`), *Shape a coast*
and *Carry a coast* (`world-transplant`), *Move the river* (`world-river`) and *Sink an island* (`world-sink`). The
command lines here are the expert route, and the only route for the verbs without a tool.

## Update / tick architecture
- **Driver:** `WMScriptDirector` (a HonoBehavior). `HonoUpdate()` → `kPadPush.CollectInput()` →
  `HonoUpdate20FPS()` → `ff9.w_frameMainRoutine()` → `ff9.w_frameUpdate()`. There is also a plain Unity
  `Update()` → `OnUpdate20FPS()` loop (count = `FPSManager.MainLoopUpdateCount`). `HonoFixedUpdate()` →
  `WMWorld.OnUpdate()` which is **empty**. `HonoLateUpdate()` = projection matrix only.
- **`w_frameUpdate()` case 2** (the per-tick body), in order: `world.OnUpdate20FPS()` (wrap + pin SkyDome to the
  actor) → `w_movementUpdate()` (movement; free-move branch gated on `ff9.GetUserControl()`, else re-ground) →
  `w_frameUpdateEvent()` → `ServiceEvents()` → `ProcessEvents()` → **`eBin.ProcessCode()`** (the world `.eb`) →
  SPS → `w_cameraUpdate()` → `w_worldUpdate()`.
- **`w_frameService()`:** `w_movementService()` (shadows ONLY) → `w_worldService()`→`w_cellService()` (world
  effects) → `w_naviService()`.
- Logical tick ≈ 20 fps; render ≈ 60 fps (so a logical-tick change shows ~2–3 render frames after an OnGUI action).

## Actor / position model
- The player is a `WMActor` (`ff9.w_moveActorPtr`) — a MonoBehaviour on a GameObject `<name>WM`, **child of
  `TranslatingObjectsGroup`** (created in `WMWorld`; despite the name it stays FIXED at the origin — never
  translated). `originalActor` = the event `Actor`/`PosObj`, whose `.pos[]` are fixed-point coords.
- `WMActor.pos` getter = `transform.position` = **SCREEN** (wrapped) Unity units. `RealPosition` =
  `World.GetAbsolutePositionOf(transform)` = **ABSOLUTE** (un-wrapped) world units — the value the minimap +
  `ff9.w_frameGetParameter` (cases 201/202/203) use. Log both when debugging.
- Transform-writing setters: `.pos`, `.pos0/1/2` (each writes `transform.position` **and** `originalActor.pos[]`),
  and `SetPosition(x,y,z)` (fixed-point; writes transform + `SetAbsolutePositionOf` + `lastx/y/z`, but NOT
  `originalActor.pos`). Units: **fixed-point = worldUnits × 256**; `ff9.UnityUnit(f)` returns `f×256`.
- **Wrap:** 24×20 blocks of 64u. `OnUpdate20FPS` sets `BlockShift = 0` then `while(!Wrap()){}` to re-center;
  blocks carry `InitialX/Y` (content identity) vs `CurrentX/Y` (screen slot). `SetAbsolutePositionOf(t, absPos)`
  maps an absolute coord onto whichever loaded block currently holds that identity (`CurrentX*64 + local`).

## Player capabilities
- **Vehicle / control mode:** `gEventGlobal[190]` = `ff9.w_moveCHRControl_No`; `ff9.w_movementChange()` re-reads
  it (in the non-Bee scene) and applies the movement profile from `ff9.w_moveCHRControl[]` (the static table in `ff9.cs`). Modes:
  0 foot · 1–5 chocobo (terrain variants) · 6 gold-flying · 7 Blue Narciss (boat) · 8 Hilda Garde III · 9
  Invincible. Boarding is event-driven (swaps the controlled actor). The debug-menu **vehicle swap** does the null-safe
  *profile* swap (`[190]` + `w_movementChange`): terrain access / flight / speed / camera change, but Zidane keeps
  his model, and flying gives flying *collision* without ascent (no actor swap).
  `gEventGlobal[102]` = a separate `wmID` used by `WorldConfiguration`.
- **⚠ The profile swap is NOT safe in every world state (crash class).** `w_movementChange` is C#-null-safe, but
  each overworld state runs a different `EVT_WORLD_WORLDxx` event-script dispatcher. **Boarding a vehicle sets
  `[190]` AND the per-vehicle nav state (`Map.Byte[24/25/26]`) together; the debug-menu swap pokes only the byte.** So on
  any state whose **per-frame vehicle switch (entry-1/tag-1, `op_0B` on `Global.Byte[190]`)** has real nav arms
  (chocobo / air / boat), forcing a mode — *even one the game legitimately uses there* — drives that arm on
  uninitialised nav state → a `CalcStack` expression underflow (`[CalcStack.pop] topOfStackID == 0`, spammed
  per-frame) → crash. **In-game proven (2026-07-02): on WORLD00 both chocobo (1–5) AND airship (7–9) crash;
  only foot (0) is safe.** The underflow itself is soft (`CalcStack.pop` returns 0 and continues); the crash is a
  secondary fault off the corrupt branch. The real game never hits this because it always boards through the
  event sequence. **Fix (s22, debug menu, commit 887ea62 + follow-up):** the vehicle buttons are gated per
  `wldMapNo` (`VehicleAllowByWorld` in `Ff9mkDebugMenu.cs`) + a belt-and-braces refuse in `SetVehicle`:

  | wldMapNo | dispatcher | switch shape | allowed modes |
  |---|---|---|---|
  | 9002, 9010, 9011 | WORLD02/10/11 | foot-only switch, **benign** idle default (no nav arm) | **0–9 (all)** — safe no-op, C# profile still swaps (WORLD11 ★in-game) |
  | 9000, 9003, 9005, 9007, 9008, 9009 | WORLD00/03/05/07/08/09 | vehicle-discriminating (real nav arms) | **0 (foot only)** — any non-foot mode crashes |
  | 9001, 9004, 9006, 9012 | WORLD01/04/06/12 | cutscene, no vehicle switch | **0 (foot only)** (conservative) |

  **Reaching a test entrance on a gated state (WORLD00 etc.):** use the vehicle-independent **Go-tab (overworld)
  Teleport** (absolute X/Z, re-grounds) — the swap can't fly you there. Making a vehicle actually work on a
  discriminating state would require replicating the boarding nav-state setup, or a *profile-decouple* (set the
  C# movement profile — `w_moveCHRControl_No`/`w_moveCHRControlPtr`, both `public static` — WITHOUT touching
  `[190]`, so the `.eb` stays on its safe foot arm). Both are unproven follow-ups.
- **Chocobo:** summonable on track topographs 3/18/21/22/28 (`w_frameChocoboCheck`) + Gysahl (event layer);
  `ff9.w_moveChocoboPtr` / `w_movePlanePtr`, availability via `originalActor.isEnableRenderer`.
- **Discs:** `WorldConfiguration.GetDisc()` FIRST checks `_customDiscModifier.HasCondition` (the Memoria config
  Disc4 override), THEN falls back to `ff9.w_frameScenePtr >= 11090 ? 4 : 1` (re-derived every world load;
  2026-07-18 correction — "purely SC>=11090, no other flag" was overstated); stored in `ff9.w_frameDisc`
  (== `gEventGlobal[0]`). Only **WorldDisc1** and **WorldDisc4** prefabs exist (discs 2–3 reuse disc-1 content).
  `WMWorld.SetDisc(1|4)` → `SceneDirector.Replace("WorldMapDebug", FadeOutToBlack_FadeIn)`. Switch via
  `ff9.w_frameSetParameter(501, 11090)` (→disc4) / `(502, 0)` (→disc1) — the stock `WMBeeMenu` pattern. It's a
  COARSE switch (doesn't advance ScenarioCounter/party), so a mismatched save can show wrong geometry.
- **Entrance dispatch** (fully byte-resolved 2026-07-01): walking an event tile fires `ff9.WorldEvent(cellX,cellZ,id)`
  which packs `num = 0x8000 | (cellZ<<8 & 0x3F00) | (cellX<<2 & 0xFC) | (id&3)` and `Request(objUID0, 1, num)`;
  `EventEngine.GetIP` matches `num` against object-0's **function TAGS** (not entry ids) — so **an entrance is a
  FUNCTION in object 0 whose tag == the cell `num`** (53 of them on disc-1 WORLD00). No matching func → silent no-op
  (that's why a bare tile-IDALL edit can't create an entrance). The func sets a place index `Map.Byte[39]` + hands off
  (`RunScriptAsync 6 1 11`) to the shared dispatcher (object 1, `tag-1`): vehicle switch → func-0xB does
  `Byte[24]=Byte[39]+100` → the dispatcher's conditional `Byte[24]-=100` → `Byte[29]=Byte[24]` → the base-2 AREA switch
  (60 cases) on `Byte[29]` → ScenarioCounter → `Field(dest)` (0x2B). **So the destination is the func's `Byte[39]`
  (== the switch case); the tile's IDALL area is only designer-correlated, NOT the dispatch key.** Interaction is the
  standard action-button `!` prompt, not a tread warp. `ff9mapkit world-locate` decodes the whole chain
  (cell tags → case → field, with navipos landmark naming); journeys re-point via `worldmap_inject`/`field_remap`. **⚠ 13 DISPATCHERS:** the disc-1 overworld runs one of `EVT_WORLD_WORLD00..12`
  (p0data7) picked by the world MapNo (9000-9012 = entry/story state) — a new entrance must be added to the WORLDxx
  actually loaded (see below).
- **The game's own debug menu:** `WMBeeMenu` (the "Bee scene" = `WorldMapDebug`). Teleport buttons =
  `SetPosition(fixedPt) + w_movementChrInitSlice()`; disc = 501/502; change char = `WMScriptDirector.SetToNextChracter`.
  It is the ground-truth reference the debug-menu tools copy.

## The 13 world states (dispatchers) + the exit cascade

The overworld is not one script — it is **13 event-script dispatchers `EVT_WORLD_WORLD00..12` = `EventDB[9000..9012]`**
(registered in `FF9DBAll.Events.cs`). Exactly one is loaded as the world's per-frame brain, keyed by `ff.wldMapNo`.

**How the game picks one — the shared "exit cascade" (settled, byte-verified):** `WorldMap()` opcode `0xB6` →
`EventEngine.SetNextMap(arg)` → `ff9InitStateWorldMap(arg)` sets `ff.wldMapNo = arg` and loads `EventDB[arg]`
(`ff9.ff9InitStateWorldMap`) — **the opcode argument IS the wldMapNo.** But no field hardcodes a single target: all **79
world-exit fields carry a byte-IDENTICAL cascade** (verified identical in field 300 Ice Cavern e2/tag2 and field
2800 Dragon Gate e21/tag2) that emits **all 13** targets and selects by **`(ScenarioCounter band) × (Map.Byte[2]
region key)`** — a chain of `opDC(0)` SC gates, each with a `opD8(2)` switch on the per-visit region/coast key.
The SC band boundaries (5990 · [9615..9790] · 10400 · 11090) are identical across exit fields, and **11090 is
exactly `GetDisc()`'s disc-4 threshold**. `9009` is every band's **default arm** (the all-vehicle, all-field superset).

**Disc model:** ONE shared set of 13 for all four discs — no separate disc-4 family. SC<5990 → disc-1 {9000,9002,
9010,9011}+9001; 5990–10399 → disc-2/3 {9003,9005}+{9004,9006,9012}; 10400–11089 → late-disc-3 {9007}+9012;
≥11090 → disc-4 {9008}+9012; every band defaults to 9009. Disc 4 loads distinct **art** (`WorldMap/wmap/disc4/*`,
only `WorldDisc1`/`WorldDisc4` prefabs exist) but the **same `.eb` dispatcher family**.

| wldMapNo | role | disc / beat | vehicles boardable | notes |
|---|---|---|---|---|
| **9000** | free-roam | disc 1, most-open | foot + chocobo (0–6) | largest disc-1 entrance table (57 funcs); + Chocobo Forest/Hot&Cold |
| **9001** | **cutscene** | disc 1 (SC ~2910) | — | Cargo Ship → Field(503) |
| **9002** | free-roam, foot-only | disc 1, **earliest** | foot only | baseline Mist Continent (21 funcs, no chocobo) |
| **9003** | free-roam | disc 2–3 | foot + chocobo + fly + **boat (7)** | first boat state; + harbors {2173,2403} |
| **9004** | **cutscene** | disc 3 (~9400) | — | Hilda Garde 1 → Field(2261) |
| **9005** | free-roam | disc 3, Outer Continent | foot + chocobo (0–6) | cascade routes here on 9615≤SC≤9790 |
| **9006** | **cutscene** | disc 3 (~9400–9600) | — | Track Kuja → Field(2856) |
| **9007** | free-roam | late disc 3 | + **Hilda Garde III (8)** | own SC tier 10400–11089; + shrines {2550,2551} |
| **9008** | free-roam | **disc 4** | + **Invincible (9)** | sole state at SC≥11090; + {2752,2901 Memoria}; disc-4 art |
| **9009** | free-roam **superset** | all discs (default) | fullest (foot/chocobo/boat/Invincible) | every band's default arm; 63 fields |
| **9010** | free-roam, foot-only | disc 1, mid | foot only | baseline (same set as 9002/9011) |
| **9011** | free-roam, foot-only | disc 1, mid | foot only | baseline; the menu-proven safe vehicle-swap state |
| **9012** | **cutscene** | discs 2–4 (reused) | scripted (self-sets 190=6) | Chocobo Treasure → Field(1953) |

**Roles:** free-roam area-switch states (9000/02/03/05/07/08/09/10/11) each have the full entry-1/tag-1 dispatcher
(vehicle switch → base-2 AREA switch, ~59 cases → `Field()`) + a big entry-0 entrance-func table; the 4 cutscene
states (9001/04/06/12, named verbatim in `ff9.eventWorldMaps`) have no AREA switch and warp to a fixed
field. **A custom entrance must be added to the WORLDxx actually loaded at that beat** (`world-entrance` targets it).

**Region-key selection — RESOLVED 2026-07-02.** Within an SC band the state is picked by a **global region key
`opD8(2)`** (GLOB source, *not* `Map.Byte[2]` — a persistent `gEventGlobal` 16-bit value at index 2)
that **each exit field writes itself, SC-gated**, then the shared cascade's `op_0B`/`op_06` switch maps region-key →
`WorldMap(wldMapNo)`. Decoded from field 300's cascade (entry-2/tag-2, 19 `WorldMap` ops) and swept across all **61**
WorldMap-emitting fields — the region-key write is **per-field/heterogeneous** (field 300 writes {41,71}; field 262
{35,46,66,75}), confirming these are region-partitioned, not one shared value. Disc-1 partition (low SC band): region
key → **9000** {17,23,24,26,27,28,33,38,41,44,46,64,66,83}, **9002** {67–78}, **9010** {18,30,37}, **9011**
{35,36,42,43,45,50}, **9001** {52}; any **un-cased key → switch default = 9009** (no field writes 9009's own key 62).
So the four disc-1 free-roam states are distinguished by **which coast/area you exit into (× story)**, not a linear
sequence — all four are live. Disc-2/3 band → {9003 (bulk), 9005, 9004:key53, 9006:key55, 9012:key85}; late-disc-3 →
{9007 (bulk), 9012:85}; disc-4 → {9008 (bulk), 9012:85}; every band defaults to 9009. *(The exact real-world area
each small key names is a further nicety; the state map itself is settled.)*

**The "13" ARE the complete LIVE set — RESOLVED 2026-07-02.** EventDB also registers `9100=WORLDTS`, `9101=WORLDSV`,
`234=PAGE_1`, `286/598=WORLD_LND00/WM_LND00`, `287/599=WORLD_TRE00/WM_TRE00` (`FF9DBAll.Events.cs`) — but
`9100/9101` ship an `.eb` **only under `jp/`** (both 21760 B, full dispatchers, near-copies of a big WORLDxx) and are
**never invoked** by any field's exit cascade *or* any engine C# path (the only `9100/9101` refs are an unrelated SC
compare + animation ids) → **vestigial dev leftovers** (TS = title-screen, SV = save experiments). The LND/TRE/PAGE
ids have **no `.eb` asset at all** → dead name registrations. So on stock Memoria the reachable worlds are exactly
the 13 (9000–9012); authoring the game's own overworld targets those.

**A kit world beyond the 13: the blank world (9013–9099, custom engine only).** The custom engine bundle boots a world
id in the band 9013–9099 on a synthetic disc of 480 open-sea cells, and reads that world's per-cell overrides from a
namespace of its own, `FF9_Data/WorldMap/Disc9`, so nothing written there touches the game's world. A mod folder
makes one exist with two things, which `ff9mapkit world-blank --mod-folder <mod>` writes (default id **9013**, name
`WORLD13`; `--remove` takes them back): a `WorldScene 9013 WORLD13` line in its `DictionaryPatch.txt` (read at
launch, so the first time needs a relaunch), and the world's dispatcher, a byte copy of the game's `WORLD11` in every
language. In the Workspace it is the World tab's folder box entry **Start a blank world in <folder>…**. Land comes
from the world verbs with `--target-disc 9`, and a field enters it with `[[gateway]] to = "worldmap", world = 9013,
arrive = [x, z]` ([FORMAT](FORMAT.md)); a `world-landmark --disc 9` is the way back out. Recipes:
[OVERWORLD_RECIPES](OVERWORLD_RECIPES.md), "A blank world of your own".

## Minimap / place-names — four distinct subsystems

"Place name" conflates four independent layers. Keeping them apart is the point:

**1. Minimap MARKERS (the town/dungeon dots).** `ff9.w_naviLocationPos` = a **hardcoded C# `navipos[2,64]`**
(`struct ff9.navipos { Int16 vx,vy; Int32 tx,ty; }`, filled from literals in `ff9`'s static initializer). Indexed
`[w_naviMapno, locationId]` — `w_naviMapno = (w_frameScenePtr>=5990) ? 1 : 0` (set in `w_worldSystemConstructor`; **dim0 = disc 1**
(`<5990`, the Mist Continent, 26 markers), **dim1 = disc 2+** (`>=5990`, the expanded/Outer/Forgotten world +
disc-4 — one shared coord layout, NOT a separate disc-4/Terra map)). `vx/vy` = **baked minimap pixels**; `tx/ty` = **world coords** (fixed-point, used *only*
for airship autopilot). Render: `WorldHUD.DisplayFullmap` loops 0..63, spawns a `LocationPointer` at `vx/vy`
directly (markers do NOT use the live `w_naviGetPos` projection — that's the moving player/vehicle BLIP, a
separate pipeline, `ff9.w_naviGetPos`). **Visibility gate = save flags:** `ff9.w_naviLocationAvailable`
draws marker `n` iff `(vx|vy)!=0` AND unlock-bit `n` is set — the 64 bits are `gEventGlobal` bytes 92/94/96/98
(`keventNaviLocF0..F3`, `FF9Define.cs`) = **bits 736-799**. Disc-4 force-ORs `0x7C0`/`0xC000` into word 92
(`ff9.w_naviSystemConstructor`). Marker NAME = the world field's own text table 0: `FF9TextTool.GetTableText(0u)[locId+1]`
(`WorldHUD.DisplayFullmap`; special-case `63→49` Chocobo's Paradise). **A mod's own dots: engine patch s175**
(`MapLocations.txt`, below) — the table grows to `[2,256]` and is filled from data on every world load.

**2. In-menu location NAME (the header on approach / in the menu).** `FF9TextTool.WorldLocationText(GetSysvar(192))`
(`UIManager.MenuOpenEvent`, `MainMenuUI.DisplayGeneralInfo`; also tile-area-keyed in `ff9.w_worldLocationName`), from a `worldLocationText`
dict loaded from embedded `/ETC/worldloc.mes`. **`FF9TextTool.SetWorldLocationText` does NOT go
through `TextPatcher.PatchDatabaseString`** (unlike item/ability text) → **the kit's `TextPatch.txt >DATABASE`
cannot reach these**; the only no-DLL override is the legacy Memoria `[Import] Text=true` →
`StreamingAssets/Text/<LANG>/ETC/WorldLocations` (a single dir, NOT FolderNames-stacked).

**3. Continent-title BANNER (the big "Mist Continent" card).** `w_naviTitle` (set in `w_worldSystemConstructor`)
= a **hardcoded scenePtr switch** — only `2400/5990/9605/9890 → 0/1/2/3`. Render =
a pre-rendered **language-keyed sprite** (`FF9UIDataTool.LoadWorldTitle`, from `WorldHUD.SetContinentTitleSprite`); rect/fade timing
tunable via `WorldConfiguration` `Title` tokens (FolderNames-stacked), but the TRIGGER is hardcoded.

**4. Player/vehicle BLIP.** live `ff9.w_naviGetPos(x,z)` world→normalized projection, with TWO REGIMES keyed on
`ff9.w_naviMapno` (set at world load: `1` from scenario 5990 on, else `0`; the debug menu can override it): map 0 =
the disc-1 Mist chart, `sx = (x − 645.12) / 890.88`, `sy = 1 − (−z − 428.8) / 851.2` (a close-up window); map 1 =
the whole world, `sx = x / 1536`, `sy = 1 − (−z) / 1280`. Any other value leaves the point at (0, 0). Its `mode`
argument is never read. The corner minimap places the arrow at `(W·sx, H·sy)` over its own image.

**The full map's west bias (fixed by engine patch s177, 2026-12-16; `studies/overworld-editor/C41.md`).** Stock
drew the full map's arrow, view cone, hand and vehicle icons at `(W−96, H−80)·(sx, sy) + (−18, 14)` on map 1 and
`(W−100, H−90)·(sx, sy) + (0, 32)` on map 0, while the dots go at `12.5 + vx·mx, −12.5 − vy·my + H` under the same
parent (mx, my = `UIManager.ResourceX/YMultipier`). Measured in game: 10 screen px west of the dot frame on the
Mist continent, 19 west and 16 north at the far-west edge (1280x720). s177 places every pointer where a dot for its
world point is centred (map 1: `x·240/1536, −z·200/1280`, the stock dots' own scale; map 0: the fit to the 26
stock Mist-chart dots); the lab holds it within 0.1 px. On stock Memoria the bias remains.

**⚠ don't confuse:** `ff9.w_worldLocX/Z/SENum` is a **3-entry** proximity/SE table (Cleyra / Wind
Shrine / Earth Shrine), NOT the 64-marker table. And the field-entry place-name banner is the *separate*,
already-solved `FieldLocationName`/s33/`[field] location` seam.

**5. The map IMAGE itself (★ built 2026-07-12 — `world-minimap`, no DLL).** The big in-game map is a
mod-overridable loose PNG (`AssetManager.SearchAssetOnDisc("EmbeddedAsset/UI/Sprites/world_map_full_all.png")`,
FolderNames-stacked — Moguri ships its own HD copy, so the override must sit ABOVE MoguriMain; reorder
BOTH `FolderNames` AND `Priorities`, same order, or the launcher reverts the move at its next start).
`ff9mapkit world-minimap --mod-folder <mod>` DRAWS the folder's deployed overworld land onto the active map:
the engine's own projection (`w_naviGetPos`: the mapped world is exactly **1536×1280 units**) onto the image's
registered art rect (the stock land mask correlated against the chart's land pixels), moved by the chart's measured
drift to where the painted world sits there (`WORLD_MAP_DRIFT`, below; ★ 2026-10-12), land colours sampled from
how the map draws real islets, a darker rim. Data-derived end to end (the 49 live navipos town anchors verify the
registration). Only land the folder ADDS is drawn; a real cell's own stock land keeps its painted look.
RELAUNCH to apply. The custom continent appears on the map; its places get dots through `MapLocations.txt` (s175, below).

**The erase (★ built + in-game proven 2026-10-12).** Land the folder REMOVED from a real cell (`world-sink`, an in-place coast cut)
comes off the chart, repainted as the sea round it (`world/maperase.py`). The chart is hand-painted: its shapes
differ from the geometry, and the painted world DRIFTS off the registered frame linearly (~4% short down, ~0.9% narrow
across: right in the middle, up to ~24px off at the top and bottom edges; `WORLD_MAP_DRIFT`, fitted over 46
islands to ~1.3px rms). So each removed island is found on the ART — the stock geometry slid up to 20px round its
predicted drift to best overlap the drawn features (IoU) — and only what the chart draws of it goes: its
land, rim, shadow, and any halo whose water turned deep. The repaint is parchment where the new water is deep, else
what the kept chart beside it draws (the green halo or parchment), with the parchment's own grain. A site the chart
does not draw (the corner island at (0, 0), under the frame) is skipped and reported. The disc-1 **Mist chart**
(`world_map_full_mistcontinent.png`, shown below scenario 5990 — a separately painted close-up of the Mist
continent, registered at 1.300 × 1.3075 px/u) gets the same erase as its own override, never touching its corner
emblem. The CLI prints each site: pixels repainted, how far the chart sat from the geometry, or why it skipped.

**Authoring seams (no-DLL vs. rebuild):**
| Capability | Seam | DLL? | Diff |
|---|---|---|---|
| **Reveal/hide an existing marker via a flag** | `gEventGlobal` bits 736-799 (kit already names them: `flags.py`, region `worldmap_unlocks`) | **no** | **low ★ cleanest win** |
| **Rename an existing marker's map label** | world field `.mes` table 0 (`GetTableText(0)[locId+1]`) | **no** | med |
| Rename the in-menu approach name | legacy `[Import] Text` → `ETC/WorldLocations` only (not the kit's TextPatch) | no* | high |
| Add / move a marker at custom coords | `MapLocations.txt` (engine patch s175; ★ built 2026-12-15) — `world-landmark` writes one per named place | custom engine | **low ★ built** |
| Fire the continent banner for a custom scenePtr | hardcoded `w_naviTitle` switch in `w_worldSystemConstructor` | **yes** | high |

**★ Built + IN-GAME PROVEN (2026-07-02) — `[startup] reveal_markers`.** Proof: revealed Lindblum (locId 24,
bit 760) — flag read 1 after entering the field, and the overworld marker changed from **"?" to "Lindblum."**
**In-game refinement:** an undiscovered marker with valid coords still SHOWS (as `"?"`); the discovery bit reveals
its NAME — so the bit gates the label, not the dot's existence (refines the `w_naviLocationAvailable` render-loop
reading in System 1). The reveal-via-flag win is now a declarative surface:
```toml
[startup]
reveal_markers = ["Alexandria", "Ice Cavern", 5, "all"]   # names (ALL matching slots), locIds 0-63, or "all"
```
on any field compiles to `set GLOB.bit[736+locId] = 1` presets prepended to that field's Main_Init — **byte-identical
to the game's own exit-cascade discovery write** (`opE4(736+locId)=1`), so entering the field reveals those markers
(persisted, save-backed). By-name resolves every slot a name owns (`"South Gate"` → 6-10; `"Qu's Marsh"` →
21/29/40/45). Registry + resolver: `ff9mapkit/world/navimap.py` (`MARKER_NAMES`, `resolve_markers`); it composes at
campaign/journey scope (the startup merge carries `reveal_markers`). Reveal-only (set to 1); to hide, use a raw
`flags = [{flag = <736+locId>, value = 0}]`. ⚠ this reveals the 64 existing slots (disc-4 force-unlocks a few
regardless); a NEW dot is `MapLocations.txt` (s175, below).

**★ Built + IN-GAME PROVEN (2026-12-15, editor rung C39) — a mod's own dots: `MapLocations.txt` (engine patch s175).**
`<mod>/StreamingAssets/Data/World/MapLocations.txt`, read from every FolderNames folder (lowest priority first, so a
higher folder's line for an id wins) by `WorldConfiguration.PatchMapLocations` on every world load, after the table is
put back to stock:
```
Location <id> [Position=x,z] [Map1=vx,vy] [Map0=vx,vy] [Condition=<NCalc>]     id 0-254
Location <id> Clear                                                            drop a lower folder's line
```
`Position` = world units (also the airship auto-pilot's target: `tx/ty = x,z * 256`). `Map1` = the full map's pixel,
default `x * 240/1536, -z * 200/1280` — exactly the stock dots' scale (every live stock dot within a few px, median
0.3). `Map0` = the disc-1 Mist chart's pixel (no default: no dot there); its stock dots are hand placed, and
`mapdots.MIST_FIT` is the least-squares fit to them (`studies/overworld-editor/c39_navifit.py`, median < 1px, worst
~10). `Condition` = when it shows, read at EACH opening (no reload needed); none = the stock bit `736+id` below 64,
always from 64 up. The label is the name table's entry `id+1` ("?" past its end) — the very slot a landmark's
nameplate case reads, so **a landmark on case `c` takes dot `c-1` and is labelled with its own name**; its "visited"
bit is the nameplate's explored bit (cases 1-64: the dot's own discovery bit; 65-155: the kit's extended words). Each
dot read and each dot drawn is one `[MapLocations]` line in `Memoria.log`. Kit: `world/mapdots.py`;
`world-landmark --map-dot visited|always|off` (default visited); the Landmark card's picker beside the name.
Gotchas found in the lab: the first world load of a session reads the name table before the game has loaded it (the
LOAD line says '?'; the drawn label is right); and after s170's in-place `worldreload` the HUD ignores Select (the
full map never opens) — judge a dot at a real world entry.

**★ Built (2026-07-02) — `world-rename-markers` (rename a marker's label).** The other minimap no-DLL win.
`GetTableText(0u)[locId+1]` reads world text **block 68** (shared by all WORLD00..12) txid-0, newline-split after
its `[TBLE=…]` tag — and `DialogBoxSymbols.ParseTextSplitTags` **ignores the TBLE offset numbers**, so
renaming is a pure splice of the `locId+1`-th line (no offset math). `ff9mapkit world-rename-markers <cfg.toml>
--mod-folder <mod>` rewrites txid-0 and shadows it per-language into `FF9_Data/embeddedasset/text/<lang>/field/68.mes`
(`navimap.deploy_marker_renames`):
```toml
[[marker_rename]]
name = "Lindblum"      # or locid = 24 (a name renames EVERY slot it owns; South Gate = 6-10)
to   = "Falcon City"
```
Splices only the target line (other 63 names + all other txids byte-identical); `--lang all` (default) writes every
language, `--lang us` just one. RELAUNCH to apply. **★ in-game proven 2026-07-02** (renamed Lindblum → "Falcon City").

**Discovery-WRITE path — RESOLVED (probe 2026-07-02).** No engine write (only reads + the disc-4 force-OR):
each field's **exit cascade sets `GLOB bit (736+locId) = 1`** (the `.eb` token `opE4(lo,hi)` with `lo+hi*256 =
736+locId`, then `op7D(1,0) op2C`), revealing the markers **reachable from that exit**. Confirmed across **50 of
61** WorldMap fields: field 300 Ice Cavern → bit 739 (locId 3); field 262 Evil Forest → locId 1/2/3
(Alexandria/Evil Forest/Ice Cavern); the South-Gate fields → the locId 6-10 cluster; Alexandria Port (2403) →
locId 0. **So a mod reveals ANY marker with `set GLOB.bit[736+locId]=1` (no DLL) — this is the flag win, exactly.**
**Full `locationId → name` map — CAPTURED** (split world txid-0 by `\n`, index `locId+1`): 64 names — disc-1 (0-25)
= Alexandria Harbor · Alexandria · Evil Forest · Ice Cavern · Quan's Dwelling · Treno · South Gate ×5 · Ice Cavern ·
Observatory Mtn · Dali · North Gate ×2 · Gizamaluke's Grotto · Burmecia · Cleyra · Chocobo's Forest · Gizamaluke's ·
Qu's Marsh · Pinnacle Rocks · Lindblum Dragon's Gate · Lindblum · Lindblum Harbor; 26-63 (dim1) = Earth Shrine …
Oeilvert … Ipsen's Castle … Memoria (54) … Chocobo's Air Garden. **Slot counts: dim0 = 26 markers (0-25), 38 free
(26-63); dim1 ≈ 54 (0-48, 54-58), 10 free** — so the table has ample room, but a new marker's coords still need a DLL.
Kit's `worldmap_unlocks` band is 736-**823** (lumps in adjacent discovery bits e.g. `mognet_central` 815); the
**marker** bits are exactly 736-**799** (64).

## Overworld weather / environment — `Environment.txt` (no DLL)

`WorldConfiguration.PatchWorldEnvironment` reads a per-mod-folder
`StreamingAssets/Data/World/Environment.txt` (FolderNames-stacked) that overrides the overworld's **mist / rain /
weather-light / world-effects / place alternate-forms** (+ the continent-banner rect). Line grammar
`^(Place|Effect|Mist|Disc4|Rain|Light|Title)\s+(.*)$`; each `[Condition=<expr>]` is **NCalc** (`using NCalc`), so
`true`/`false` force on/off and a modifier is active if ANY of its conditions holds (conditions may reference world
state via `NCalcUtility.worldNCalcParameters`). **Kit: `ff9mapkit world-environment <cfg.toml> --mod-folder <mod>`**
emits the file (`ff9mapkit/world/environment.py`, `build_environment_txt`/`write_environment`):
```toml
[world_environment]
mist  = false                    # force the Mist-Continent mist OFF (true = on; omit a key = engine default)
disc4 = "ScenarioCounter >= 11090"   # NCalc condition passthrough (WorldDisc, ScenarioCounter, GetEventGlobalByte(i), ...)
# stack = "combine"              # OR with lower-priority folders' conditions instead of replacing them

[[world_environment.rain]]       # -> Rain Add [Position] [RadiusLarge] [RadiusSmall] [RainSpeed] [RainStrength]
position = [700, -800]           # WORLD units (engine ×256 via ff9.S); the numeric params are optional
radius_large = 400
strength = 220

[[world_environment.light]]      # -> Light Add [Position] [Radius] [Light]
position = [900, -600]
light = 2

[[world_environment.effect]]     # force a WorldEffect on/off (AlexandriaWaterfall, SandStorm, WindShrine, Windmill…)
name = "AlexandriaWaterfall"
on = false

[[world_environment.place]]      # force a WorldPlace alternate-form (Alexandria/Cleyra/Lindblum destroyed, …)
name = "Alexandria"
on = true
```
Valid effect names: `environment.WORLD_EFFECTS` (baked from `Memoria/World/WorldEffect.cs`). A place must be one of
the 9 with an alternate block form (`environment.FORM_PLACES`: SouthGate_Gate, Alexandria, FireShrine, Lindblum,
Cleyra, BlackMageVillage, WaterShrine, MognetCentral, ChocoboParadise); the engine never asks about any other, so the
kit refuses one. RELAUNCH to apply (parsed at overworld init). The `Title` token (banner rect/timing) is not yet
exposed. **★ in-game proven 2026-07-02** (`mist = false` forced the disc-1 Mist-Continent mist off).

**Stacking (after 1.0.0b19; terrain study defect 20).** The engine reads the base file, then every FolderNames folder
from the lowest priority to the highest, and conditions for one key accumulate: two folders that set `Place Cleyra`
OR their conditions. So the kit writes each place/effect/mist/disc4 line after its `Clear` (`Place Cleyra Clear`),
and the folder's condition replaces what lower folders set for that key; a higher folder is read later and can still
add a condition or clear this one. `stack = "combine"` writes no `Clear`. Rain and light zones are lists and always
add. On write the verb names each stacked line for the same keys (replaced below, still applied above). Memoria's
shipped `Environment.txt` header tells modders to write `Clean`, but the parser reads only `Clear`: a `Clean` line
does nothing, and the verb flags one in any stacked folder.

**What a place switches: 26 cells, two block forms (terrain study defect 19).** Each of the 9 places swaps a fixed
set of cells to their form-2 meshes once per world load (`ff9.w_worldChangeBlockSet`; `world-forms`
lists the cells and the default conditions). Seven are gated on disc 1; Mognet Central and Chocobo's Paradise switch
on a story flag on every disc. On those cells `Terrain`, `Object`, `VolcanoCrater1`, `VolcanoLava1` (and `Sea3-5` at
the Water Shrine cell (3,9)) are form-1 parts, and `Terrain2`, `Object2` and the other `*2` parts are form 2; water
and river parts render in both (`WMWorld.LoadBlock`). The s34 override key is the part's name, so a kit `Terrain`
edit there replaces form 1 only: when the place switches, the stock `Terrain2` comes back and the edit vanishes. A
`Block[x][y] Terrain2.ff9mesh` override replaces form 2 (walked in game: terrain study in-game round 1, story terrain
with no DLL; round 5 saw a form-1 edit vanish on the switch and a Terrain2 keep it). Every world writer now warns
when it writes a form-1 part of such a cell with no form-2 override beside it (the post-step every writer runs,
`discmirror.auto_mirror`), and `world-forms --mod-folder F` or `--stack` checks deployed overrides (exit 1 on one).
A disc-1 place's cells on disc 4, and a Path D namespace's cells (switched only in `CloneStockWorld` mode), are
reported as dormant.

**Editing form 2: `--form 2` (`world-terrain`, `world-deploy`).** It reshapes the place's alternate ground: the
deployed `Terrain2`, else stock form 2 (`0_2`), written back as `Terrain2`. Run the same edit with and without it to
make it in both forms. Its pins follow the form (the shared water and `Object2` hold it, the form-1 `Object` does
not), and every cell outside the place is held at its border. One place per edit; disc 1 or 4. Disc 4 is never
copied to (its form 2 differs from disc 1's on 5 of 20 cells): Mognet Central and Chocobo's Paradise, which switch
there too, get the edit re-run on disc 4's own form 2; the disc-1 places are left alone there. The Black Mage Village
flatten round 1 built by hand is exactly `world-terrain --at 1440 -928 --radius 12 --flatten --height 26 --form 2`.

**Story terrain on ANY cell (custom engine patch `s92`; terrain study P1).** Stock bakes the 26 cells above as the only
switchable ones. With `s92`, any other cell that has a loose `Block[x][y] Terrain2.ff9mesh` is armed at world load
(`IsSwitchable` set at runtime; no serialized field added), and switches to that ground when its
`Block[x][y] Form.txt` holds -- one NCalc line, evaluated once per world load like an `Environment.txt` condition
(`WorldDisc`, `ScenarioCounter`, `GetEventGlobalByte(i)` ...); no `Form.txt` = never. The engine registers a copy of
the cell's form-1 terrain as `Terrain2` (so the loose file replaces it) and keeps its form-1 Object in form 2, unless
a loose `Object2` replaces it. Authoring: `world-forms --mod-folder F --arm X Y --when "(GetEventGlobalByte(1089) & 1)
!= 0"` writes the `Form.txt`, then `world-terrain --form 2 ...` edits the cell's `Terrain2` starting from its own
form-1 ground. Cells with the same condition switch together and may be edited together; cells on different
conditions refuse one edit, as two places do. Disc 4 needs its own `--arm ... --disc 4`; then a form-2 edit is replayed
there. `Memoria.log` names each armed cell (`[CustomFormCells] armed ...`) and each switch. Stock Memoria ignores both
files. Proven in game on cell (6,12) (terrain study round 6): it switched on `true` and on a story flag set in a field,
stayed stock on `false`, the flag off and no `Form.txt`, and kept its Object walkable in form 2.

**Buildings that change with the story (engine patch `s93`; `world-forms --building2`).** An armed cell's building in
form 2 is its loose `Object2`: `--building2 X Y none` removes the stock building there, `PATH.obj` shows another
(render only; topograph 59 under its footprint), `keep` undoes it. Every stock building plugs a hole in its cell's
ground -- over 59 disc-1 cells, nothing else answers the ground query under 90% of a building's footprint
(`studies/terrain-malleability/forms/object2_census.py`) -- so removing one writes the cell's `Terrain2` with that hole
filled from the tiles around it, and refuses when the hole reaches the cell's edge (most towns: the building is the
ground there). On a cell with no stock building, `s92` ignores an `Object2`; `s93` registers it in form 2 only, and
makes a bare kit `Object` beside it form 1 only. Proven in game (terrain study round 7): a removed building, an added
one and `keep`, on two cells sharing one condition, on discs 1 and 4.

**Entrances that change with the story (`world-forms --entrance2`).** An entrance is ground tiles with IDALL event
bits, and the form switch swaps the walked ground whole, so an armed cell's entrance follows its two grounds: `off`
clears the bits in its `Terrain2` (closed once it switches), `only` clears them in its form-1 `Terrain` (open only
once it switches), `both` restores either. The world script's trigger stays; with no tile it never fires. Proven in
game on the Ice Cavern's entrance (terrain study round 8): an entrance is a prompt ("Enter with X"), and with
its tiles' bits cleared the prompt never shows.

## Debug-menu overworld teleport — the `SmoothFrameUpdater_World` reverter
`SetActorPosition`/`SetPosition` moved the player; it held ~2 render frames, then snapped back to the **exact**
prior position on the first logical tick. **Root cause: `Memoria.SmoothFrameUpdater_World`** — Memoria's own
60fps world frame-interpolation smoother (active when render fps > the 20fps logical tick; `SmoothFrameUpdater_World.Enabled`),
which keeps its **own** committed position store per `WMActor` (`_smoothUpdatePosPrevious`/`_smoothUpdatePosActual`,
captured each tick in `RegisterState()`). Two of its methods write the actor transform **DIRECTLY**, bypassing every
`WMActor.pos`/`pos0`/`pos1`/`pos2`/`SetPosition` property:

- `ResetState()` — `wmActor.transform.position = wmActor._smoothUpdatePosActual;`,
  an **unconditional** snap to the cached pos, run at the **START of every logical tick BEFORE movement**
  (`HonoBehaviorSystem.Update`, inside the `MainLoopUpdateCount` loop). **This is the reverter.**
- `Apply()` — a per-render-frame `Vector3.Lerp(prev, actual, t)`, **guarded** by `frameMove.sqrMagnitude < 100f`
  so a *big* teleport delta is **skipped** → the player visibly holds ~2 render frames, then the next
  tick's `ResetState` snaps him back. This accounts for every observed symptom.

Because both writes hit `transform.position` directly (not the `pos` property), stack-trace probes on the
`WMActor.pos*` **property setters** never fire for the player — a result easily misread as a
"non-C# native driver." It is plain Memoria C#. **Animation is ruled out as the reverter**:
`UpdateAnimationViaScript` samples `originalActor.go`, which `WMWorld.addGameObjectToWMActor` parents
**under** the `_WM` transform — so animation only moves the model's *local* pose inside the parent; it cannot
re-assert the parent's world position.

**The fix (the game's OWN idiom):** after repositioning, set `SmoothFrameUpdater_World.Skip = N`. The `Skip` setter
clears every actor's `_smoothUpdateRegistered` flag, so `ResetState` (guarded `!_smoothUpdateRegistered`) and `Apply`
(guarded `_skipCount > 0`) pass the actor over until the next `RegisterState` re-seeds prev+actual from the **new**
transform. The engine does exactly this whenever it repositions the world control actor —
`EventEngine.DoEventCode` (the `CC`/`DefinePlayerCharacter` opcode) and `SceneDirector` (scene change): both set
`SmoothFrameUpdater_World.Skip = 1`.
`Ff9mkDebugMenu.WorldTeleport` now does, in order: `EventEngine.SetActorPosition` (writes `po.pos[]` + `lastx/y/z` +
the wmActor transform) → `w_movementChrInitSlice` (re-ground Y) → `w_movementAutoPilotOFF` → **`SmoothFrameUpdater_World.Skip = 2`**
(the game uses 1; 2 gives margin because the debug-menu write lands from OnGUI at an arbitrary phase vs the tick). The movement
tick itself is NOT a reverter — `w_movementUpdate`/`w_movementControl` read the *current* transform (`lastx/y/z` are
re-derived from `pos0/1/2` each tick) and `w_movementSetheight` rewrites only Y, so the teleported XZ survives.
Engine patch: `memoria-patches/s22-debug-menu-f6.patch`. Proven in-game.

## Authoring a new overworld entrance

> **Start with `world-landmark`.** In the Workspace it is **Maps ▸ World** → **Edit the map** → **Add a landmark**: click
> the ground, pick the field it enters, type a name. From the command line, `ff9mapkit world-landmark --mod-folder
> <mod> --at WX,WZ --enters FIELD [--name NAME] [--building OBJ] --dry-run` takes a world point, the field and the
> name, and picks the lanes below for you (the route, a free nameplate case, the host area, the render-only building
> stamp). Recipes: [OVERWORLD_RECIPES](OVERWORLD_RECIPES.md), "An enterable place". This section is how the
> entrance works underneath, and `world-entrance` is the expert verb with every option exposed.

Proven in-game. First authored overworld connectivity: a plain road cell (35,25, east of Dali) → custom `!` prompt → Confirm →
entered the journey's forked Ice Cavern (**map 7000**, via the `s28 ForkSiblingField` redirect of the dispatcher's
`Field(300)`). Recipe:

1. **Pick the cell + destination.** `num = 0x8000|(cellZ<<8 & 0x3F00)|(cellX<<2 & 0xFC)|event` (6-bit z — the kit's `pack_cell_tag` refuses z ≥ 64). The debug-menu **Go** tab (overworld context) shows the live
   cell (`w_worldPos2Cell` = `(int)(x/32), (int)(z/-32)`, identical to the readout) — use it as the targeting oracle.
   The destination is chosen by cloning a func whose `Byte[39]` routes there (each existing entrance func is `Byte[39]
   == its dispatch case`; e.g. `0x9895` → case 4 → Field 300 = Ice Cavern).
2. **Add the trigger func** to object-0 of the world `.eb`: `ff9mapkit.eb.edit.add_function(worldeb, 0, num, body)`
   where `body` is a VERBATIM clone of an ungated entrance func (`0x9895`: 29 B, no story-gate, no position check —
   `if Byte[24]==100 && on-foot { Byte[39]=4; RunScriptAsync 6 1 11 } return`). Round-trips byte-exact; the 56+ existing
   funcs + the dispatcher stay identical.
3. **⚠ Add it to the RIGHT dispatcher(s).** The disc-1 overworld runs one of `EVT_WORLD_WORLD00..12` by entry/story
   MapNo (9000-9012). Add the func to **every full dispatcher that has your clone source** (WORLD00/02/03/07/09/10/11
   all have `0x9895` + the area-4 case; WORLD01/04/06/12 are tiny cutscene states; WORLD05/08 have area-4 but not
   `0x9895`). Missing the loaded WORLDxx = silent no-op (a real failure mode: a func added only to WORLD00 never fires on the other states).
4. **Set the tile event bits.** `ff9mapkit.world.mesh.retarget_tiles(bm, event=1, center=<cell centre>,
   radius<=16)` + `deploy_override(...)` — a loose `.ff9mesh` (needs the `s34` WorldMeshOverride engine patch). Keep the
   radius inside the 32-unit cell so it doesn't spill into a neighbour's entrance. **Give the tiles their HOST ground's
   area** (`mesh.host_area`, then `retarget_tiles(..., area=<host>)` on the same selection), never the dispatch case:
   dispatch ignores area, but the encounter zone, camera place, area-12 lock, weather, location labels and beach
   search all read it. Every stock entrance tile carries the area of the ground around it, and none its case.
5. **Deploy + relaunch.** World `.eb` → `<mod>/StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/
   world/<lang>/EVT_WORLD_WORLDxx.eb.bytes` for **all 7 langs** (loader uses `Localization.CurrentSymbol`). ⚠ **Patch each
   language's OWN dispatcher, don't clone US to all** — unlike field scripts, the world dispatchers are NOT fully
   language-identical: **JP** carries localized inline event dialogue in the dispatcher entries + a distinct layout (its
   `WORLD00` is 16 B shorter than US); uk/es/fr/gr/it are code-identical to US. Cloning US bytecode into `jp/` clobbers
   the Japanese overworld dialogue. Relaunch (or exit+re-enter the overworld) to reload. On foot, walk the cell and press
   **Confirm** on the `!`.

### `world-entrance` — the whole flow in one command (`world/entrance.py`)
The five steps above (+ the optional building below) are folded into one command, `ff9mapkit world-entrance`
(module `world/entrance.py`), so a whole entrance is a single call:

```
ff9mapkit world-entrance --cell 35 25 --field 300 --mod-folder FF9CustomMap \
    [--building castle.obj --flatten-pad 14] [--dry-run]
```

What it does, generalizing + hardening the manual recipe:
- **Destination.** `--field N` inverts `case_to_fields` to the dispatch case (prefers a `default` branch; errors with the
  reachable-field list if N isn't overworld-reachable); `--case C` sets `Byte[39]` directly. `--field 300` → case 4 (Ice
  Cavern), the proven default. **`--field-direct N` targets a CUSTOM field**: the trigger func keeps the template's own
  vehicle/state gate verbatim, then performs the real **zone-in choreography** itself before warping `Field(N)` — the
  `Byte[39]`+`RunScriptAsync` handshake it replaces reaches that choreography in the dispatcher's MAIN loop (the shared run
  before its AREA switch, which only carries real base fields): `DisableMove/DisableMenu` + window cleanup + the
  **fade-to-black** (24 frames) + `Wait(25)` + the **`D8:2 = 9999` worldmap-arrival entrance sentinel** + the ready poll,
  each byte-identical to the real run (test-asserted against WORLD00). Without the carry a custom destination loaded *in
  the clear* — you watched the smooth-cam settle that the black normally hides, and the field read a stale last-gateway
  entrance. No dispatcher case is used or touched, so custom entrances compose additively. Deployed to every free-roam
  dispatcher. Pair the destination field with a `[[gateway]] to = "worldmap"` exit ([FORMAT](FORMAT.md)) for the return
  leg. The destination must be DEPLOYED (a registered-but-assetless id crashes on warp). **`--trigger-only` re-deploys
  just the dispatcher trigger funcs** (terrain/tiles/building untouched) — the refresh mode for picking up a kit upgrade
  to the trigger body on an already-authored entrance. **`--action-prompt`** (with `--field-direct`) makes it the
  faithful **"!" confirm-to-enter** entrance instead of auto-warp: the tile raises the `FICON` "!" bubble and warps
  only when you press **Confirm** while standing on it (a `B_KEYON(Confirm)` gate byte-copied from the real dispatcher
  main loop — stock FF9 town entry is confirm-gated, NOT walk-on). Default = auto-warp the instant you step on the tile.
  A nameless `world-landmark` is exactly this.
- **The approach nameplate (a custom place's name + "Enter with [X]").** `--nameplate-name NAME` (with
  `--field-direct`) gives the entrance the game's own approach nameplate under a custom name, sets the place's
  explored bit and warps `Field(<custom>)`. NAME goes into world text block 68; it reads "?" until the first visit, as
  a stock town's does. RELAUNCH to apply. `--nameplate-case N` picks the case, in one of two lanes:
  - **the virgin band, 61-155 except 91-93** (the vehicle HUD's; the top is `entrance.VIRGIN_CASE_MAX`): past the stock
    name table and AREA switch, so no stock byte is touched; block 68 is extended to reach it. Cases 65-155 need
    the extended nameplate band spliced into func-0xB, which a deploy past 64 runs for you
    (`--extend-nameplate-band` deploys it alone). The robust lane, and the one `world-landmark` uses: it gives a
    named place the lowest free case, or the one its name already holds.
  - **the surgery lane, 2-60** (default 53): repoints a DEAD stock AREA-switch case and refuses a live one. Switch-dead
    is not enough: case 52 is the quicksand's hardcoded `Battle(0,144)` branch and 43/54-59 carry real labels, so
    **53 is the only clean slot**.

  **Superseded:** `--nameplate` (with `--action-prompt`) self-summoned the nameplate from the trigger (it ran the
  dispatcher handshake with the unmapped case 1, then held the warp on its own Confirm gate). It is too timing-fragile
  and a recorded dead end; `--nameplate-name` refuses to combine with it. Do not use it for a new entrance.
- **Trigger func.** Clones WORLD00's `0x9895` body and **patches its single `Byte[39]=<case>` literal** (`D5 27 7D <lo>
  <hi>`, unique in the 29 B body) to the chosen case — so ONE proven template routes to any reachable field. Re-disassembled
  to confirm `Byte[39]==case` + `RunScriptAsync(6,1,11)` before use.
- **Dispatcher coverage.** Deploys to **every dispatcher whose base-2 area switch carries that case** (not just those with
  `0x9895`): all 9 (`WORLD00/02/03/05/07/08/09/10/11`) carry case 4 — the manual recipe above misses `WORLD05/08`. All 7 langs.
- **Stacking + idempotency.** Reads the mod-folder `.eb`/`.ff9mesh` as the base when present (so a 2nd entrance ADDS to the
  1st, and terrain/building overrides compose via `mesh.blockmesh_from_ff9mesh`), backs up each pre-edit dispatcher, and
  **skips** a dispatcher that already has the cell's tag (never clobbers). `--dry-run` prints the full plan writing nothing.
- **Event tiles + building.** Sets the cell's terrain event bits (radius kept inside the 32u cell — warns if 0 tiles
  match), and with `--building` places+seats the OBJ as the Object mesh (folds `world-mesh-build`: `--building-at`,
  `--no-seat`, `--replace-town`, `--topograph`).
- **Trigger AREA = the host ground's (`--tile-area`, default `host`).** The trigger tiles take the dominant area of the
  walkable ground within 3u around them (`mesh.host_area`), which is what stock's own entrance tiles carry. Through
  1.0.0b19 the default was the dispatch case (`& 0x3F`), which imported an unrelated region onto the trigger (the case
  aliases a stock area: 3 of 151 cases lock the camera, 70 make the trigger roll battles). `keep` leaves each tile's area,
  `case` restores the old stamp, `N` sets one; any of them that leaves the trigger off its host's area prints a
  `!! WARNING` naming what changes.
- **⚠ SEAT, don't flatten.** `--flatten-pad R` reshapes WALKABLE ground; on bumpy terrain the former high bumps become
  local walls you get stuck against (the overworld only raycasts DOWN, so you can't climb back out). It's auto-capped to
  the building's INSCRIBED footprint (min centroid-to-edge, not the max corner — an asymmetric building would poke a
  circular pad past its narrow side into walkable ground) so any step stays under the impassable structure. **Seating
  alone is the right default** — the skirt hides a small float.
- **⚠ Stacking compounds geometry.** Re-reading the deployed override composes event tiles across entrances, but a
  flatten pad / a kept building COMPOUNDS on re-run (a 2nd castle stacks on the 1st). Use **`--fresh`** to re-read the
  block from pristine p0data for a clean re-iteration.
- **⚠ Building = RENDER-ONLY object + TERRAIN-block collision (never the object mesh as a collider).** Four layered
  fixes made a Blender building work at an entrance: (1) **render on ANY cell** — the s34 hook only overrode an
  EXISTING Object component, so a building on an open cell was INVISIBLE; `WMWorld.RegisterBareObjectOverride` now
  CREATES an Object component on a bare block (names it "Object" → object-atlas material). (2) **render-only** — do NOT
  feed the object mesh to `AddWalkMeshForm1`; a 3D building as a collider makes its back-face-culled walls + sub-ground
  base into INVISIBLE collision. (3) **collision = the TERRAIN under the building's convex HULL set to topo-59**
  (`retarget_tiles(topograph=59, only_polygon=<hull>)`) — conforms to the ground (a floating prop base buries/floats);
  topo has ZERO render effect (UV-only, byte-verified) so it's invisible. (4) **place by bbox-CENTRE, not vertex
  centroid** (`build_from_obj`/`_building_world_hull`) — an asymmetric model's centroid bulges it ~15u off-cell.
  `world-entrance` does all this by default; triggers use `exclude_polygon=<hull>`.
- **⚠⚠ "Render-only" is CONDITIONAL — it holds ONLY on a BARE block (found 2026-07-25).** The bare-block path
  (`RegisterBareObjectOverride`) never walkmeshes the override. But on a block whose EFFECTIVE prefab already exposes an
  Object component — every real town block, and every reclaimed cell whose `Donor.txt` donor has one (the
  `world-island` default donor (0,0) DOES) — the override takes `RegisterBlockComponent(form1: true)` →
  `AddWalkMeshForm1` and registers BEFORE Terrain, so it wins the first-mesh ground query. There a
  plain topo-59 building becomes INVISIBLE COLLISION and SHADOWS any event tiles under its footprint. Fix:
  **`--building-idall 4078`** (the `WMPhysics` skip id: walk queries pass through to Terrain; sky-cast placement paths
  set `IgnoreExceptions` and still hit it, so keep arrivals off the footprint) with the terrain hull carrying collision
  as usual. Proven on the Lantern Quay beacon, block (0,18): the deployed-bytes probe measured the walk query passing
  through to Terrain while a sky-cast hit Object 4078.
- **⚠⚠ Pick a genuinely OPEN cell — check the WHOLE BLOCK, not a 16u radius.** A repeated stuck + "dirt mounds"
  symptom was (a) the placed footprint block, and (b) the block's OWN natural terrain (block[18][12] = 195 topo-49 dirt/river tiles;
  the cell centre was walkable so a 16u scan passed it, but the surroundings are river). Scan the block's blocked-
  fraction: block[15][15] is 0% blocked (clean grass). The solid footprint is also SPAWN-FRAGILE — teleporting/returning
  INTO it = stuck. For an entrance building, **`--hollow-building`** (render-only + no footprint block = zero blocked
  tiles = never stuck) is the safe default unless the arrival point is guaranteed outside the footprint. Diagnose a
  trap with a point-in-triangle walkability map: if the spot reads walkable it's not a
  topograph trap (look at the placement / a spawn inside the footprint).
- **⚠ Walkability / escape.** A live soft-lock escapes via **~ → Go → Teleport on the map**. On-foot walkability is
  `ff9.w_movementCheckTopographID(limit, id)` with on-foot `limit = {0x0010667F, 0xD8FF3CFF}` — **topo 10/36
  walkable, 49/59 blocked** (a building's topo-59 is the wall). `world-entrance` also LINTS the cell
  (`_cell_openness_note`) and warns on mostly-blocked (river/cliff) cells; an open, all-walkable cell is roomier but the
  solid base is what prevents the box.

**★ IN-GAME PROVEN 2026-07-01:** a Blender-modelled castle spawned assembled + grounded at the command's cell, the `!`
prompt fired, warped to the forked Ice Cavern.

### The building layer (the town/dungeon model) — s34-overridable
Each block loads TWO baked meshes (`WMWorldPrefabMaker.LoadModelAsset`): **"Terrain"** (ground + walkmesh + IDALL) and
**"Object"** (the buildings/towns/trees). `WMWorld.RegisterBlockComponent` runs the `s34` override
for BOTH, interpolating `transform.name` — so a `.ff9mesh` at `…Block[X][Y] Object.ff9mesh` overrides the building mesh
with **no engine change**. ~63 of ~260 blocks carry an Object mesh (`extract.list_object_blocks`). Kit:
`extract.read_block(part="object")`, `mesh.deploy_override(…, part="Object")`, `mesh.place_building(dst, src, translate)`
(append a copied structure — flat/unindexed mesh concat + index offset; UV/tangent carry over → the shared object atlas).
★ Copied Alexandria's castle onto the cell-(35,25) entrance → it rendered + warped. **Polish gotchas:** the Object mesh
is added to the WALKMESH (form-1), so a raw copy is 3D collision you snag on → give the building tiles an *impassable*
topograph (`w_movementCheckTopographID`, a bit outside the on-foot `limit` mask) so you're blocked at the
perimeter; and a flat-based building on sloped terrain buries/floats → seat it on a `flatten_region` pad. A block with
NO stock Object mesh needs a small `s34` tweak (fire the Object override when `prefab.ObjectForm1==null`). **★ GOTCHA
(in-game 2026-07-02): an Object `.ff9mesh` override REPLACES the whole block's Object mesh — so deploying just your
structure WIPES the block's stock objects (trees, bridges, a town).** Use `world-mesh-build --keep-block` (or
`place_building(stock, new)`) to APPEND onto the stock mesh; `build_from_obj` now reports `replaced_stock_tris` and the
CLI warns when a plain deploy would delete stock geometry.

**Blender mesh-surgery round-trip** (`world/blendio.py`, ★ round-trip byte/geometry-exact): `world-mesh-export
--block X Y [--block …] --part object --out m.obj` writes the block(s)' sub-mesh to a Wavefront OBJ in WORLD coords
(UVs + normals preserved; several blocks line up so you can splice a multi-block structure — Alexandria is `[19][10]`
fragment + `[20][10]` keep). Edit in Blender (default OBJ axes, Y-up). `world-mesh-build m.obj --into-block X Y --part
object --topograph 59 --mod-folder <mod>` rebuilds it into that block's local frame + loose `.ff9mesh`, unindexing the
flat mesh and STAMPING a uniform IDALL (topo 59 = impassable — the right model for a solid building), then deploys via
the s34 Object override. Buildings are clean because their IDALL is uniform; per-triangle TERRAIN IDALL (walkmesh) is
the follow-up (needs a spatial re-derive or a Blender face-attribute sidecar).

## `world-terrain` — author walkable new land by reshaping stock terrain

`ff9mapkit world-terrain --mod-folder <mod> --radius R (--at X,Z | --ridge X0 Z0 X1 Z1) (--raise H | --lower H |
--flatten)` authors walkable terrain — a hill/crater/plateau or a ridge/valley (`world/terrain.py` → `deform_radial` /
`deform_ridge` / `flatten_region`). **The load-bearing lesson: RESHAPE the stock terrain verts; do NOT overlay a new
mesh.** Why (ground-follow RE): the player's Y is a **down-raycast from `player.y + rayStartOffsetY` (2.34375)** for
`rayDistance` (2.8) (`ff9.w_nwpHit`: the patch stack shifts lines, so this page names symbols, never line
numbers; `grep` for the name), and the walkmesh only accepts **up-facing** triangles (`Dot(up, normal)
> 0.1`, `WMPhysics.Raycast`), and a per-frame **triangle cache** re-hits the player's current tri first (`WMBlock.Raycast`).
Net effect: a mesh *overlaid on top of* intact ground is **non-walkable** — the stock surface underneath keeps winning
the raycast (so an overlay is decoration/props, not ground you climb). Displacing the existing verts leaves a **single
walkmesh surface** → walkable. Three more facts baked into `world-terrain` (each a real bug hit + fixed): build in the
block's **LOCAL frame** (verts are local; a world-coord mesh lands off-block and is culled); **winding** must be
up-facing to match stock (`geom-normal Y ≥ 0`, else back-face-culled + walkmesh-rejected — seen through); the index
buffer (`flat_index`) IS the triangle list, so emit **fresh verts per triangle** (shared verts desync it → garbage
faces). And **multi-block**: a deform wider than one 64u block is applied to EVERY touched block with the SAME
**world-space** center/radius/amount, so shared block-edge verts move identically → **seamless** (else the hill is cut
at the grid boundary). Reshape keeps the stock texture + walkability topograph. ★ Proven: a seamless walkable grassy
hill across blocks (16,14)+(16,15).

**Edits stack (after 1.0.0b19; terrain study defects 3-4).** `world-terrain`, `world-deploy`, `world-retarget` and
`world-transplant --in-place` read each block from the mod folder's **deployed override** when there is one, like
`world-entrance` always did, so a second edit composes with the first. Before, they read pristine stock: the last
writer silently erased every earlier edit of the block, and a reshape or retarget killed a `world-entrance` (its `.eb`
trigger left with no tile to fire it). They print `stacked on N deployed override(s)`. **A re-run compounds** (a
`--raise 3` run twice is +6). **`--fresh`** re-reads stock to re-do an edit from scratch; it names every file it
discards and refuses to erase a kit entrance's trigger tiles without `--allow-overwrite` (`--allow-mod-overwrite` on
`world-transplant`). An in-place morph's tweaks are built from stock, so it refuses to change tris a deployed edit
already changed (the same waiver applies). Stacking also lets `world-terrain` reshape a **kit island**, which it used
to skip as open sea.

**Seams hold (after 1.0.0b19; terrain study defect 5).** The stock overworld is one conforming mesh: every place
Terrain meets a sea, beach, river, Object or volcano part (11.4% of Terrain positions) is an exact shared vertex.
`world-terrain` and `world-deploy` write Terrain only, so a reshape used to tear exactly the seams it moved. A +3 edit
at a beach left a 3u slit and a one-way wall (in-game proven), and 149-154 of 154 beach-centred ±3 edits did. Now
every Terrain vertex welded to another part is **held**, in its own block and its neighbours; the water stays at its
level and Objects stay rigid. The land fades in over `--seam-taper` units from those seams (default 4, one lattice
step; 0 is a hard hold, which can leave a near-vertical lip). A **stitch gate** checks every weld before the first
write and refuses on any tear (`mesh.stitch_gate`; the old `weld_audit` only sees splits under 0.05u). The verbs print
how many vertices they held. A flatten with no `--height` now uses one mean across all its blocks; per-block means
pulled shared borders apart. `world-transplant` runs the same gate (defects 10-11): an `--in-place` morph checks every
weld on the cell, including the parts it does not load (Object, river, falls, volcano, Beach2, Sea6), which it never
moves; a carry checks every donor weld through its tweaks, rotation and shift, against the parts the donor's prefab
still renders where they are. A growth cut splits the welds on its line on purpose; its filler column re-welds them.

**Walls are judged by what the edit makes (after 1.0.0b19; terrain study defect 23).** On foot the player moves
0.4375u a tick and finds ground at most 2.34375u above him (the walk ray's start; 1.171875u from canopy, where he
stands sunk). So an edge longer than a step is unclimbable above ~79.4°, and a shorter one when it rises more than
the reach; in game a ~1u vertical step was climbed and a 2.5-3u one was not. `world-terrain` refuses an edit only for
an edge it turns from climbable into unclimbable on a tile the walker can enter (`--allow-steep` overrides). Stock
town walls and cliffs, and rock tiles walled by their topograph, never refuse. The old gate refused any touched edge
over ~79.4° and turned down half of all random ±4 land edits for walls that were already there.

**Entrances are guarded (after 1.0.0b19; terrain study defect 6).** `world-terrain`, `world-deploy` and
`world-transplant --in-place` refuse an edit that drops or re-cuts a walk-on entrance tile: the dispatcher still
routes that entrance, with no tile left to fire it. `--allow-entrances` overrides. A tile an edit only moves still
fires and is reported. `world-deploy` used to refuse any reshape of a block that carries entrance tiles at all (half
of all r16 edits).

**Where a field exit sets the player down.** Every free-roam dispatcher's player Init places him from a persisted
position record, height included (`MoveInstantXZY(Global.Int24[64], Int16[67], Int24[69])`). The record holds either
a constant a field exit wrote (56 stock exits, 43 door arrivals: `entrance.door_arrivals`) or wherever he stood when
he walked onto the entrance tile. The stored height does not decide where he stands, though. `w_frameMainRoutine`
then loads every block and casts every actor down from the sky (`w_movementChrInitSlice`, from `w_frameMainRoutine`), so he
lands on whatever ground is there now. In game (terrain study in-game round 3), Burmecia's landing lowered 3u, raised
1u and raised 4u (3.6u above its stored height, past the walk ray's reach) each put him at rest on the new ground,
and he walked. So raising or lowering the ground under an entrance is safe.

**What froze the player at Dali in July 2026 was a shaft (terrain study in-game round 4).** Dali's walkable town plate
is an Object that fills a hole in the Terrain, and the ground query takes the first mesh in registration order that
its ray hits, not the highest. The kit of that day had no seam pins. Its +24 hill raised the hole's rim 21u and left
the plate where it was. The exit still landed the player on the hilltop, but walking into town dropped him onto the
plate at the bottom of a 21u shaft, walled beyond his reach on every side. Rebuilt with that kit, the edit traps him
exactly so in game; rebuilt with today's kit, the seam pins hold the plate's welded rim and he climbs out. So the
seam pins ("Seams hold" above) are what prevent this. `world-deploy`'s diagnostic `--lift`/`--spike` hold no seam,
so the stitch gate refuses their tears (the unedited neighbour blocks' Terrain included) unless `--allow-tear`; on
Dali's block `--lift 4` tears 96 welds, the town plate's among them.

## `world-reclaim` — reclaim ocean cells as walkable land

The overworld is a **fixed 24×20 = 480-block grid where every ocean cell already exists as a real `WMBlock`** — it
just short-circuits to one shared `SeaBlockPrefab` (in `WMWorld`'s block loader, `LoadBlock`, on the initial load and
the streaming reload alike). So "new
continent" is **make designated ocean cells load land**, not mint a new world. `ff9mapkit world-reclaim --mod-folder
<mod> --cells "x,y;x,y"` (or a range `x0-x1,y0-y1`) synthesizes a fresh flat, textured, **walkable** terrain override
per sea cell (`world/terrain.py` `reclaim` → `mesh.flat_block_mesh` + `palette.apply_palette_uvs` → a loose
`Block[x][y] Terrain.ff9mesh`, deployed like any Terrain override).

**The ground's AREA (terrain study policy R1).** Area picks the encounter zone, the camera place and the location
name (window title, main menu, save slot). Mints used to stamp area 0: zone 0, Mist Continent battles on the grass and
"Gunitas Basin". Now `--area N` wins; else a `world-reclaim` cell that joins stock land with walkable ground at the
shared edge takes that ground's area (`terrain.host_area_for_cells`: the 8u strip along the edge), so the camera,
battles and name carry on; else, out at open sea, **area 14, the safe road** (zone 6 has no battle records for any
ground the kit mints, so with the s60 patch nothing rolls; it reads "Lindblum Plateau"). `world-island` always mints at
open sea. The verb prints the area and why. Sea parts keep area 0, like the stock ocean.

**Why it needs an engine change (the make-or-break, RE'd over the WM source):** `block.IsSea` is read in EXACTLY two
places, both pure prefab-routing to `SeaBlockPrefab` — there is **NO** downstream movement / collision / encounter /
camera gate on it (walkability is 100% the mesh's `tangent.x` topograph, `WMBlock.Raycast`; `w_worldSeaBlockPtr` /
`HasSea` are dead code). But a sea cell short-circuits to `SeaBlockPrefab` — which carries only **Sea** forms, **no
`TerrainForm1`** (verified offline: block `[12][0]` has only `sea4`/`sea6` meshes) — *before* the s34 override hook can
fire. So on stock/current Memoria, dropping a Terrain override on an ocean cell is a **no-op**.

**The s34 extension (data-driven divert; `memoria-patches/s34-worldmap-mesh-override.patch`):** at BOTH sea call sites,
if `WorldMeshOverride.HasLandOverride(disc, x, y)` (a `File.Exists` check for the cell's loose `Block[x][y]
Terrain.ff9mesh`), route the cell onto a cached **plain land DONOR prefab** (`Block[12][10]` — has a `Terrain` child,
no town `Object`; null-guarded) instead of `SeaBlockPrefab`. `RegisterBlockComponent` then swaps the per-cell override
(keyed on the TARGET block's `InitialX/InitialY`, not the donor's) in as the cell's Terrain **render + walkmesh +
topograph**. `IsSea` is left untouched (harmless — the divert no longer consults `SeaBlockPrefab` for that cell) and
grid placement is `InitialX/InitialY`-driven, so the donor's own coords are irrelevant. BOTH sites must stay identical
or a reclaimed cell renders on first load then reverts to ocean after streaming out/back.

**Authoring facts (reuse the reshape stack):** the flat plane is built in **LOCAL** block space (x[0,64] z[-64,0],
Y=`height` default 0 = sea/coast level — real land bottoms out at Y=0), **fresh verts per triangle** (flat/unindexed),
**up-wound** so the *geometric* normal `Cross(v1-v0, v2-v0)` is +Y (the walkmesh up-facing filter uses that, NOT the
stored vertex normal — `WMBlock.AddWalkMesh` / `WMPhysics.Raycast`), `tangent.x = encode_id(topograph)` with **topograph 0 =
walkable plains** (the on-foot mask `0x0010667F/0xD8FF3CFF` admits 0/10/17/36…; **49/58/59 are BLOCKED** — 59 is the
building-footprint wall, NOT walkable, so do not use it for ground), and palette-stamped terrain-atlas UVs so it
textures like stock land. **Reachability:** a lone reclaimed cell is an ISLAND (the surrounding stock sea stays
non-walkable on foot) — prove render+collide with **~ → Go → Teleport on the map** onto the cell's world center
(`x*64+32, -(y*64+32)`); ship on-foot reachability as a **contiguous bridge of reclaimed cells from the coast** (each
cell just needs its own override — the divert is per-cell/data-driven). This is the FOUNDATION of a true new landmass;
the remaining Path-D frontier is scale + a coastline/height pass + true new-continent geography.

★ **PROVEN 2026-07-02** (screenshot): a 2-cell strip (2,12)+(2,13) rendered as walkable grassy land, player stood +
walked on it, and was blocked at every sea seam (island behavior, as designed). **TWO lessons from the first run:**
(1) ⚠ **do NOT add a serialized field to `WMWorld`** — the donor cache field must be `[NonSerialized]`; a public field
broke the baked-prefab deserialization → NRE flood → overworld blackscreen (logged in Unity's `output_log.txt`, not
Memoria.log). (2) **`--height 0` z-fights with the sea surface** (the flat plane is coplanar with
the water → interlaced green/blue strips; functional but ugly). Deploy an open-ocean island at **`--height` a few units
above 0** to clear the wave plane. ⚠ Raising height under a STANDING player embeds them (down-ray from `player.y+2.34`
misses the higher surface) — teleport away + back (the menu teleport re-grounds) after a height change, or set height before first
arrival. A coast-flush BRIDGE wants `--height 0` at the shore (matches the coast, which bottoms at Y=0).

### `world-coast` — place a real FF9 coastline

The synthetic `island` profile is a STYLIZED grass/sand slab; a real FF9 coast is layered **animated sub-meshes**
(`terrain` land + `sea3/4/5` water + a dedicated `beach1` sand/foam mesh driven by `WMRenderTextureBank` — NOT the
terrain atlas, which is why no terrain tile can reproduce the white foam). To author a *genuine* coast, CARRY a real
coastal block: `ff9mapkit world-coast --cells X,Y --donor dx,dy` copies the real donor block's terrain (real shape +
shore rim + UVs + walkable topographs) to the cell's Terrain override **and** writes a `Block[x][y] Donor.txt` sidecar
= `"dx,dy"`. **Engine (s34 per-cell donor):** the sea-cell divert calls `ResolveReclaimDonor` → `WorldMeshOverride.
TryReadDonorPath` reads the sidecar → loads THAT real coastal block prefab as the donor (cached in a `[NonSerialized]
Dictionary`; `LoadBlock` renders its `Beach1/Sea/foam` gated on `prefab.<field>`, not `block.Number`, so they carry
onto the cell), falling back to the plain inland donor (Block[12][10]) when no sidecar. ★ IN-GAME PROVEN 2026-07-02: a real beach +
foam rendered on cell (2,17) via a `Donor.txt`=`"18,15"` sidecar (per-cell, not a hardcode), faithfully walkable.
`ff9mapkit world-coast --list` browses the 44 real beach donors. ⚠ do NOT donor block 219 (Water Shrine — its form-2
sea is target-`Number`-gated). Trade-off: faithful land is a MOSAIC of real coast pieces (assembled from FF9's actual
coastline blocks), not an arbitrary outline — the next frontier is authoring coastlines from scratch.

**debug-menu teleport fix (bundled):** warping onto varied coastal terrain stranded the player under it — NOT a short re-ground
ray (`w_movementChrInitSlice` already sky-casts infinitely from +400u), but `w_nwpHit` early-returning `defaultHeight=0`
on a destination block not yet `IsReady` at warp time. Fix: `WMWorld.ForceLoadBlockReadyAt(pos)` force-loads the target
block (synchronous `LoadBlock` sets `IsReady`) before grounding. Observable only on a FAR/unstreamed warp.

### `world-transplant` — carry a complete real island anywhere

Where `world-coast` re-tags a donor's terrain in place (block-relative, no repositioning), `world-transplant` carries
the COMPLETE real block — terrain + `beach1` + every Sea sub-mesh, the full Wang'd ocean with its real peninsulas and
stipple tiles — to a custom ocean cell **with position knobs**: `ff9mapkit world-transplant --cell X,Y --donor 7,17
[--rot 90|180|270] [--shift dx,dz | auto]`. 90-degree rotations and 0-mod-4 shifts keep the 4u tile lattice EXACT, so
the whole block stays byte-verbatim through the move (tiles rotate into their own legal rotation variants; free angles
/ off-lattice shifts would strain the Wang tile language and are not offered). Where the donor's own land crosses a
block border — the (7,17) island's east tongue lives in (8,17) — that neighbour's edge strip comes along automatically
(`--strips auto`); neighbour blocks are otherwise FOREIGN content (someone else's landmass edge) and are never carried
silently. The shift window follows the carried strips: shifting may only vacate an edge a strip can refill.

Every build must pass the OFFLINE GATE SET before any file is written: the engine-placement census (`miss=0` — full
walk/sail coverage), the **weld audit** (`ff9mapkit.world.mesh.weld_audit`, 0 near-miss vertex pairs — the
hairline-crack detector: two verts closer than 0.05u but not identical read as a crack in-game; judged as a
differential, like the T-junction gate: a pair the donor itself carries, mapped through the carry, is reported as
`inherited`, not refused — only disc 4's (18,4) has any, 3, terrain study defect 13), land-fit, frame
bounds, and each edit's exact tri-count scope. Component EDITS on a transplant are library-level
(`ff9mapkit.world.transplant`): `TileRetexture` retextures whole lattice cells in the learned tile language (UVs +
IDALL only, geometry verbatim — the proven chocobo-track de-quest), and `PatchRecover` drops tris and re-covers their
footprint with corner verts CAPTURED bit-exact from the dropped tris (the proven one-column beach shrink) — never
hand-type geometry: real donor verts are off-lattice floats, and any rounded coordinate renders as a hairline crack.
★ IN-GAME PROVEN 2026-07-08: the (7,17)+(8,17) island at cell (4,2), rotated 90°, auto-shifted (0,−8), de-quested +
beach-shrunk — indistinguishable from the game's own coast ("that's it"); the kit build is byte-identical to the
proven artifact, per part. Two further library tweak classes are in-game proven on transplants: `VertexDisplace`
(weld-preserving geometric vertex moves — a fine-adjustment tool, ~±2.5u envelope) and `RowInsert` (the GROWTH seed,
★ 2026-07-08: a whole 4u lattice column inserted at a crossing-census-clean cut line — split-shift + a seam-profile
extrusion whose welds are bit-exact by identity, with per-class UV fill [cliff vocabulary / neighbour-aware mains +
relief / plan-affine mirror]; the island measurably grows +4u, seam invisible). **Requires the custom engine (s34 +
`Donor.txt`); RELAUNCH.**

**The orphan-decal gate** (`world/orphangate.py`, productized 2026-07-22 from the comp[1] fringe arc's
proven rule set — `studies/overworld-topography/GROUND-FAMILY-DECODE-2026-07-19.md` Round 10) rides
alongside the effective-prefab and Wang-carry gates on every `world-transplant`/`--size` carry. A
transition-vocabulary tri (`grassland.STRIPS` — `('grass','desert')` or `('desert','dunes')`, any row/
orientation) is an **orphan** unless its carried neighbourhood justifies it: a same-cell straddle for
rows 1/3, the partner family within 2 cells for rows 0/2 (the observed curvature bound is 4), or — a
second, independent axis — its own topo byte matches its decal group's measured norm. Same shape as
`wang_carry_gate`: **WARN by default** (report-only, names the cells + missing context + remedy),
`--enforce-orphan-decals` refuses, `--allow-orphan-decals` waives. `--redress-orphans` auto-fixes every
finding to the wearing side's plain `GROUNDS` mains IN MEMORY at build time (the proven FIX-G shape —
`assign_mains` → `ground_uv`, UV always, topo only when the decal's own dedicated fringe topo is still
worn) — opt-in, since it changes output bytes. In WARN mode the gate never mutates anything, so it never
perturbs an existing clean carry.

### `world-fuse` — compose transplants into a continent layout, plus the shore tweaks

`ff9mapkit world-fuse <layout.toml> [--dry-run] [--allow-overwrite]` composes several `world-transplant` placements
into ONE archipelago/continent: every placement gates clean on its own, target rects must not overlap, and every
SHARED border certifies row-by-row per the fuse law (each 4u row prefab or pure open water on both sides — LAND never
knits; the WATER knits). The classic layout is a toml of `[[placement]]` tables (`cell`, `donor`, `size`; optional
`rot`, `shift`, `land_margin`, `strips`, `grow_cut`, `grow_cut_z`). The shipped
[`examples/continent-v1/`](../examples/continent-v1/) is the in-game-proven four-island reference.

**A layout composes more than placements.** One toml carries one table per world verb, and `world-fuse` runs each
row through that verb's own entry point and gates, in a fixed three-tier order (`fuse.COMPOSE_TIERS`; inside a tier,
rows with `step = N` first in step order, then table and document order):

1. **base land** — `[[placement]]` (fused as one step), `[[island]]`, `[[river]]`, `[[sink]]`, `[[morph]]`,
   `[[beach]]`, `[[transplant]]`, `[[prefab]]`;
2. **relief on the deployed land** — `[[mountain]]`, `[[forest]]`, `[[hill]]`, `[[terrain]]`, and the story-form
   rows `[[building2]]` / `[[entrance2]]`;
3. **navigation stamps on the deployed water** — `[[coastnav]]`, `[[rim_retile]]`.

Each row's keys are checked strictly (an unknown key is refused). It writes `world_manifest.json` beside the deploys:
per file, its md5 and the row that produced it. A later compose refuses when a file the manifest records has changed
on disk (a hand edit, another session) unless `--allow-overwrite`. A World tab recipe is a layout of this kind
(its `step` keys record the order the edits were made in).

**The shore tweaks (the island-B pattern).** A placement can prepare its own shore and mint a NEW beach on it. (The
July census found only 3 real-coast windows a mint takes ALONE; with the bank lowered first and the parts a block
lacks grafted, 42 places on the stock coast take one in place: `world-beaches` below.)

```toml
[[placement]]                     # the shore island, carried verbatim...
cell = [0, 15]
donor = [10, 17]
size = [2, 2]

[placement.bank_lower]            # ...its mesa rim sunk to a beach-capable cay profile
center = [674.0, -1168.4]
radius = 7.0
shore_slope = 0.75                # y target = min(shore_slope * d_shore, cap)
cap = 3.6
along = [[666.9, -1168.6], [681.1, -1168.2]]   # corridor mode: falloff from the beach CHORD

[placement.virgin_mint]           # ...and a real-scale beach minted on the lowered bank
start = [666.9, -1168.6]
end = [681.1, -1168.2]
width = 3.6
swash = 4.4
pins_from = [7, 17]               # foam/sand language byte-read from a beach-bearing block
```

Coordinates are donor-WORLD coordinates; each verb's tweak block derives from them (the canonical
`floor(x/64), floor(-z/64)`) and must sit inside the placement region. The mint composes on the bank (it computes on
the post-sink geometry); touched cliff walls re-pin V per column under the LIP ANCHOR (the crest keeps the painted
lip row, the base sheds its deepest rows at the column's own density, and the V-IN-BAND gate refuses any wall texel
outside the byte-derived rock strip). The same pair rides a single `world-transplant` as
`--bank-lower "CX,CZ:RADIUS[:SLOPE[:CAP]][:along=AX,AZ/BX,BZ]"` and
`--virgin-mint "X0,Z0:X1,Z1[:WIDTH[:SWASH]][:pins=PX,PY][:wash=R][:landable]"`. Tweaked layout placements are rebuilt FRESH for the gate
pass and the deploy pass (tweak objects are stateful — the CLI wires this automatically; library callers pass
`tweaks_factory`). Deterministic builders make a re-deploy byte-identical — re-running the shipped layout over the
live folder changes ZERO bytes. **Requires the custom engine (s34 + `Donor.txt`); RELAUNCH.**

### `world-boat` — a boat of your own (stock Memoria)

```
world-boat --mod-folder FF9CustomMap-world --at 480,-1133 --name Kestrel     # place (again: moves it)
world-boat --mod-folder FF9CustomMap-world --at 480,-1133 --when 10500       # only while story flag 10500 is set
world-boat --mod-folder FF9CustomMap-world --at 480,-1133 --model 6321       # wearing a hull of your own (below)
world-boat --mod-folder FF9CustomMap-world                                   # says the folder's boat
world-boat --mod-folder FF9CustomMap-world --remove
```

In the Workspace this is **Maps ▸ World ▸ Edit the map → Add a boat**: click the water, give it a name (and a story
flag, if it comes later); the card marks the square it boards from and the shore it lands on, and shows the folder's
boat when it has one (Place then moves it). Like a landmark, it writes the folder itself after a confirm, not a draft.

**One ship.** The engine drives exactly one ship actor, the one whose `SetObjectIndex` is 8 (index = travel mode
+ 1), steered by the Blue Narciss's row of the vehicle table (mode 7, so `world-handling --vehicle boat` sets its
speed too). The kit's boat is the Narciss hull in that slot, written into every free-roam world state whose script has
no index-8 actor of its own: 9000, 9005, 9007, 9008, 9009, 9010 and 9011. Not 9003/9006 (the game's own boat), not
the cutscene states, not 9002 (its party anchor is not index 1).

**The party is not drawn aboard.** Every vehicle attaches the party to itself, and the world engine stands an
attached actor at its parent's centre; whether it shows is the party's own object flag. The game's boat and airships
hide it, the chocobo does not (Zidane rides on his own riding clips). The kit's boat hides it as it boards and every
frame aboard, and shows it again on landing.

**The point** must be water a boat floats on (topograph 53, 54 or 57 under the hull) with ground to stand on within 32
units, on both asset trees (disc 4 too, or the disc-4 state is left out). Nearer is better: the board box is 40 units.

**Aboard and ashore** follow the game's own protocol (`studies/custom-vehicle/`): within 40 units on foot the boat
summons its own nameplate (a virgin case, as a landmark's), Confirm boards; Confirm or Cancel at sea asks the engine's
getoff service, which lands the party only when the tile ahead of the bow is beach wash (53) with ground round it.

**Its hull** (`--model ID`, editor rung C45) is the Narciss unless you give it another: a world model minted from the
Narciss and reshaped, so it keeps the skeleton the boat's clips move by bone name (`--no-anims` below: those clips
are the Narciss's own, and an edited one would change the game's boat too).

```
model-mint GEO_SUB_W0_008 --id 6321 --name GEO_SUB_W0_KST --deploy FF9CustomMap-world   # a new id (RELAUNCH once)
model-gltf GEO_SUB_W0_008 --out narciss.glb                                             # edit it in Blender
model-import hull.glb --like GEO_SUB_W0_008 --id 6321 --deploy FF9CustomMap-world --no-anims
world-boat --mod-folder FF9CustomMap-world --at 480,-1133 --name Kestrel --model 6321
```

The verb takes the Narciss (321) or a `GEO_SUB_*` model, id 6000 up, that a folder the game loads registers with a
`3DModel` line and holds at `Models/5/<id>/<id>.fbx` on the Narciss's 14 bones; anything else is refused in words
(another real model, an unregistered id, a missing file, another skeleton). With no `--model` a placed boat keeps the
hull it wears; `--model 321` puts the Narciss back. A new hull at the same point is the same boat (the same stamp,
so saves keep its parked place). **A minted hull needs the Dream World IX engine**: the world constructor finds the
boat by the Narciss's own clone name and black-screened the world on a minted one until custom patch s51; the verb
refuses on an engine it can tell is stock Memoria. The card's **Hull** list holds the Narciss and every minted world
model of the folder stack, one it cannot wear greyed with the reason. Worked example: `studies/overworld-editor/c45/`
(a mast, a yard and a billowed square sail added in Blender by `hull_sail.py`, on the Narciss's own wood and canvas;
proven in game by the harness, `c45_lab.py`).

**Where it waits:** while sailing the boat writes its place every frame into save bytes 1990-1997 (X, Z, facing and
the placement's stamp, `flags.BOAT_PARK_BYTE`), and every world load puts it back there. Placing it at another point
changes the stamp, so it starts from the new point in every save. The world's name table is read at launch: relaunch
once for the name.

**The plate, from an object that is not a tile trigger** (three laws, `studies/overworld-editor/C44.md`): the world
script's main loop resets `Map.Byte[24]` to 100, so it is never a boarding gate (gate on `Map.Byte[39]`, the last plate
summoned); entry 1 opens the plate windows only for a summon made from object 0, so the boat asks object 0 to run a
relay (`RunScriptAsync(6, 0, 44)`) holding stock's own summon; and with the plate up (`Byte[24]` = the bare case, in
[1, 90)) entry 1's native confirm path would fade to black and write the region key (`Global.Int16[2] = 9999`), so
the relay puts the byte back to 100 on Confirm before entry 1 runs.

### `world-handling` — how each vehicle handles (stock Memoria, no relaunch)

Stock Memoria replaces the world map's whole vehicle table from `StreamingAssets/Data/World/TransportControls.csv` at
every world-map load: the first folder of the stack that has one, else the copy Memoria installs in the game's own
StreamingAssets. One row per travel mode (`gEventGlobal[190]`: 0 on foot, 1-5 the chocobos, 6 the gold chocobo
flying, 7 the Blue Narciss, 8 the Hilda Garde III, 9 the Invincible; rows 10-11 are cut rows, kept).

```
world-handling --mod-folder FF9CustomMap-world                          # says the table the game reads
world-handling --mod-folder FF9CustomMap-world --vehicle boat --speed 480
world-handling --mod-folder FF9CustomMap-world --vehicle walking --ground light-blue --battles off
world-handling --mod-folder FF9CustomMap-world --vehicle yellow --music kuja
world-handling --mod-folder FF9CustomMap-world --vehicle boat --reset    # (--reset-all: every vehicle)
```

Each value is offered only where the engine reads it for that vehicle: **turning** for the boat and the flyers (on
foot and on a chocobo the party turns toward the stick at a fixed rate), **climb** for the flyers, **random battles**
on for a vehicle on the ground only (off anywhere), **ground** as another stock vehicle's set and only ever gained,
for the vehicles on the ground (walking < light-blue: rivers and shallows < red: mountains < deep-blue: the sea <
airship: everywhere), **music** one of the world's eight songs, never for walking or the Invincible (the engine sets
those two itself at every load).

**Speeds stop where they are proven.** A step is checked at its end only, so a step longer than a thin wall lands
beyond it. Ground vehicles stop at 200 and flyers at 500 (the game's own fastest); the boat at 480, measured in game
(`studies/overworld-editor/C43.md`: it sails at twice the speed and still lands on a beach, every sea being one region
for a boat). A faster boat COASTS further once let go: about seven steps, 13 units at 480. A folder higher in the stack
with its own table is what the game reads, so an edit under it is refused. The World tab's Edit the map -> Vehicle
handling… dialog plans through the same laws.

### `world-beaches` — a beach on a real coast, where a boat can land (engine patch s178)

A boat puts in only where the water under its hull is **topograph 53** (the dismount gate, `ff9.w_movementGetGetoff`;
the Blue Narciss sails 53, 54 and 57). Stock's beaches front their sand with it: 83% of the water within 2u of the
foam, 63% at 4-6u, 8% by 10-12u, nothing past 14u, and only in their Sea2/Sea1 parts. A minted beach kept whatever
id bits its re-banded water carried before (54/55/57), so it could be sailed past but never landed on.
**`:landable`** (`coastmorph.beach_front`) stamps the wash the stock way: Sea2/Sea1 within 6u of the new sand to 53,
any standoff (55) within 12u to 54. Topograph bits only; no vertex moves.

A real land block loads its own prefab, and a prefab carries transforms only for its own parts (THE ABSENT-PART LAW:
a loose override for a part the block lacks never binds). Most cliff coasts have no Beach1/Sea1/Sea2, so a beach
minted there showed sand with no foam and no shallows. **`--graft-parts`** writes such parts anyway, beside a
`Block[x][y] Graft.txt` naming them, and memoria-patch **s178** hosts each named part on a copy of the block's terrain
transform with the part's shared animated material. A grafted part starts empty, so the in-place frame gate holds it
off the block border. The sidecar is ledgered (part `Graft`), mirrored to disc 4 and carried by a draft like the
donor sidecar. Without s178 the sidecar is ignored.

`world-beaches --block BX,BY [--disc 1|4] [--all-tries]` (`world/beachscan.py`) cuts the block's shore into 8/12/16u
stretches every 3u, spells each as the command (`--virgin-mint ...:landable` alone, else on a `--bank-lower` along its
chord), and judges it with the command's own builder and the in-place dry run (`graft=True`). Every printed line
deploys as printed. The sand language comes from the block's own beach, else from a proven beach block for the
ground behind (grass: (7,17); desert: (13,2)); snow, canyon and brush coasts have none. Map-wide: 42 places on 25
blocks, 5 on the block's own parts and 37 grafted (`studies/overworld-editor/c42/beach_census.py`). The World tab's
**Add a beach** card (`workspace/worldbeach.py` over `world/beachedit.py`, sites cached per block) offers the same, and
writes a `[[beach]]` recipe row: the command's own `virgin_mint`, `bank_lower` and `graft_parts`.

In game (2026-12-16, `studies/overworld-editor/C42.md`): the beach on stock (10,18) drew its foam and shallows on
s178, and the Narciss stopped on its wash on 53 and Cancel put the party on the foam; the same beach without
`:landable` stopped on 54 and Cancel kept them aboard.

### `world-water` — synthesize open-ocean water from a depth field

Where `world-coast` MOSAICS real coastline pieces, `world-water` **synthesizes** faithful open-ocean water from a depth
field — the "author water from scratch" frontier the coast section flagged. `ff9mapkit world-water --cells X,Y
[--deep S] [--donor 15,4]` deploys, per cell: a flat `Terrain` override at `Y≈0` (the s34 land-override GATE **and** the
cell's WALKMESH — see below), the three `Sea3`/`Sea5`/`Sea4` water sub-meshes at `Y=0`, blanked `Sea1`/`Sea2`, and a
`Donor.txt` naming a real deep-ocean block (same per-cell donor mechanism as `world-coast`). Code: `world/water.py`
(algorithm + orchestration) + `mesh.tri_soup_block_mesh`/`hidden_block_mesh` (the render-sub-mesh + blanking primitives).
**Requires the custom engine (s34); RELAUNCH.** Proven in-game.

**Walkmesh / boat traversal (RE 2026-07-06, source-confirmed).** On a reclaimed cell the `Terrain` override is registered
BEFORE the Sea meshes (`WMWorld.LoadBlock` order) so it WINS the walkmesh raycast (`WMBlock.Raycast` iterates
`ActiveWalkMeshes` and returns the first mesh hit). So the `Terrain` override IS the cell's walkmesh, and its Y +
topograph are the levers. Real ocean has NO terrain — its Sea meshes at `Y=0` carry a SEA topograph (sea3=54 shallow,
sea4=57 deep, IDALL `tangent.x` bits 2-7) and ARE the walkmesh; a BOAT (movement mode 7) is a surface follower whose
`Y` = the raycast hit (`w_nwpHit`→`w_cellHit`, no default-height fallback on a ready cell), and its traversal mask
`{0x02600000,…}` admits topographs 53/54/57 while ON-FOOT (mode 0) + chocobos are BLOCKED on water (mask
`{0x0010667F, 0xD8FF3CFF}`). So `world-water` sets the `Terrain` walkmesh to `Y=-0.1` (`WATER_Y` — just below the `Y=0`
water render, so a boat floats ~at the surface with the model visible; hidden under the opaque water → no z-fight; `0`
z-fights, a bigger negative sinks the vehicle — tune with `--height`) carrying `topograph 57` (`WATER_TOPOGRAPH`,
`tangent.x=228`). Result: a boat sails on top / on-foot is blocked — real ocean. (Before this: `Y=-3`/topo-0 = a land
floor UNDER the opaque water, so travel happened submerged with the character hidden.) **Test with a boat** (~ → Go
→ vehicle swap to Blue Narciss if you don't have one) from a NON-parked-on-the-cell save — changing the topograph under
a parked on-foot actor risks the "no controlled actor" brick (silent black screen, no log; recover by loading a field save or starting a New Game).

**The byte-derived recipe** (surveyed across all 15 disc-1 open-ocean blocks; tile-for-tile 17/17 shape-match vs the
real game; the only per-cell difference is a corner seam-variant the game itself coin-flips 50/50):

- **Alphabet = 3 shades.** Open ocean uses ONLY `Sea3` (light/shallow) / `Sea5` (transition) / `Sea4` (dark/deep).
  `Sea1`/`Sea2` are COAST-only (0 of 3583 surveyed open-ocean tiles) → blanked (a buried degenerate tri), else they
  read as misplaced river tiles.
- **Placement = a MARCHING BAND.** Sample the depth field at each 4u sub-tile's four EDGE MIDPOINTS **in WORLD
  coordinates**; an edge is "deep" if `depth > threshold`. 0 deep → `Sea3`; 4 → `Sea4`; 1–3 → a `Sea5` transition.
  Because the samples are the SHARED cell-edge midpoints, neighbours agree by construction → `Sea3` can never touch
  `Sea4`, seams line up, **and this holds ACROSS block boundaries** (adjacent cells sample the same world edges) → a
  contiguous multi-cell region is seamless. This world-space sampling is the one real generalization over the single-
  block scratch prototype.
- **Transition UV = a Wang tile** keyed by which edges face deep (`DEEPSET2TILE`): 1 deep → a "tip" v-strip rotated to
  point at the deep side; 3 deep → a strip pointing at the lone shallow; 2-adjacent (a corner) → one of two seam-
  variants; 2-opposite (a channel, no Wang tile) → degrade to the deepest single edge.
- **Mains UV = quadrant + 4-rotation anti-tiling.** `Sea3`/`Sea4` pick one of the texture's 2×2 quadrants (parity flip
  ~68% between neighbours) and one of **4** rotations (prefer-same ~45%) — the real caustic shuffle. **Depth is carried
  by WHICH SHADE, never by orientation.**

Byte-exact constants (reconstructed from real block (8,4), in `world/water.py`): `URECT`/`VRECT` (mains quadrant),
`UFULL`/`VSTRIP` (transition full-width-u × quarter-strips-v), `NORMAL = (-0.12, 0.98, 0.17)`. The mesh is **position +
UV only** (the `WorldMap/Terrain` shader binds only vertex + texcoord — normals/tangents are irrelevant to water
rendering, so a single byte-proven normal is stamped everywhere). Depth is caller-controlled with two built-in fields
(or pass your own `depth(world_x, world_z)` callable — a hand-authored map / real contour): the DEFAULT (no `--deep`)
is **faithful open ocean** (`open_ocean_depth_field` — mostly deep, ~94% Sea4 like real FF9 open water, with a
`--shallows`-fraction scatter of coherent shallow patches, each ringed by transition; `--shallows 0` = uniform deep
Sea4); a direction `--deep N/S/E/W` opts into a **graded shallow→deep RAMP** (`default_depth_field`, for a coast/bay;
`--threshold`/`--span`/`--noise`). Anti-tiling is seeded per cell from `(--seed, x, y)` so a region doesn't macro-repeat;
the shade PLACEMENT is seed-independent (set by depth).

**Hard-won lessons (do NOT relitigate — offline rendering + marginal statistics CANNOT judge water quality; both of
these were invisible to them and found only by UV byte-analysis + in-game inspection):** (1) real ocean uses all
**4** rotations of each quadrant, not just 0/180 (a generator doing only 0/180 is wrong on ~46% of tiles, invisible to
stats); (2) the transition tile identity is the deep-edge-SET, not a shallow/deep depth bias (that heuristic regressed).
Validate everything against a verbatim real block; don't treat a change as correct before it is confirmed in-game. **Two A/B
references are built in** (both keep the identical deploy shape — flat Terrain gate + Sea3/Sea4/Sea5 + blanked
Sea1/Sea2 + donor sidecar — so only the water differs):
  * `world-water --cells X,Y --verbatim [BX,BY]` deploys a REAL open-ocean block (default `8,4`, the byte-proven block
    the synth was validated 17/17 against) VERBATIM — the north-star, isolating SYNTHESIS from the deploy pipeline
    (`water.deploy_verbatim`).
  * `world-water --cells X,Y --reproduce [BX,BY]` reads that block's shallow/deep LAYOUT and regenerates it through the
    synth mesh pipeline (`water.reproduce` → `arrangement_from_block`: same shade grid + fresh mains anti-tiling). Each
    Sea5 transition tile is read from the block's ACTUAL UVs — the exact `(strip, rotation)` **and** its real v-band
    rect (`read_sea5_tiles`/`_fit_tile`, the fit that scored 17/17) — so a thin peninsula comes out right, not
    guessed from neighbour shades (that shade heuristic, `_repro_deepset`, is only the fallback for the rare
    transpose tile a pure rotation can't represent). Deploy it beside `--verbatim` of the same block — they should look
    alike. This holds the LAYOUT fixed (a real block's) so the only variable is tile quality — the in-game form of the
    offline 17/17.
**In-game loop:** relaunch → ~ → Go → Teleport on the map, to the cell centre (`x*64+32, -(y*64+32)`; the proven demo cell
(3,17) → `224, -1120`). Remaining frontier: seam-match the corner variant via the connective-adjacency rules instead of
the 50/50 coin-flip (cosmetic — the game itself coin-flips it).

### `world-island` — synthesize a landmass on open ocean

`ff9mapkit world-island --mod-folder M --center WX,WZ --radius R [--seed S --lobes N --patches P]` synthesizes a
fully-custom walkable landmass: organic multi-lobe coastline (gated against the measured FF9 coastline language),
the ~73° rock rim, native grass mains + verbatim meadow stamps. The interior is FLAT at `--height` by design —
explicit relief comes from `world-hill` / `world-forest` / `world-mountain` (an ambient rolling-relief field shipped
with the first release but never applied due to a coordinate-frame bug, and flat interiors were repeatedly in-game
approved — up to an r52 pure-plain desert island — so it was retired, 2026-07-15). Every footprint block must be TRUE
open ocean (the open-ocean target law — a real sea-skirt block loads its own prefab and the fragment silently never
renders). Offline gates: geometry, UV language, the engine-placement census (0 MISS), Moguri-atlas alpha, shape.
Proven in-game; the proven canvas: archipelago island E (`--center 344,-1152 --radius 46 --lobes 3 --seed 55`).
Its ground (Terrain and the Beach1 sand) is stamped area 14, the safe road, or `--area N`: see `world-reclaim`'s
**The ground's AREA** above.

**Ground families — `--ground` (★ 2026-07-15).** THE TRANSLATION LAW IS UNIVERSAL: every stock walkable
ground family is the grass language translated in the atlas — same mains 2×2 rects (widths, gutters,
cell mapping, rotations, neighbour policy) at the family's own spot, outer-bound byte-exact at 5dp
(`grassland.GROUNDS`; measured by `studies/overworld-topography/desert_ground_anatomy.py` + the
`ground_families_anatomy.py` census, whose grass control recovers delta (0,0) with zero spread). The
registry: **grass** (identity) · **desert** (topo 17; mains +(0.65332, −0.09863), wall +(−0.27127,
−0.02066); in-game proven) · **scrub** (topo 4; +(0.25977, −0.06738); the grass↔dirt ecotone set) ·
**brush** (topo 38; +(0.45703, −0.20215); its stock cliff wall IS the desert wall — measured native
adjacency) · **snow** (topo 27; +(0.0, −0.33691); icy wall +(−0.44021, +0.05161)) · **canyon** (topo 45;
+(0.7793, −0.31641); red-rock wall +(−0.69509, −0.49722)) · **dunes** (topo 41; +(0.38964, −0.13477);
its own pale-sand set — the one family-model exception). Scrub and dunes never touch the coastal wall
in stock, so they borrow the desert band (an authoring choice). In-family topo ids (grass 1/2/3/10-13/42,
dirt 19/20) are byte-proven gameplay variants of the same tile set. `world-island --ground <fam>` mints
the whole island in the family (meadow stamps are grass vocabulary and disable); `world-mountain
--ground <fam>` speaks it in the carve's plain-ground checks + zip annulus. Real ground additionally
slides FREE fractional windows over its painted-over internal gutter (THE COL-FREEDOM LAW at ground
scale); the mint uses the locked grass-form window, itself a common real form.

**Family CLASSES (`GROUNDS[..]["cls"]` — the ground-sampler playtest, 2026-07-15).** A translation
makes the tiles paint right, but only **island-class** families (grass, desert, snow, canyon) are
whole-landmass fills whose coast reads native — **caveat (2026-07-18 map-wide re-census):** canyon is
cls-island for TRANSLATION only; its wall is `wall_coastal=False` (0 open-sea canyon walls map-wide,
1 borderline face wholly below datum = an interior gorge, per `family_wall_envelope.py`), so a coastal
canyon ISLAND is refused — a canyon fill is island-class in the atlas only, not at the coast.

**THE WALL-CONTEXT LAW (fail-closed).** A minted island's rim is a sea cliff, so its ground's wall band must be
one stock puts on the open sea (`GROUNDS[..]["wall_coastal"] is True`). Only **grass, desert and snow** pass:
`world-island --ground` mints a whole island only in those three, and refuses **scrub, brush, dunes and canyon**
with the reason. The same law guards the other chokepoint, a ground-retile carry of a donor with sea cliffs. The
guards are the wall-context check in `build_landmass` (`world/island.py`) and in `GroundRetile.for_donor`
(`world/transplant.py`). Use the refused families as interior ground behind a lawful coast. Why each is
off-language at the coast: **scrub** is a
*transition* set — stock lays it only as narrow seam strips between solid grass and dirt fields, with
free grass-style placement (the macro-tile parity hypothesis measured false, ~chance), so a scrub
field shows raw tiling mismatches; **brush** is a *slope* set — stock paints it on ~30°-median
hillsides, so a flat fill reads as brush canopy and its rim lip doesn't line up; **dunes** is an
*interior* fill — the ground reads fine but the family has no native coast band.

### `world-mirror` — mirror custom land onto the disc-4 tree

The overworld ships exactly **two** asset trees: `worldmap/disc1` (used by discs 1–3 — there is no
disc2/disc3 tree) and `worldmap/disc4` (distinct art; only `WorldDisc1`/`WorldDisc4` prefabs exist).
Every s34 lookup — override files, `Donor.txt` sidecars, the reclaim fallback prefab — keys on the
engine's `currentDisc`, so custom land deployed only under `Disc1/` VANISHES once the scenario (or
the debug-menu disc switch) crosses the disc-4 threshold (SC ≥ 11090). `world-mirror --mod-folder M` closes
the gap: it copies every Block override + sidecar into the `Disc4` tree, gated per cell (the
destination's real cell must be open ocean, or the same mesh on both discs, compared as a triangle multiset so
a cell that only holds its triangles in another order still passes — real cells that differ,
e.g. (9,17), skip with a warning), and **pins** a sidecar cell's un-overridden donor-prefab
free-ride parts (falls/rivers/objects) as explicit source-disc-byte overrides — several real donors
(the Daguerreo blocks) genuinely differ between the trees. **This now runs AUTOMATICALLY** after every
worldmap-override deploy verb, scoped to exactly the cell(s) that verb just wrote (`--skip-mirror` opts
out); the standalone `world-mirror` command above remains for a manual whole-tree re-sync. Relaunch to apply.

**The automatic mirror is edit-atomic (after 1.0.0b19; terrain study defects 7-9).** It used to gate each written
cell alone, so an edit across a copyable cell and one whose disc-4 ground differs reached disc 4 on one side of
their border only: a +4 hill left a 4.0u step there. Now a group of adjacent written cells is mirrored whole or not
at all, and the verb says `NOT MIRRORED` when it holds one back. `world-terrain`, `world-deploy` and the coast
morphs (`world-transplant --in-place`) go further: they re-run the same edit on disc 4's own ground (its own seams,
every gate; a morph rebuilds its window from disc 4's bytes) where it cannot be copied, and name each cell where disc 4
differs so it can be checked there. Disc 4 redrew 180 of its 275 blocks, so on most real coasts a morph replays. A
replay the verb's gates refuse on disc 4 leaves disc 4 untouched, and an `--in-place` dry run says beforehand which it
will be (copied, replayed, or refused there). The standalone `world-mirror` still gates cell by cell and names any refused cell that borders a copied
one.

### `world-sink` — turn a real island into open water

`world-sink --mod-folder M --at WX WZ` removes the whole island under the point, the way disc 4 removes Shimmering
Island (the game deletes it and re-tiles the water; nothing is left under the sea). The island is its land (terrain
and beach1 joined by shared vertices) plus its own beach water (sea1, sea2 nearer to it than to other land). Its land,
every 4u tile it touched and the coast-conforming water round it are replaced by whole stock water tiles at y 0, and
near-shore water that no other land explains takes its band's open class, or a ring the Blue Narciss cannot cross
would wall off where the island was.

The new water takes the bands of the water round it, by the open-ocean marching band `world-water` lays (every tile
edge deep or not; no deep edge is mid water, sea3; four is deep sea, sea4; one to three is a sea5 transition tile drawn
for its deep edges from the learned tile table). An edge on the region's rim reads the kept water across it, so a kept
transition tile keeps its look; an interior edge interpolates the rim's. An island in deep water re-bands to deep sea
throughout; an island in mid water to mid water; an island on a shelf edge gets the transition band carried across
where it stood. Navigation classes follow stock: mid water 54 and deep 57 away from land (both sailable), a
transition tile by its deep edges, the standoff belt 55 and keel 56 within 2u of land that stays.

**Island clusters.** Where the island's coastal water also hugs a neighbour's coast, re-tiling its tiles would take
the neighbour's water too. Then the island sinks alone by its FOOTPRINT, the way disc 4 removed Shimmering Island and
kept its seven islets: only its land (and its own beach water) goes; a 4u cell its footprint covers whole is re-tiled
in the band the marching band gives it, and a part-cell continues the kept water beside it (that water's band, affine
uv map, normal and area), so the water runs on over the old coastline; every water tri round it and every neighbour
stays. Where a 4u line crosses the old coastline, the kept water tri there is split, so the fill meets it vertex to
vertex (the whole-tile sink splits a kept coastal tri running past a re-tiled tile's corner the same way).
`--cluster` instead sinks the island together with every island its water joins, re-tiled as one.

**Islands with a building.** Every stock building plugs a hole in its ground. The island's building -- every Object,
waterfall, river and river-joint tri joined to it by shared vertices, with any land it carries -- goes with it, and the
hole it plugged becomes water too: inside the island (Daguerreo, its Object, waterfall and rivers), or across its
coast, part land and part water (a lagoon island's cliff arch). A building that also stands on other land is refused.
Each part the building empties is blanked under the engine's own name (`Object`, `Falls`, `River`, `RiverJoint`).

An island over several blocks sinks in one edit, every block gated before any is written; a block left with no land
gets the hidden blanking stub. Disc 4 is replayed on its own ground where it differs. `--list` finds the islands it
takes (land no water meets is not an island). Refused: beach water another coast shares, a block whose prefab lacks a
band the tiles need. An entrance on the island or its building goes with it only with `--allow-entrances` (sinking
Daguerreo drops a story location's entrance). A party standing where the island was stands in
the water at its class's walk sink (0.586u under the surface on mid water, 1.367u on deep). The big map draws the
island until `world-minimap` runs: it takes the island off both charts (below).

### `world-forest` + `world-hill` — interior topography on a deployed island

Both verbs reshape the DEPLOYED override bytes of a kit island (never a real block — that is `world-terrain`'s job)
and are the productized island-E studies, proven by a zero-byte-diff identity run against the in-game-proven deploy:

* `world-forest --mod-folder M --near WX,WZ` (or `--center` exact) carries a REAL canopy blob (verbatim topo-37
  verts/UVs/normals — THE CANOPY CARRY LAW: canopy texture is hand-authored, never synthesize it) from `--donor`
  (default `15,15`, the clean grass-bounded blob): carve a hole in the mains, seat the blob, zip a grass annulus
  whose per-4u-cell mains UVs are DECODED from the kept bytes. Gated by the COMPREHENSIVE CANOPY STEP LAW (per-rim-
  station lift against the exact canopy surface one foot step inside) + a PERIMETER WALK-IN simulation of the
  engine's climb rule around the whole rim (takes a few minutes) + the placement census. `--spread S` (1.0-1.5) scales the
  canopy in plan and `--rot DEG` turns it to any angle, about its centre, heights/UVs/topographs carried (terrain
  study X3; in-game kept to x1.5). A mapped canopy closes the donor's HAIRLINE CURTAIN (one top corner 0.0195u off
  its base: a strip no down-ray grounds on), splits rim edges longer than the donor's (THE RIM GRAIN), and zips with
  the mountain's minimal-chord DP given an ny floor of 0.5 (no slivers); the unmapped carry keeps its July bytes. `--donor BX,BY` takes
  the largest topo-37 blob touching that block whose rim meets only grass, gathered across block borders (a 3x3
  window); five donors qualify by census (`world-donors --class canopy`: 15,15 / 3,12 / 19,8 / 18,15 / 13,15), all
  in-game proven; a blob that meets rock or other ground refuses.
* `world-hill --mod-folder M --near WX,WZ [--height 4.2 --radius 18]` raises a raised-cosine grass hill by PURE-Y
  displacement (mains UVs are XZ-linear, so every tile stays lawful) with local normal re-smoothing. Gated by the
  measured grass-language envelope (flank p99 ≤ 28.6°, peak ≤ the lowland band top 8.6), the crack scan, and the
  census. The `--near` scan only offers footprints inside the ROLLING-RELIEF envelope (pure mains, y-span ≤ 2.4u,
  clear of forest/stamps/rim) — it will refuse rather than stack a hill on prior displacement.

### `world-mountain` — carry a real mountain onto a deployed island

`world-mountain --mod-folder M --near WX,WZ` (or `--center` exact, rotation 0) carries a REAL rock massif whole —
the productized Uaho carry (in-game approved 2026-07-13: *"the cliff is great — walkable, seams against the grass
great"*). Small mountains are TERRAIN+OBJECT **ensembles**, and the carry honours that: the blob is the donor's
largest massif-rock component (topos **49/7/62** — not the coastal-lip topo 58) plus any enclosed raised tris, the
donor-conditional **alcove floor** (Uaho's notch pocket; a new `--donor` needs its own anatomy pass first), and the
Object-mesh **aperture plugs** (THE FALLS-APERTURE LAW: extra blob rims must be literal Object-vertex rings; the
plugs wear the rock collar's own affine UV chart, gated against the atlas rock band). The mechanism stack:

* **THE ROCK-RIGID LAW** — carried rock never deforms beyond the global affine (a least-squares rim **de-tilt** +
  the vertical anchor `DY`); ALL seating deformation goes to the GRASS, a donor-shaped pure-Y apron lift rising
  from bench ground to the rigid rim (the proven hill-at-scale mechanism), tapered at block borders and before the
  coast band.
* **`--rock-height S` (1.0–2.0), the one declared exception** — the carried rock stretched S times taller about
  its rim, UV carried: `y' = b + S (y − b)` in the de-tilted donor frame, where `b` is the plane through the
  pinned positions plus an inverse-distance blend of their residuals. Pinned (never moves): the rim, every
  aperture ring, and each rock position shared with non-rock carried geometry or the donor's Object, so the
  rim, plugs, apron and zip are the rigid carry's. The ROCK-RIGID gate then measures the carry against that
  declared shape, so any other deformation still trips it. Refused for a massif with geometry on its face
  that does not weld to the rock (a footprint sweep, an ensemble mouth: the horseshoe) and for a peak above
  stock's tallest terrain (42.68; the airship flies at 42.1875). In game, the owner passed Uaho stretched
  ×2.0 (terrain study X1, `studies/terrain-malleability/rockstretch/`); the kit's map reproduces that
  build's rise to the millimetre.
* **`--rot DEG`, any angle** — the massif turns about its centre (clockwise seen from above); quarter turns keep
  the exact integer swap (the approved bytes), other angles the same rotation by cos/sin. Rotation about Y keeps
  every UV; the grass stays on its lattice and the zip is minted fresh. In game: Uaho at 0/45/30° (×1.5), owner-passed.
* **`--spread S` (1.0–1.5), wider in plan** — the whole carry (rock, rim, plugs, any falls/river parts) scaled S
  times about its centre inside the one donor-to-world map, heights kept, UVs carried; normals take the inverse
  transpose. With `--rock-height S` too it scales uniformly. The rock-rigid gate measures against the widened
  shape. THE RIM GRAIN (the forest's law): a rim edge longer than the donor's longest is split along itself (a
  planar fan, renders the same), so the zip never bridges a coarser rim than the donor's. Offline: 46/48 widened
  carves over the five donors at four angles; the horseshoe refuses two placements where a widened falls part
  straddles a block border (a census MISS). The footprint grows S², so mint a bigger island. In game: Uaho at
  ×1.25, ×1.5 and ×1.5 scaled whole, 57/57, owner-passed. Terrain study lane `studies/terrain-malleability/mountainspread/`.
* **THE HOME-GROUND WARNING** — every massif donor stands on ONE ground family at home (its rim's feet): Uaho,
  comp20 and the horseshoe on grass, the crag, the desert peak (`--donor 19,3`) and the desert scrub crag
  (`--donor 14-15,3`, its walled scrub canopy carried as the alcove floor) on desert, the snow ridge
  (`--donor 8-10,0-1`, which needs a big two-lobe snow island) on snow. `ff9mapkit world-donors --class massif` lists
  the qualified donors and how to seat each; the donor catalog
  (`world/data/donors.toml`, `home_ground`) records it; `world-mountain` and `world-fuse`'s `[[mountain]]` warn
  when `--ground` differs (a lawful carry whose foot meets a ground it never meets in stock: no gate can see
  that). Carry a desert massif onto `world-island --ground desert` with `--ground desert`. In game: the desert
  peak at 0/200/30° (×1.5) on a desert island, owner-passed (terrain study, `mountaindonors/`).
* **THE EXACT-WELD LAW** — the zip's grass corners take the kept grass's own float positions, never the hole
  ring's rounded weld keys: built from keys they sat up to 5e-4u off (one weld, two floats), a pinhole ring round
  the foot that no key-based gate can see. `carve_forest` follows the same law.
* **THE WELD-SAFE LIFT** — worldmap meshes don't share vertex entries, so every lift computes per POSITION and
  applies to every coincident entry (a one-sided lift splits the weld = sea visible through the sliver).
* Hole carve + a **minimal-total-chord DP zip** (a greedy walk stalls on floor-mouth concavity) + an apron normal
  re-smooth blended by lift magnitude.
* **THE DONOR-DISPATCH STRIP** — a carried IDALL keeps its topograph + flags but drops the donor's event/area
  bits: area feeds the overworld camera's place bucket (`w_cameraArea2Place`; Uaho's baked area=63 = bucket 2 =
  cameraDistance 6000, a visible zoom-out on the alcove floor) and event 1–3 marks a PLACE-ENTRANCE tile that
  fires the world `.eb` — donor dispatch context, meaningless and hazardous on a custom island.
* Gates: single-rim accounting, dropped-tris-all-plain-grass, baseline-subtracted once-edges (cracks), down-facing,
  near-miss welds, ROCK-RIGID drift < 3.5% (against the declared shape), zip rise ≤ 2.34 / winding ≥ 0.83, apron slope ≤ 29.5°, the placement
  probes (blob centre grounds on carried rock; the grass just outside stays plain), the Moguri-atlas alpha gate
  (when installed), and the census. The whole working band must fit inside ONE deployed block.

Acceptance was proven by IDENTITY (`studies/overworld-topography/mountain_productize_check.py`): the pristine bench
mint → module carve reproduces the deployed, playtested Uaho bench **byte-for-byte**; the go-forward fresh-mint path
differs only by the mint's own concave-dent fix, far outside the carve. `world-mirror` now runs automatically
after deploying (see `world-mirror` above).

**THE ENSEMBLE CARRY.** A water-bearing massif's extra blob ring is a river/falls MOUTH owned by the UNION of
the donor's `Object`/`Falls`/`River`/`RiverJoint` parts — Uaho's object-only aperture law is the small-mountain
special case. Such rings classify as **ensemble apertures**: no plug is built; instead every auxiliary part
component inside the massif footprint rides the same rigid map (positions de-tilt+rotate+translate, normals by
inverse-transpose, REAL tangents as sheared directions, UVs verbatim — the animated water materials bind by part
name) and deploys as per-block part overrides, with BLANKS for every uncarried ensemble part on every span block
(un-overridden donor-prefab parts free-ride verbatim — the v4 law) and a `Donor.txt` divert to a donor block
carrying all deployed part transforms. Proven end-to-end on the Daguerreo horseshoe (713 terrain + 122 aux tris,
a 10-block span). Horseshoe-scale benches: `world-island` grows adaptive outline density past r60 and a
conditional >8u interior refinement — both byte-frozen no-ops for every existing radius.

**Multi-block carries.** `--donor` also accepts a block rect (`10,5-6` = the crag island's stock massif, one
294-tri component straddling a border — the blob builds on the merged world-frame donor bytes; the crag's own
anatomy pass is `studies/overworld-topography/crag_anatomy.py`). The TARGET sizes itself automatically: a blob
that fits one block (`2·(radius + band) ≤ 64`) runs the proven single-block pipeline byte-identically; a bigger
one works over the minimal SPAN of deployed blocks covering its footprint (every span block must hold a deployed
Terrain override — mint a big enough island first). New tris split at the 64u borders exactly how stock
cross-block mountains ship (identity welds via the shared clip plane); the apron lift welds internal span borders
per POSITION and tapers only at the span's outer borders; the crack gate, probes, and census run span-wide.

## Overworld texturing — the model + the learned UV palette

**The atlas is global + shared, not per-block.** The overworld's terrain uses ONE atlas, **1024×1024** in the game's
own bundle (`WMConstants.TerrainAtlasWidth`/`TerrainAtlasHeight`), bound to the single static `WMWorldPrefabMaker.TerrainMaterial`; `LoadMesh` gives *every*
block's Terrain mesh that same material. Buildings/props use a paired global **Object**
atlas (`ObjectMaterial`). A block's mesh selects *which tile* it draws purely by its **per-vertex UVs** (normalized
0–1, so any atlas size renders; `pixel = uv × size`). Beyond those two there are ~9 special materials (Beach/River/Stream/Falls/Sea1-6/Volcano),
some **animated** by `WMRenderTextureBank` (frame-swap or `_Offset` scroll) — those are hardcoded per-material in C#.
The static atlas textures load through `WMBlock.LoadMaterialsFromDisc` → `AssetManager.SearchAssetOnDisc`, which checks
**mod paths first** — so an atlas PNG in the mod folder wins (Moguri's HD-reskin hook). On a Moguri stack the
atlases the game renders are Moguri's HD ones: terrain **2048×4096** (not square) and object **4096×4096**.

**Topograph does not select the texture — but it *correlates* with it.** Texture is chosen only by UV; the
per-triangle `topograph` (`tangent.x` IDALL) drives walkability/encounters. Empirically, though, real faces of the
same topograph reuse a small, stable set of atlas tiles (probed across blocks; the *same* tile UVs recur block after
block), so topograph is a usable **key for a learned UV palette** — with the caveat that some topographs are broad
buckets (topo 49 spans many tiles), so the robust unit is "a real donor face's UV triplet," modal tile as default.

**No-DLL feasibility — three tiers:**
- **T1 — reuse existing atlas tiles via UVs (★ IN-GAME PROVEN 2026-07-02, no DLL).** Learn `topograph → real donor UV
  triplets` from shipping blocks; stamp them onto new/UV-less faces (which otherwise carry `[0,0]` = the atlas corner,
  which is a **blank white** tile). ★ Proven: a small test box stamped with a real Alexandria wall tile (UV ≈0.58,0.45)
  rendered the masonry wall in-game, side-by-side with a plain `[0,0]` box that rendered solid white. `world/palette.py`:
  `build_palette` (cached per disc/part) · `pick_uvs` · `apply_palette_uvs` (per-triangle, only zero-UV faces).
  `world-mesh-build --texture` applies it (covers a UV-less Blender model + the `add_solid_base` hull);
  `world-texture-palette` inspects it. **Tiling caveat:** a real tri's UV rect is ~5-6% of the atlas, so a donor
  triplet is stamped PER TRIANGLE — don't stretch one tile across a big face. **The modal is always a REAL tile**
  (probed: 0/2604 terrain and 0/1219 object palette tiles are transparent — real faces carry real UVs; the white
  box in testing was the *no-palette* `[0,0]` default, which is a transparent atlas corner, not a palette pick). So
  the picker below is for choosing *which* real tile (a wall vs a road vs bark), not for avoiding white.
- **The atlas + tile PICKER (★ built).** `world/atlas.py` reads the two shared RGBA atlases
  (`res(1_24)_terrain`/`_objects`, p0data3; `WMBlock.ObjectNameToPaths`), both **1024×1024** in the bundle.
  `world-atlas-extract` dumps the PNG the ENGINE renders, resolved across the `FolderNames` stack the way
  `SearchAssetOnDisc` does: on a Moguri stack that is the HD terrain 2048×4096 / object 4096×4096; with no loose
  override, or with `--source bundle`, it is the vanilla 1024². It prints the size and where it came from; `world-atlas-catalog` renders a contact sheet (each topograph's real donor
  tiles as labeled `TOPO:VARIANT` thumbnails); `world-mesh-build --tile TOPO:VARIANT` forces the picked tile on all
  new faces (e.g. `--tile 52:0` = a castle wall). Blank tiles (should any exist) are detected by **alpha** (the
  transparent-white `[0,0]` corner) via `atlas.tile_is_blank`/`filter_blank` (opt-in `build_palette(skip_blank=True)`).
  UV→pixel is `(u·W, (1-v)·H)` for a W×H atlas (Unity V is bottom-up).
- **T2 — HD atlas reskin (★ deploy built, no DLL; repaint is the art task).** `world-atlas-extract` → repaint the PNG
  (same UV layout) → `world-atlas-reskin` deploys it to `<mod>/StreamingAssets/assets/resources/worldmap/textures/
  res(1_24)_<terrain|objects>.png` (the `AssetManager.SearchAssetOnDisc` mod path, checked before the
  embedded asset). Replace the *pixels*, keep the *tile positions*, and all existing geometry reskins for free.
  `world-atlas-reskin` copies the PNG as given and checks no size: its help names the vanilla 1024×1024, but
  UVs are normalized, so any size works as long as every tile keeps its fractional position. Repaint the atlas you
  extracted, at its own size (the HD one on a Moguri stack, or `--source bundle` for vanilla), and keep the target
  folder above any other folder that ships an atlas (MoguriMain included), or that folder's wins. RELAUNCH to apply.
- **T3 — genuinely new atlas content (★ pipeline built 2026-07-02, no DLL).** FF9's atlases have ample UNUSED
  (fully-transparent) space — **124 free 32px cells in terrain, 373 in object** — so a *new* appearance goes into a
  free region of the EXISTING atlas (no new material needed). `world-atlas-add-tile <tile.png>` finds a free gap
  (`atlas.find_free_region`), composites the tile with a **1px UV inset** (dodges the configurable bilinear bleed,
  `WMBlock.SetTextureFilterMode`→`WorldSmoothTexture`), deploys the reskin, and prints the UV rect; then
  `world-mesh-build --tile-uv Umin,Vmin,Umax,Vmax` stamps that region on custom geometry (`palette.stamp_uv_rect`).
  ★ Proven the pipeline end-to-end offline with a magenta test tile (rendered on a box, forest/bridge kept via
  `--keep-block`); the *art* (a nice tile) is a manual step, the plumbing is done. (A genuinely SEPARATE atlas — vs a
  free-region add — would need a new material entry in the code-hardcoded `WMBlock.ObjectNameToPaths`; the
  free-region route avoids that entirely.)

Open: the atlas tile-grid pitch is inferred (~5-6%/tri), not read from a constant; the palette is disc-1-derived
(per-disc rebuild if the mapping differs). (Resolved: in the bundle the object atlas is 1024² like terrain; a loose HD override is larger, and the kit
reads whichever the engine renders; atlas lives in p0data3 as `res(1_24)_*`; the extract/catalog/reskin tools are
built.)

## Overworld encounters + the world-pack binary

The last un-RE'd overworld data system. Fully traced through the Memoria C# (with a direct
cross-check of every load-bearing line). Two halves: a **baked binary table** (which monsters, keyed by
terrain) and a **live per-frame trigger** whose *rate* the world `.eb` itself pokes.

### The world-pack container (`discmr.img`)

All native overworld tables live inside one asset per disc — `w_fileImagename[0]` =
**`WorldMap/wmap/disc1/discmr.img`** (disc-4 twin `…/disc4/discmr.img`). It is a **two-layer
container**:

1. **Sector TOC** — the first 2048-byte sector is a table of `w_fileImageSectorInfo[]` `{start, length}` records
   (each in 2048-byte disc sectors), read by `w_fileSystemConstructor`.
2. **The pack** — section **index 1** (`w_fileImageSectorInfo[1]`) is read into the fixed **92160-byte**
   `w_memorySPSData` buffer (in `w_worldSystemConstructor`). This buffer is itself a **pointer-table pack**: `w_framePackExtractPosition(data, no)`
   reads `count = ReadInt32(@0)`, then returns `ReadInt32(@ 4 + no*4)` = the absolute byte offset of
   sub-table `no`. `w_framePackGetPtr_*(data, no)` seeks there and deserializes.

Sub-table indices (the `ff9.kWorldPack*` constants; liveness per the 2026-07-19 full-pack decode,
`studies/overworld-topography/discmr_subtables.py`): **3 = EncountTable**, **4 = EncountSpecial**,
**41–52 = twelve LIVE per-`WorldEffect` effect-area tables** (one each for FireShrine/SandPit/SandStorm/
AlexandriaWaterfall/Memoria/Windmill/WaterShrine/WindShrine + 4 Unknowns — variable-length, sentinel-terminated
(`no == -1`) lists of 64-byte `s_effectData` ambient-SPS spawn records, `w_framePackGetPtr_s_effectDataList`), **6 = AnimationTable**
(live for exactly 2 fields: `texturePixelAnime[0]/[1].speed` = the beach1/beach2 foam-scroll cadence; the rest
parses and is never read). Dead or dark: 0 EffectAreaBin / 1 ChocoboPal / 2 PaletVolcano / 7 SpsData have no
reader at all; 5 ColorTable(weather) is commented-out dead code superseded by `Data/World/WeatherColors.csv`;
8–40 (minus 37) are 32 unlabeled sub-tables with no format oracle; 53–65 ("the named world SPS effects") are NOT
pack-extracted — they are Unity scene-asset name lookups that merely share the `kWorldPack*` naming; **66 =
ModelSea** (`sNWBBlockHeader`) is loaded into `w_worldSeaBlockPtr` (in `w_worldSystemConstructor`) but its only consumer (`w_nwpInitialize`/`w_nwpMakePages`)
is empty commented-out code with zero call sites — the rendered sea is `SeaBlockPrefab`, so ModelSea cannot
ground-truth `world-water` (the real-block byte survey remains the ground truth). Every LIVE table is
byte-identical disc1 vs disc4; only dead tables 2 and 5 differ. Codec caveat: `offs[count]` is an over-read into
sub-table 0's payload — generic readers must clip to indices `0..count-1`.

**Load path is mod-overridable.** `FF9Pc_SeekReadB` reads via **`AssetManager.LoadBytes(fileName)`**
— the same FolderNames-stacked path every other mod asset uses. So a mod folder that ships a replacement
`WorldMap/wmap/disc1/discmr.img` is honored. (Caveat: it's whole-file replacement of a two-layer binary, so it
needs a kit codec — see feasibility.)

### The 355-record encounter table (`EncountData`)

`w_frameBattleScenePtr` = pack sub-table 3, an array of **355** `EncountData` (loaded in `w_worldSystemConstructor`;
`WMBinarayReaderExtension.ReadEncountData`). **Packed record = 10 bytes** — the reader is sequential, no alignment padding:

```
UInt16 scene[4];   // 8 B — battle-scene ids (scene[3] = the special/friendly variant, see below)
Byte   pattern;    // 1 B — topographId = (pattern >> 2); low 2 bits = scene-slot select
Byte   pad;        // 1 B — hasFog = (pad & 1); (pad >> 1) = reserved
```

(355 × 10 = 3550 B. Two other plausible strides — 6 and 12 — are wrong: 6 is a miscount, 12 is the C# managed
`sizeof` with struct alignment. The **binary stride is 10**.)

**Record selection — `ff9.w_worldGetBattleScenePtr()`:** it is keyed by **zone × topograph × fog**, not
a flat area lookup:
1. `zoneId = w_worldArea2Zone(area)` (`w_worldAreaZone[]` LUT); the table is sliced per zone by the CSR array
   `w_worldZoneInfo[zoneId .. zoneId+1]` (a `Byte[26]`, built at load from `w_worldZoneFigure[zone]*2` in `w_worldSystemConstructor`).
2. Within the slice, pick the record whose **`(pattern>>2) == m_GetIDTopograph(actor)` AND `(pad&1) == w_frameFog`**.
   So the *same* terrain gives a different monster set with mist up vs down.
3. **Disc-4 alternate band:** if `w_frameDisc==4 && i<100`, it returns `w_frameBattleScenePtr[i + 254]` instead
   — the disc-4 monster re-table lives +254 records up in the same array.

### The per-frame trigger — TWO separate paths

> **★ SETTLED 2026-08-27** (full source decode + all 13 dispatchers disassembled). Two mechanisms were conflated
> here for a year. `case 205` / `w_frameEventBattleProb` is **the Ragtime Mouse**, not the encounter rate. The
> ordinary random encounter is `ProcessEncount` + a per-zone `ENCRATE` ladder, and it has **no topograph 36–38
> clause anywhere**. The earlier "gated on topograph 36–38" reading was falsified in-game twice (2026-07-02 and
> again on 2026-07-26, when Lizard Man / Sand Scorpion / Axe Beak / Ironite were fought on open grass at
> topograph 16/41) and had already survived one correction cycle — do not reintroduce it.

#### Path A — the ORDINARY random encounter (native, step-accumulated)

This is what fires normal overworld battles. Nothing in it looks at topograph 36–38.

- **The roll** — `EventEngine.ProcessEncount` (`EventEngine.ProcessEvents.cs`):
  `_encountBase += encratio; if (random8() < _encountBase >> 3) …`, guarded by `usercontrol != 0` and
  `_encountTimer > Configuration.Battle.EncounterInterval`. Its call site (`EventEngine.ProcessEvents`) additionally
  requires `hasMoved`, the control object, `_moveKey`, and `encratio > 0`.
- **`_moveKey` on the world map** — at `gMode == 3` it IS `ff9.w_frameEncountEnable` (`EventEngine.ProcessEvents`).
  That flag is cleared every frame by `w_movementUpdate` and re-armed by `w_movementControl`
  when the vehicle's `encount` flag is set, the player moved, **topograph ≠ 52**, and no title
  banner. **`≠ 52` is the only terrain clause on this whole path.**
- **The rate** — the `ENCRATE` opcode **`0x57`** (`SetRandomBattleFrequency`) → `_context.encratio`
  (`EventEngine.DoEventCode`). Each free-roam dispatcher carries a **per-ZONE ladder**: a 25-case switch (one per zone, `ZONE_COUNT`) on GET-sysvar
  **207** (= `w_worldArea2Zone(m_GetIDArea(...))`, in `ff9.w_frameGetParameter`) that assigns a frequency, then one
  `SetRandomBattleFrequency`. In `WORLD00` the values run 11–32 (zone 0 → 12, zone 2 → 11, zone 23 → 32 …).
  **This is the real encounter-rate lever** — authored by `world-encounter-frequency` (below).
- **The monsters** — `EventEngine.SelectScene` → `ff9.w_worldGetBattleScenePtr`, the
  zone × topograph × fog table above, resolved off the walked tile's AREA bits. A table hole = no encounter,
  which is how kit land authors a safe road — note that hole is **our `s60` patch**; stock fell back to the zone
  slice's last record.

#### Path B — `case 205` = the RAGTIME MOUSE (script-polled)

GET-sysvar **case 205** (`ff9.w_frameGetParameter`) is polled by the world `.eb` — it lives in the dispatchers, not a
native loop. It returns 1 only when **all** hold:

- `w_frameEncountEnable` and `w_moveCHRControl_Move` (position changed this frame),
- **topograph ∈ [36,38]**,
- `w_frameCounter > 400` (post-load settle), and the HUD is not FullMap,
- the RNG roll hits: `((random8()<<8 | random8()) % (w_frameEventBattleProb+1)) == 1` → **per-frame p = 1 / (w_frameEventBattleProb+1)**.
- Short-circuit above all of it: `FF9StateSystem.Settings.IsNoEncounter` → always 0.

Disassembled across all 9 free-roam dispatchers, case 205 has exactly **one** consumer each, and it is always the
same shape — the forest special:

```
if (sysvar 205)
  if (!GLOB.Bit[1608] && !GLOB.Bit[1609])       # (WORLD08/09 add a scenario-counter window)
    switch (sysvar 193 = topograph)             # 36 -> nothing | 37 -> Battle(0,942) | 38 -> Battle(0,941)
                                                # 941/942 = BSC_WM_9900/9901 = RAGTIME MOUSE
```

`Battle` is `ENCOUNT` `0x2A` → `SetBattleScene(id)` with `isRandomEncounter = false`: a **fixed** scene, not a
table roll. So `w_frameEventBattleProb` — whose only engine reader is that case 205 — sets how often the Ragtime
Mouse turns up in forest, and nothing else. It is a `UInt16` written by the world `.eb` via
SET-sysvar **case 26** (`ff9.w_frameSetParameter`).

#### The other topograph 36–38 tests (not encounters)

`ff9.w_movementHumanOperation` spawns the forest dust SPS (`MOVE_FOREST`) and `ff9.w_cameraUpdate` adjusts the
field of view there; `EventCollision` holds `IsChocoboFlyingOverForest` /
`IsChocoboWalkingOrFlyingInForestArea` / `IsChocoboWalkingInForestArea` — Chocobo Hot & Cold. None gate a battle.

### Special / friendly encounters (`sworldEncountSpecial`)

Pack sub-table 4 = **9** records of `{ UInt16 area[12] }` (24 B each, 216 B; `ff9.sworldEncountSpecial`,
`WMBinarayReaderExtension.ReadWorldEncountSpecial`). A non-zero `area[j] = N` is a **1-based index** into the 355-table
(`w_frameBattleScenePtr[N-1]`); unused slots are **`0xFFFF`** (65535, `worldpack.SPECIAL_EMPTY`) in both real
disc trees — 2026-07-18 correction: NOT `0` (the earlier "`0` = empty slot" was wrong). At world init a bitmask
from **event-globals 194 & 198** selects
which of the 9 records are active (`ff9.w_worldMapConstructor`); each active record's target rows get `scene[3]`
overwritten with their own `scene[2]`. `w_worldSystemConstructor` collects the `scene[3]` of every row the 9 records
name into `w_friendlyBattles`.
When `SettingsState.IsFriendlyBattleOnly`, `SelectScene()` filters encounters to that set. **The 9 records are the
9 FRIENDLY-MONSTER sidequest creatures** (user-confirmed, 2026-07-02): `0` Mu · `1` Ghost · `2` Ladybug · `3` Yeti
· `4` Nymph · `5` Jabberwock · `6` Feather Circle · `7` Garuda · `8` Yan — each record's `area[12]` = the overworld
areas that creature roams, and event-globals 194/198 are the quest-progress bitmask of which are currently
placeable. The `scene[2]→scene[3]` swap makes the friendly creature the encounter's overriding scene where its
areas match. (Still open: exactly when 194/198 flip along the quest.)

### Battle handoff

Trigger → `ff9worldInternalBattleEncountStart()` (from `WMScriptDirector.HonoUpdate20FPS`, sets the state attrs) →
`SelectScene()` picks a `scene[]` slot → the id lands in `FF9StateWorldMap.nextMapNo` (an `Int16` that here holds
a **battle-scene id**, not a map no) → BGM via `FF9SndMetaData.GetMusicForBattle(BtlBgmMapperForWorldMap, wldMapNo,
nextMapNo)` (the mapper is a `(worldMapNo → (battleSceneId → songId))` dict loaded from
`EmbeddedAsset/Manifest/Sounds/WldBtlEncountBgmMetaData.txt`) → `SceneDirector.Replace("BattleMap", SwirlInBlack)`
(all in `WMScriptDirector.HonoUpdate20FPS`).

### No-DLL feasibility (what this unlocks)

| Lever | Cost | Notes |
|---|---|---|
| **Ragtime Mouse *probability*** | ★ **BUILT** (`world-encounter-rate`) — free, no DLL/codec | rewrites the world `.eb` SET-sysvar case-26 writes (`w_frameEventBattleProb`) — same surface as `world-entrance`. ⚠ despite the verb name this is **not** the encounter rate; see below. |
| **Encounter *rate*** (the real one) | ★ **BUILT** (`world-encounter-frequency`) — free, no DLL/codec | rewrites the per-ZONE `ENCRATE` (`0x57`) ladder in each free-roam dispatcher, switched on GET-sysvar 207. Same `.eb` surface as the above, but a different opcode, a computed (not immediate) argument, and per-zone targeting. See below. |
| **Per-vehicle encounter on/off** | free | `TransportControls.csv` col 12 (`CsvParser.Boolean`), already patched by `WorldConfiguration.PatchWorldCHRControl`. ⚠ the two airships hold **22/23** in that Boolean column — unexplained (open q). |
| **Re-table which monsters spawn where** | ★ **BUILT** (`world-encounters`) — no DLL | edits `EncountData.scene[]`/`pattern`/`pad` in place + deploys a whole-file `discmr.img` mod override (`AssetManager.LoadBytes` honors it). See below. |
| **A mod's own fights, by land** | ★ **BUILT** (engine patch s176, `world-fights`, 2026-12-16) | `Data/World/Encounters.txt`, read with the world patchers on every world load: a set of cells gets its own record and rate, ahead of the zone table. See below. |
| **Friendly/special-zone authoring** | research | via event-globals 194/198 + the 9 special records; blocked on the open questions. |

**Correction:** re-tabling monsters is *not* impossible without a DLL — the `.img` loads
through the mod-override path, so a whole-file repack works; only a *targeted patch* needs the engine seam. The
encounter *rate* is likewise free via the world `.eb` — but through the `ENCRATE` ladder, not the case-26 writes
the kit rewrites today.

### `world-encounter-rate` — retune the Ragtime Mouse probability (no DLL)

> ⚠ **The verb name is a misnomer, kept for compatibility.** It writes `w_frameEventBattleProb`, whose only engine
> reader is `case 205` = the Ragtime Mouse (Path B above). It does **not** change how often ordinary overworld
> battles fire, and `--peaceful` does **not** give an encounter-free overworld. The real rate lever is the per-zone
> `ENCRATE` ladder (Path A) — use **`world-encounter-frequency`** for that.

`ff9mapkit world-encounter-rate --mod-folder <mod> [--multiplier F | --set PROB | --peaceful]` (`world/encounter.py`).
It rewrites every immediate `RunWorldCode(26, value)` write in the world dispatchers' `.eb` — probed empirically as
**exactly 18 writes**: the 9 free-roam states (9000/02/03/05/07/08/09/10/11) each carry 2 (entry-0 tag-0 `Main_Init` +
entry-0 tag-10 `Main_Reinit`); the 4 cutscene states carry none. The game ships only two values, `prob 231`
(p=1/232, standard) and `prob 365` (p=1/366, the gentler disc-1 `Main_Init` value that normalizes to 232 after the first
battle). `--multiplier` is a **frequency** scale (2.0 = the Mouse appears twice as often; it divides the period
`prob+1`, preserving the shipped ratio and staying idempotent by always deriving from the pristine dispatcher);
`--set` forces an absolute `w_frameEventBattleProb`; `--peaceful` sets `0xFFFF` (the Mouse ~never appears). Deploy is a
per-language `.eb` shadow (the writes are language-identical in count, JP at different offsets) that STACKS on any
`world-entrance` edit (reads the mod-folder override if present). RELAUNCH / re-enter the overworld to apply.

**On "proven in-game" (2026-07-02):** that playtest reported "a very noticeable difference walking the overworld",
which is consistent — at `prob 231` the Mouse rolls ~1/232 *per frame* in forest, so retuning it is very visible.
But the test could not tell Ragtime Mouse from ordinary encounters, so it proves the immediate rewrite reaches the
engine, **not** that this knob is the encounter rate. The 2026-07-26 R4 playtest settles the other half: ordinary
battles fired at topograph 16/41, which `case 205` can never reach.

### `world-encounter-frequency` — retune the ORDINARY encounter rate (no DLL)

`ff9mapkit world-encounter-frequency --mod-folder <mod> [--multiplier F | --set N | --peaceful] [--zone Z ...]`
(`world/encounter.py`). This is the **real** rate lever — Path A above. It rewrites the per-ZONE `ENCRATE`
(`0x57`) ladder that every free-roam dispatcher feeds to `ProcessEncount`.

**The shipping ladder** (probed across all 13 dispatchers x all 7 languages): each of the 9 free-roam states
carries exactly ONE 25-arm ladder — a contiguous `SWITCH` on GET-sysvar **207** (the zone) whose arms each do
`<instvar> = const(N)`, followed by a single `SetRandomBattleFrequency({<instvar>})`. **Every dispatcher and
every language ships the identical 25-zone vector**
`[12,16,11,14,16,14,16,14,16,16,24,12,16,16,16,11,16,16,16,14,16,16,16,32,16]`; `WORLD05` alone carries one
extra *immediate* `SetRandomBattleFrequency(11)` (entry 15 tag 1, a player-setup sequence). The switch's
DEFAULT arm targets the `ENCRATE` itself, so an out-of-range zone reuses the previous frame's value.

**⚠ The multiplier is QUADRATIC, and the verb does the squaring for you.** `ProcessEncount` *accumulates*
(`_encountBase += encratio` per step tick; battle when `random8() < _encountBase>>3`), so the distance between
battles falls as `1/sqrt(encratio)` — measured over 200k simulated battles per point, `encratio * M**2`
delivers frequency `M` to within ~3% across M in 0.25..4. So `--multiplier 2.0` writes `16 -> 64`, not `16 -> 32`.
`--set N` forces an absolute `encratio`; **higher = MORE battles**, the opposite sense from
`world-encounter-rate`'s probability denominator.

**`encratio` is a Byte in both the ladder target and the opcode cast, so 256 truncates to 0 = encounters
silently OFF.** Every value is clamped to 0..255, and a `--multiplier` result floors at **1**, never 0 — only
`--peaceful` means zero, and it means it properly (`ENCRATE 0` zeroes `_encountBase`, and the `ProcessEncount`
call site requires `encratio > 0`). Pair `world-encounter-frequency --peaceful` with
`world-encounter-rate --peaceful` for a genuinely battle-free overworld.

`--zone Z` (repeatable) scopes the edit to one zone's arm — the surgical lever for making just the kit's own
land safe or dangerous (the southern ring's safe-road stamp puts kit ground on **area 14 -> zone 6**).
`--zone Z --peaceful` is therefore a much cheaper safe road than re-stamping AREA bits across the terrain
— but it silences **every area that maps to that zone**, so read `--list`'s areas column first: a zone the
kit shares with stock land would go quiet too. (The AREA-stamp/table-hole route stays the per-tile lever.)
`--list` prints the current ladder with each zone's areas and its ratio vs stock, reading the deployed
override when `--mod-folder` is given. Deploy is a per-language `.eb` shadow that STACKS on any
`world-entrance` / `world-encounter-rate` edit; `--multiplier` stays idempotent across re-runs by always
deriving from the pristine dispatcher. RELAUNCH / re-enter the overworld to apply.

**Structure gate:** an expression-valued `ENCRATE` whose ladder is not the shipping shape (wrong switch
selector, wrong arm variable, wrong arm count) raises `EncrateStructureError` rather than being silently
mis-patched — a dispatcher another tool has restructured is refused, not guessed at.

### `world-encounters` — re-table which monsters spawn where (no DLL)

**★ Confirmed in-game 2026-07-02:** setting **all 355 records** to one scene (`[[set]] all = true`) made every
overworld battle the identical fight (scene 359 = Mist-Continent Pythons/Goblins on the forest BG), everywhere on
the map — so the `discmr.img` override *loads* and the codec is byte-correct. **Targeting lesson (the thing that
can fool a first test):** record SELECTION is **zone-slice-primary** — `w_worldGetBattleScenePtr`
scans only the current *area*'s slice of the table (`w_worldZoneInfo[zone..zone+1]`), matches `topograph` + `fog`
within it, and **falls back to the slice's last record** when nothing matches. So a `topograph=`-only edit can miss
the record that actually fires (its zone had no topograph match → the fallback record, a different topograph, fired).
Use `all = true` for a uniform overworld, target a specific record `index`, or — the proper surgical lever — scope
by **`area`/`zone`** (below). Also note the operative encounter TRIGGER is the
EventEngine step-accumulator `ProcessEncount` (`EventEngine.ProcessEvents.cs`: `_encountBase += encratio` →
`random8() < _encountBase>>3` → `SelectScene`→`w_worldGetBattleScenePtr`), **not** the `case 205` topograph-36–38
gate — that gate is a separate world-`.eb` sysvar path whose only consumer is the Ragtime Mouse (see
"The per-frame trigger — TWO separate paths" above). `w_frameEventBattleProb` moves the Mouse, not the rate.

`ff9mapkit world-encounters --list [--all] [--disc 1|4]` inspects the table; `--config <toml> --mod-folder <mod>
[--disc N] [--dry-run]` edits + deploys (`world/worldpack.py`). The `Discmr` codec parses the two-layer container
(sector-TOC → pointer pack) and edits the 355 `EncountData` **in place** — re-tabling only changes record *values*,
never counts, so it rewrites the 3550 encount bytes at their absolute offset and leaves the 2 pad bytes + every
other pack section verbatim (`Discmr(x).to_bytes() == x` for an unedited image, proven on both discs). The edit
config: `[[set]]` matches by `index` or `topograph` (+ optional `fog`) and sets `scene` (a 4-list or per-slot
`scene0..3`) / `pattern` / `pad`; `[remap]` swaps a battle-scene id for another across every slot (e.g. "replace
formation 358 with 999 everywhere"). Deploy writes a **whole-file** `discmr.img` override at
`<mod>/StreamingAssets/assets/resources/worldmap/wmap/disc{N}/discmr.img.bytes` (the `AssetManager` bundle-branch
path, `AssetManager.LoadBytes` → `Assets/Resources/…​.bytes`, case-insensitive; the same convention the `.eb` overrides
use). Disc 1 and disc 4 have separate tables (disc 4 also backs the `i+254` alternate band); edit both to fully
re-table. RELAUNCH to apply (it's a bundled asset, not menu-reloadable).

**The zone/area layout (the selection key — ★ IN-GAME PROVEN 2026-07-02).** A zone-0-only edit (`[[set]] area = 0`)
changed *only* the Alexandria/Mist start (menu `area` 0/1 → uniform scene 359) while every other region kept its normal
encounters — confirming area → zone → table-slice end-to-end. The 355 records are laid
out **zone-by-zone**. Two hardcoded engine LUTs (baked into `world/worldpack.py`): `ff9.w_worldAreaZone`
maps each overworld **area** (0–63, the 6-bit `m_GetIDArea` tile field the debug-menu Go tab (overworld) prints) → one of **25 zones**;
`ff9.w_worldZoneFigure` gives each zone its count of topograph entries (×2 fog twins = its record count).
The CSR `zone_info[z] = 2·Σ figure[0..z-1]` places zone `z` at records `[zone_info[z], zone_info[z+1])`. The disc-1
zones sum to exactly **254 records (0–253)** — which is precisely why the disc-4 alternate offset is `+254`
(in `w_worldGetBattleScenePtr`): records 254–354 are the disc-4 band. So the authoring flow is: stand where you want to change
encounters → read `area` off ~ → `[[set]] area = N` (or `zone = Z`), optionally `+ topograph/fog` to narrow within
the slice. `world-encounters --zones` prints the whole `zone → areas → record-slice → topographs` map. Example: zone 0
(areas 0,1 = the Alexandria/Mist start) = records 0–5, topographs {0,13,37} — record 4 (topo 37) is scene 359, the
grass encounter proven above.

### `world-fights` — a mod's own fights on its land (engine patch s176)

**★ Built + IN-GAME PROVEN (2026-12-16, editor rung C40).** The table's selection key is the walked tile's AREA, and
all 25 zones are stock land's, so a mod's land could only BORROW a region's fights by taking its area -- and with it
the region's name in the menu and save slot, its camera place and its rate. Kit land minted on open sea carries area
14 (zone 6: records at topographs 10 and 36 only), a hole for every ground the kit makes: the safe road. Patch s176
keys a mod's fights by CELL instead:

```
Encounter <name> [Cells=<cz>:<cx0>-<cx1>,...;...] [Scenes=a,b,c,d] [Pattern=0-3] [Topographs=t,...]
                 [Rate=0-255] [Music=<song>] [World=main|blank] [Condition=<NCalc>]
Encounter <name> Clear
```

`<mod>/StreamingAssets/Data/World/Encounters.txt`, every FolderNames folder, lowest priority first (a higher folder's
line for a name wins), read by `WorldConfiguration.PatchEncounterSets` with the other world patchers on every world
load. Three hooks: `ff9.w_worldGetBattleScenePtr` asks `CustomEncounter()` first (the party's cell, wrapped as the
debug menu wraps it, the walked topograph in the set's list, the world -- `main` or the blank world -- and the
condition); the step roll's ratio (the call-site gate and `ProcessEncount`'s accumulator) asks `EncounterRatio()` on
the world map, so a set's `[Rate]` replaces the zone's ladder value on its land; and the battle swirl, when the
world's song table has no song for a fight a set started (a field battle: the swirl would play on under the world's
music), asks `CustomEncounterSong()`: the set's `[Music]`, else the song any world gives that scene, else this world's
commonest battle song. A record's slots: 1 scene fills all four, 2 = a,b,a,b at the even weights, 3 = a,b,c,a under
weight row 2 (about a third each), 4 = as given (`[Pattern]` = a stock record's exact weights). With no file the
engine reads nothing and every path is stock's. One `[Encounters]` line in `Memoria.log` per set read, per walk onto
or off a set's land (with the rate), per fight it starts and per song it picks.

The kit (`world/fights.py`): the land is every cell joined to a clicked one (8 ways, across the x seam) that holds
walkable ground of the folder's own Terrain overrides; `--like AREA` copies that region's record for the land's
ground kind, its fourth slot -- a Friendly Monster while its sidequest is open, swapped by the special rows only for
records IN the table -- given the third's battle; `--scenes` names 1-4 battles (stock, or a `BattleScene` a loaded
folder registers); `--rate rarely|normal|often|very-often` = ratio 4/16/36/64 (half / the usual / half again / twice:
battles come as the root of the ratio). The World tab's **Set the fights** card writes the live folder after a confirm.

The lab (`studies/overworld-editor/c40_lab.py`, on the Waystation's drawn island): rate 0 -> 900 units walked, no
battle; the file taken out -> 900 units, no battle, no s176 line (the safe road); rate 255 -> a battle within a few dozen
units, the set's own scene. ⚠ A battle a folder's BattlePatch names (`Battle: N` / `Music: M`) already HAS a song:
the swirl's lookup answers first and s176 picks none (the lab's run 2 hit exactly that on scene 67).

### Open questions (confirm before building an authoring feature)

- ~~Confirm the 10-byte stride against real bytes~~ → **confirmed** (`world/worldpack.py` parses both discs, span
  off[3]→off[4] = 3552 = 355×10 + 2 pad; round-trip identity holds).
- ~~Whether the kit needs an `.img` codec~~ → **built** (`world/worldpack.py`).
- ~~The exact `m_GetIDArea` mask~~ → **confirmed**: `ff9.m_GetIDArea` returns `(IDALL & 0x3F00) >> 8`.
- The 9 special records are the **Friendly-Monster** creatures (resolved above). Still: when **event-globals
  194 & 198** flip along the sidequest.
- The airship **encount = 22/23** in a Boolean-parsed CSV column — rate? mask?
- ~~**In-game**: confirm the `discmr.img` mod-override path takes~~ → **confirmed in game** (the all-355-records
  test under `world-encounters` above: every overworld battle became the same fight). Still open: an in-game check
  on disc 4, whose own table also backs the `i+254` alternates; until then, edit both discs.
