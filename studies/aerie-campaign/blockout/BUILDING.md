# Building one Highgale Heights room (the blockout)

For an agent given one room to block out. Done means: the room's plan, Blender scene and logic file written,
the pipeline run clean, the room deployed to its id, walked in the game with every check passing, and the
work committed on the current branch. Paths below are from the repo root unless they say otherwise.

The blockout is massing, not finish: the right floor at the right heights on the field's exact camera, the room's
shapes and light, and the few details that make it this room. A brief (Fable) and an art pass come later and
work from your render; what they need from you is a floor that is right and a layout that tells the room's story.

## Read first

- `studies/aerie-campaign/README.md`: *The rooms*, *Doors*, your room's entry in *Room by room*, *Cast*,
  *Flags* and *The blockout*. Skim *The story* for what happens there.
- `studies/aerie-campaign/blockout/rooms.py`: your room's row (id, name, title, camera preset, exits). It is
  fixed: the ids are registered and the cameras are the owner's picks (two of them, M1 high and G4 low, chosen
  on purpose). `rooms.incoming(key)` lists the entrances doors write into your room.
- The two worked examples, plan and scene and logic file each:
  - `blockout/plans/lift.py`, `blockout/scenes/lift.py`, `HG_LIFT/hg_lift.field.toml`: flat, the high camera,
    a drop into the Mist, a jetty over it (its own ground builder, written before `Stage.ground(deck=)` existed).
  - `blockout/plans/flagstair.py`, `blockout/scenes/flagstair.py`, `HG_FLAGSTAIR/hg_flagstair.field.toml`: three
    levels joined by two flights; `Stage.ground` on a plan with heights; wall faces and steps.
- The library (Black Lantern Village's, shared; do not edit it):
  `studies/village-cave-campaign/blockout/planlib.py` (the module docstring's FLOOR HEIGHT; `Plan`'s methods) and
  `bl_block.py` (builders: `box`, `cylinder`, `cone`, `tube`, `lathe`, `blob`, `rock`, `pine`, `tree`, `bridge`,
  `post_row`, `rail_fence`, `barrel`, `water`; `Stage`: `ground(height, colour, deck=)`, `on_ground`, `floor_at`,
  `scatter`, `mb(mat, piece, camera=, shadow=)`, `point`, `sun`, `render`).
- An interior: Black Lantern's `blockout/plans/inn.py` and `scenes/inn.py` (walls the light sees and the camera
  does not: `S.mb(..., camera=False)`; a save moogle). A cave: its `scenes/mouth.py` and `scenes/depths.py`.
- The skill `laying-out-ff9-fields` before you place anything: spacing, facing bytes, which way is which.

## Steps

**1. The plan** (`blockout/plans/<key>.py`). Start it the way lift.py does (`hm.use_our_rooms()` before
`import planlib`). First map your camera's canvas to the ground, so the floor lands where you mean it:

```
py - <<'EOF'
import sys; sys.argv = ["x"]
sys.path.insert(0, "studies/aerie-campaign/blockout")
import hm; RM = hm.use_our_rooms()
sys.path.insert(0, str(RM.CAMPAIGN.parents[1] / "ff9mapkit"))
from ff9mapkit.scene import cam as C
cm = RM.Room("<key>").kit_camera()
for row in (60, 120, 180, 224, 300, 380, 447):
    print(row, C.canvas_row_z(cm, row)[0])        # which depth z of ground at height 0 is on that canvas row
print(C.to_canvas((x, h, z), cm))                   # a point at height h (up) -> (column, row) on the canvas
EOF
```

Then `py studies/aerie-campaign/blockout/plans/<key>.py` until it prints no WARNING.
- Every exit rooms.py gives your room gets a door zone of that name; every entrance `rooms.incoming` lists gets
  an arrival; entrance 0 is the default spawn (debug warps land there).
- Doors agree with their neighbours. If a neighbour is built, read its plan: you arrive in your room near the edge
  that leads back to it. A door on the room's side leads the way the neighbour lies on the map in *Doors*.
- The floor stays on the canvas (wire warns when it leaves); ext_wide rooms are 768 wide and scroll.
- People: NPCs at least 120 from the floor's edge and 250 apart, at least 200 from an arrival; an arrival at least
  120 from any door zone. Plan.check enforces most of this.
- Heights: `P.terrace` for each level, `P.wall_line` where two meet, `P.stair` for each flight (a gradient of about
  0.6 or less: 330 of rise wants 550 of run). Raised walkways over a drop: a terrace or stair at height, with the
  scene's `S.ground(deck=...)` leaving the drop under it.
- Front pieces (`P.piece(10+, name, foot)`): anything a walker can pass behind (a post, a pillar, an arch, a tree,
  a bell frame), with the ground spot that gives its depth.

**2. The logic file** (`studies/aerie-campaign/HG_<NAME>/hg_<name>.field.toml`), LOGIC ONLY, headed like the
examples' (what the room is, that placement lives in the scene.toml). `[field]` id, name, `area = 11`, title,
location. `[[npc]]` rows by the plan's names: a preset (`burmecian_soldier`, `burmecian_woman`, `burmecian_child`,
`alexandria_soldier`, `pluto_knight`, `old_man`, `moogle` ...; lint names the rest) and a line or two in the
character's voice (the *Cast*). `[[event]]` look-at messages for the room's details. No cutscenes, story flags,
battles or gating: the logic pass adds those. Your flag block is 10400 + 8 x (your room's position in rooms.py,
counting from 0): name it in the header, unused. A save moogle (Mobell in M2, Mothie in G2) is a `[[savepoint]]`
as Black Lantern's `HM_INN/hm_inn.field.toml` does it. Add a `[[field]]` block for the room to
`studies/aerie-campaign/campaign.toml`, in rooms.py order.

**3. The scene** (`blockout/scenes/<key>.py`). The shapes, the heights, the light and the three to five details
that make the room (its *Room by room* entry). Keep the campaign one place: the examples' stone and rock palette,
the Mist below every drop, the same sun (`direction=(0.55, 0.30, -0.78), energy=7.0, colour=(1.0, 0.92, 0.82),
sky="#b7c3cb", sky_strength=0.7`) outdoors; interiors their own lamps and window light. The Mist stays far
below the floor (the Lift Landing's 4000 down, soft puffs on its surface): lumps of it near floor height read as snow
(the Cloister's west side does). `S.ground(deck=fn)` is new:
the first room to use it checks that its render shows the drop running on under the deck. `S.ground` holds the
ground at the floor's height under the walk (its `margin`): a floor of planks laid at that height (an interior's deck)
z-fights it, faceted and then black (the Captain's Quarters' first renders). Pass `margin=0` and let the planks be the
floor, as `scenes/cabin.py` does.

**4. Run it**: `py studies/aerie-campaign/blockout/run.py --room <key>` (wire, cams, render, finish, rewire, build,
lint, probe; `--only a,b` for some). The render takes about a minute. Read `studies/aerie-campaign/out/<key>/overlay.png`:
the walkmesh outline must sit on the rendered floor at every level, doors at openings, people on open floor. Fix and
re-run; at most three render rounds, then go on with what you have and say what is weak. A tall front piece on a
terrace's lip hides a strip of the terraces behind it: check that no person, arrival or walk spot lands under a front
piece's painted pixels (the Cloister moved its bell frame and a Trainee for this).

**5. Deploy**: confirm the id is free (`grep -oE "FieldScene [0-9]+"` over each `FF9CustomMap*/DictionaryPatch.txt` in
the game folder), then `py tools/deploy_field.py studies/aerie-campaign/HG_<NAME>/hg_<name>.field.toml --id <id> --name HG_<NAME>`.

**6. Walk it**: add the room to `SPOTS` in `blockout/walk_room.py` (three to six spots covering every level and
area, and each look-at event with where to stand and which way to face), then from the repo root
`HG_ROOM=<key> py tools/play.py studies/aerie-campaign/blockout/walk_room.py`. The game is shared: if it refuses
because one is running, wait a minute and try again; never start a second. Every check must pass (arrivals, spots,
the engine's player height against the plan's, events, doors). A press must answer with THAT event's own message, so
keep look-at zones well clear of people (the Bell Loft's telescope was first answered by Ondine, 215 away). Every
door whose far room is already deployed is walked too: the game must land you on that room's arrival for the door's
entrance, at its floor height -- so your doors and arrivals must agree with your built neighbours'. Doors to rooms not
yet deployed are skipped and named. Look at the frames in `.harness-runs/<run>/shots/`: feet
on the painted floor, nobody standing in a wall.

**7. Record and commit.** Add your room's row to the table in README *The blockout* and bump the count. Commit on
the current branch, adding only your room's files and the shared ones you touched (`campaign.toml`,
`walk_room.py`, `README.md`), with a message like the earlier blockout commits (`git log --oneline -5`) ending in
the co-author line they carry.

## Rules

- Never walk the game through a door to a room that is not deployed: an unregistered id black-screens. walk_room
  never takes a door.
- Do not change rooms.py, another room's files, the Black Lantern folder (planlib, bl_block, wire are shared), or
  any kit code. If the room needs a library change, stop and say what and why in your report.
- Do not merge to master, push, or open anything outward-facing.
- Report at the end: what you built, the check results, the frames worth looking at, what is weak or unresolved,
  and anything you changed outside your room.
