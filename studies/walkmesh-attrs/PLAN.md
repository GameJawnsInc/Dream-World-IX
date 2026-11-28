# Walkmesh triangle attributes -- footstep surfaces and door strips

Board item #3 of [`../untapped-features/BOARD.md`](../untapped-features/BOARD.md). Each walkmesh triangle's u16 triFlags
has a high ATTRIBUTE byte the engine reads; `bgi.build` stamped `0x0001` on every triangle, so a reshaped fork lost
every footstep surface and door strip its donor had, and a novel field could not author one.

## What the engine does (Memoria source, read; cites are Assembly-CSharp)

| bit (u16) | name | reader | effect |
|---|---|---|---|
| 0x0001 | active | WalkMesh.cs:1151 | clear = closed to every actor (EnablePath / EnablePathTriangle toggle it) |
| 0x1000 | STEP2 | FF9Snd.cs:1356-1360 | a footfall plays the actor's `sndEffectID[1]`, not `[0]` -- unmasked |
| 0x2000 | STEP1 | **none** | stock's common 0x2001 behaves as 0x0001 |
| 0x4000 | NPC | WalkMesh.cs:1155-1170 | closed to every actor but the controlled one |
| 0x8000 | CPC | WalkMesh.cs:1160-1165 | closed to the controlled actor (scripted walks included; pathing-off actors skip the mesh) |
| 0x0080 | visited | runtime scratch | never author it |

- The CPC/NPC bits are ANDed with `BGI_DEF.attributeMask`, which only `SetTriangleFlagMask` (0x27) writes. It is **0 at
  every field load** (FieldMap.cs:432 builds a fresh BGI_DEF) and on the return from a battle. Stock sets 255 with every
  EnableMove and 127 with every DisableMove (12,523 calls of 255 and 13,387 of 127, in 815 of 817 scripts). The kit's docs said 255 on
  load (WalkMesh.cs:1690 is the legacy path's PRIVATE mask) -- corrected.
- Footstep sounds are `RunModelCode` 16 (sound) / 17 (STEP2 sound) / 18 (random pitch) / 19 (delete) per
  (actor, clip, frame) (fldchar.cs:122-150). The table is wiped on every field load, battle return included
  (FF9StateFieldMap.ff9ResetStateFieldMap); stock's Main_Reinit re-runs the player's footstep function. The kit
  template registers 912 for BOTH codes (Zidane walk clip 25 @4/@13, run clip 38 @0/@8).
- The kit called RunModelCode rows "animation-pack loads". The dispatch has no load: 0 = semi-transparency blend (the PSX/Actor_Abr_<n> shader), 4 = body slice,
  8-11 = mirror, 16-19 = footsteps. Comments corrected; behaviour unchanged (the splice is what gives a fork its
  donor's footstep pair).

## The stock census (`stock_tri_census.py`, 674 .bgi / 90,499 tris)

0x2001 73,381 · 0x1001 12,704 (STEP2 on 325 walkmeshes / 426 field ids) · 0x0001 2,914 · 0xA001 922 · 0x9001 261 (CPC on 139 walkmeshes / 194 field ids) ·
0x0101 135 · 0x8001 42 · 0xD001 24 (NPC only here, fields 158/1219/1811/3003) · low byte 0x02/0x03 on 2 fields (the
walkmesh-animation frames of 404 and 2930). **98.6% of floors are uniform** -- stock authored these per floor, as
Memoria's FieldCreator does. CPC strips: 89% touch a boundary edge; 69% cap a dead end. Joined to the scripts: 371 fields pair STEP2 triangles
with a different code-17 sound (912/907, 912/914, 914/923 are common); 55 have STEP2 triangles but the same sound twice.

## Shipped (offline-proven; in-game pending)

- **The carry** (`build._carry_tri_attributes`, in `resolve_walkmesh`'s obj branch). An explicit `o floor_<N>` name
  decides first: a face under a UNIFORM donor floor's name takes its attribute wherever it moved; on a mixed floor the
  same-index face if it overlaps at its level or moved rigidly, else that floor's donor triangles under it. Unnamed:
  the same face (level-aware overlap) else the donor triangles under it. Low byte always 0x01. **Gate**
  (`carry_gate.py`, every stock walkmesh): unedited, vertices renumbered, nudged, floor names stripped, an attribute
  floor moved 250u, floor 0 deleted with renumbering -- 0 triangles WRONG in every variant, every field exact; 24/674
  exact with the carry off. Two review rounds found the moved-strip, deleted-strip and stacked-twin cases the first
  version got wrong; the gate now carries all three.
- **The donor's footstep pair**: `eventscan.scan_player_footsteps` (the donor's first Zidane-form player entry, every
  function -- stock often registers them in a footstep function, field 50's Zidane_11) and the import writes it as
  `[player] footstep` / `footstep_alt` when it is not the template's 912 / 912 (Dali 350: 912 / 907). Without it the
  carried alternate floor of a default `--editable` fork was inaudible.
- **Authoring**: `usemtl ff9_tri_<hex4>` OBJ tags (bgi.py, vendored to Blender) and top-level `[[surface]]` rows
  (floor and/or zone; `footstep`, `blocks`); `[player] footstep` / `footstep_alt`.
- **After a battle**: the handler re-registers the player's footsteps (a player tag-11 copy of the Init rows) and sets
  the mask 127 / 255-with-the-grant, as stock does.
- **Lints**: spawn / arrival / gateway zone (exact polygon-vs-triangle) / NPC shut out by a strip, on BG-borrow forks
  too; an inaudible alternate footstep, judged on the pair the build ships; `[player] footstep*` ignored on a verbatim
  fork. Kit NPC routing and the cutscene stall check wall off NPC-closed triangles (`pathfind.npc_view`, the identity on
  a mesh without one, with its own `floors_at` / `seam_edges_xz` so multi-floor routes still cross seams); the
  player's own cutscene walks keep the raw mesh.

## In-game ladder (one change per test)

**RUNG 0 PROVEN IN-GAME BY THE HARNESS (2026-11-27, `rung0_strip.py`, 14/14 on run 2;
`.harness-runs/20261127-232659-tri-rung0-r2`):** a `[[surface]] blocks = "player"` strip stopped the player at z -980,
one collision radius short of it, and he never stood on a strip triangle; the identical open band in the control lane
let the same push through to z 177; the rover NPC marched across the strip (UTRI read strip triangles). After a battle
the fixed handler's strip still held (B1), while the CALIBRATION copy with the pre-fix handler let the player walk
straight through it after the same battle (C1: z 177) -- so a battle return DOES reset the triangle mask to 0 (the
source read, now measured) and the handler's 127/255 is what keeps strips working. Run 1 lost its calibration to a Game
Over (a second fight on a spent party) and reported 12/12 because C1 was skipped silently; the scenario now soft-resets
to a fresh party and records a C1 that could not run as a failure.


- **Rung 0 -- the bench (30913; calibration copy 30914, `calib_deploy.py`).** A novel field with a `[[surface]] blocks = "player"` strip beside an identical open
  lane, a `footstep = "alt"` band and `footstep_alt = 907`. Harness: the player held into the strip never enters it
  (the open lane carries him past); the rover NPC crosses it. Owner: the band sounds different.
- **Rung 0b -- after a battle.** On the bench: `start_battle` + flee, then walk. `steps_fired_player` rises again
  (it stayed 0 before the fix, if the source read is right -- calibrate on the old build first) and the strip still
  holds.
- **Rung 1 -- the carry.** `import --editable` Dali 350 (at a free scratch id) with `[walkmesh] obj`: the player stalls
  at the stock door strip exactly as on stock 350 (the PAIRED-WALK LAW); the owner hears Dali's 912/907 surfaces (the
  import writes the pair).

## Not done

- A Workspace form for `[[surface]]`. (Blender authoring is DONE, add-on 0.9.31, offline: the Surfaces panel marks an INT
  face attribute `ff9_tri_flags`, 0 = unset; Import fills it from the donor; Export writes `usemtl` runs.
  `blender_surfaces.py` runs the whole loop headless on Dali 350 -- import, mark in Object and Edit Mode, export,
  `ff9mapkit build` -- and the built .bgi has exactly the 15 marked triangles changed, an unmarked round trip is
  byte-identical to the carry, and a `[walkmesh] bgi` toml warns and ships untouched. In-game check pending.)
- A donor's walkmesh ANIMATION (fields 404, 2930) and the per-triangle slope normals are still lost by an obj rebuild.
- `[player] model` re-skins keep footstep records keyed to Zidane's clips (likely silent; unverified).
- 320 of 674 stock .bgi do not round-trip byte-exact through `BgiWalkmesh.to_bytes` (a 2-byte pad after the vertex
  section); the verbatim `bgi` path ships bytes unchanged, so nothing ships wrong today.
- No harness key says which footstep SLOT played (`steps_fired` counts frame matches only); proving STEP2 by
  instrument needs a witness patch (DLL, owner-gated).
