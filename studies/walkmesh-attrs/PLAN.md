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
  EnableMove and 127 with every DisableMove (13,387 / 12,523 calls in 815 of 817 scripts). The kit's docs said 255 on
  load (WalkMesh.cs:1690 is the legacy path's PRIVATE mask) -- corrected.
- Footstep sounds are `RunModelCode` 16 (sound) / 17 (STEP2 sound) / 18 (random pitch) / 19 (delete) per
  (actor, clip, frame) (fldchar.cs:122-150). The table is wiped on every field load, battle return included
  (FF9StateFieldMap.ff9ResetStateFieldMap); stock's Main_Reinit re-runs the player's footstep function. The kit
  template registers 912 for BOTH codes (Zidane walk clip 25 @4/@13, run clip 38 @0/@8).
- The kit called RunModelCode rows "animation-pack loads". The dispatch has no load: 0 = animation rate, 4 = body slice,
  8-11 = mirror, 16-19 = footsteps. Comments corrected; behaviour unchanged (the splice is what gives a fork its
  donor's footstep pair).

## The stock census (`stock_tri_census.py`, 674 .bgi / 90,499 tris)

0x2001 73,381 · 0x1001 12,704 (STEP2 on 325 fields) · 0x0001 2,914 · 0xA001 922 · 0x9001 261 (CPC on 139 fields) ·
0x0101 135 · 0x8001 42 · 0xD001 24 (NPC only here, fields 158/1219/1811/3003) · low byte 0x02/0x03 on 2 fields (the
walkmesh-animation frames of 404 and 2930). **98.6% of floors are uniform** -- stock authored these per floor, as
Memoria's FieldCreator does. CPC strips: 89% touch a boundary edge; 69% cap a dead end. Joined to the scripts: 371 fields pair STEP2 triangles
with a different code-17 sound (912/907, 912/914, 914/923 are common); 55 have STEP2 triangles but the same sound twice.

## Shipped (offline-proven; in-game pending)

- **The carry** (`build._carry_tri_attributes`, in `resolve_walkmesh`'s obj branch): per rebuilt triangle, the attribute
  of its named donor floor when uniform and corroborated; else the same face (vertex-index set, overlap-guarded); else
  the donor triangles under its centroid when they agree. Low byte always 0x01. **Gate** (`carry_gate.py`): 674/674
  stock fields exact unedited, vertices renumbered, nudged, and with the floor names stripped; 24/674 with the carry off.
- **Authoring**: `usemtl ff9_tri_<hex4>` OBJ tags (bgi.py, vendored to Blender) and top-level `[[surface]]` rows
  (floor and/or zone; `footstep`, `blocks`); `[player] footstep` / `footstep_alt`.
- **After a battle**: the handler re-registers the player's footsteps (a player tag-11 copy of the Init rows) and sets
  the mask 127 / 255-with-the-grant, as stock does.
- **Lints**: spawn / arrival / gateway zone / NPC shut out by a strip; an inaudible alternate footstep on a novel field.
  Kit NPC routing walls off NPC-closed triangles (`pathfind.npc_view`, identity on a mesh without one).

## In-game ladder (one change per test)

- **Rung 0 -- the bench (30913).** A novel field with a `[[surface]] blocks = "player"` strip beside an identical open
  lane, a `footstep = "alt"` band and `footstep_alt = 907`. Harness: the player held into the strip never enters it
  (the open lane carries him past); the rover NPC crosses it. Owner: the band sounds different.
- **Rung 0b -- after a battle.** On the bench: `start_battle` + flee, then walk. `steps_fired_player` rises again
  (it stayed 0 before the fix, if the source read is right -- calibrate on the old build first) and the strip still
  holds.
- **Rung 1 -- the carry.** `import --editable` Dali 350 at 30914 with `[walkmesh] obj`: the player stalls at the stock
  door strip exactly as on stock 350 (the PAIRED-WALK LAW); the owner hears Dali's 912/907 surfaces.

## Not done

- Blender authoring (a face attribute + panel; export writes the tags) and a Workspace form for `[[surface]]`.
- A donor's walkmesh ANIMATION (fields 404, 2930) and the per-triangle slope normals are still lost by an obj rebuild.
- `[player] model` re-skins keep footstep records keyed to Zidane's clips (likely silent; unverified).
- 320 of 674 stock .bgi do not round-trip byte-exact through `BgiWalkmesh.to_bytes` (a 2-byte pad after the vertex
  section); the verbatim `bgi` path ships bytes unchanged, so nothing ships wrong today.
- No harness key says which footstep SLOT played (`steps_fired` counts frame matches only); proving STEP2 by
  instrument needs a witness patch (DLL, owner-gated).
