---
name: laying-out-ff9-fields
description: Spatial layout for FF9 fields -- world axes, cardinals, facing bytes, model scale, spacing, and the offline layout probe. Use this EVERY time you place content in a field.toml (NPC/prop/spawn/arrival/gateway/zone positions, `face` values, cutscene walk/path coordinates) or narrate a direction in FF9 ("the goblin walks north", "the door on the left", "behind the player") -- in dialogue text, commit messages, study notes, or questions to the playtester. Also for "how big is a character / how far apart should NPCs be / will these overlap on screen / which way does W move". The recurring failure this prevents -- content packed too close (two rows jam closer than their two collision reaches -- 112u for two NPCs, 152u for an NPC and the player) and inverted cardinals (FF9's camera sits at NEGATIVE z, the room's FRONT is -z, and yawed cameras rotate the whole screen<->world mapping). Run `tools/field_layout_probe.py` and READ its PNGs before claiming any layout is correct.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Laying Out FF9 Fields

Spatial ground truth for placing and describing content in a field. Two chronic mistakes this
skill exists to kill: **inverted cardinals** (narrating "north" for what is south on screen) and
**over-packed layouts** (actors closer than the engine's own collision allows). Both have the same
cure: don't reason from raw coordinates -- render the layout offline and look at it.

## The world frame (memorize this block)

```
              +z   NORTH  =  the BACK of the room  =  up-screen (at yaw 0)
               ^
    -x WEST <--+--> EAST +x          y = up; the ground plane is X/Z
               v
              -z   SOUTH  =  the FRONT  =  toward the CAMERA  =  down-screen
                             (the camera sits out here: C = (0, +D*sin(pitch), -D*cos(pitch)))
```

- The camera lives at **negative z**, above the floor, looking toward +z. So a room's near/front
  edge has the MOST NEGATIVE z. (In-game proven: ARRTEST, `studies/field-entry/README.md` --
  "FRONT = toward the camera = NEGATIVE z"; the canonical vivi-hut floor spans z -2400..-800 with
  the gateway strip at the front/-z end.)
- **Facing byte** (`[player] face`, `[[npc]] face`, arrival `face`, chest/prop `face`, TurnInstant):
  raw FF9 0-255 compass, written verbatim -- **0 = south (faces the camera), 64 = west, 128 = north
  (faces away), 192 = east**. Direction vector: `(dx, dz) = (-sin(f/256*2pi), -cos(f/256*2pi))`.
- **Computed motion** (`[[prop]] motion`): an orbit's angle 0 is due north of its centre (+z, the far
  side) and angles run clockwise seen from above (N, E, S, W); facing bytes also increase clockwise, so
  the `travel` facing is the orbit angle (as a facing byte) + 192. Recipes → FORMAT.md § Computed motion.
- **Movement**: with the default control TWIST (-1), W/up moves the player toward **+z** (up-screen,
  into the back). The kit auto-derives the TWIST from camera yaw so W tracks "up the screen" at any
  yaw (`build.resolve_control_value`).
- Cutscene `walk = [x, z]` / `path` / `teleport` and every authoring surface take plain world
  `(x, z)` -- the kit hides the engine's one sign quirk (POS3) internally. No authored negations.

## THE CARDINAL LAW

Cardinals are **world-frame** terms (N=+z, S=-z, E=+x, W=-x -- exactly the facing-byte compass).
The screen mapping above holds **only at yaw 0**. Real fields ship yaws up to +/-169 degrees
(GZML -24, TSHP1 -90, TRNO -169), and a fork/borrowed `.bgx` camera can point anywhere. So:

- **Never narrate a screen direction from coordinates.** Run the probe (below) and quote its
  COMPASS table -- it measures the mapping empirically through the exact engine projection, so it
  is right for synthesized, yawed, AND borrowed real cameras.
- When writing prose for the playtester on a yawed camera, give both frames: "walks north
  (up-left on screen)".
- Dialogue/flavor text a PLAYER reads should use screen-relative words ("the door on the right")
  or landmarks -- the player has no compass.

## Scale (world units -- the packing numbers)

| Thing | Value | Consequence |
|---|---|---|
| Player controller radius | **80u** (`cam.COLLISION_RADIUS_W` = `routes.WALL_CLEARANCE_W` = `floorplan.R_WALK`) | The player CENTRE can never get within 80u of a walkmesh edge; extend the mesh 80u past painted floor edges the player should reach. ⚠ Was 48 until measured in-game 2026-07-30 — one literal still lags, see the split note below. |
| Object<->object collision | **each model's own** (`SetObjectLogicalSize` collRad x4): the player **96u** (`cam.OBJECT_COLLISION_W`); Vivi, the moogles, most NPCs and props **56u**; a bigger rig 80u; a chest **160u** -- read off a built script | Two rows jam when closer than their reaches added: two vivis **< 112u**, an NPC and the player **< 152u**, the player and a chest < 256u. `ff9mapkit lint` and the Workspace's Check name every jammed pair (`ff9mapkit/crowding.py`). The old "two characters jam under 192" is the PLAYER's reach twice -- a kit NPC is no longer a player clone. The layout probe, the Behavior/Cutscene drag guides and the build's cutscene walk check use the same per-row reaches. |
| Standing-NPC spacing | **>= 300u** | What real fields use; 192-300u is walkable but reads cramped. Conversation partners: ~250-400u. |
| Human height / width | **530u** to the hat's tip, body ~100u, 230u in a cloak | Measured in walk frames (Freya 510-552, Steiner 498-530: `studies/aerie-campaign/artpass/people.py`). `paint.py` still pads for 560, a screen reading of +-15%. Moogle 440, chest 300, tent 680, ladder 700 (`paint.HEIGHT_BY_NAME`). Doors, rails, seats and roofs built round a person: `building-ff9-zone-rooms`. |
| Canonical room | **~2400-2800 x 1600-2200u** | Scaffold camera: pitch 48, distance 4500, fov 42.2, canvas 384x448. A room is ~25 character-widths across -- 5 NPCs is roomy, not crowded. |
| Gateway edge strips | **~170-600u deep** | Wide enough the player can't skirt them; never under the spawn/arrival point. |
| Facing-arrow sanity | face 0 looks at the viewer | An NPC "greeting the player entering from the front door" faces 0 (south), not 128. |

On-screen size is `H / |z_cam|` -- a back-of-room NPC renders visibly smaller and two actors spaced
fine in world can still stack on screen (depth foreshortening). The probe warns on exactly this.

> ⚠ **THE 48/80 SPLIT — now HALF closed. The walk radius is 80 everywhere; ONE literal still says 48.**
> The controller radius was measured in-game on 2026-07-30 (calibration field 30510: the clamped
> stop read exactly 80u off the wall) and `cam.COLLISION_RADIUS_W` was corrected **48 → 80**.
> `scene/routes.WALL_CLEARANCE_W` has since been reconciled to **80** on owner sign-off — it was
> never independently derived, just a stale copy of the mis-measured value, and it erred OPTIMISTIC
> (a 130u corridor measures 1820 standable cells at 48 and **zero** at 80, so every route sweep
> certified patrols the engine cannot walk). **So the route numbers below are 80, and
> `content/pathfind.py` no longer disagrees with itself** — its two entry points both resolve to 80.
> **Still 48, deliberately: `imagefield.COLLISION_OUTSET`** — so a traced/painted field's walkmesh
> still stops 32u short of its painted edge ("the back edge is a bit short"). Offline it looks
> equally wrong and flipping it breaks no test, but it moves the shipped geometry of every traced
> field, so it is held for a traced-field **playtest**, not a green suite.
>
> ★ **AND THE LAW THAT FLIP TAUGHT: a RESOLUTION is never a RADIUS.** `sweep_pursuit`/`sweep_wander`
> used to take their sampling `grain` from `WALL_CLEARANCE_W`, so raising the radius made them
> COARSER — at 80 they went blind to a 40u notch and reported **0 blocked of 1358 pairs**, a false
> clean. The sweep grain is now its own `routes.SWEEP_GRAIN_W = 40u`, decoupled from every radius
> (same 40u as `sweep_polyline`'s step and `pathfind._MESH_STEP_W`). **So: clearances are 80, the
> sampling grain is 40.** A gap narrower than 40u is still missed by design — every sweep's rate is
> a FLOOR on the real one, never a ceiling.

## THE INVISIBLE-DOOR LESSON (zones the player cannot see)

A zone has no pixels. On borrowed/pre-rendered art nothing marks it, so a layout can pass every
spacing warning and still be unplayable in-game -- **the probe measures geometry, not comprehension**
(the Lantern Hall berth row, 2026-07-26: zero warnings, playtest verdict "I can't tell what I'm
supposed to do... randomly trigger warps"). Laws:

- **Walk-on zones (gateways, auto-pop events) must never occupy the casual walk lane.** Keep them at
  room edges/dead-ends the player enters deliberately, anchored to a feature the ART actually shows
  (a painted door, stair, archway). If the art shows nothing at that spot, do not put a walk-on
  trigger there.
- **The spawn must be clear of every zone's full x/z BAND, not merely outside the quads** -- a spawn
  at the same depth as a zone row is one sideways step from firing it.
- **N invisible destination doors in one room is the wrong shape.** Stock's idiom for
  multi-destination travel is a DIALOG (the Blue Narciss "Where to?"); the kit's `[[ferry]]` lane
  productizes it (choice window -> worldmap exit per arm, decline arm mandatory + last).
- **After ANY zone reshape, re-derive every actor-vs-zone relation from the new quads.** The same
  NPC coordinates were safe under one layout and inside a door under the next -- twice in one arc
  (the Purser, R2 passes B and R2c).

## The probe -- run it, then LOOK

```
py tools/field_layout_probe.py <field.toml> [--out DIR] [--camera N]
```

Outputs (default `tools/scroll_out/layout_probe/<name>/`) -- **Read all three**:

- **`topdown.png`** -- world X/Z from above (+z UP, matching yaw-0 screen): walkmesh floors EACH IN
  ITS OWN TINT with cross-floor SEAM edges in green (a raised terrace reads at a glance), zone
  quads, a true-scale 80u controller ring and each row's own collision-reach ring, facing arrows, the camera's position (the FRONT is the
  edge nearest it), and a compass rose whose green arrow shows which world way is UP-SCREEN.
- **`camview.png`** -- the painted-canvas view through the exact `cam.to_canvas` projection:
  walkmesh outline, zones, each marker with its projected height pole = how big the model actually
  renders at that depth.
- **`report.txt`** -- the COMPASS table (quote it when narrating), every item world->canvas with its
  facing named, and WARNINGS: colliding pairs (closer than their two reaches -- the pairs Check reports), tight pairs (<300u), wall-huggers (<80u from
  an edge), off-mesh, off-canvas, content inside trigger zones, world-spaced-but-screen-overlapping
  pairs.

Workflow: author/edit the field.toml -> **probe** -> fix warnings + check the picture matches your
intent -> `ff9mapkit lint` -> deploy -> `tools/game_snap.ps1` / playtest. The probe is offline and
instant; there is no excuse to deploy a layout you haven't looked at.

## Routes -- scripted WALKS are segments, not points (probe them too)

A `[[marker]]` may carry **`path = [[x,z], ...]`** (+ `closed = true` for a patrol ring): the
polyline a scripted walker (patrol, march, flee line, cutscene walk) will actually travel. Markers
stay build-inert; the probe DRAWS each route on both PNGs and **walkability-SWEEPS every leg**
(~40u samples), warning with world coordinates on any off-mesh span (drawn in red) and on legs
that pass under 80u from a walkmesh edge. Declare a route for EVERY scripted multi-point walk --
the BTRAID bench shipped a patrol ring whose two off-mesh legs stalled guards in-game, invisible
to point checks; the sweep finds that class offline in seconds.

Movement facts the sweep encodes (engine: walkers move STRAIGHT at their target and slide on
contact -- there is NO pathfinding):
- **Convex obstacles are survivable; concave ones are not.** A walker clipping a round monument
  slides around it (ugly but progresses); one entering a bay, notch, or spur WEDGES and stalls.
  Off-mesh spans = must-fix; sub-80u grazes along a long PARALLEL wall = usually a tolerable
  slide -- judge with the picture.
- **Snap walk targets to points with real wall clearance (~100u+), not merely on-mesh.** A bare
  point-in-triangle test happily accepts a 1u edge sliver; a unit sent there is shoved off it
  and oscillates. When generating layouts programmatically, filter candidate points by
  distance-to-boundary-edge before nearest-snapping.
- Long walks across an irregular field usually need WAYPOINTS at the concavity mouths (necks,
  gates); pick them from the probe's picture, then sweep the multi-leg route until clean.
- **THE FLOOR LAW (multi-floor meshes).** A walker lives on ONE floor and changes floors only at a
  SEAM edge (green on the topdown); anywhere else two floors meet in top-down view -- a terrace
  base, a balcony lip -- is a WALL a flattened point test cannot see (the HANGOUT lesson: three
  playtests of "glitchy waypoints" every offline gate called clean). The report names each item's
  floor(s); the sweeps error on any leg crossing floors away from a seam ("NO SEAM"), and the
  wander sweep models the roll landing ANYWHERE in its box -- off-mesh or off-floor box area jams
  the walker. Keep a walker's posts, routes, and wander box on floors its own floor seams into.

Scrolling fields ([camera.scroll] enabled): the probe auto-skips OFF-CANVAS warnings there --
the viewport pans, so content beyond one static screen is normal, not a bug.

Warning semantics: **spawn/arrival off-mesh = a real bug** (player strands). **An NPC off-mesh does
not stay there either** (in-game, HM_INN): the engine snaps every actor whose pathing is on onto the
walkmesh each frame and resets one with no triangle under it (`UpdateActiveTri` -> `ResetPos`);
`CreateObject` turns pathing on. Two counter NPCs 105-140u off the floor were both drawn at one spot
on the open floor. To keep the player out (behind a counter), stand the NPC on a small walkmesh patch
of its own with no edge to the floor -- the player can never reach it, and it stays put.

## Caveats

- A **campaign field with NAMED flags** (`set_flags = [{flag = "ember_taken"...}]`) won't load
  standalone (flags resolve at journey level) -- probe it before wiring named flags, or use numeric
  indices while iterating layout.
- A **borrowed camera** needs its `.bgx` beside the toml or in the extract cache; fresh worktrees
  have no cache (same reason ~451 byte tests skip there). Extract or copy it first.
- Multi-camera fields: probe each `--camera N`; every camera has its OWN compass and its own
  control direction.
- The probe reads geometry only -- it can't see art occlusion (a marker may be behind a painted
  pillar) or `.eb`-scripted motion. For cutscene WALKS, probe the endpoint coordinates too (add a
  temporary `[[marker]]`), and remember `Walk(x, z)` blocks until arrival.

## Cross-links

- `building-ff9-zone-rooms`: doors, rails, seats, stairs and roofs sized round a person, when a room is made from scratch.
Camera/walkmesh construction math -> the `authoring-ff9-scenes` skill + memory
`[[project-ff9-camera-math]]`. Event logic / TurnInstant / walk opcodes -> `authoring-ff9-field-scripts`.
Off-mesh + reachability build warnings -> `ff9mapkit lint` (the probe complements, not replaces, it).
