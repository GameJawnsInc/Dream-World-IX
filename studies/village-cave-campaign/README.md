# Hollowmere: a village, a road, a forest and a cave

> **The village's name in the game is Black Lantern Village** (the owner's choice; every player-facing string, place name and the
> campaign name use it). "Hollowmere" stays as this study's working name in code, comments and these notes, and the
> `HM_` prefix on the deploy names is unchanged.

A small campaign laid out end to end and **blocked out**: eleven new rooms, each a simple Blender
massing model rendered on the room's exact field camera, so that every room is walkable, wired and
compiling now, and an art pass can replace each picture later without touching the layout.

It follows the render route of [`../field-painting/vivi-house/`](../field-painting/vivi-house/README.md)
(Vivi's house, fields 31520 and 31521): build the room in Blender on the kit camera, render, cut the
layers, and cut the walkmesh from the same ground plan the picture was rendered from. What this study
adds is the layer underneath that route: a shared ground-plan library, a blockout library, a room
registry that owns every door, and one pipeline that runs a room from plan to compiled field.

**Status: blocked out, all eleven rooms in art.** Hollowmere Square (31600), Pond Lane (31601), the North Gate (31602), the Lantern Inn (31603), the Elder's House (31604), the Old Road (31605), Glowworm Hall (31608), Thornwood Trail (31606), Cliff Hollow (31607), the Root Stair (31609) and the Root Chamber (31610) have had their art pass (see *The art pass*). Every room builds and lints offline, the whole campaign builds with `build-all` and passes `lint-campaign`, and each door's compiled warp writes the entrance the registry names. **Deployed to 31600-31610 and walked
in the real game by the test harness** (see *In the game*); the owner has not played it yet.
See *What is left*.

## The campaign

**Story.** Hollowmere is a hidden village of mage-folk in a forest hollow. Its lanterns were all lit by
one lamp-stone kept in a shrine in the square. Three nights ago, roots came up out of the ground in the
dark and dragged the stone away north. The Elder asks you to bring it back. The road north leaves by the
village gate, crosses a meadow into the Thornwood, and ends at a cliff where the roots go down into
Bellroot Cave. At the bottom, in a chamber of roots, the Root Warden holds the stone. You beat it, carry
the stone home, and the village is lit again.

**The path of play**

1. **Hollowmere Square** (New Game starts here). The empty shrine, villagers who tell you what happened.
   The inn is on the square; the Elder lives down Pond Lane to the west.
2. **Pond Lane** and **the Elder's House**. The Elder gives the quest (flag `elder_quest`).
3. **The Lantern Inn** (optional): an item shop and a save point.
4. **The North Gate**. Until the Elder has spoken, the gatekeeper stands in the arch and his body shuts
   the way; afterwards he stands aside.
5. **The Old Road**: a meadow, the first (weakest) battles.
6. **Thornwood Trail**: a wide forest screen, a creek and its log bridge, a chest, forest battles.
7. **Cliff Hollow**: the cave mouth; the last save point before the boss; a hunter's warning.
8. **Glowworm Hall** and **the Root Stair**: the cave's two screens, cave battles, a chest each.
9. **the Root Chamber**: the boss. Beat it (`boss_down`), take the stone (`stone_taken`).
10. Walk home. **The Elder** takes the stone (`stone_returned`) and rewards you.
11. **Hollowmere Square** again. The story ends when you step up to the shrine: one line, and home to
    [the hub](../story-hub/README.md), which marks it *(finished)*.

![rooms and doors](out/map.png) *(out/ is not committed: regenerate with `blockout/sheet.py`)*

**Rooms**

| id | name | room | kind | camera |
|---|---|---|---|---|
| 31600 | HM_SQUARE | Hollowmere Square | exterior | wide, scrolling (768 x 448) |
| 31601 | HM_LANE | Pond Lane | exterior | one screen |
| 31602 | HM_GATE | the North Gate | exterior | one screen |
| 31603 | HM_INN | the Lantern Inn | interior, cut-away | one screen, nearer |
| 31604 | HM_ELDER | the Elder's House | interior, cut-away | one screen, nearer |
| 31605 | HM_ROAD | the Old Road | exterior | one screen |
| 31606 | HM_TRAIL | Thornwood Trail | exterior | wide, scrolling |
| 31607 | HM_MOUTH | Cliff Hollow | exterior | one screen |
| 31608 | HM_HALL | Glowworm Hall | cave | one screen, steeper (pitch 36) |
| 31609 | HM_DEPTHS | the Root Stair | cave | one screen, steeper |
| 31610 | HM_LAIR | the Root Chamber | cave | one screen, steeper |

**How the screens join.** Leaving one screen by an edge lands you on the matching edge of the next,
facing the way you were going: north out of the gate is the bottom of the Old Road, facing north; back
down the road is the inside of the gate, facing south. Interiors are entered by a door at the back of a
street and left by the doorstep at the front of the room. The registry (`blockout/rooms.py`) owns every
pairing, and `wire.py` writes both ends of each door from it, so a door and the arrival spot it lands on
cannot disagree.

**Story flags.** Four, shared by every room, above the rooms' own blocks:

| flag | index | set by | read by |
|---|---|---|---|
| `elder_quest` | 8800 | the Elder (HM_ELDER) | the gatekeeper and the gate's road door (HM_GATE) |
| `boss_down` | 8801 | the boss battle (HM_LAIR) | the boss (hidden once beaten), the stone on its throne |
| `stone_taken` | 8802 | taking the stone (HM_LAIR); cleared by the Elder's thanks | the Elder's hand-over (it means "carrying the stone") |
| `stone_returned` | 8803 | the Elder's thanks (HM_ELDER) | the ending at the shrine, lines that change once the village is lit |

The boss's [behavior] block also publishes two flags of its own from the behavior band (`wake` 14867, `beaten` 14868). Each room owns an 8-bit block for its chests and one-time scenes, in member order from 8712 (square
8712-8719 ... lair 8792-8799). This is the campaign lane the live opening campaign also uses, so the two
must never share a playthrough. Highgale Heights may: [the hub](../story-hub/README.md) keeps both stories in one save.

**Battles.** Stock scenes, chosen to climb gently: the Old Road scene 67 (Evil Forest's weakest,
Goblin/Fang, freq 32), the Thornwood scene 305 (Goblin/Fang, freq 48), the cave scene 22 (Ice Cavern:
Flan, Cave Imp, freq 64). **The boss has a battle and an arena of its own:** scene 31611 HM_WARDEN, a
fork of stock scene 326 (Gizamaluke: the enemy, its AI, text and camera are a stand-in), fought on battle
map BBG_B316, which is the Root Chamber itself (see *The boss arena*). Because it is a fork, the real
Gizamaluke fight keeps its own grotto and music. A New Game party will still find Gizamaluke far too
strong: the enemy is the next thing to replace (`authoring-ff9-battles`: tune it in `HM_WARDEN/battle.toml`
under `[scene]`, or a new enemy).

## Room by room

Screen positions are canvas pixels (384 x 448, or 768 x 448 for the two wide rooms). The full numbers
for every spot are in each room's `plans/<room>.py` and its generated `scene.toml`.

![every room's blockout with its walkmesh, doors and spots](out/sheet_rooms.png)

### 31600 HM_SQUARE, Hollowmere Square (wide, scrolling)

A broad oval plaza in a forest hollow, about 3500 x 2500 world units. The stepped stone shrine stands in
the middle (front piece 10) with its empty, cold lantern-cage; you can walk all the way round it. The
Lantern Inn is back-left: two storeys, a huge hat roof, and the only lit windows in the picture.
Six more round huts ring the plaza with their doors shut (five in the art pass: see *Hollowmere Square*). Front pieces: the shrine, the low fence along
the front edge (11), the water pump (12) and the south-east lantern post (13).

- **Doors:** to the inn at its front door, back-left. To the gate up a lane running north-east between
  two huts. To Pond Lane along a lane off the left edge.
- **New Game** starts at the plaza's south edge facing the shrine; a once-only narration (flag 8712)
  says every lantern has gone dark.
- **People:** the Shrine Keeper (the story of the roots; sends you to the Elder), the Lamplighter, and
  a child by the pump. After `stone_returned` the first two are replaced by lit-village versions with
  new lines, standing elsewhere.
- **The shrine:** a repeatable press read while the stone is gone. Once it is back, the stone glows in the cage
  from the moment you come in (`[[mechanism]] shrine_light`), and stepping up to it is
  **the end of the story** (the owner's choice of place): a scene of one line (flag 8713, once), then home
  to the hub. *Continue* there leads back to the square, and you can walk about. Without a hub the scene
  says its line and gives control back (see *What is left*).

### 31601 HM_LANE, Pond Lane

A lane running west from the square past a pond with a jetty to the Elder's crooked-hatted house.
The pond fills the front-left; the mooring posts at the jetty's end are front piece 12. The Elder's
porch and roof are front piece 10 and a herb-garden fence is 11.

- **Doors:** to the square at the lane's east end; to the Elder's house under the porch, back-left.
- **People:** the Fisher at the jetty's end (after `stone_returned`, a second version stands
  mid-jetty), and the Herbalist at the garden gate.
- **Reads:** a fingerpost at the fork; a second hut's shut door (press, it stays shut).

### 31602 HM_GATE, the North Gate

The lane from the square opens into a small yard. On the right is the gatekeeper's round hut with a
notice board by its door. The village palisade runs across the back, with the gate arch (front piece
10) in the middle; the dirt road leaves through it into a dark pine wood. The barrel stack is front
piece 11.

- **Doors:** to the square at the bottom; to the Old Road through the arch. The road door is also
  gated on `elder_quest`.
- **People:** the Gatekeeper stands in the arch until `elder_quest` is set, so his body shuts the way.
  After that he stands aside in the yard. The Woodcutter is by the woodpile.
- **Reads:** the notice board (repeatable press).

### 31603 HM_INN, the Lantern Inn (interior, cut-away)

A round room about 2100 across, entered through the door in its front wall. The Innkeeper stands behind
a curved counter at the back-left. The Shopkeeper is behind a stall on the east wall: shop 96 (Potion,
Phoenix Down, Antidote, Eye Drops, Echo Screen). A stair climbs the back-right wall. The save moogle is
at the stone hearth on the west wall. The Lamplighter is here too until `stone_returned`.

- **Front pieces:** the front wall stub and door posts (10), the counter (11), two tables (12, 13), the
  stall in two halves split at the Shopkeeper (14, 16), and the roof beam with its two lanterns (15).
- **Reads:** the notice of rooms, on the landing post.

### 31604 HM_ELDER, the Elder's House (interior, cut-away)

A round room around an empty cradle where the lamp-stone is kept (front piece 12; press to look). There
is a desk with maps, a hearth and a round window. The Elder has three NPC rows, one for each story
state, so only one ever stands in the room:

- **Before the quest:** the Elder at the desk. Talking runs the quest choice, which sets `elder_quest`.
- **While you are away:** the Elder waits by the window.
- **Coming back with the stone (`stone_taken`):** a cutscene. The waiting Elder walks to you and gives
  his thanks, along with 1000 gil and an Ether. It sets `stone_returned`, clears `stone_taken`, fades,
  and reloads the room.
- **Afterwards:** the Elder at the hearth.

The Apprentice also has a before and an after row. The hand-over is a cutscene followed by a reload, not
an [[on_entry]] write, because an NPC row's flag condition is read once, when the room loads.

### 31605 HM_ROAD, the Old Road

A meadow road. It comes up from the gate at the bottom, bends left to a patch with a signpost (front
piece 12, press to read) and the Shepherd, then swings right between two huge trees (front piece 11)
into the dark of the Thornwood. A broken cart stands off the road at the front left (piece 10).
Encounters: scene 67, freq 32, across the whole road.

### 31606 HM_TRAIL, Thornwood Trail (wide, scrolling)

A forest screen 768 wide. The trail enters at the bottom left. It winds behind a giant foreground trunk
(front piece) to a log bridge over a north-south creek (its near rail is a front piece), then passes
behind a second trunk and forks. A spur runs east to a mossy hollow with a chest (Hi-Potion, flag 8760).
The way on runs north under two trunks that lean together in an X (front piece). No NPCs. Encounters:
scene 305, freq 48.

### 31607 HM_MOUTH, Cliff Hollow

A clearing below a cliff, with the cave mouth in the cliff a little left of centre. Roots pour out of
it over a lip of rock (front piece 10, "mouth"). On the right is a hunter's camp: a campfire, a tent, a
log and a lit lantern. A boulder bites into the west edge (front piece 11).

- **Doors:** to the trail at the bottom; into the cave through the mouth.
- **Save point:** the last before the boss, with a tent row.
- **People:** the Lost Hunter by the fire warns you about the roots. After `boss_down` he waits by the
  trail to go home.
- **Reads:** a thick root arching out of the ground at the west edge.

### 31608 HM_HALL, Glowworm Hall (cave)

A cave chamber lit by daylight from the passage at the bottom and by glowworms and blue crystals. A
stalagmite stands mid-floor (front piece 12), with a still pool in the west bay. A stalagmite column and
a crystal cluster frame the front corners (pieces 10, 11). The way on is a tunnel at the back right,
under a rock arch (piece 13). A chest in the back-left nook holds a Phoenix Down (flag 8776).
Encounters: scene 22, freq 64.

### 31609 HM_DEPTHS, the Root Stair (cave)

A ledge 440 wide that switchbacks three times down a dark shaft, from the hall's tunnel at the top right
to a low rock arch (front piece 10) at the bottom left. The middle leg crosses a gap on a root bridge. A
spur off the third leg reaches a root-island with a chest (Ether, flag 8784). A root-wrapped stalactite
column (piece 11) stands at the right edge. The floor is flat throughout: the "descent" is the
switchbacks, not a slope. Encounters: scene 22, freq 64.

### 31610 HM_LAIR, the Root Chamber (cave, the boss)

A tunnel opens north under a three-strand root arch (front piece 10) into a round chamber of roots about
2300 across. At the back, in a throne of roots, the lamp-stone glows as the room's main light. The Root
Warden (stand-in model `prison_cage`) stands at the throne's foot.

- **The fight:** one walk band across the chamber (while `boss_down` is clear) wakes the Warden: his
  [behavior] plays the war cry and starts battle 31611 HM_WARDEN with song 35. When the battle returns to
  the room it is won: the battle's `after` table sets `boss_down` and raises the behavior flag `beaten`, so
  the Warden is removed as the room fades back in. On later visits an [[on_entry]] raises the same flag.
  (Until 2026-12-08 a second walk band set `boss_down` and the Warden stood until the next entry; see
  *The first playthrough's notes* below.)
- **The stone:** a press at the throne's foot, which needs `boss_down`. It gives the lamp-stone and sets
  `stone_taken`.
- No chest, no save point, no random battles.

## The boss arena

The fight in the Root Chamber is staged in the Root Chamber. Its battle map, BBG_B316, is made from the
room's own blockout script, and its colour and light come from the same lamps the field picture was
rendered under:

    py studies/village-cave-campaign/blockout/battle_arena.py --rebake --preview   # scene, bake, build, look
    py tools/deploy_battle.py studies/village-cave-campaign/out/lair_battle/project/battle.toml

| Step | File | What it does |
|---|---|---|
| Fork | `battle_arena.py` | `battle-import BBG_B030 --fork-scene GZ_E014 --ship-as BBG_B316`: the stand-in boss's scene as 31611 HM_WARDEN, into `out/lair_battle/project` (the user's own game data, never committed). The donor map's geometry and textures are deleted: nothing stock ships in the map. |
| Scene | `scenes/lair.py --battle 1` (Blender) | The field room's own script, dressed for a camera that stands on the floor: the wall full height all round, roots that ride the wall down into the floor, roots creeping over the floor's rim, spikes and rubble at the wall's foot, six more crystals, a canopy of great roots overhead. Saved unrendered. Every battle-only line is under `if BATTLE`; the field's own build was checked identical before and after (same meshes, same lights). |
| Bake | `battle_bake.py` (Blender) | Keeps what lies within 1750 of the chamber's centre and sorts it into three parts: **floor** (unwrapped straight down, so its texture is a plan of the floor), **rock** (the cave wall and the stones) and **bark** (every root, and the crystals). Gives each a grain of its own (packed earth with patches and drying cracks, layered rock, lengthwise bark) and bakes colour + light with Cycles, 2048 px a part. About a minute. |
| Grade, place | `battle_arena.py` | Each bake through its own curve (below), then x5.5 about the chamber's centre (its 1150 radius becomes about 6300, the size of the donor grotto), (east, north, up) to battle (x, y up, z north), winding reversed (the axis swap is a reflection), welded, chunked under Unity's vertex limit. The floor is `Group_2` (the ground shader), the rest `Group_0`. |
| Light | `battle_arena.py` | What a bake cannot hold: the **lamp-stone** as a clean sphere shaded pale gold to ember; a **glow** round it and round each crystal on the engine's additive light layer; a violet-black **shell** closing the chamber on every side and overhead. |
| Build | `HM_WARDEN/battle.toml` | `battle-build`: the map, the minted scene, a static INB, `BattleScene 31611 HM_WARDEN BBG_B316`. |
| Look | `battle_preview.py` (Blender) | Four views of the built map from battle-like cameras, drawn as the engine draws it (unlit textures, back faces culled, the light layer added), tiled into `out/lair_battle/preview.png`. Catches a hole, a floating root or a muddy texture without a game round. |

The throne and the lamp-stone sit at the north end, about z +6400: behind Gizamaluke (z 900) and facing the
camera, which looks from the party's side toward +z. The tunnel and its root arch are behind the party.
HM_LAIR's [behavior] battle and its [[battle_bgm]] point at 31611. 76,000 triangles, seven textures.

**Why a battle variant of the scene, and not the field's blockout as it stands** (the first version): a field
camera looks down from the south, and the blockout is built for that one view. From the floor its front wall
was a knee-high lip, its wall roots (straight chords starting 50 outside the floor) hung off the wall like
drapes and stopped in mid-air, and there was nothing overhead.

**The grade.** Under one amber lamp, rock, root and earth all bake the same brown, and the first in-game
frames were brown on brown. Each part now has its own curve: the rock is pulled toward grey-violet, the
roots keep their amber, the floor sits between, and every part's shadows lean violet (the room's own
ambient). The shoulder works on brightness and keeps the colour, so what stands by the lamp-stone goes pale
gold, not flat white. The battle scene also takes more of the violet fill light from above than the field does.

What the engine taught, each in one in-game round, each now handled in code:
- **No exponent notation in the FBX.** Memoria's FBX reader rejects `4e-05` ("Invalid integer"); the map
  fails to load and the battle comes up with no fighters at all. Fixed in the kit's emitter
  (`ff9mapkit/battle/fbx.py`, `_num`, with a test); a stock map's own normals carry such values too.
- **The floor writes no depth, and must not.** `Group_2`'s ground shader draws without depth, so anything
  lying under the floor plane draws over it. Putting the floor in `Group_0` instead hides all of that by
  depth, but it also hides the fighters' blob shadows (measured: they vanish). So the floor stays `Group_2`
  and nothing may lie under it: props' bottom caps are dropped, sunk feet are clamped to the floor plane and
  baked with the floor casting no shadow (so they bake lit), and the shell starts AT the floor plane. A shell
  skirt 400 below it drew as a violet line along the whole foot of the wall.
- **A submesh can pick its own shader, and the stock set has a light layer.** The FBX material's
  ShadingModel is the shader that sticks. `PSX/BattleMap_Plus_Abr_1` writes no depth and blends
  One / OneMinusSrcColor at half strength: a glow that the boss, standing in front of it, still covers. The
  kit's emitter now takes `"shader"` on a submesh. (Read from the game's own shader sources: every plain
  battle-map shader is also alpha-tested, so a PNG with alpha is a cut-out. Not used here yet.)
- **Battle-map group names are not what the old notes said.** `Group_0` ("PLUS") is the ordinary opaque
  shader.
- **Do not decimate the floor.** A collapse moves its rim off the wall's foot, and the gap is a hole.
- **Pure emission bakes to one flat colour.** The lamp-stone drew as a white paper disc and the crystals as
  cyan cut-outs. The lamp-stone is now built, not baked; the crystals bake as a lit surface that also glows.

Left for the art pass: the roots' flared feet read a little like boots; the throne's bowl is a plain lathe
with two baking flaws on its rim; the stand-in boss's wings hide most of the throne in the settled shot;
x5.5 leaves the overhead sweep shot a large floor for one fighter (a full party fills it more); a thin dark
slit under the throne's nest. (The field picture's art pass fixed the feet, the bowl and the slit in its own scene,
`artpass/lair.py`; the arena is unchanged and still has all five. See *Root Chamber*, below.)

## How it is made

| Step | File | What it does |
|---|---|---|
| Registry | `blockout/rooms.py` | Ids, camera presets, file paths, and which door leads to which room and entrance. Checks the door graph. |
| Plans | `blockout/planlib.py`, `blockout/plans/<room>.py` | Each room's ground plan: the walkable floor as shapes (ribbons, polygons, discs, cut-outs), the doors, the arrival spot for each entrance, NPC spots, logic zones, markers, and the front pieces with the ground spot that gives each its depth. The walkmesh is cut from it by a conforming Delaunay triangulation. Floors may stand at more than one height (planlib's FLOOR HEIGHT: `terrace`, `wall_line`, `stair`, or `level`/`ramp`/`rise`): the walkmesh carries the heights (refined where a slope bends), `check` names a floor that climbs a wall, and the Blender ground rises from each floor's own level. Every room here is flat, and rebuilds byte for byte as before; the first rooms on more than one level are Highgale Heights' (`studies/aerie-campaign/`). |
| Camera | `blockout/cams.py` | The room's camera through the kit's own resolver, as Blender numbers, with 60 check points. |
| Scene | `blockout/bl_block.py`, `blockout/scenes/<room>.py` | The massing: terrain from the plan's distance field (the floor at its planned height, banks, walls or chasms beyond it), buildings, trees, rocks, props, lights. Refuses to render unless Blender's camera matches the engine's projection (0.07 game px on every room checked). |
| Layers | `blockout/finish.py` | The render, toned, as `art/plate.png`, and one hard-edged `art/front_<name>.png` per front piece. |
| Wiring | `blockout/wire.py` | The walkmesh `.obj`, the room's `scene.toml` (placement only), `plan.png` and `overlay.png` (the walkmesh, doors and spots projected through the engine camera over the picture). Where the art pass made lamp light (`out/<key>/light_layers.json`), its additive layers too. |
| One room | `blockout/run.py --room <key>` | wire, cams, render, finish, rewire, build, lint, layout probe. |
| All of it | `blockout/sheet.py` | `out/map.png` (the door map) and `out/sheet_rooms.png` (every room's overlay). |

**Two files per room.** `<room>.field.toml` is the logic, hand-written: who stands there and what they
say, flags, shops, chests, encounters. `<room>.scene.toml` is placement, written by `wire.py` and never
edited by hand: camera, walkmesh, layers, spawn and arrivals, and the position or zone of every named
door, NPC, event and marker. The build overlays the scene on the logic by name (`FORMAT.md`, *Two files*).
So an art pass can re-render and re-wire a room without touching a line of its dialogue.

Regenerate a room (from the repo root; Blender 5.1, about a minute and a half a room at 32 samples):

    py studies/village-cave-campaign/blockout/run.py --room gate

Check the whole campaign:

    py studies/village-cave-campaign/blockout/rooms.py
    cd ff9mapkit && py -m ff9mapkit lint-campaign ../studies/village-cave-campaign/campaign.toml --graph

## For the art pass

Each room is ready for the Vivi's-house treatment (`../field-painting/vivi-house/README.md`, and the
painting guide `../field-painting/GUIDE.md`):

- **Keep the plan, the camera and the front-piece indices.** Replace the massing in
  `blockout/scenes/<room>.py` with detailed modelling (or build a new scene script on the same Stage);
  objects that are front pieces keep their pass index, so `finish.py`, `wire.py` and the layer depths
  carry over. Anything that moves the walkable floor is a plan change: edit `plans/<room>.py` and re-run
  `wire.py`, and the picture must follow.
- **Mood rooms** for `brief.py --mood` are in `rooms.py` per room: the Black Mage Village tokens the Vivi
  study used for the village, Evil Forest fields for the road and trail, Gizamaluke's Grotto, Ice Cavern
  and Fossil Roo fields for the cave.
- **Then the paint-over**: the Vivi study's `finish.py` grade (values, haze, warmth, saturation to the
  mood band), `strokes.py` brush strokes, and a lamps-on / lamps-out render pair for the additive glow
  layer. The blockout does none of these.
- **Two looks for the village.** The village is dark while the stone is gone and lit once it is back.
  A second plate per village room (lanterns lit) would carry the ending. The kit can swap layers on a flag
  since `[[mechanism]]` (`show`, `hide`). Made so far: the shrine's own light in the square.

## The art pass (all eleven rooms)

**All eleven rooms have had their art pass: 31600 Hollowmere Square, 31601 Pond Lane, 31602 the North Gate, 31603 the Lantern Inn (the first interior), 31604 the Elder's House (the other interior), 31605 the Old Road, 31608 Glowworm Hall
(a cave), 31606 Thornwood Trail (the wide forest screen), 31607 Cliff Hollow (the cave mouth), 31609 the Root Stair
(the shaft below the hall) and 31610 the Root Chamber (the boss room).** Each picture is the
Vivi's-house route applied to this study's room: the same camera, the same ground plan, the same front pieces in the
same places; only the picture changed. The passes were made by Claude Opus 5.5, as a side-by-side with a
Fable pass, so the start points are left untouched: `blockout/scenes/<room>.py` and `plans/<room>.py` are
unchanged, and a second pass on the same room starts from exactly the same place.

| File | What it does |
|---|---|
| `artpass/lib.py` | The Vivi study's builders, made general: a round hut of any size with its door any way (`house`), its thatched hat with any crown, lean and flop (`hat`, which also tells a porch post how high the brim is over it), a stick fence along any line, a forest tree, the canopy that breaks the sun into pools, grass over any ground, lily pads, mushrooms; water, glass and cloth materials. For caves: crystal clusters, dripstone (fluted, calcite toward the tip, either way up), glowworms on silk threads, and a rock material with strata, cracks and damp. For forests: ferns, bramble brakes, a forest-floor material with the trail packed in it, and a haze volume. For the gate: a palisade of sharpened logs, a pine, barrels, a crate, a dark hanging lantern and one on a bent post, a notice board, a woodpile, a chopping block with its axe, a trough, lichen and ivy on a tree (`tree(lichen=, ivy=)`), and `occluder`, the camera's test of whether a thing would stand in front of walkable floor on screen. For the road: the trail's forest giant made general (`giant_trunk`, its buttress roots kept within an arc and its foot's spread set, so it can stand beside a walk), a spoked cart wheel (`cart_wheel`), a split-rail pasture fence with dropped and fallen rails (`rail_fence`), a field boulder of several masses with lichen and moss (`boulder`), and two options whose defaults draw what they drew before: `tree(leaf_scale=)` and `grass(weeds=)`. For Cliff Hollow: `Strata`, the bedding of a face of layered rock (beds of uneven thickness standing out or set back, swelling and pinching out, undercuts that leave ledges and come and go, joints in some beds, a gentle dip), the hall's rock in daylight; `rock_block`, a block fallen from such a face (a rounded box cut into flat, chipped faces, its top mossy); `root`, a gnarled root of any size (knots, a wandering line, side roots, hair roots), which can creep over a surface, the ground or a rock face (its side roots spread across that surface), and be cut where it passes from one front piece into another; `add_quads`; and `dark_lantern(glass=, glass_col=, flame=)`, which with its defaults draws the dark lantern as before and otherwise a lit one. For the Root Stair: `great_root`, a root as big as a bridge (a round or flattened section swept along a line, furrowed bark, a crown worn pale where feet go, a darker underside, knots, a slow twist); `face_strip`, a face of rock hung along a line on the plan (a cliff below a ledge's lip, a shaft's wall), facing whichever way it is told; and `crystals(axis=)`, a cluster that grows out of a face instead of up (with no axis it grows up, as before). For the Root Chamber, the boss arena's look as field materials: `mat_earth`, packed earth with broad patches and a broken net of drying cracks (uv.x masks the cracks); `mat_orb`, the lamp-stone, pale gold at its heart to ember at its rim as the camera sees it and a plain amber lamp to everything else; `mat_halo` and `halo_disc`, a glow that adds light and is see-through to the passes; `root_flare`, a root's foot that divides into tapering roots spreading over the ground (one swollen stump read as a boot); the palettes `LAIR_ROCK`, `AMBER_BARK`, `EARTH`; and `mat_cave(cracks=)`, which with its default draws as before. For the square: `stone_ring`, a ring of dressed stone blocks round a centre (a course of a round plinth, or flags round one), bevelled, each a little out of true, heaved up and tipped where something came up from below, with gaps where a block is gone; `lantern_cage`, the empty iron cage a lamp-stone sat in (bars bulging, some wrenched outward or snapped, the stone's seat a cup with its claws bent open, a domed cap); `pump`, a village hand pump on a basin of dressed stones; `stall`, a market stall shut up under a striped awning; `eave`, a thatched eave round a drum, a hat's brim with no crown (the inn's storeys); `hanging_sign`, a board on an iron bracket with a lantern painted on both faces; the palettes `SHRINE_STONE`, `IRON`, `RUST`, `WAX`. For the Lantern Inn: `cut_height`, the sawn top edge of a cut-away round wall (the blockout's); `cutaway_wall`, its upright boards (the stub's outside face in its own colours, a second storey's boards above a line, windows' openings cut through them); `cutaway_shell`, the front wall and roof that only the light sees, with the door and any windows cut in them; `thatch_inside`, a hat roof's underside (lining, rafters, battens, the straw's ends between them); `oil_can`, a lamplighter's can (a tin body, a screw cap, a long spout, a wire bail); `oil_lamp`, a table lamp with a glass chimney, lit or not; `shelf_wares`, bottles, jars, boxes and cans along a shelf; `mat_vc_emit`; the palettes `OIL_TIN`, `OIL_PAINT`, `BRASS`, `GLASS_WARES`. For the Elder's House (its own cut-away builders, made beside the Inn's in parallel): `room_wall` and `room_shell`, a cut-away round room's wall (upright boards in two tiers, the front sawn to a ragged stub, openings cut in it) and the light-only shell of its sawn-off front with the door and windows cut in it; `roof_inside`, the underside of a hat roof (rafters, battens, thatch); `carved_cradle`, the lamp-stone's carved seat (the throne's bowl, rim and fingers cut in rootwood, sized for a stone of any radius, a velvet pad in the shape of its underside); `round_bookcase`, shelves of books following the round wall; `cold_hearth`, a round open hearth gone cold; `candle`; `map_heap`, a desk's heap of maps and rolls; `mat_vc_glow` and `mat_velvet`; the palettes `CRADLE_WOOD`, `VELVET`, `GILT`, `BOOK_COLS`, `PAPER_OLD`. The Vivi study's `bl_lib` and `finish` are loaded from there (`load_vivi`), not copied. |
| `artpass/lane.py`, `gate.py`, `road.py`, `hall.py`, `trail.py`, `mouth.py`, `depths.py`, `lair.py`, `square.py`, `inn.py`, `elder.py` | One room each, built on the blockout's `Stage`, so the camera is checked against the engine before it renders. Each copies its blockout's land (height function, walls, creek) and only re-dresses it. |
| `artpass/finish.py` | The Vivi study's paint-over, unchanged (tone, haze, warm lights, values and saturation pulled onto the mood rooms' band, about a million brush strokes), then the blockout's own layer cut, so `wire.py` places the pieces as before. Its grade options are the Vivi study's; the cave and the forest use a cool one (below). `--unlit <tag>` takes a lamps-out render of the same scene: the plate is that picture, and the light the lamps add becomes additive layers, one per lamp (Cliff Hollow, below). For a room lit by one lamp (the Root Chamber), two options that default to off: `--value-pos` (where in the mood band the value match pulls the percentiles; low keeps the falloff into the dark) and `--violet` (the shadows lean violet, as the arena's grade has them, the hue only). For a glow in the air (the Lantern Inn's lanterns' halos), `--glow-linear`, off by default: the lamps' light is the two renders' linear difference toned on its own, not the difference of the two toned renders, which carries the structure of whatever lies behind the glow. |
| `artpass/slices.py` | Depth slices (below): a front piece's pixels grouped by the render's depth, each group its own layer at its own depth, so the engine sorts a walker against the piece part by part. Pure numpy and scipy; `finish.py` calls it (`--slice-height`, default 80; 0 = one layer a piece, as before). Tests: `ff9mapkit/tests/test_artpass_depth_slices.py`. |
| `artpass/occlusion.py` | The occlusion audit: from the render's own depth and object-index passes, for a character standing on every walkable spot, the pixels where something drawn in the plate (or in a front piece whose foot is beyond him) is nearer the camera than he is. The engine would draw him over it. Writes `out/<key>/occlusion_<tag>.png`. `--inset 80` checks only the spots a walker can reach (the engine keeps his centre 80 inside the walkmesh's edge). |
| `artpass/square_light.py` | The stone's light back in the shrine's cage: `HM_SQUARE/art/light_shrine.png`, made from the committed picture and its depth slices without a render. The square shows it once `stone_returned` is set |
| `artpass/probe.py` | The test harness photographs a room in the game: `HM_ROOM=lane` (or `gate`, `road`, `hall`, `trail`, `mouth`, `depths`, `lair`, `square`, `inn`, `elder`) `py tools/play.py studies/village-cave-campaign/artpass/probe.py`. It warps in, takes the spawn, then walks to each front piece and stands behind it. A trip can set story flags first (`FLAGS`); the room is then warped into again, so it reads them. Flags in `PRE` are set before the room is first warped into (the square's once-only narration). |

### Editing the text

Every spoken or shown line (NPC dialogue, signs and events, the choice and its replies, the Elder's cutscene lines, the save
moogle's prompt, the opening narration, the Warden's war cry: 43 strings in eight rooms) lives in each room's
`HM_*/hm_*.field.toml`. `textedit.py export <out.json>` writes them all in play order, with who says each and the flag it
waits for; `textedit.py apply <edits.json> [--write]` puts edited text back. It rewrites only the string literal (comments,
other lines and line endings stay), finds each string by its key and order in the file, and refuses an edit whose original
text no longer matches the file. Names (an NPC's `name`, a cutscene's `speaker`) are identifiers or labels and are not
editable. After applying, redeploy the room (`tools/deploy_field.py ... --id N --name HM_X`); text edits hot-reload.

### Depth-sliced front pieces

![the stalagmite before and after](out/hall/depth_slices_before_after.png)

**The fault** (the owner, playing 31608 Glowworm Hall): "the stalagmite has occlusion/clipping issues. when Zidane
stands behind it his head/torso stick out through the middle of the stalagmite." The same happens in hand-painted
fields: the walker is a 3D model and the drawing is flat.

**The cause.** A front piece was ONE layer at ONE depth, its foot's. The engine depth-tests a walker per vertex, and
the camera looks down, so a point h up is nearer the camera than the floor under it: by h x sin(pitch) / 4 layer depth
units (a walker's head, 440 up, is 65 nearer than his feet in the caves, pitch 36, and 50 in the interiors, pitch 27).
A walker whose feet stand d north of a piece's foot is behind its one plane only up to a height of d / tan(pitch)
(1.4 d at pitch 36, 2 d at 27); above that he is drawn in front. The hall's walk gets him to 270 from the
stalagmite's foot, so everything of him above about 380 was drawn over the spire: his head, in the middle of it. The
real spire's upper part is nearer the camera too, by the same rule, but one flat layer cannot say so. The Root
Chamber's arch, the Elder's cradle and the Lantern Inn's counters are the same fault.

**The fix.** A piece is cut into layers by its own depth. `artpass/finish.py` reads the render's depth pass (the one
the occlusion audit reads; in layer depth units it is the view distance / 4 plus the camera's depth offset, as
`ff9mapkit.scene.cam.depth` gives a walker's), groups the piece's pixels in steps of depth, and writes each group as its own
layer at its own depth: `art/front_<name>__NN.png`, 00 the nearest (`artpass/slices.py`, pure numpy; `wire.py` writes
one `[[layers]]` row each from `pieces.json`'s `slices`). An upright spire comes out as bands across the screen, each
nearer than the one below. A mound's foot comes out as contour rings, an arch as its legs' bands and its lintel, a
table as its top's strips and its legs: the slices follow the depth, not the screen's rows, so a piece that is not one
upright thing is still right. A piece all at one depth stays one layer by the same rule. The original game does the
same: a tall foreground object is many tiles at their own depths.

- **The step** is what 80 units of height make at the room's pitch: 11.8 depth units in the caves, 9.4 outdoors, 9.1
  in the interiors. A slice's depth is the middle of its step, so no part of a piece is more than 40 units of height
  (6 depth units, a tenth of a walker's own lean) from its layer. A layer's depth is a whole number, and one unit is
  about 7 units of height, so a much finer step buys nothing. The middle, not the near or the far side: a walker
  behind a piece and one in front of it are wronged equally by an error, and the walk keeps both 80 clear of it.
  `--slice-height` sets it; `--slice-height 0` is the old cut (one layer a piece, at the foot's depth), and
  `--slice-keep name,name` keeps the old cut for some pieces.
- **Stray pixels.** The depth is taken as the index pass is (the same render pixel for both), a 5 x 5 median over the
  piece's own pixels takes out lone outliers, and a step with fewer than 64 texels joins its neighbour.
- **No seams.** Each slice is grown 2 texels into its neighbours (never outside the piece), so the bilinear edge
  between two layers is covered twice. Every slice keeps the clear 4-texel ring against the texture-wrap line; the
  build's wrap warning is silent. The pieces' pixels are the plate's, as before, so with nobody behind them the
  picture is unchanged: the hall's plate is pixel for pixel the committed one, and the spawn frame before and after
  differs only where Zidane breathes.
- **Tight textures.** A layer's texture is its box. A slice that fills under a fifth of a box over 80 game px a side
  (a round wall's arc) is cut in two across its long side, twice at most, where that saves a quarter of the texture.
- Light layers and the plate are not sliced. A piece that carries a lamp with a light layer is kept whole (the Inn,
  below). The plan's foot (`P.piece`) is no longer read for a sliced piece.

**In the game** (31608, deployed in place, no relaunch; `HM_ROOM=hall HM_TRIPS=...` runs only the named trips). The
same five spots before (the one-layer deploy) and after, 6 of 6 checks each, in
`.harness-runs/20261208-104933-hall-before/` and `20261208-105404-hall-after/`:

| Spot | Before | After |
|---|---|---|
| in front of it, close (285 south) | all of him over it | the same |
| beside it (270 east) | clear of it | the same |
| behind it, as close as the walk allows (275 north) | his head drawn through the middle of the spire | hidden; only his hair's edge and his tail show, outside the spire's outline |
| behind it, 390 north | hidden (at this distance one layer was enough) | the same |
| the old trip's spot (325 north, 40 east) | hidden to the neck, his head over the spire | hidden; his hair's edge shows beside the spire |

No seam, gap or line shows on any of the four pieces in any frame.

**The cost.** The hall goes from 5 layers to 73 (the column 20, the crystals 10, the stalagmite 15, the arch 27), its
art folder from 3.5 to 4.2 MB on disk, and its front pieces' textures from 3.4 to 10 MB in memory (a slice's box is
larger than its pixels: 2 to 4 times the piece's box in all). The Lantern Inn, the heaviest room cut so far (a front
wall across the whole picture), goes from 10 layers to 152 and from 10.6 to 19.5 MB of piece textures. The engine has
no limit near that: overlays are a list, their count a 16-bit number, each one quad and one texture. The kit's own
budget is 255 (a script addresses a layer by one byte); `wire.py` warns over it. Real fields carry dozens to over a
hundred overlays. The harness measured 32 frames a second on 31608 after and 24 to 31 before (the machine was busier before): no cost that shows.

**The Lantern Inn (31603)** was re-cut the same way from its existing renders, the plan untouched, to see whether its
keepers now stand behind their counters (`out/inn/depth_slices_before_after.png`, the same seven spots before and
after, 7 of 7 checks each). They do: the counter (11) covers the Innkeeper to the chest where he was drawn whole in
front of it, and the stall's counter and its post (14/16) cover the Shopkeeper's legs. Behind the near table Zidane
is covered by the table's pot and top as before. One thing went wrong on the first cut: the beam and its two lanterns
(15), sliced, came out at their true depth (the lanterns hang 800 up, 90 depth units nearer than the floor under
them), nearer than the lanterns' light layers, which sit at their ground spot's depth, so the lanterns covered their
own glow and looked dull. The beam is kept whole (`--slice-keep hanging`; it hangs over every walker's head on screen
anyway) and the glow is back:

    py studies/village-cave-campaign/artpass/finish.py --room inn --tag art --unlit noglow --glow-linear --glow-gain 0.7 --value-pos 0.25,0.3,0.4,0.5,0.5,0.5,0.5 --slice-keep hanging

**What it does not fix.**
- A piece whose picture is wrong about the walk (a walker can stand where the object is) still sorts wrongly: the
  slices are only as true as the scene.
- Anything in the PLATE that stands in front of a walker is still drawn under him. That is the occlusion audit's job.
- A hand-painted layer has no depth pass. The kit would need to be told a foot and a height and assume an upright
  plane (not built; see the report of this pass).
- Pond Lane, Thornwood Trail and the North Gate are re-cut too (their sections, at the end of each follow-up pass). The Old Road, Cliff Hollow, the Root Stair and the Root Chamber are cut with slices from the start of their follow-up passes. That was ten rooms cut with slices: Pond Lane, Glowworm Hall, Thornwood Trail, the North Gate, the Lantern Inn, the Old Road, Cliff Hollow, the Root Stair, the Root Chamber (its arch, the piece that first showed the fault, in 13 slices: at the spot where one layer drew a walker over the lintel, the lintel covers his head) and Hollowmere Square (its follow-up: 86 layers; behind the shrine's pillar nothing of a walker shows through it). The Elder's House, the eleventh and last, is cut with slices in its follow-up (130 layers; 201 behind the cradle's foot, as close as a walker gets, the bowl and the hands hide all of him, where one layer drew his head over the bowl at 220). All eleven rooms are cut with slices now. Any room is cut again, from its existing render, with its own `finish.py` line (its grade
  flags, in its section above) and then

      py studies/village-cave-campaign/blockout/run.py --room <key> --only rewire,build,lint,probe
      py tools/deploy_field.py studies/village-cave-campaign/<ROOM>/<room>.field.toml --id <id> --name <ROOM>

  A room whose `out/<key>/render_<tag>.npz` is gone needs its render again first. The piece PNGs change name
  (`front_<name>.png` becomes `front_<name>__NN.png`), so commit the whole `art/` folder.

### Pond Lane (31601)

![the blockout and the art pass](out/lane/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_LANE/hm_lane.field.toml --mood bv_ent bv_csk bv_abr --out studies/village-cave-campaign/out/lane/paint_brief
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/lane.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room lane --tag art
    py studies/village-cave-campaign/blockout/run.py --room lane --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/lane/flat_art.png studies/village-cave-campaign/HM_LANE/hm_lane.field.toml --brief studies/village-cave-campaign/out/lane/paint_brief

The render takes about 3 minutes (1.6 million faces, 160 samples, one RX 6600) and the grade and
strokes about 2 more. `brief.py` needs the local style data the Vivi study made (`../field-painting/out/style.json`,
`../field-art-pastiche/out/census.json`; game-derived, never committed).

`lane.py` is the blockout's ground (its height function, unchanged, except that the pond stays a pond under
the jetty), the walkable floor paved by the ground material, the pond with reeds, cattails, lily pads,
duckweed and floating leaves, the jetty plank by plank, the Elder's house and hut 2 in boards and thatch, the
porch, the herb garden, the fingerpost, the washing line, the fish rack, the dark lantern, trees, undergrowth,
the far forest. Its camera checks to 0.08 game px.

**What changed in the picture, and why:**
- The hat roofs are thatched in salmon wood strips, as the village's are, not smooth purple cones. The
  Elder's crown climbs crooked, leans west and flops over within the frame; hut 2's flops back toward the
  north-west, so its tip stays in the picture. (The art-pass note asked for more droop and crookedness.)
- The light comes through a leaf canopy that the camera never sees: pools of sun on the lane, the yard,
  the pond and the garden, dapples everywhere else, the forest behind in leaf shade.
- The washing line moved from just behind the fingerpost (the frame review read the two as one tangle)
  to the green between the two houses. It is decoration; nothing in the plan moved.
- The pond is dark and carries duckweed, floating leaves and lily pads. Bare, it was the largest flat
  area in the picture and the canopy's sun dapples painted pale blotches on it.

**What the check says** (`check.py` against the three village rooms the Vivi study used): every value,
colour and warmth row and every surface row inside the mood band, except one. 6.6% of the picture is
flat at game size against 1.6 to 4.6% in those rooms (the Vivi house's outside shipped at 5.6%); what is
left is the shaded tree trunks at the top and the open water. It was 8.5% before the duckweed.

**In the game:** deployed in place to 31601 (`deploy_field.py --id 31601 --name HM_LANE`); the revert is
`tools/scroll_out/revert_deploy_31601.py`. `artpass/probe.py` walked it through the harness, 4 of 4
checks, no engine errors: the spawn, out along the jetty to the Fisher (the mooring posts draw over him),
the Elder's yard, and up the side path behind the garden's north fence (the fence draws over Zidane's
legs). The game shows about half the canvas at a time, scaled up, and the picture holds at that size.
The owner has not looked at it yet.

**Left for this room:** the shaded trunks at the top are still flat; the garden's herbs are hard to see
behind its fence; the lit-village look (lanterns lit, after `stone_returned`) is not made, as for every
room (see the note on two looks, above).

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/lane/followup_before_after.png)

    py studies/village-cave-campaign/artpass/occlusion.py --room lane --tag art --inset 80          # on the first pass's render, first
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/lane.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room lane --tag art
    py studies/village-cave-campaign/artpass/occlusion.py --room lane --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room lane --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/lane/flat_art.png studies/village-cave-campaign/HM_LANE/hm_lane.field.toml --brief studies/village-cave-campaign/out/lane/paint_brief

A second look at the first room, after the ten others had been made and several matched to it. The camera, the plan and
the front pieces' indices and places are as they were; the grade is the first pass's (the village default). The first
pass's picture is kept as `out/lane/flat_art_pass1.png`. The render takes 2 minutes (1.7 million faces, 160 samples),
the grade and strokes 1 more; six 24-sample tests were run, five at half size (about 35 seconds each) and one at full
size for the audit. The 160-sample final was rendered three times: the second for the water (the first's was bare and flat), the third
to clear a bough's leaves off hut 2's hat.

**What the critique found** (`out/lane/scratch/critique.md`), ranked:
1. The pond did not read as water: duckweed from bank to bank, a green carpet with pale blotches.
2. The bottom third was the brightest and emptiest part, a band of sunlit grass with large weeds, and tall cattails
   stood in it (the later rooms' rule: nothing tall in the bottom third).
3. The story was contradicted: hut 2's window was lit, with a lamp behind it, when in the Square only the inn is lit.
   And nothing said why the Fisher stands idle.
4. The Elder's door, where the room leads, was hard to find: the hat sat level, so its brim hid the wall's two tiers and
   rope belt; the porch lantern hung in the door's opening and vines covered both its sides.
5. The occlusion audit had never been run here. On the first pass's render it flags 17 reachable spots (`--inset 80`),
   up to 8.4% of a walker: the fingerpost's east arrow before the side path, a bush before the yard's east edge, a
   bush before the lane's west bend, and a post of the garden's west fence before the path north of the garden.
6. Even dapple everywhere: no place the light gathered and no edge that fell away.
7. The paving was one clean sheet (the Square's is worn through to earth, with weeds in its joints).
8. The trunks at the top were flat slabs (the first pass's own note).
9. The herbs could not be seen behind the garden's fence (the first pass's own note).
10. A tangle between the two hats: washing line, lantern post, lit window, mushrooms.

**What changed:**
- **The pond** is open dark water. Duckweed lies in drifts along the banks only, with a thin scatter of flecks, fallen
  leaves and rafts of lily pads on the open water, and the water's surface ripples more (`lib.mat_water(ripple=,
  ripple_scale=, colours=, murk_scale=)`; its defaults draw the water as before). Where the reeds stand in the bottom
  of the picture they are low sedge, thinned, with no cattails.
- **The Fisher's boat lies keel-up on the east bank**, on two logs: clinker strakes, the two by the gunwale in old teal
  paint worn back to the wood, the rest tarred; the oars shipped against it, three empty creels (one on its side), his
  bucket, a coil of rope, and two old mooring stakes in the shallows. The fish stopped biting when the lamp-stone went
  dark, and this is where the bottom-right's empty grass was. All of it is low and tested against the walk as it is
  placed (`lib.occluder`).
- **Every window and lantern is dark.** Hut 2's window is dark glass and the lamp behind it is gone; its lantern post
  is the village's (`lib.lantern_post`), its arm toward the hut's door, clear of the washing line; a water butt and a
  pot of flowers stand by the door, as by the Square's huts.
- **The Elder's house**: the hat is tipped back 5 degrees, as the Square's huts' are, and its front fringe is shorter,
  so the wall shows under it: the salmon lower boards, the rope belt, the grey upper boards. The porch's dark lantern
  (`lib.dark_lantern`) hangs from the beam's west end outside the post, against the pale upper boards; hung off the
  east end, the first try, the vine and the window behind swallowed it. The vine climbs the east post only, leaning
  away from the door. The crown is a little lower (the tip-back raised it toward the frame's top). The two tiers, the
  belt, the stovepipe on the east side, the porch, the window east of the door and the barrel and clay pots by it are
  all kept, so the Elder's House interior (31604) still agrees.
- **The two hats' silhouettes are kept clear.** Each tree now grows from its own seed (changing one no longer moves
  the others), and the trees round the two hats keep only their top crowns, above the frame: on a test a bough's leaves
  covered the Elder's flopped tip, on another hut 2's.
- **The audit's finds:** the fingerpost stands 20 further west and its east arrow is 72 shorter; every bush is tested
  against the walk as it is placed and left out if it would stand before a walker; the garden's west fence below the
  gate is part of front piece 11 now (in the plate its posts stood before a walker north of the garden).
- **The light:** pools on the lane, the Elder's yard up to his door, the jetty's end, the garden, the Elder's hat and a
  small one on the boat. The front grass, the pond's south half and the picture's right edge are in leaf shade.
- **Wear:** the paving is worn through to packed earth in patches, more toward its edges, with weeds in the joints and
  darker leaves among the litter. The trunks carry lichen and ivy (`tree(lichen=, ivy=)`). Near trees and the front
  shrubs have smaller leaves; the lawn has fewer broad weeds and is trodden round the boat.
- **The garden's fence** is lower (205 to 250, the Square's is 220 to 270), and the herbs stand higher in alternate
  rows, with white, violet and yellow flowers.

**What the check says** (against the same three village rooms): every value, colour and warmth row is inside the mood
band: the darkest 12.5, the middle 31.9, the brightest 84.9, 0.6% below value 10, saturation 35.2 (the strongest tenth
49.3), 71.6% warm hues, R minus B 23.1 in the lights and 2.5 in the shadows, value step 6.6, hard steps 27.6%, detail at
one game pixel 5.1. Two rows sit a hair past the band without being marked: 4.0% above value 80 (3.9) and detail finer
than a game pixel 4.1 (3.9). One row is marked, as on the first pass: 7.0% flat blocks (band 1.6 to 4.6; the first pass
had 6.6, and the first full render of this pass, with the water bare, 9.2). The flat blocks are the open water now, not
the trunks: the price of a pond that reads as one. The game's own rooms run from 5.6 up.

**The occlusion audit:** the first pass's render flags 17 reachable spots, up to 8.4% of a walker. The follow-up flags
none (0 offending pixels with `--inset 80`). Without the inset, 4 spots at the walk's very edge are over 2% (the worst
5.7%: the fingerpost, from the side path's west edge; the porch's west post from the doorstep's edge), where nobody
stands.

**The front pieces:** the porch (10) 239 by 219 game px, the fence (11) 70 by 61 (it was 81 by 50: lower, and with
the west run), the jetty's posts (12) 62 by 60. The build's wrap-line guard is silent.

**In the game:** deployed in place to 31601 (`deploy_field.py --id 31601 --name HM_LANE`; no relaunch, the id is
registered). `HM_ROOM=lane` walked it through the harness, 6 of 6 checks, no engine errors; the frames are in
`.harness-runs/20261208-093427-probe/shots/` (a sheet of them: `out/lane/ingame_sheet_followup.png`). `probe.py` has
two more trips for this room: hut 2's door, and the lane's east end short of the square's door. The frames: the spawn
on the lane, the fingerpost and the Herbalist ahead, the boat on the bank below; out on the jetty behind the Fisher
(the "!" up; the two mooring posts and their rope, piece 12, draw over the Fisher's legs); the Elder's yard before his
door, the dark lantern at the porch's west post beside him, the wall's two tiers and belt over the door; behind the
garden's north fence (piece 11: its posts and rails draw over his legs to the knee); at hut 2's shut door (the "!" up,
the dark lantern on its post at his left, the pot of flowers and the water butt either side); and the lane's east end,
the boat, the creels and the bucket below him. The picture, the walkmesh and his feet line up in every frame, no seam
or edge line shows, and the picture holds at the game's scale (it shows about half the canvas at a time). On the last
trip one leg stopped against the Herbalist's body (the route passes 212 from her) and the walk went on to its end.
The porch (10) is still not stood behind: the doorstep under it is the warp into the Elder's house. The owner has not
looked at it yet.

**Still weak:** the open water is the flattest part of the picture now (7.0% flat blocks, marked); painted reflections
of the trunks and the jetty would carry it better than flecks and leaves do. The boat's hull is pale where the sun's
pool lies on it and its strakes are faint at game size; the bucket beside it is paler still. The firewood stacked west
of the Elder's door shows its pale cut ends to the camera and reads as a heap of stones. Hut 2 is still cut by the
frame's right edge (the plan puts it there; its door is a press zone). The jetty is short and stubby, as the plan cuts
it. The garden lies half in shade and its herbs, though they show now, are small. The lit-village look (lanterns lit,
after `stone_returned`) is not made, as for every village room.

**Re-cut with depth slices** (after the pass; the render and the picture untouched, the same `finish.py` line): the
porch (10) is 76 layers in 40 depths, the garden's fence (11) 15, the jetty's posts (12) 6: 97 front layers where there
were 3. The plate is byte for byte the committed one, the occlusion audit is still clean (0 of 900 spots, `--inset 80`),
and the build's wrap-line guard is silent. In the game (31601, 9 of 9 checks, `.harness-runs/20261208-115542-probe/shots/`,
a sheet in `out/lane/depth_slices_before_after.png`): 125 north of the garden's north fence, as close as the side path
lets him, its posts and rails cover his legs to above the knee and none of him shows through them; on the lane south of
the garden and before the porch's west post all of him is drawn over the piece; on the jetty the two mooring posts and
their rope cover the Fisher's legs, who stands 150 behind them (his body keeps Zidane 150 further back). No seam or
line shows on any piece, and the spawn frame differs from the follow-up's only where the figures breathe. Nothing
changed that a player would see: these pieces are low, and one layer already did their work. `probe.py`'s routes past
the Herbalist now keep 245 from her (at 212 to 240 the walk stuck against her body on one leg or another in each of three runs).

### North Gate (31602)

![the blockout and the art pass](out/gate/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_GATE/hm_gate.field.toml --mood bv_ent bv_csk bv_abr --out studies/village-cave-campaign/out/gate/paint_brief
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/gate.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room gate --tag art
    py studies/village-cave-campaign/artpass/occlusion.py --room gate --tag art
    py studies/village-cave-campaign/blockout/run.py --room gate --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/gate/flat_art.png studies/village-cave-campaign/HM_GATE/hm_gate.field.toml --brief studies/village-cave-campaign/out/gate/paint_brief

The render takes a little over 2 minutes (1.8 million faces, 160 samples), the grade and strokes under 1
more. The grade is the lane's: the Vivi finish's defaults. This is the lane's village, so the picture uses
the lane's materials, palette, sun (from behind the camera's left) and canopy pools, and its paving.

`gate.py` is the blockout's land (its height function, unchanged) re-dressed: the yard and the lane paved in
flagstones, the palisade, the arch, the gatekeeper's hut and notice board, the barrel stack, the trough, the
woodpile and chopping block, a dark lantern on a post, broadleaf trees and bushes inside the palisade and a
pine wood outside it. Its camera checks to 0.07 game px.

**What changed in the picture, and why:**
- The palisade is sharpened logs, salmon and grey, each a little crooked, their points hewn in facets that
  show paler wood, two rails lashed across the inside face. The arch is two great posts with braces and a
  crossbeam under a small thatched hat whose crown flops east; its lantern hangs dark. All of it is front
  piece 10, as in the blockout.
- Outside the gate the paving stops. A dirt road with two ruts and a grassy crown runs into a wood of pines
  (the kit had no conifer: `lib.pine`), with young pines, ferns, a fallen trunk and mossy stones between
  them. The wood lies in the canopy's shade but for a few flecks and one pool just past the arch, so it is
  darker and cooler than the yard; the road bends away into the trees, and the far wall of the wood is a
  dark backdrop, so the view out does not end in a bright gap.
- The gatekeeper's hut shows its door on the yard and a thatched hat whose crown leans and flops west. It
  stands 110 east of the blockout's: its brim's fringe hung over the yard's north-east corner. The hat's
  shorter fringe faces the yard.
- Moved because the blockout drew them in the plate in front of walkable floor, so a character walking
  behind them would have been drawn over them (`occlusion.py` found them, below): the lantern post and its
  rail fence (they stood in front of the yard's east side; the post is now at the yard's south-east
  corner on the bank, the fence is gone), the notice board (now further east and south, turned toward the
  yard and the camera, still beside the notice zone), and the chopping stump, which stood on the walkable
  floor (it is now by the woodpile, off the walk). The hut that stood behind the camera's left is gone:
  only its brim came into the frame, as a large ragged fan of thatch.
- The trough is low and of dark boards, with leaves floating on it. Pale stone in the sun read near white.
- The yard is old paving: dense fallen leaves, some dark, and weeds in the joints, thickest toward its
  edges. Bare, the sunlit paving was the smoothest and brightest part of the picture, and the check marked
  it on four rows.
- Broadleaf trees stand only on the banks behind the yard, off the walk's line of sight. The camera stands
  high, so a crown near it filled the first test with leaves bigger than a character. Their trunks carry
  lichen and ivy (`tree(lichen=, ivy=)`), as the trail's did.

**The occlusion audit** (`artpass/occlusion.py`): the engine draws the plate under every character, so
anything in the plate that stands in front of a walkable spot on screen is drawn under the character who
walks behind it. The audit reads the render's depth and object-index passes and, for a character on every
walkable spot (520 tall, the plan's mask every 40 units), counts the pixels where something in the plate is
nearer the camera than he is, or a front piece is nearer but its foot is beyond him. On the blockout it
flags 143 spots: the lantern post and rail fence, the notice board's post, the stump, the trough. On the
art pass it flags 23, all of them the trough: a character standing right behind it has his feet hidden by
its rim in the real world (at most 6.5% of him), and the engine draws them over it. The trough is in the
plan's cut, so it stays; it is 84 tall.

**The front pieces:** the barrel stack (11) has no holes. There is no haze in this scene, so the passes
come from the surfaces themselves; inside the palisade's (10) silhouette, 3.9% of the pixels are not the
piece, and every one is real: the gaps between logs under the rails, where the wood behind shows (1.4%),
and the bushes, grass and leaves of the plate in front of its foot (2.4%). The posts and the lantern are
solid.

**What the check says** (against the same three village rooms as the lane): no row is marked. Middle value
32, saturation 34, 76% warm hues, R minus B 24.6 in the lights. Two rows sit just past the mood band, inside
the check's slack: 4.1% of the picture above value 80 (band 3.4 to 3.9; the sunlit paving) and detail at one
game pixel 4.5 (band 4.7 to 5.4). Flat blocks are 4.5%, against 6.6% on the lane.

**In the game:** deployed in place to 31602 (`deploy_field.py --id 31602 --name HM_GATE`); the revert is
`tools/scroll_out/revert_deploy_31602.py`. `HM_ROOM=gate` walked it through the harness, 7 of 7 checks, no
engine errors: the spawn (the Gatekeeper in the arch), behind the barrel stack (the crate and a barrel draw over
Zidane's legs), in the notice zone (the "!" comes up beside the board), by the woodpile and the Woodcutter;
then, with `elder_quest` set and the room entered again (the Gatekeeper now stands aside in the yard), through
the arch onto the road, on toward the road door, and to the road's east edge just past the gate, where the
east post draws over half of him with a clean edge. The picture, the walkmesh and the characters' feet line
up in every frame. The game shows about half the canvas at a time, scaled up, and the picture holds at that
size. The owner has not looked at it yet.

**Left for this room:** the gatekeeper's hut is cut by the frame's right edge, and its hat reads as a mass of
thatch more than as a hat; its lit window is hidden by the brim. The barrel stack is small and plain beside
the rest. The pines are much alike and evenly spaced, more a plantation than a wood. The broadleaf crown in
the top-left corner has leaves larger than anything else in the picture. The lit-village look is not made,
as for every room.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/gate/followup_before_after.png)

    py studies/village-cave-campaign/artpass/occlusion.py --room gate --tag art --inset 80          # on the first pass's render, first
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/gate.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room gate --tag art
    py studies/village-cave-campaign/artpass/occlusion.py --room gate --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room gate --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/gate/flat_art.png studies/village-cave-campaign/HM_GATE/hm_gate.field.toml --brief studies/village-cave-campaign/out/gate/paint_brief

A second look, after the Square, the Old Road and Pond Lane's follow-up. The camera, the plan and the front pieces'
indices and places are as they were; the grade is the first pass's (the village default). The first pass's picture is
kept as `out/gate/flat_art_pass1.png`. The render takes 2 minutes 17 (2.4 million faces, 160 samples), the grade and
strokes under 1 more; three 24-sample tests were run, two at half size (about 40 seconds each) and one at full size
for the audit (1 minute 20). The 160-sample final was rendered once. Nothing was added to `lib.py`.

**What the critique found** (`out/gate/scratch/critique.md`), ranked:
1. The way out led nowhere. North of this gate is the Old Road, a sunlit meadow; the picture showed a dense dark pine
   wood hard against the palisade, and the road through the arch died in the dark a few steps out. The arch is the
   room's subject and was the darkest thing in the middle of the picture.
2. It was not a gate: two posts and a hat, nothing that shuts. A palisade with a hole in it.
3. The story was contradicted and untold: the hut's window was lit, with a lamp behind it (only the inn is lit in this
   village), and nothing said the watch is kept in the dark.
4. The gatekeeper's hut was cut in half by the frame, and its hat sat level, so the brim hid the wall and the whole
   read as a heap of thatch (the first pass's own note).
5. The pines were alike and evenly spaced, with boughs to the ground: a plantation, and a wall of needles over the
   whole top third (the first pass's own note).
6. Even dapple, and the bottom of the picture the brightest part; broad weeds and tall grass in the bottom corners.
7. The paving was one clean sheet (the Square's and the lane's are worn through to earth).
8. The barrel stack (front piece 11) was small and plain: three barrels knee high (the first pass's own note).
9. The crown in the top-left corner had the biggest leaves in the picture (the first pass's own note).
10. The audit, with `--inset 80`, flagged one reachable spot on the first pass: 2.4% of a walker, the trough's rim.

**What changed:**
- **The way out.** The wood outside is a belt of old pines round the hollow: tall, their trunks bare to high crowns,
  standing in clumps with gaps between, young pines only in the clumps. Past the belt (about 1750 north) there is no
  canopy: the Old Road's meadow lies in the sun, with its grass, seed heads, drifts of wildflowers, a split-rail fence
  along the road and a few boulders (`road.py`'s recipe), and a far wood beyond it. So the meadow shows as a band of
  light between the trunks and over the palisade's points, and the road through the arch runs from the yard's light
  through the belt's shade toward it. The arch's dark lantern hangs in the opening.
- **The gate has its leaves:** two leaves of grey boards, three salmon ledges and a brace each, iron strap hinges to
  the posts, a ring to pull them shut by, folded back against the palisade's inside face (the east one a little
  ajar), and the drawbar taken down and stood beside the east leaf. They are part of front piece 10 and stand west
  and east of anywhere a walker can be. The horn that hung on the east post is gone (the leaf hangs there).
- **The hut:** the window is dark glass and the lamp behind it is gone. The hut is smaller (radius 370 for 420) and
  stands 165 further into the picture, its hat's brim smaller and the hat tipped back 5 degrees, as the Square's are:
  the door, the lower boards, the rope belt and the upper boards show under the brim. It was placed by the camera's
  test: 45 further west the brim's fringe stood before the yard's north-east corner. A pot of flowers stands by the
  door (the water butt would have stood before the walk, and was left out).
- **The watch's brazier, cold:** an iron basket on three legs between the hut and the arch, charred ends and pale ash
  in it, ash scattered under it, the gatekeeper's stool beside it and his spear leant on the palisade's rails. The
  bushes round it are cleared. It stands north of the yard's edge, where nobody walks behind it.
- **The barrel stack (piece 11)** is two tiers: a fourth barrel and the crate stand on the first three, a dark lantern
  is set down on the crate, a sack and a coil of rope lie at the foot. The piece is 53 by 68 game px (it was 51 by 49).
- **The light:** pools on the middle of the yard, at the arch's threshold, on the road outside it, at the hut's door,
  the woodpile, the barrels and the brazier. The bottom of the picture, its two bottom corners and the pine belt are
  in leaf shade.
- **Wear and scale:** the paving is worn through to packed earth in patches, more toward its edges; the lawn has half
  the broad weeds and is lower at the bottom; the broadleaf trees have smaller leaves (the nearer the smaller), more
  lichen on their trunks, and each grows from its own seed.
- **The trough** is lower and narrower (70 tall for 84, its north rim 30 inside the plan's cut): its rim hid the
  ankles of a walker right behind it, the one spot the audit flagged.

**What the check says** (against the same three village rooms): no row is marked, and every row but one is inside the
mood band. The darkest value 12.3, the shadows 17.1, the middle 32.0, the lights 66.3, the brightest 84.7; 0.8% below
value 10 and 3.9% above value 80 (the first pass had 4.1, just past the band); saturation 35.8 (the strongest tenth
51.0); 81.4% warm hues; R minus B 23.5 in the lights and 3.3 in the shadows; value step 6.7; hard steps 27.8%; flat
blocks 3.9% (4.5 on the first pass); detail at one game pixel 5.2 (4.5 on the first pass, under the band). Detail finer
than a game pixel is 4.2 against a band of 3.4 to 3.9, inside the check's slack.

**The occlusion audit:** the first pass's render flags 1 reachable spot (`--inset 80`), 2.4% of a walker, 424 offending
pixels: the trough. The follow-up flags none: 45 offending pixels in all, the worst spot 0.3% of a walker. Without the
inset, 8 spots at the walk's very edge are over 2% (the worst 3.2%, at the edge of the barrels' cut; the rest the
trough, 2.6%), where nobody stands. The build's wrap-line guard is silent.

**In the game:** deployed in place to 31602 (`deploy_field.py --id 31602 --name HM_GATE`; no relaunch, the id is
registered). `HM_ROOM=gate` walked it through the harness, 10 of 10 checks, no engine errors; the frames are in
`.harness-runs/20261208-114304-probe/shots/` (a sheet of them: `out/gate/ingame_sheet_followup.png`). `probe.py` has
three more trips for this room: the hut's door, the yard's north edge beside the brazier, and a spot close behind the
east post. The frames: the spawn (the Gatekeeper in the arch between the two leaves, the brazier and the stool at his
left); behind the barrel stack (it covers him to the chest; his tail shows beside it); in the notice zone (the "!" up
beside the board); at the hut's door; beside the brazier at the yard's north edge; by the woodpile (the "!" up at the
Woodcutter); then, with `elder_quest` set, through the arch onto the road (the meadow's light over the palisade, the
dark lantern over his head), on toward the road door, and to the road's east edge, where the east post covers half
of him with a clean edge. The picture, the walkmesh and his feet line up in every frame; no seam or edge line shows.
The owner has not looked at it yet.

**Where a front piece fails to cover him** (the one-depth-per-piece fault; noted, not worked round): at (146, 431) on
the road, close behind the east post. His feet are 131 north of the palisade's foot (z 300) and his right side
overlaps the post's west edge on screen; the whole of him is drawn over the post there, where everything of him above
about 260 should be behind it. The same holds on both sides of the road for the first 200 or so north of the arch (z
300 to about 520), wherever his body overlaps a post. At (193, 720), 420 north of the foot, the post covers him
properly. Behind the barrels (560, -1650) there is no fault: the stack is lower than he is.

**Still weak:** the road through the arch is a brown strip of litter and does not itself reach the sun inside the
opening (the hat's brim covers the far end of it); the meadow reads over the palisade and beside the hat, not through
the arch. The meadow's fence shows as two pale posts. The hut is still cut by the frame's right edge (a third of it
now, not half) and its hat is still a heavy mass. The stool by the brazier reads as a mushroom at game size, and the
brazier is small and dark against the bushes. The two near trunks on the left are broad brown slabs, lichen and ivy
or not. The worn patches in the paving are faint under the leaf litter. The lantern set down on the barrels reads as
a tin. The lit-village look is not made, as for every village room.

**Re-cut with depth slices** (after the pass; the render and the picture untouched, the same `finish.py` line): the
gate (10: the palisade, the two posts, the leaves and the hat) is 61 layers in 26 depths, the barrel stack (11) 5: 66
front layers where there were 2. The plate is byte for byte the committed one, the occlusion audit reads as it did (0
of 1951 spots over 2%, 45 offending pixels, the worst spot 0.3%: the trough, in the plate), and the build's wrap-line
guard is silent. In the game (31602, 12 of 12 checks, `.harness-runs/20261208-124837-probe/shots/`; the spot behind the
post again, nearer, in `20261208-125017-probe/shots/`; a sheet in `out/gate/depth_slices_before_after.png`): **the east
post covers him now.** At (143, 403), 103 north of the palisade's foot (the old frame stood at 131 and drew all of him
over the post), the post's west edge cuts his right arm, shoulder and side cleanly from the head down to the thigh;
only his boot, at the ground, is over the post's foot, as it should be. At the road's east edge, 420 north, the post
covers half of him as before. In the arch 110 south of the post, and at the yard's north edge before the west leaf
and the palisade, all of him is drawn over the piece. Behind the barrels the stack covers him to the waist as before.
No seam or line shows on any piece, and the spawn frame differs from the follow-up's only where the figures breathe.
`probe.py`'s trip behind the post has a second leg now, to the walk's edge: the one leg stopped inside its tolerance,
190 north of the foot, where he barely touches the post.

### Old Road (31605)

![the blockout and the art pass](out/road/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_ROAD/hm_road.field.toml --mood 250 255 1451 --out studies/village-cave-campaign/out/road/paint_brief
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/road.py -- --tag art --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/road.py -- --tag passes --haze 0 --spp 4 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room road --tag art --passes passes --warm 0.0 --warm-gain 1.3 --green-gain 0.95
    py studies/village-cave-campaign/artpass/occlusion.py --room road --tag art --passes passes
    py studies/village-cave-campaign/blockout/run.py --room road --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/road/flat_art.png studies/village-cave-campaign/HM_ROAD/hm_road.field.toml --brief studies/village-cave-campaign/out/road/paint_brief

The render takes about 3 minutes (2.0 million faces, 160 samples), the passes render 1 more, the grade and strokes
under 1. A 24-sample test at full size takes under 2 minutes and predicts the check's numbers.

This room is the hinge between the village and the Thornwood, and the picture is made of both. The meadow and the road
are the village's: its late sun from behind the camera's left, and the gate's road carried on (packed brown earth, two
ruts, a grassy crown). The back of the picture is already the trail: its grey-green giants, ferns and brambles, a
cool fill under a canopy the camera never sees, and its haze, lit only where the sun comes through the canopy's gaps.
`road.py` is the blockout's land (height function, the road's course, the tree line), re-dressed. Its camera checks to
0.06 game px.

**The grade sits between the two ends, and the mood rooms ask for that.** The brief's mood rooms are two Evil Forest
rooms (dark, blue-green, no warm hues) and one Black Mage Village room (bright, 83% warm), so the band is wide and its
middle, which the finish pulls the values onto, is halfway: middle value 22, against 32 for the village and 12 for
the trail. The village's default grade lands the picture at the warm top of the band (79% warm hues, lights R minus
B 23); a cool one (`--warm -0.2`) turns the sunlit road grey and the fence blue and pushes the strongest saturation
past the band. The grade used is neutral: no split tone (`--warm 0.0`) and warm and green gains between the village's
and the trail's (1.3, 0.95). The warmth comes from the render's own light: a warm sun on the meadow, a teal fill in
the wood.

**What changed in the picture, and why:**
- The meadow is grass in blades with straw seed heads, drifts of small wildflowers (white, yellow, pink, blue,
  purple) thickest toward the gate end, and lichened boulders sunk in it, each three or four masses run together.
  The grass is lower toward the gate end, so nothing near the camera is large. The first test had three times the
  seed heads, larger flowers and pale boulders with big lichen spots: it read as a wheat field strewn with confetti
  and pillows. Broad-leaf weeds are cut to a third (`grass(weeds=0.35)`): in open sun they read as bright
  lettuce.
- The road: the crown is a narrow strip of short grass and the verges grass over only at the walk's very edge. With
  wider grass strips the first test read as two narrow tracks; with larger pebbles, as cobbles. Twigs and old leaves
  thicken toward the wood.
- The trodden patch at the bend is worn grass over bare earth, with clover, plantain and pebbles. Short dense
  blades alone read as a lawn.
- The cart is a two-wheeled cart that lost its left wheel and sat back on its tail: the axle rests on a stone, the
  right wheel (spoked, an iron tyre) still on, the shafts up in the air with a crossbar, the tailboard hanging open,
  the load (sacks, two crates, turnips) spilled behind it, the lost wheel flat in the grass. The pitch is solved so
  the bed's tail rests on the ground. The raised shafts are what a walker on the road's west edge passes behind:
  the blockout's cart was too low ever to cover anyone. A first try with the shafts lower read as two poles lying on
  the road.
- The signpost has two arrow boards with carved letters, both pointing east over the patch, a little thatched hat of
  the village's kind and a cairn on its west side. The hat at first was twice the size and read as a scarecrow.
- The two huge trees are the Thornwood's giants (`giant_trunk`): fluted bark, lichen, ivy, moss on their north
  sides, their buttress roots turned away from the road and their feet spread less than the wood's. A limb from each
  rises over the road and crosses the other, hung with moss: the way in is a pointed gap under them. A single bough
  between them read as a lintel.
- The tree line is a mantle of brambles (with a tuft of the lost flock's wool caught here and there), ferns, foxgloves
  and hawthorn in front of the giants, and young trees only inside the edge: in front of it, their crowns came out as
  the brightest, largest leaves in the picture. Behind it the wood lies in shade; gaps in the canopy send shafts
  down through the haze, and one pool of sun lies on the road just inside the trees.
- The pasture fences are split rails, silver-grey, on hewn posts. The one along the upper road has a rail dropped
  and one down in the grass, where the Shepherd's flock got out. The blockout's fence stub, cut by the bottom edge,
  is gone, and two boulders cut by the frame's edges moved in or went.

**The occlusion audit** (`artpass/occlusion.py`): the blockout passes it (no spot over 2%). The first art tests did
not: the signpost's lower board pointed south-east, so its tip stood nearer the camera than the post's foot, and a
reader standing between them would have been drawn over it (7 spots, up to 17% of him). Both boards now point east.
The giants' flaring feet reached a few units onto the road's edges (one spot, 3%); they spread less now. The cairn,
on the walk's edge (one spot, 2%), moved to the post's west side. On the art pass no spot is over 2% (the worst is 0.1%).

**The front pieces:** inside each piece's filled outline, the cart (10) has 16% that is not the piece, nearly all of
it real openings (the space between the raised shafts and under their crossbar, the gaps between spokes) and 0.4%
grass in front of it; the trees (11) 12% (gaps between leaves and between the limbs, 2% ferns and grass in front of
their feet); the signpost (12) 1.3% (the gaps between boards, post and hat). Scattered single-pixel holes are under
0.5% in each. The haze box starts behind the two giants, so even the hazy render's passes are clean here (the two
renders' piece masks agree to 0.1%); the passes render is used anyway, as the rule says.

**What the check says** (against Evil Forest 250 and 255 and Black Mage Village 1451): no row is marked. Middle value
21.6, saturation 47, the strongest tenth 61.9 (band top 62.4), 67% warm hues, R minus B 19.8 in the lights and 0.4 in
the shadows, 19% flat blocks. Detail finer than a game pixel, 3.8, is inside the mood band but above most of the
game (3.6). (A reading note: for the cool grade, check.py marked the strongest tenth high and still ended with "no
row is outside the mood rooms' band"; that last line only counts rows that have advice, so read the rows.)

**In the game:** deployed in place to 31605 (`deploy_field.py --id 31605 --name HM_ROAD`); the revert is
`tools/scroll_out/revert_deploy_31605.py`. `HM_ROOM=road` walked it through the harness, 5 of 5 checks, no engine
errors: the spawn; the road's west edge behind the cart, where the raised shafts and their crossbar draw over Zidane;
the signpost; up the road to between the two giants, just short of the door; and the west giant's foot. The picture,
the walkmesh and the characters' feet line up in every frame. The game shows about half the canvas at a time, scaled
up, and the picture holds at that size. The first runs failed on the routes, not the picture: in the game the
Shepherd's body reaches 200 from where he stands, and a route that passed 210 from him stopped against him; and a target just outside the walk
made the harness nudge north into the door's zone, so it warped to the trail. The engine keeps a character's centre
80 inside the walkmesh's edge, so a target must be that far in.

Two things the frames show about the pieces. At the signpost a reader can stand at most about 80 units behind the
post (the Shepherd and the walk's edge keep him there), and there the engine draws him over the boards, though the
kit's depth puts him 18 depth units behind the post's foot; the cart, whose foot is 165 depth units nearer the camera
than he is, draws over him, and the gate's barrels did at about 45. So the boards do not hide a reader; moving the piece's foot south
would be a plan change, and he reads as standing in front of the sign. And the giants never cover a walker who has
not reached the door: the plan keeps both trunks off the road and the edge margin keeps him from their feet (they
touch 2% of him). Piece 11 does its work only as he leaves. The owner has not looked at it yet.

**Left for this room:** the shafts, strong in the render, are faint after the finish: the value match lifts the
wood's darks to the band's middle (the darkest 2% at value 9), which the mixed band demands. The shaded giants
are the flattest part, as on the lane and the trail. The meadow's right half is even (grass, flowers, boulders) with no
big shape in it, and the cart's spilled load reads as dark lumps at game size.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/road/followup_before_after.png)

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/road.py -- --tag art --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/road.py -- --tag passes --haze 0 --spp 4 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room road --tag art --passes passes --warm -0.03 --warm-gain 1.15 --green-gain 0.95 --value-pos 0.35,0.4,0.5,0.7,0.85,0.9,0.9 --clarity 0.4 --stroke-clarity 0.08 --soften 1.0
    py studies/village-cave-campaign/artpass/occlusion.py --room road --tag art --passes passes --inset 80
    py studies/village-cave-campaign/blockout/run.py --room road --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/road/flat_art.png studies/village-cave-campaign/HM_ROAD/hm_road.field.toml --brief studies/village-cave-campaign/out/road/paint_brief

A second look, after both neighbours had theirs: the North Gate's follow-up shows this meadow in the sun beyond its
pine belt, and the trail's west door has this road's last fence. The camera, the plan and the front pieces' indices
and places are as they were. The first pass's picture is kept as `out/road/flat_art_pass1.png`. The render takes 2
minutes 25 (2.1 million faces, 160 samples), the passes render 45 seconds, the grade and strokes about 1 minute; two
24-sample tests were run, one at half size (46 seconds) and one at full size for the audit (1 minute 30). The
160-sample final was rendered once. Nothing was added to `lib.py`. This is the first room whose follow-up cut is
depth-sliced from the start.

**What the critique found** (`out/road/scratch/critique.md`), ranked:
1. It was not the bright room. The meadow sat at one dull middle green from the bottom edge to the tree line; the
   gate's picture shows it as a band of sun. The value match pulled the whole picture onto the middle of a band made of
   two night forests and one village.
2. No value structure: the bottom as bright as the middle, the wood a dark band on top, a hard line between. The
   pine belt the player has just walked out of, between him and the sun, threw no shade.
3. The story was thin. A shepherd has lost his flock and the way lanterns are dark: the picture had one dropped rail,
   wool specks nobody could see, and no lantern at all (the trail has two).
4. The meadow's right half had no shape in it (the first pass's own note).
5. The wildflowers were confetti: five colours mixed evenly everywhere.
6. The two giants were flat grey slabs (the first pass's own note), and so was the whole face of the wood: the sun
   comes from behind the camera, but the canopy's shade began in front of the trunks' feet.
7. The cart's spilled load read as dark lumps (the first pass's own note).
8. The front pieces were one layer each; the signpost's boards were drawn under a reader standing behind them (the
   first pass's own note).
9. The road's pebbles are even pale dots along its whole length. (Left.)

**What changed:**
- **The Shepherd's fold** stands in the east meadow, across the road from him: a ring of the pasture's split rails
  round ground trodden bare, its hurdle swung open toward the road, a board trough with a little water left, a heap of
  hay against the north rails, wool on the rails. It is empty. From its way in a line of trodden grass (worn to the
  earth in places, the grass short beside it, tufts of wool along it) runs north round the fold and into the
  Thornwood: where the flock went. All of it is east of the road, where nobody walks; each post is tested by the
  camera (`HIDES`).
- **Two way lanterns, dark.** One hangs from an iron bracket on the signpost's west side (part of front piece 12; the
  west side is away from the reader and the walk). One stands at the wood's mouth, west of the road under the west
  giant: a hewn post weathered like the rails, an iron arm toward the road, `lib.dark_lantern` a fifth bigger than the
  lane's. They are the fellows of the trail's two. (A first try used the lane's bent post: in the sun it read as an
  orange cane.)
- **The sun strikes the wood's face.** The canopy's shade begins 320 behind the tree line (`EDGE_BACK`), so the
  mantle of brambles, ferns and foxgloves is in the sun, the two giants (piece 11) are lit over their lower trunks
  and go into shade above, and the road runs from the light into the dark between them. The dark lantern hangs against
  the west giant's lit bark.
- **The pine belt's shade.** Five pines of the belt the gate's picture shows stand behind the camera (`PINES`; the
  camera does not see them, only the sun does): their tops throw long shade across the bottom-right corner and the
  foot of the road. The cart is left in the sun.
- **The wildflowers are in drifts of one kind each:** a broad field picks each drift's flower (white, yellow, pink,
  blue or purple), and four in five of a drift's flowers are of it.
- **The grade** is brighter and softer. The value match pulls the lights toward the band's light edge and the darks
  toward its dark side (`--value-pos 0.35,0.4,0.5,0.7,0.85,0.9,0.9`): the middle value goes from 21.6 to 26.6, the
  lights from 45 to 63, the darkest from 8.8 to 6.8. That contrast alone put the meadow's grass outside the game's
  band for detail (value step 8.1, hard steps 33%, detail finer than a game pixel 5.6), so the strokes are softer
  (`--clarity 0.4 --stroke-clarity 0.08 --soften 1.0`), which brings every row back inside. The warm gain is 1.15 for
  1.3 and the split tone a breath cool (`--warm -0.03`): at 1.2 and 0.0 the lights' R minus B was 26.5, past the band's
  25.1; at 1.1 and -0.06 the strongest saturation was 63.0, past its 62.4.
- **The cart's sacks** are paler and a little bigger.

**What the check says** (against Evil Forest 250 and 255 and Black Mage Village 1451): no row is marked and every row
is inside the mood band. The darkest value 6.8, the shadows 10.0, the lower quarter 15.1, the middle 26.6, the upper
quarter 43.0, the lights 63.1, the brightest 79.0; 9.9% below value 10 and 1.8% above value 80; saturation 46.9 (the
strongest tenth 62.0, the band's top 62.4); 68.8% warm hues; R minus B 24.4 in the lights (the band's top 25.1) and
-0.1 in the shadows; value step 6.0; hard steps 25.1%; flat blocks 15.7% (18.9 on the first pass); detail at one game
pixel 4.7; detail finer than a game pixel 3.2 (3.8 on the first pass).

**The occlusion audit:** no reachable spot over 2% (`--inset 80`: 0 of 1037 spots, 144 offending pixels, the worst
spot 0.1% of a walker). Without the inset, 0 of 1509, the worst 0.2%. The build's wrap-line guard is silent.

**The front pieces, depth-sliced:** the cart (10) is 21 layers in 16 depths (125 by 192 game px), the two giants (11)
53 layers in 33 depths (233 by 179), the signpost with its lantern (12) 9 layers (73 by 76): 83 front layers where
there were 3. The art folder is 6.3 MB.

**In the game:** deployed in place to 31605 (`deploy_field.py --id 31605 --name HM_ROAD`; no relaunch, the id is
registered). `HM_ROOM=road` walked it through the harness, 10 of 10 checks, no engine errors; the frames are in
`.harness-runs/20261208-133719-probe/shots/` (a sheet of them: `out/road/ingame_sheet_followup.png`). `probe.py` has
five more trips for this room (the signpost's old trip is split in two). Each piece from both sides, where the walk
allows:
- **The cart (10).** On the road's west edge north of it (the first pass's spot) the two raised shafts and their
  crossbar draw over him, cleanly. Hard by the shafts' tips, at the walk's edge 180 further south, he stands clear of
  them beside the east shaft. South-east of the shafts all of him is drawn over the cart. Nobody can stand south of
  the cart: it is off the walk.
- **The signpost (12).** 175 south of the post all of him is drawn over the boards (his head before the lower one).
  100 north of the post (the walk's edge keeps him 190 east of it) **the lower board is drawn over his shoulder and
  back**, its tip across him: the first pass drew a reader over the boards here. (The first run's spot ended 215
  from the Shepherd and did not stick; the trip now ends 251 from him, run again alone, 3 of 3 checks,
  `.harness-runs/20261208-134934-probe/shots/`, the same result.)
  The boards' tips are drawn over the Shepherd too (the upper one over his hat's brim, the lower over his robe), who
  stands 320 north of them.
- **The giants (11).** At the west giant's foot and the east giant's foot all of him is drawn before them. Nobody
  gets behind them short of the door's zone (their feet are at z 1330, the zone starts at 1240): the piece covers a
  walker only as he leaves, as before.
The picture, the walkmesh and his feet line up in every frame, and no seam or edge line shows on any piece (the trees'
first cut had the 1-px line; the ring mends it). The game shows about half the canvas at a time: the bottom screen
holds the cart, the fence, the fold and the pine shade; the top one the signpost and its lantern, the fold, the lit
mantle, the way lantern and the dark way in. The harness waited 21 minutes for another session's test run before the
guard let it start. The owner has not looked at it yet.

**Still weak:** the fold's trough reads as a crate and its open hurdle as one more length of fence. The
flock's track is a faint paler line; it is found if looked for. The pine belt's shade is only the bottom-right corner
and a few bars across the foot of the road: the bottom-left, the cart's corner, is as bright as the middle. The
meadow is still busy at game size (seed heads, blades, flowers), softer strokes or not, and its green is strong. The
way lantern's dark glass is brown and, with its iron, reads as a small barrel on a hook. The cart's load is still
lumps behind the crates. The wood above the mantle is the same dark band with the same large-leaved young trees at
its right; only its foot changed. The road's pebbles are as they were. There is no sky: the horizon is above the
frame, so "wide-skied" is said only by the light.

### Glowworm Hall (31608)

![the blockout and the art pass](out/hall/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_HALL/hm_hall.field.toml --mood 702 703 301 --out studies/village-cave-campaign/out/hall/paint_brief
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/hall.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room hall --tag art --warm 0.0 --warm-gain 1.0 --green-gain 1.05 --haze 0.08

The render takes about 7 minutes. **What changed in the picture, and why:**
- The rock is rock: strata in warped bands up the walls, a network of cracks, damp gloss low down, the
  walls fluted and crusted with ledges. The blockout's smooth walls took the light as one gradient.
- Dripstone: fluted stalagmites with knobs, pale calcite toward the tip, standing at the wall feet, and
  stalactites hanging in clusters under the broad overhangs. The blockout's cones stood on the slopes
  pointing up and read as floating. The mid-floor stalagmite (piece 12) and the column (10) are the same
  kind of thing.
- Crystals are six-sided prisms in clusters, deep blue, lit from within, and they grow at the wall feet.
  Pale ones high on the walls read as snow.
- The glowworms hang on silk threads in clusters from the lit rock, with a faint teal wash round each
  cluster. The art-pass note said the blockout's bare dots on the black tunnel read as a night sky.
- Roots climb down the walls from above and run along the wall feet (this is Bellroot Cave), and three
  hang irregularly from the tunnel arch (piece 13). Straight, evenly spaced ones read as a portcullis.
- The grade is cool: no warm split tone. The default grade is the village's, and in a cave it turned the
  daylight from the passage orange.

**What the check says** (against Gizamaluke's Grotto 252 and 253 and an Ice Cavern stair): no row outside the mood band. Middle value 27,
saturation 24, R minus B -9 in the lights.

**In the game:** deployed in place to 31608 (`deploy_field.py --id 31608 --name HM_HALL`); the revert is
`tools/scroll_out/revert_deploy_31608.py`. `HM_ROOM=hall` walked it through the harness, 4 of 4 checks,
no engine errors: the spawn in the passage, behind the mid-floor stalagmite (it draws over Zidane's
legs), into the tunnel mouth under the arch, and to the chest's nook. The owner has not looked at it yet.

**Left for this room:** the walls at the top of the picture are the plainest part; a Fable pass might
give the back wall more relief.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/hall/followup_before_after.png)

    py studies/village-cave-campaign/artpass/occlusion.py --room hall --tag art --inset 80          # on the first pass's render, first
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/hall.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room hall --tag art --warm 0.0 --warm-gain 1.0 --green-gain 1.05 --haze 0.08 --violet 0.3 --sat-bias 0 --value-pos 0.15,0.15,0.2,0.25,0.35,0.45,0.6
    py studies/village-cave-campaign/artpass/occlusion.py --room hall --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room hall --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/hall/flat_art.png studies/village-cave-campaign/HM_HALL/hm_hall.field.toml --brief studies/village-cave-campaign/out/hall/paint_brief

A second look at the first cave, after Cliff Hollow outside it and the Root Stair and the Root Chamber below it had been
made. The camera, the plan and the front pieces' indices and places are as they were. The first pass's picture is kept
as `out/hall/flat_art_pass1.png`. The render takes 2 minutes 35 seconds (0.24 million faces, 160 samples; the first
pass's took 7), the grade and strokes 1 more; four 24-sample tests were run at half size (about 30 seconds each) and
one at full size for the audit. The 160-sample final was rendered twice: the second to take some green out of the
glowworms' light.

**What the critique found** (`out/hall/scratch/critique.md`), ranked:
1. The glowworms did not carry the room: about sixty large white dots on plain rock, no blue-green light, no threads to
   be seen, no place where they gathered.
2. The value structure was upside down: the daylight from the passage made the cut-away rock at the bottom the
   brightest and emptiest part of the picture, and the chamber above it was one even mid-grey.
3. The rock was not the cave's rock: smooth fluted slabs with blob shelves on them, no bedding, where Cliff Hollow and
   the Root Stair are both layered rock. The back wall was plain (the first pass's own note).
4. The occlusion audit had never been run here. On the first pass's render it flags 38 reachable spots
   (`--inset 80`), up to 24.7% of a walker: the crystal clusters at the west wall's foot, the back wall's clusters' rock
   bases, the east wall's cluster and the tunnel's west side.
5. The crystals were flat cyan shapes, all one size, and the biggest (front piece 11) was the most saturated thing in
   the picture, in its bottom corner.
6. The roots were plain tubes, one hanging in the air, and none of them said where the way on is.
7. The arch (piece 13) was a heap of blobs under a cap, and the tunnel behind it an open slot.
8. The floor was one even sheet with brown pebbles like confetti; the pool reflected nothing.
9. The dripstone was pale pink in the daylight and read as tusks.

**What changed:**
- **The glowworms light the hall.** About 2,700 of them, small, in two brightnesses, on silk threads: in drifts under
  the beds that stand out of the walls and under the walls' overhang, thickest on the back wall and round the pool, few
  on the walls nearest the camera, a curtain of them in the tunnel's mouth and a few down the tunnel. Each drift throws
  a blue-green light on the rock round it. (`lib.glowworms(thread=, bead=, colours=, mat=, silk_r=)`; its defaults
  draw the first passes' few large ones, with the same random draws.)
- **The daylight is one pool behind you**: a spot on the passage's floor at the bottom of the picture, a breath warm
  against the cave's cold. The cut-away rock either side of it is dark, with fallen blocks and stubs of dripstone on
  it, and frames the hall instead of outshining it.
- **The walls are the cave's layered rock** (`lib.Strata`, as on Cliff Hollow's cliff and in the Root Stair's shaft): a
  face hung along the walls' foot, round the pool's bay too; beds of uneven thickness standing out or set back,
  buttresses, bays, a few deep cracks, flowstone streaks, a damp bloom low down. It leans back to a man's height and a
  half and then arches over into the roof, most on the wall that faces the camera, so the glowworms' threads hang free
  and stalactites hang from it. Toward the camera it steps down, and may hide neither the walk nor the pool. The first
  pass's height field is still the land (the floor, the pool, the rock in front, the tunnel) and stands behind the face.
- **The tunnel is a mouth in the back wall**, round-topped, under the arch (piece 13), which is now blocks of the
  wall's rock with a root over its lintel and rootlets hanging in the opening. The roots on the walls are gnarled
  (`lib.root`), with a dark stain on the rock round them, and the thick ones gather over the mouth: the Root Stair is
  below. A cold light just inside shows the floor running on.
- **Crystals** are fewer, smaller and a deeper blue, their facets shaded (the glow in them is a fifth of what it was).
  Every one is tested against the walk as it is placed (`lib.occluder`): at the back wall's foot, in the chest's
  corner and on the pool's far side a walker is always in front of them; on the east wall the cluster grows 800 up; two
  at the side walls' feet were left out. One lights the chest.
- **The pool** lies dark under a shelf of rock that hangs a fringe of glowworms over it, and mirrors them.
- **The floor** is darker, with broad damp patches, the trail worn paler from the passage to the tunnel, and less
  gravel, close to the floor's own colour. The wet floor and the pool do not mirror the lamps that stand in for the
  daylight and the cave's dark (the first test showed one as a white disc in the pool).
- **Dripstone** has a greyer skin (`lib.dripstone(calcite=)`; the default is the pale one, as before).

**Light layers** (Cliff Hollow's route) were considered and not used. A layer earns its place where a walker goes round
a lamp. Here the glowworms hang above every walker's head and the crystals stand where nobody gets behind them, so the
plate alone draws them as layers would.

**The grade** is the first pass's cool one with the darks pulled low in the mood band (`--value-pos`, the Root
Chamber's option) and a little violet in the shadows (`--violet 0.3`). Pulled to the band's middle, as the first pass
was, the dark rock in front came up to mid-grey and the hall lost its falloff; the band is wide because one of the
three mood rooms is the Ice Cavern's bright stair, and the two Gizamaluke rooms sit at its dark end. Three grades were
compared on the first final render (`out/hall/grades_followup.png`): on all three the saturation's strongest tenth
was marked high (69 to 72). The glowworms' light and the crystals were then made less saturated in the scene, and the
grade's saturation bias is 0.

**What the check says** (against the same three rooms): no row outside the mood band. The darkest 4.5, the middle
18.3, the brightest 71.1, 20.2% below value 10, saturation 32.0 (the strongest tenth 51.7), 2.5% warm hues (the
daylight's pool), R minus B -5.5 in the shadows, value step 2.4, hard steps 6.7%, flat blocks 51.0%, detail at one
game pixel 1.9. One row is marked low: R minus B in the lights, -18.7 (the mood band ends at -14.3, the game's at
-21.0; the first pass had -9.0). The lights are the glowworms and what they light, and they are blue-green. One row is
a hair under the band without a mark: 0.0% above value 80 (the band starts at 0.1), as on the first pass.

**The occlusion audit:** the first pass's render flags 38 reachable spots, up to 24.7% of a walker. The follow-up
flags none over 2% (`--inset 80`; the worst is 0.7%, the tunnel's east jamb from inside the door's zone). Without the
inset, 10 spots at the walk's very edge are over 2% (the worst 12.4%, at the chest corner's north edge, behind the
stalagmite and the crystal's base at the back wall's foot; 7.5% at the passage's bottom edge), where nobody stands.

**The front pieces:** the column (10) 133 by 165 game px, the crystals (11) 85 by 97 (it was 99 by 121), the
stalagmite (12) 76 by 111, the arch (13) 118 by 135 (it was 92 by 145: wider, with its roots). The build's wrap-line
guard is silent.

**In the game:** deployed in place to 31608 (`deploy_field.py --id 31608 --name HM_HALL`; no relaunch, the id is
registered). `HM_ROOM=hall` walked it through the harness, 6 of 6 checks, no engine errors; the frames are in
`.harness-runs/20261208-101150-probe/shots/` (a sheet of them: `out/hall/ingame_sheet_followup.png`). `probe.py` has
two more trips for this room: the back wall's foot, and the walk's west edge beside the pool. The frames: the spawn in
the daylight's pool, the dark rock either side, the crystals (11) at the right; behind the mid-floor stalagmite (12),
which draws over him from the neck down; in the tunnel's mouth under the arch, the curtain of glowworms over his
head; at the chest, its "!" up, the crystal beside it lighting it; at the back wall's foot under the thickest
drifts; and beside the pool. The picture, the walkmesh and his feet line up in every frame, no seam or edge line
shows, and the game's screen holds the back wall, the pool and the tunnel together. The first run failed 4 of 6: the
arch trip's last leg overran its target by more than the 50 units left before the door's zone and he went down to the
Root Stair; the trip now ends 70 short of the zone, on a shorter last leg. Where he stands under the arch (42 behind
its foot) nothing of it covers him: the lintel is above his head on screen. The column (10) and the crystals (11) are
not stood behind (the plan keeps the walk clear of both). The owner has not looked at it yet.

**Still weak:** the lights are bluer than the mood rooms' (the marked row). The pool is small, half hidden by its
rim, and at game size its mirrored glowworms read as teal streaks, a little like reeds. The arch does not read as an
arch: its legs merge with the walls beside them and its lintel is dark against the dark wall above, so the way on
reads as a mouth with roots over it. The cut-away rock at the bottom is close to black (a fifth of the picture is
below value 10), and the column (10) is a silhouette with little form. The stalagmites at the back wall's foot are
evenly spaced pale spikes. The front crystals (11) are still the most saturated thing in the picture. The roots on the
walls are thin and hard to find at game size. The flat-topped blocks (the shelf over the pool, the crystals' base)
read as slabs. The top of the picture, above the overhang, is dark and empty.

### Thornwood Trail (31606)

![the blockout and the art pass](out/trail/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_TRAIL/hm_trail.field.toml --mood 250 252 256 --out studies/village-cave-campaign/out/trail/paint_brief
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/trail.py -- --tag art --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/trail.py -- --tag passes --haze 0 --spp 4 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room trail --tag art --passes passes --warm -0.6 --warm-gain 1.0 --green-gain 1.1 --sat-bias 30 --haze 0.2 --clarity 1.0 --stroke-clarity 0.35 --soften 0.5

The render takes about 2 minutes on a quiet machine, the grade and strokes 1 more. **The second render
is not optional.** Cycles writes the object-index and depth passes from one sample per pixel, so wherever
that sample scattered in the haze before it reached a surface, the pixel says "index 0, nothing". Cut from
the hazy render, the front pieces were 42 to 59% holes, and in the game Zidane showed through the west
trunk as a stipple of dots. The same scene rendered with no haze (same seed, same geometry, 4 samples)
gives clean passes, and `finish.py --passes` takes the index and depth from it and the colour from the
hazy render. It also showed that the check had been flattered: the holes broke the trunks into noise,
which counted as texture. Cut cleanly, the big trunks were flat slabs, so the two foreground trunks got
lichen patches close to the bark's own value.

**What changed in the picture, and why:**
- The sun comes down in shafts. A thin haze fills the forest under the canopy, and only the sun lights it,
  so it shows only where the canopy's gaps let the sun through. (The art-pass note asked for "shafts of low
  sun through the Thornwood canopy".) Two things keep the rest of the haze dark: the big fill light that
  stands in for the sky is light-linked away from it, and the world sky is not seen by volume scattering.
  With either one on, the haze is an even grey fog and the shafts disappear into it. `--haze 0` turns it off.
- The giant trunks have bark, buttress roots, moss at their feet and ivy climbing a vine round them.
- The forest floor is moss and leaf litter, the trail packed brown earth with gnarled roots across it
  (paint only: the walkmesh stays flat). Litter on the trail is thin: dark leaves on sunlit earth read as holes.
- Ferns are fronds of leaflets. The thorn brakes are bramble canes arching back to the ground, with thorns,
  leaves in threes and dark berries. The blockout's spiked lumps read as hedgehogs, and thin canes alone
  read as dead spiders.
- The creek runs between dark, moss-capped stones. The village's pale stone shone like snow here.
- The bridge has log sills, uneven brown planks, and rough rails lashed to their posts (the near rail is
  front piece 12). Grey boards went icy blue under the grade.
- The hollow has moss mounds, a fallen log with shelf fungi, and pale glowing mushrooms by it.
- The grade is cold. The mood rooms the brief chose are the Evil Forest's, which are blue-green with no
  warm hues at all. So the sun is pale, the shade teal, and the finish runs a cool split tone. Grading a
  warm render cold is not enough: the first try was still marked warm on every colour row.

**What the check says** (against three Evil Forest rooms): no row marked. Middle value 12.4, saturation 43,
R minus B -8.8 in the lights, 0.2% warm hues, 51% flat blocks (the band tops out at 50). The finish runs a little more edge
clarity and a little less softening than the Vivi defaults: with the trunks cut cleanly, the default
finish left 55% of the picture in flat 4x4 blocks.

**In the game:** deployed in place to 31606 (`deploy_field.py --id 31606 --name HM_TRAIL`); the revert is
`tools/scroll_out/revert_deploy_31606.py`. `HM_ROOM=trail` walked it through the harness, 6 of 6
checks, no engine errors: the spawn, behind the west trunk (it hides Zidane but for the tip of his tail),
across the bridge behind its near rail, off the bridge's east end behind the east trunk, the hollow with
its chest, and up the trail to just short of the north door under the leaning trunks. The first run is
how the holes in the trunks were found. The owner has not looked at it yet.

**Left for this room:** the shaded trunks are still the flattest part of the picture, as on the lane. One of
the leaning trunks at the way out catches a shaft and goes nearly white.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/trail/followup_before_after.png)

    py studies/village-cave-campaign/artpass/occlusion.py --room trail --tag art --passes passes --inset 80          # on the first pass's render, first
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/trail.py -- --tag art --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/trail.py -- --tag passes --haze 0 --spp 4 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room trail --tag art --passes passes --warm -0.6 --warm-gain 1.0 --green-gain 1.1 --sat-bias 30 --haze 0.2 --clarity 1.0 --stroke-clarity 0.35 --soften 0.5
    py studies/village-cave-campaign/artpass/occlusion.py --room trail --tag art --passes passes --inset 80
    py studies/village-cave-campaign/blockout/run.py --room trail --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/trail/flat_art.png studies/village-cave-campaign/HM_TRAIL/hm_trail.field.toml --brief studies/village-cave-campaign/out/trail/paint_brief

A second look at the third room made, after the Old Road before it and Cliff Hollow after it had their pictures. The
camera, the plan and the front pieces' indices and places are as they were; the route (a hazy render for the colour, a
haze-free one for the passes) and the grade are the first pass's. The first pass's picture is kept as
`out/trail/flat_art_pass1.png`. The render takes 2 minutes 40 seconds on a quiet machine (0.85 million faces, 160
samples; the first of the two finals took 7 minutes 40 with other sessions at work), the passes render 1 minute, the
grade and strokes 1 more; three 24-sample tests were run at half size (about 55 seconds each). The 160-sample final
was rendered twice: the second for the pale mushrooms (electric blue under the cold grade), the sun's colour and two
pools among the west trunks.

**What the critique found** (`out/trail/scratch/critique.md`), judged whole and one 384-px screen at a time:
1. The trunks were pipes: half of the west screen was a wall of smooth, straight cylinders of one dark, with no
   layering by distance (the first pass's own "shaded trunks are the flattest part").
2. The sun pools were clipped sky-blue blots on the bridge, the east trail and in the hollow; they read as puddles.
3. Nothing said where the trail goes: no rock, though the next room is a cliff with a cave in it, and nothing of the
   Old Road at the west door.
4. The east screen had no focus and an empty band: the hollow was a log in a glare, the lower right third an even
   carpet of same-sized ferns, one leaning trunk of the way out nearly white, nothing seen beyond it.
5. The occlusion audit had never been run here. On the first pass's render it flags 11 reachable spots (`--inset 80`),
   up to 5.8% of a walker: a bramble at the east trail's south edge just off the bridge, and brambles south of the spur
   into the hollow.
6. The roots across the trail read as black snakes lying on it.
7. No story: no sign that the village ever kept this trail.
8. Smaller: the hollow's glowing mushrooms were cyan blots.

**What changed:**
- **The trunks** are fluted and buttressed: seven to ten ridges of bark run down each one and flare into the floor.
  Some carry a broken stub and a burl. A far trunk fades toward the forest's air, and the far floor with it (it used to
  darken with distance), so the trunks stand in layers. The two foreground trunks (front pieces 10 and 11) are fluted
  too; their feet are where they were.
- **Rock, Cliff Hollow's**, comes out of the ground east of the way out and rises eastward behind the mossy hollow, to
  about 1200 high: a face of layered rock (`lib.Strata`, the cliff's beds), moss on its ledges and over its lip, roots
  of the trees on top creeping down it (`lib.root`), blocks fallen at its foot (`lib.rock_block`), ferns along the lip.
  All of it is north of every walkable spot. Lone mossy blocks stand out of the forest floor beside the east trail,
  more of them toward the cave end. One of the sun's pools lies on the rock and its rubble behind the hollow.
- **What people left.** At the west door the last lengths of the Old Road's rail fence run along the trail's far side
  (`lib.rail_fence`, gone green-grey, its last rails down), a mossy field boulder behind them. Two of the village's
  way lanterns stand on bent posts, dark: one at the bridge's west end, one east of the leaning trunks at the rock's
  foot. They are `lib.dark_lantern` on a taller post, the lantern a fifth bigger (the lane's size was a hair at this
  camera's distance).
- **The fern bank below the east trail** has a fallen giant across it, broken at both ends, moss along its back, a
  stub, shelf fungi and pale mushrooms under it, and a pool of sun on it.
- **Pale mushrooms**, the Evil Forest's, stand in clusters at some trunks' feet and round the hollow's log. The
  hollow's own glow is under half as strong.
- **The light:** the sun is a sixth weaker and a little warmer, so the pools keep the earth's texture. The first
  pass's pool whose shaft bleached a leaning trunk is gone; new pools lie on the rock, on the fallen giant, on the
  trail beyond the leaning trunks (the way on), and two among the trunks west of the creek.
- **The roots across the trail** are `lib.root`: knotted, half sunk, with side roots, near the earth's own value.
- **The audit's finds:** everything that stands beside the walk (ferns, brambles, stones, blocks, mushrooms) is tested
  as wide and as tall as it really is, from the ground it stands on (`hw`); a bramble is tested at 1.35 times its size
  (its canes arch out past it).

**The grade** is the first pass's. Three warmer candidates were finished from the first final render and checked
(`--warm -0.3 --sat-bias 24`, `-0.45/34`, `-0.5/40`): each made the pools paler and less blue, and each was marked
(greyer than the mood rooms, or its lights too warm for them). The Evil Forest's lights are blue; the first pass's
grade is the only one of the four with no marked row.

**What the check says** (against the same three Evil Forest rooms): no row outside the mood band. The darkest 3.6,
the middle 12.4, the brightest 48.9, 35.8% below value 10, saturation 40.1 (the strongest tenth 55.8), 0.4% warm
hues, R minus B -9.1 in the lights and -2.6 in the shadows, value step 1.7, hard steps 3.9%, flat blocks 52.7% (the
first pass had 51), detail at one game pixel 1.4. Four rows sit a hair past the band without a mark: the strongest
tenth of saturation (the band starts at 60.9), R minus B in the lights (the band ends at -9.3), flat blocks (the band
tops out at 50.2) and 0.0% above value 80, as on the first pass.

**The occlusion audit:** the first pass's render flags 11 reachable spots, up to 5.8% of a walker. The follow-up flags
none over 2% (`--inset 80`; the worst is 0.2%, the west leaning trunk's foot from inside the north door's zone). The
first full-size passes render of this pass flagged one spot, 2.1%: a block of the new rock had rolled onto the
hollow's floor; each block is now tested where it lands. Without the inset, 13 spots at the walk's very edge are over
2% (the worst 11.8%, the hollow's north rim under its log; the first pass had 42, the worst 13.9%), where nobody
stands.

**The front pieces:** the west trunk (10) 134 by 400 game px (it was 137 by 402), the east trunk (11) 115 by 388, the
rail (12) 143 by 47, the leaning trunks (13) 154 by 174. The build's wrap-line guard is silent.

**In the game:** deployed in place to 31606 (`deploy_field.py --id 31606 --name HM_TRAIL`; no relaunch, the id is
registered). `HM_ROOM=trail` walked it through the harness, 8 of 8 checks, no engine errors; the frames are in
`.harness-runs/20261208-111900-probe/shots/` (a sheet of them: `out/trail/ingame_sheet_followup.png`). `probe.py` has
two more trips for this room: the bridge's west end beside the way lantern, and the hollow's north-west under the rock.
The frames: the spawn at the west end, the fence and its boulder behind him, a root across the trail at his feet;
behind the west trunk (10), which hides all of him; at the bridge's west end, the dark lantern on its post over his
shoulder; on the bridge behind its near rail (12), which draws over his legs; off the bridge's east end behind the
east trunk (11), which hides all of him; in the hollow at the chest, its "!" up, the rock's lit rubble and the roots
down its face behind; in the hollow's north-west under the rock; and up the trail short of the north door, the
leaning trunks (13) and the second lantern above him. The picture, the walkmesh and his feet line up in every frame,
and no seam or edge line shows. The game's screen shows about half the canvas's width, and each of the three
screenfuls holds something: the fence, the boulder and the big trunk at the west end; the bridge, the creek and the
lantern in the middle; the pools, the hollow, the rock and the fallen giant at the east end. The first run failed 1 of
8: the trip under the rock went straight from the chest's side and stopped against the chest's body; it now goes
west first, round it. The harness waited about 25 minutes in all for another session's test runs before the guard let it
start. The owner has not looked at it yet.

**Still weak:** the sun pools are still blue at their middles, on the bridge's deck most of all: the mood rooms' lights
are blue and the grade follows them, and a warmer grade fails the check. The rock is dark and the frame's top cuts
it, so at game size it is a ledge behind the hollow, not yet a cliff; the pool on it lights its rubble more than its
face. The top of the west screen is still the darkest and emptiest part: the flutes show where a shaft crosses them
and are lost elsewhere. The pale mushrooms under the fallen giant are the bluest things in the picture. The two way
lanterns are small and dark against dark trunks: found if looked for. The fence reads as fallen poles more than as a
fence. The creek's north reach is still lost in the dark, and the leaning trunks still read as an X of logs, not as a
door.

**Re-cut with depth slices** (after the pass; the renders and the picture untouched, the same `finish.py` line with
`--passes passes`): the west trunk (10) is 45 layers in 35 depths, the east trunk (11) 34, the rail (12) 7, the
leaning trunks (13) 37: 123 front layers where there were 4. The plate is byte for byte the committed one; the
occlusion audit has no offending pixel at all now (0 of 1855 spots, `--inset 80`; the 0.2% it had was the leaning
trunks' foot read at one depth); the build's wrap-line guard is silent. In the game (31606, 11 of 11 checks,
`.harness-runs/20261208-124417-probe/shots/`, a sheet in `out/trail/depth_slices_before_after.png`), with three more
trips at the walk's south edge: behind the west trunk he is hidden as before (from the nearest spot, at the trunk's
west side, the part of him behind it is cut off at its edge; his tail's tip shows beside it, outside its outline);
behind the east trunk he is hidden completely from both spots; at the deck's south edge the near rail covers him to
the waist, a post across his middle, and from mid-deck his legs, as before; short of the north door all of him is
drawn before the leaning trunks. Nobody can stand in front of the two trunks or the rail (their feet are south of the
walk), nor behind the leaning trunks (their foot is past the door's zone). No seam or line shows on any piece, and
the spawn frame differs from the follow-up's only where he breathes. The harness waited about 50 minutes for another
session's test run before the guard let it start.

### Cliff Hollow (31607)

![the blockout and the art pass](out/mouth/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_MOUTH/hm_mouth.field.toml --mood 253 261 701 --out studies/village-cave-campaign/out/mouth/paint_brief
    py studies/village-cave-campaign/artpass/occlusion.py --room mouth --tag blockout --inset 80
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/mouth.py -- --tag art --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/mouth.py -- --tag nolamp --lamps 0 --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/mouth.py -- --tag passes --haze 0 --lamps 0 --spp 4 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room mouth --tag art --unlit nolamp --passes passes --warm -0.3 --warm-gain 1.0 --green-gain 1.05 --sat-bias 8 --haze 0.15 --clarity 1.0 --stroke-clarity 0.35 --soften 0.5
    py studies/village-cave-campaign/artpass/occlusion.py --room mouth --tag art --passes passes --inset 80
    py studies/village-cave-campaign/blockout/run.py --room mouth --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/mouth/flat_art.png studies/village-cave-campaign/HM_MOUTH/hm_mouth.field.toml --brief studies/village-cave-campaign/out/mouth/paint_brief

The renders take about 2 minutes each (0.44 million faces, 160 samples, about half of it building the scene; the lamps-on
and lamps-out renders are the same scene), the passes render 1, the finish under 1. A 24-sample test at full size (all three
renders, the finish, the check and the audit) took 5 to 8 minutes with other sessions' tests running.

The clearing is the end of the Thornwood and the door to Bellroot Cave, and it is made of both. The forest is the
trail's: ferns, brambles, mossy stones and leaf litter at the bottom of the picture, a cold light from above through a
canopy the camera never sees. The cliff is the hall's rock in daylight. `mouth.py` is the blockout's land (height
function, cliff line, the roots' courses), re-dressed; its camera checks to 0.06 game px.

**What changed in the picture, and why:**
- **The cliff** is layered rock (`Strata` in lib.py): beds of uneven thickness, each standing out or set back by its
  hardness, swelling and pinching out along the face, a few broken by joints, a softer bed weathered back at its foot
  so the one below shows a ledge with moss, ferns and grass on it and ivy hanging from it; a gentle dip to the west, the
  face's big forms (buttresses, bays, a few deep cracks), damp streaks below the ledges. The first tests had every bed
  jointed and undercut end to end, and read as a wall of masonry. The rock is grey, a breath warm: the hall's
  violet-grey, under the teal sky and the cool grade, came out periwinkle.
- **The mouth** is cut out of the face: a round top on upright jambs, a lip of rock standing proud round it and turning
  in at its edge, so the rock's thickness catches the light. The face's grid squares inside the opening are dropped and
  the corners left inside are slid out onto the edge (without that, the edge is a staircase). No bed stands out over
  the opening: from the camera's height a projecting bed's straight edge hid the arch's round top. Behind it, a vault
  of the same rock bends away to the left and falls into black: the mouth is dark inside. Fallen stones of the same
  rock stand at the jambs' feet, off the walk.
- **The roots.** On the face, a web of them, as over the entrance of Gizamaluke's Grotto: thick and thin, sunk in
  the rock with a damp dark stain round them, meandering down from the forest above and gathering over the opening,
  where they go in under its top; thin ones spread out across the beds and end; one comes down beside the opening
  to the ground. Three thick roots straight down the face read as poles leant on the cliff; eight read as a cage.
  A curtain of rootlets hangs in the opening, short over the walk. Out of the mouth, the blockout's five roots cross
  the clearing, half sunk and dipping in and out of the earth (paint only, the walk stays flat), with dead grass
  along them.
- **The read at the west edge** is a root as thick as a man's waist heaved up out of the earth in an arch: moss on its
  back, the clods it lifted at its feet, a ring of dead grass, and a small pool of sun on it. It is the end of a root
  that crawls out of the mouth along the clearing's west side.
- **The boulder** (piece 11) is two blocks fallen from the cliff, of its rock, moss over the top, ferns at its foot.
- **The camp:** a ring of sooty stones on an ash bed with charred logs, embers and a pot; an A-frame tent of grey
  canvas turned toward the fire, with a bedroll, a pack, a spear and a bow (moved 100 in from the frame's edge,
  where the blockout had it cut); the fallen log, its broken end pale; and a lantern on a crooked stick at the save
  moogle's spot.
- **The light** is the trail's: a pale sun from high behind the camera's right, through a canopy the camera never
  sees, a teal fill from overhead, and a cool fill from far behind the camera for the cliff's face (near, it lit the
  boulder and the ferns by the camera twice as bright as the cliff). Two gaps let the sun through: onto the arch
  root, and a small one on the roots above the mouth. Larger pools on the face read as white paint, one near the
  camera lit a fern neon, and pools on the floor read as puddles. A thin haze, lit only by the sun, fills only the
  west corner, so no shaft crosses the mouth.
- **The floor** is packed earth, grey, a breath brown (grey-olive went teal, like concrete), with dark damp soil at
  the cliff's foot and ash round the fire. Grit, pebbles and leaves on the walk are few and close to the earth's own
  colour: more, or paler, read as confetti.

**The lamps.** The fire and the lantern are the only warm light, and they are additive layers, not paint: the scene
renders twice, lamps on and lamps out (`--lamps 0`: no flames, no point lights, dark glass, cold embers), and
`finish.py --unlit` makes the plate from the lamps-out render and one light layer per lamp from the difference. Each
is cut to the lamp's reach (from `out/mouth/lights.json`, which the scene writes), stands at the depth of the lamp's
foot, and uses the additive shader `PSX/FieldMap_Abr_1`; `wire.py` adds them to the scene file (the scene file owns
`[[layers]]`). A character in front of the fire covers its glow; one behind it has the glow added over him. Vivi's
house used the same shader for one full-picture light layer at z 100, over everything, characters included; that
suits lit windows in a wall, not a fire a character walks round. Two things made the layers work: the difference is
taken from the toned renders before the grade (graded, the value match squashed the flames), and it is masked to each
lamp's reach (unmasked, render noise made it touch 40% of the picture; masked, 8%).

**The grade is the trail's, eased.** The brief's mood rooms are two Evil Forest rooms and the entrance of Gizamaluke's
Grotto: dark, blue-green, no warm hues. Three grades on the same renders, side by side (`out/mouth/grades_art.png`):
the trail's cold split tone (`--warm -0.6`) turned the floor icy blue and pushed R minus B in the lights to -22.5,
marked low and outside the game's band; the hall's neutral one (`--warm 0.0`) made the floor read as earth but put R
minus B in the lights at -1.0 and in the shadows at 0.3, both marked high, with 8.9% warm hues; halfway
(`--warm -0.3`) keeps both R minus B rows near the band and the forest cold, and is the one used. A green gain of 1.05
instead of the trail's 1.1 brings the strongest saturation (the ivy on the face) from 59.1 to 57.3, inside the band.

**The occlusion audit:** the blockout fails it: 71 spots over 2% of a character, up to 20%, all inside the
mouth, where its curtain of roots and its rim stones were in the plate in front of the walk into the cave. On the art
pass no reachable spot is over 2% (`--inset 80`; the worst is 1.1%, at the floor roots in the mouth). Without the
inset, 24 spots at the walk's very edge are over 2%: the ring cut round the fire (its stones stand nearer than a
walker could, if he stood on the cut's edge) and the ferns at the bottom corners; the engine keeps a walker 80 inside
the edge, so nobody stands there.

**The front pieces**, cut from the passes render and read by depth: inside its filled outline, the mouth (10)
has 1.9% that is not the piece, all of it farther than the piece (the gaps between the hanging rootlets and between
the roots over the lip), 0.01% nearer; the boulder (11) 0.15%, single pixels. Cut from the hazy render they would
have been 9.9% and 37%: the haze fills the west corner, where the boulder stands. The mouth's foot is at depth 2158
and the door into the cave starts 70 units behind it (depth 2173), so, like the Old Road's giants, the lip covers a walker
only once he is in the door's zone, leaving. Behind the boulder a walker stands 60 depth units behind its foot.

**What the check says** (against Evil Forest 253 and 261 and Gizamaluke's Grotto 701): one row is marked, warm
hues, 3.0% against a band of 0 to 0.1: the fire and the lantern, which the brief asks for, and the plate alone (lamps
out, no light layers) is 1.1% (the lit sides of the roots on the face, the tent's poles, the bramble canes, the dead grass). Middle value 22.8,
saturation 27 (the strongest tenth 57.3), R minus B -11.1 in the lights, 15% flat blocks. Two rows are just outside
the mood band without a mark: R minus B in the shadows, -0.8 (the band tops out at -1.9; the game's runs to 8.7), and
the share above value 80, 0.1% (the band starts at 0.6): the brightest thing in the picture is the fire, and it is
small.

**In the game:** deployed in place to 31607 (`deploy_field.py --id 31607 --name HM_MOUTH`); the revert is
`tools/scroll_out/revert_deploy_31607.py`. `HM_ROOM=mouth` walked it through the harness, 7 of 7 checks, no engine
errors: the spawn; behind the boulder, which draws over Zidane up to his shoulders; the arching root, where the read's
"!" comes up; up into the mouth as far as the door's zone allows, Zidane dark against the throat; in front of the fire,
where he covers its light; behind it, where the flames are drawn over his legs; and the save moogle's spot by the
lantern, where the save's "!" comes up. The picture, the walkmesh and the characters' feet line up in every frame; the
Lost Hunter stands by the fire and the moogle by his tent. A 1-pixel dark line runs down the boulder piece's right
edge, where its box ends over the floor (below, *In the game*).

**Left for this room:** the lit sides of the roots on the face are the largest warm thing in the plate; a greyer
bark would bring the warm row nearer the band. The boulder's mossy top, lit by the whole sky, is still the brightest
thing in the west corner. The floor is a wide even expanse, with no big shape in it but the roots and the fire. The
one shaft (onto the arch root) is faint after the finish, as on the road. The lip covers a walker only in the door's
zone; covering him short of it would move the door, a plan change. The owner has not looked at it yet.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/mouth/followup_before_after.png)

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/mouth.py -- --tag art --haze 0 --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/mouth.py -- --tag nolamp --lamps 0 --haze 0 --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room mouth --tag art --unlit nolamp --passes nolamp --warm -0.3 --warm-gain 1.0 --green-gain 1.05 --sat-bias 8 --haze 0.15 --clarity 1.0 --stroke-clarity 0.35 --soften 0.5
    py studies/village-cave-campaign/artpass/occlusion.py --room mouth --tag art --passes nolamp --inset 80
    py studies/village-cave-campaign/blockout/run.py --room mouth --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/mouth/flat_art.png studies/village-cave-campaign/HM_MOUTH/hm_mouth.field.toml --brief studies/village-cave-campaign/out/mouth/paint_brief

A second look, after both neighbours had theirs: the trail's east end now shows this cliff's layered rock behind its
giant trunks, and Glowworm Hall, one door in, is lit blue-green by its glowworms. The camera, the plan and the front
pieces' indices and places are as they were. The first pass's picture is kept as `out/mouth/flat_art_pass1.png`. The
route is the first pass's (a lamps-on and a lamps-out render, `finish.py --unlit`, one additive light layer per lamp),
the grade's flags unchanged, with one difference: the renders have no haze (`--haze 0`), so the lamps-out render also
gives the cut its index and depth passes and the third render is not needed. The lamps-on render takes 1 minute 20
(0.45 million faces, 160 samples), the lamps-out one 47 seconds, the finish about 1 minute; four half-size tests
(24 to 32 samples, 30 seconds each with a 16-second finish) came first, and the 160-sample pair was rendered once.
Nothing was added to `lib.py`.

**What the critique found** (`out/mouth/scratch/critique.md`), ranked:
1. The mouth was a flat black hole. Nothing said what the cave is, and the hall behind it is now full of glowworms.
2. No value structure on the cliff: one even pale grey from its foot to the top of the frame and from edge to edge,
   the largest and palest thing in the picture.
3. The floor was a wide even expanse (the first pass's own note), dotted evenly with pebbles that read as confetti,
   with no way trodden in it.
4. No forest in the forest's last room: not one trunk.
5. The ivy on the face was head-sized saturated leaves, confetti at game size.
6. The boulder's mossy top was the brightest, mintiest thing in the west corner (the first pass's note).
7. The tent's canvas was the palest thing after the fire.
8. The story's dark way lanterns (the road has two, the trail two) stopped short of the cave.
9. (The first pass's notes) the roots' lit sides are the plate's largest warm thing; the one shaft is faint; the lip
   covers a walker only in the door's zone.
10. One layer a piece, and the boulder's 1-px edge line.

**What changed:**
- **The cave shows what it is.** Deep in the throat, past the door's zone, the hall's first glowworms hang on the
  walls (176, small, thicker the deeper in), three small clusters of its blue crystals stand at the walls' feet, and
  two faint blue-green lights find the rock and the floor past the bend; the throat's rock no longer falls to black
  at once. They are the cave's own light, in the plate, lamps on or out. The first tests had 600 larger glowworms
  from the opening inward: the camera sees the throat's walls edge on, and they ran together into two flat cyan slabs
  on the jambs.
- **A trodden way.** The floor has two ways worn in it, paler and bare: up from the trail to the mouth, and off to the
  camp and the save moogle. Off them the earth is darker and going green, with thin short grass creeping in (it stops
  short of the roots, where the grass is dead, and of the fire). Half the pebbles are gone.
- **The cliff is shaded** up the face (half as bright at the top of the frame) and toward the frame's sides, in its
  own colours, so the light sits on the hollow and the mouth. Its ivy leaves are a quarter smaller and darker.
- **The wood comes up to the cliff:** one of the trail's giants (`lib.giant_trunk`) stands at the cliff's foot at the
  west edge, west of every walk, its trunk leaving the frame, ivy on it. Its roots point away from the arching root,
  which stays the Bellroot's.
- **The last way lantern,** the trail's bent post with its dark lantern, stands right of the mouth, north of the walk.
- **The boulder's** rock and moss are darker (the wood's shade, not the cliff's sky); **the tent's** canvas is older
  and greyer, so the fire is the palest thing in the camp.
- **No haze.** The first pass's haze filled a box over the west corner, lit evenly; with the cliff shaded, the box's
  east edge showed as a straight line down the face beside the mouth. The shaft onto the arching root, faint before,
  is gone with it.

**The lamps and the slices.** Neither front piece carries a lamp: the fire and the hunter's lantern stand in the
plate, and their light layers (fire 151 by 140 game px, lantern 70 by 105; together they touch 7.4% of the picture)
stand at their ground spots' depths, 1787 and 1868, as before. So both pieces are sliced and nothing is kept whole.
The mouth (10) is 25 layers in 20 depths (137 by 143 game px, depths 1991 to 2169), the boulder (11) 8 layers (70 by
78, depths 1589 to 1654): 33 front layers where there were 2. The art folder is 5.4 MB. The build's wrap-line guard
is silent.

**What the check says** (against Evil Forest 253 and 261 and Gizamaluke's Grotto 701): one row is marked, as before:
warm hues, 2.5% against a band of 0 to 0.1 (3.0 on the first pass): the fire and the lantern. The darkest value 6.4,
the shadows 11.2, the lower quarter 16.0, the middle 22.8, the upper quarter 34.5, the lights 48.1, the brightest
62.4; 7.3% below value 10 and 0.1% above value 80 (the band starts at 0.6, unmarked, as before); saturation 28.8 (the
strongest tenth 54.7, 57.3 on the first pass); R minus B -10.5 in the lights and -0.9 in the shadows (the band tops
out at -1.9, unmarked, as before); value step 4.2; hard steps 14.6%; flat blocks 9.4% (15 on the first pass); detail
at one game pixel 3.2; detail finer than a game pixel 2.8.

**The occlusion audit:** no reachable spot over 2% (`--inset 80`: 0 of 2837 spots, 624 offending pixels, the worst
spot 1.1% of a walker, at the floor roots in the mouth, as on the first pass). The glowworms and the crystals are
past the door's zone or on the walls; the giant and the way lantern were tested with `lib.occluder` as they were
placed.

**In the game:** deployed in place to 31607 (`deploy_field.py --id 31607 --name HM_MOUTH`; no relaunch, the id is
registered). `HM_ROOM=mouth` walked it through the harness, 14 of 14 checks, no engine errors, on the first try; the
frames are in `.harness-runs/20261208-140459-probe/shots/` (a sheet of them: `out/mouth/ingame_sheet_followup.png`).
`probe.py` has seven more trips for this room. Each piece from both sides, where the walk allows:
- **The boulder (11).** Behind it, as close as the walk's west edge allows, it covers him to the shoulders, and no
  part of him shows through its outline. South-east of it all of him is drawn over it. No line runs down its edge
  (the first pass's cut had the 1-px line; the ring mends it).
- **The lip (10).** In the mouth, short of the door (z 930), at the middle and by each jamb's foot, and before the
  lip, all of him is drawn over it, his feet over the roots that spill out of it: he stands south of its foot at
  every one of those spots. Nobody gets behind it short of the door's zone; it covers a walker only as he leaves, as
  before.
- **The lamps.** Both glows show in every frame. South of the fire he covers its light; north of it the flames are
  drawn over his legs. South of the lantern's spot he stands before its stick and covers it; north of it he stands
  clear, the lantern lit beside him. The save's "!" comes up at the moogle.
- **The way lantern** (the plate's): he stands under it, all of him before the post.
The picture, the walkmesh and his feet line up in every frame, and no seam shows on either piece. The glowworms and
the crystals show in the mouth from every spot on the upper screen. The owner has not looked at it yet.

**Still weak:** the throat's crystals read as two or three flat blue blobs and the glowworms as a few specks, the
most saturated things in the picture; it says "something glows in there", not "a hall of glowworms". The giant is
cut by the frame's left edge, a dark slab with large ivy leaves on it more than a tree. The thin grass off the ways
is speckle at game size, with a few stray pink and yellow flowers. The cliff's middle band, round the mouth, is as
pale as it was and its beds are big blocks. The way lantern's post is pale and thick, a crook, and its lantern a
small barrel (the road's fault too). There is no shaft of sun at all now. The roots' lit sides are still the plate's
largest warm thing, and the warm row is still marked. The lip still covers a walker only in the door's zone. The
harness's spot north of the lantern ends 167 from the save moogle, nearer than the 245 the other routes keep; he
stood there, once.

### Root Stair (31609)

![the blockout and the art pass](out/depths/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_DEPTHS/hm_depths.field.toml --mood 703 706 1400 --out studies/village-cave-campaign/out/depths/paint_brief
    py studies/village-cave-campaign/artpass/occlusion.py --room depths --tag blockout --inset 80
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/depths.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room depths --tag art --warm 0.06 --warm-gain 1.25 --green-gain 1.1 --haze 0.08 --sat-bias 5.5
    py studies/village-cave-campaign/artpass/occlusion.py --room depths --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room depths --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/depths/flat_art.png studies/village-cave-campaign/HM_DEPTHS/hm_depths.field.toml --brief studies/village-cave-campaign/out/depths/paint_brief

The render takes about 4 minutes (0.42 million faces, 160 samples; the scene builds in about 10 seconds), the finish
under 1. A 24-sample test at full size took about 1.5 minutes, and 14 of them were run.

The room is Glowworm Hall one floor down: the same layered rock, crystals, glowworms and roots, darker and deeper. The
floor stays the plan's (flat), so the descent is the switchbacks and the picture has to sell the drop. `depths.py`
keeps the blockout's camera and ground plan and builds the land round them anew: the walk hangs on the walls of a dark
shaft where it runs along them (the back wall under the hall's tunnel, the west wall, the east wall) and is a rib of
rock across the shaft where it does not. Its camera checks to 0.04 game px.

**What changed in the picture, and why:**
- **The shaft.** Its walls are one face of the hall's rock (`Strata`), along a line drawn round the walk, with the
  hall's tunnel cut into the back wall. The rock is darker than the hall's and falls to black with depth, with
  flowstone streaks and stains where roots ran. The first tests had most beds jointed and read as padded masonry;
  fewer joints, flutes and crags made it rock.
- **The ledge.** Every edge of the walk that is not a wall is a cliff: a face of the same layered rock hung under the
  lip (`face_strip` along the traced outline of the walk), with calcite streaks and a dark groove under the lip,
  fading into black below. The floor is pale grey-brown rock, earth worn into it where feet go, dark and damp at the
  walls' feet. The walk is paler than anything round it: in the early tests walls and floor were one value and the
  path did not read against the drop.
- **The bridge** is a great root (`great_root` in lib.py), the blockout's flat brown span made a round body of
  furrowed bark about 600 wide, wider than the 440 of the path, 300 thick at mid-span and swelling to 440 where it
  grips the rock at both ends; its crown is worn pale where feet go, its underside darker. Lesser roots run braided
  along its flanks and sink back into it at the ends (where they stood up, they read as fence posts). Twenty-two
  rootlets, six of them thick, hang from its underside with glowworms among them, and a faint teal light under it
  shows its round section against the dark. A narrow pale light from high above lands on the crown. The void shows
  beside it and under it: a crystal on the lip beside it lit the gap and was moved, a crystal on the face behind it
  was moved west of it, and the mist sheets that first hung under it read as planks and now lie only far down in the
  south. Roots gripping the lips at its ends read as stakes and were taken out.
- **The spur** crosses to the island on a second, smaller root of the same kind, and the island is held in six roots
  that come over its rim and down its faces; a second narrow light from above lands on it.
- **The roots thicken going down:** thin ones meander down the back wall from the hall above; more and thicker ones
  come over the lower lips and down the cliffs; the low arch at the bottom is wrapped in them. The first cliff roots
  read as pipes, beams and posts; anchored on the lip, slanting down the face, flattened against it, half sunk and
  darker, they read as roots.
- **The low arch** (piece 10) is two posts of rock and a lintel, three dark roots over the lintel and down the posts,
  a curtain of rootlets under it, and through it a faint warm breath from the Root Chamber below.
- **The column** (piece 11) is a stalactite grown down to a stalagmite: fluted, knobbed, pale calcite at its waist,
  three roots spiralling round it, from the top of the frame to its foot on the island's edge. The piece is now the
  column's full height (75 by 428), where the blockout's was its lower part (69 by 271).
- **Crystals** are the hall's blue prisms, at the walls' feet and on the cliff faces below the lips (`crystals(axis=)`
  grows them out of a face), so they light the drop from within. Their light is paler than they are: a strong blue
  turned every lit pixel blue. The ones on the side walls are set as high as they must be not to stand in front of a
  walker (the occluder test); at the walls' feet they hid 16% of a walker.
- **Glowworms**, nine clusters on the walls and more under the roots. The first test had 26, and read as a starfield.
- **Dripstone:** stalactites rooted in the cliff faces and under the lips, stalagmites only where they fit under the
  camera's line to the walk. Free-standing bosses of stalactites read as shelves and funnels.
- **The light** is all the cave's: no daylight. A faint neutral fill (the first tests' was nine times as strong, and
  the shaft read as a lit room), the two narrow lights on the roots, the hall's light down its tunnel at the top, the
  crystals and glowworms, and the warm breath under the arch.

**No light layers.** Cliff Hollow's lamps are additive layers because a character walks in front of them and behind
them. Nothing lit here stands where a walker can pass behind it: the crystals and glowworms are on the walls and under
the lips, off the walk, and the Root Chamber's glow is a soft wash in the plate. So the plate carries the light.

**The grade is the hall's, warmed a little.** The brief's mood rooms are two of Gizamaluke's Grotto's caverns (703,
706) and a Fossil Roo cavern (1400); Fossil Roo's earth makes their band warmer than the hall's rooms. Three grades on
the same 24-sample render, side by side (`out/depths/grades_t8.png`): the hall's (`--warm 0.0 --warm-gain 1.0
--green-gain 1.05`) left warm hues at 5.1% (the band starts at 8.0) and R minus B in the lights at -8.1, marked low; a
warm one (`--warm 0.12 --warm-gain 1.5 --green-gain 0.95`) made the floors sandy, warm hues 33.9% and R minus B in the
shadows 0.4, marked high; halfway (`--warm 0.06 --warm-gain 1.25`) put every row in the band, and is the one used. A
green gain of 1.1 and `--sat-bias 5.5` bring the strongest tenth of saturation (the crystals) from 31.5 to 33.3,
inside the band (it starts at 31.8).

**What the check says** (against Gizamaluke's Grotto 703 and 706 and Fossil Roo 1400): no row is outside the mood
rooms' band. Middle value 12.9 (the hall is 27: this is the darker room), 33% of the picture below value 10,
saturation 21.7 (the strongest tenth 33.3), 12.2% warm hues, R minus B -5.8 in the lights and -0.6 in the shadows, 51%
flat blocks.

**The occlusion audit:** the blockout passes it (`--inset 80`: no spot over 2%, the worst 0.5%), and so does the art
pass (no spot over 2%; the worst is 1.6%, inside the hall's tunnel by its west jamb). Without the inset, 29 spots at
the walk's very edge are over 2%, the worst 41.5% at the tunnel's slot, where nobody stands.

**The front pieces**, read by depth: inside its filled outline, the arch (10) has 2.33% that is not the piece, all of
it farther than the piece (the gaps between the roots and between the rootlets), 0.00% nearer, 0.07% single pixels;
the column (11) has none. Just short of the Root Chamber's door a walker stands about 100 depth units behind the
arch's foot, and it covers more than half of him. The column covers a walker only on the island's south-east, and all
of that is inside the chest's reach: the chest's body reaches 160 and Zidane's 96, so he stops 256 from it and never
stands where the column would be drawn over him. The blockout's column, at the same place, covered no spot he can
reach either (at most 7.7% of him, all inside the chest's reach).

**In the game:** deployed in place to 31609 (`deploy_field.py --id 31609 --name HM_DEPTHS`); the revert is
`tools/scroll_out/revert_deploy_31609.py`. `HM_ROOM=depths` walked it through the harness, 5 of 5 checks, no engine
errors: the spawn on the landing under the hall's tunnel; on the great root's crown in the middle of the break, the
void and its hanging rootlets and glowworms under him; the east turn; on the island, 270 north of the chest, where the
chest's "!" comes up; and just short of the Root Chamber's door, where the arch draws over Zidane up to his shoulders.
The picture, the walkmesh and his feet line up in every frame. Two 1-pixel dark lines show (below, *In the game*): one
down the column piece's left edge, the height of the picture, crossing the chest, and one along the arch piece's top
edge. In the game the root's flat crown and its near flank are parted by a dark crease along its length, so from the
camera it can read as two logs side by side.

**Left for this room:** the column covers nobody (above); covering a walker means moving
the chest or the column, a plan change. The root's crown and near flank should read as one body: the crease
(probably the braided flank roots' shadow) wants softening. The ledge's floor is one even pale grey across all four legs, and the upper walls, with their crystals
and glowworms, are busier than the bottom of the picture. The descent is still the switchbacks: the floor is flat (see
*What is left*). The owner has not looked at it yet.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/depths/followup_before_after.png)

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/depths.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room depths --tag art --warm 0.0 --warm-gain 1.0 --green-gain 1.05 --haze 0.08 --sat-bias -3 --violet 0.6 --value-pos 0.15,0.15,0.2,0.25,0.35,0.45,0.6
    py studies/village-cave-campaign/artpass/occlusion.py --room depths --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room depths --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/depths/flat_art.png studies/village-cave-campaign/HM_DEPTHS/hm_depths.field.toml --brief studies/village-cave-campaign/out/depths/paint_brief

A second look, after the hall above it had its follow-up (thousands of blue-green glowworms) and with the Root Chamber
below it as it is (amber light, great roots, packed earth, violet shadows). The stair is the way from the one to the
other, and the picture now says so. The camera, the plan and the front pieces' indices and places are as they were.
The first pass's picture is kept as `out/depths/flat_art_pass1.png`. The render took 3 minutes 31 seconds (0.47
million faces, 160 samples) with other sessions busy on the machine and 43 seconds without, the finish under 1; five
half-size tests (24 samples, about 30 seconds each, 10 for the finish) and two full-size ones for the audit (24
samples, 1 minute 30 each) came first, and the 160-sample final was rendered twice (the second after the first
in-game frames, below).

**What the critique found** (`out/depths/scratch/critique.md`), ranked:
1. The picture did not carry a walker from the hall to the chamber: one even cold grey from top to bottom, nothing of
   the hall's glowworms above, nothing warm below. The warm breath under the arch (one faint lamp) could not be seen.
2. The glowworms were the first pass's: a few dozen large white dots, as many at the bottom as at the top.
3. The crystals were flat cyan cut-outs, the most saturated things in the picture, the same at every level, and one
   stood beside each end of the bridge and pulled the eye off it.
4. The way on could not be read: the low arch (piece 10) was a dark mass in the bottom-left corner.
5. The great root read as two logs (the first pass's own note).
6. The floor was one even pale grey on all four legs (the first pass's note): nothing to follow.
7. The bottom of the picture was murk: mist that read as a scribble, plain dark walls, and no roots thicker than the
   ones at the top.
8. The column (piece 11) was a dark slab against the right edge.
9. No value plan: tunnel, bridge and arch should be the eye's three stops, and none was.
10. The front pieces drew a 1-pixel line each and the arch covered a walker only to the shoulders (one layer a piece).

**What changed:**
- **The descent is in the picture** (`descent()` in `depths.py`: 0 on the first leg, 1 on the last; the glowworms,
  the crystals, the roots' bark and the floor all hang on it).
- **Above, the hall.** About 2,200 small glowworms on silk threads, in two brightnesses, in drifts under the beds that
  stand out of the shaft's walls: thickest round the hall's tunnel and on the back wall, fewer on each leg down, none
  from the third leg on; more under the tunnel's vault, where they come from, a drift on the cliff under the first
  leg, the last of them under the great root. Each drift throws the hall's blue-green light on the rock and a faint
  glow in the air (`lib.halo_disc`, as in the hall). The light down the tunnel and the narrow light on the great root
  are the hall's colour now.
- **The crystals** are the hall's follow-up's: deeper blue, shaded facets (the glow in them is a fifth of what it
  was), smaller, 10 clusters where there were 19, biggest under the hall and none below the third leg. The two beside
  the bridge's ends are gone.
- **Below, the chamber.** Six great roots in the Root Chamber's amber bark come up out of the dark under the low legs
  (`build_deep_roots`): out of the west wall and across under the island, up between the last leg and the island to
  grip the third leg's lip, down from the island, down the east wall past the column, and two thinner, darker ones
  higher up. All of each is below the walk's level, so none can stand in front of a walker. The roots over the lips,
  on the island, on the arch and round the column turn from the hall's dark grey-brown to the chamber's bark going
  down. The mist sheets are gone.
- **The amber.** The lamp-stone's light comes through the arch (a lamp beyond it and one in its opening, onto the
  last leg's floor and the west wall) and up out of the deep (three lamps far below the lips, on the cliff faces and
  the great roots from underneath), with a glow in the air before the arch and low in the void. The rootlets under
  the lintel are thin: thick ones, lit from behind, read as fangs.
- **The great root is one body.** It was not the flank roots' shadow. `lib.great_root` multiplied the whole radius by
  the factor meant to keep the bumps off the crown, so the crown sank into a trough 124 below the walk and a walker
  crossed on air between its two shoulders: the two logs. It is mended (only this room draws great roots), the crown
  is flatter (`p_top` 3.4), the bark's uv seam is underneath (`seam=`; it was a dark line along the near flank), the
  braided root on the near flank is gone, the ends narrow into the ribs (the east end showed past the rib's lip like
  a sawn log), and the bark is paler under its light.
- **The floor** has a trodden line, a pale ribbon down the middle of every leg with the floor darker toward its
  edges, and turns from the hall's grey rock to the chamber's packed earth going down.

**The grade** is no longer the first pass's. That one was warmed to bring warm hues into the mood band; the scene
has its own amber now, and under the warm grade the bottom half went orange. It is the hall's follow-up's grade (cool,
the darks pulled low in the mood band with `--value-pos`, so the falloff into the dark stays), with more violet in
the shadows (`--violet 0.6`, toward the Root Chamber's) and the saturation bias at -3. Three were compared on a
full-size test (`--violet 0.3 --sat-bias 0`; this one; this one with `--warm 0.03 --warm-gain 1.1`): the first and
third left the strongest tenth of saturation at or over the band's top.

**What the check says** (against the same three rooms): no row outside the mood band. The darkest 2.6, the middle
11.8, the brightest 39.2, 38.7% below value 10, saturation 30.2 (the strongest tenth 50.2), 24.8% warm hues (it was
12.2), R minus B -5.3 in the lights, value step 1.8, flat blocks 49.4%, detail at one game pixel 1.4. Two rows are
marked high: R minus B in the shadows, 0.6 (the band ends at -0.1, the game's at 8.7): the amber in the dark at the
bottom, which is the pass's point; and hard steps, 4.6% (the band ends at 3.8, the game's at 25.0): the glowworms.
One row is a hair under the band without a mark: the darkest value, 2.6 (the band starts at 2.7).

**The occlusion audit:** no spot over 2% (`--inset 80`; the worst is 1.6%, inside the hall's tunnel by its west jamb,
as on the first pass). The first full-size test flagged that jamb at 6.0%: glowworms on the tunnel's walls at a
walker's height. They hang under its vault now, over his head on screen. Without the inset, 29 spots at the walk's
very edge are over 2% (the worst 41.5%, at the tunnel's slot), as on the first pass, where nobody stands.

**The front pieces** are cut with depth slices: the arch (10) 178 by 102 game px in 13 slices (27 layers), the
column (11) 74 by 427 in 21 slices (25 layers), 52 front layers in all. Neither carries a lamp with a light layer, so
both are sliced. The build's wrap-line guard is silent.

**In the game:** deployed in place to 31609 (`deploy_field.py --id 31609 --name HM_DEPTHS`; no relaunch, the id is
registered). `HM_ROOM=depths` walked it through the harness, 10 of 10 checks, no engine errors; the frames are in
`.harness-runs/20261208-145056-probe/shots/` (a sheet of them: `out/depths/ingame_sheet_followup.png`). `probe.py`
has five more trips for this room: the first leg under the hall's glowworms, the island's east edge beside the
column, the low leg's middle over the great roots, and the last leg's west and east edges under each end of the arch.
The picture, the walkmesh and his feet line up in every frame; on the great root he stands on its crown.
- **The edge lines are gone.** The first pass's frames had a 1-pixel dark line down the column piece's left edge,
  the height of the picture and across the chest, and one along the arch piece's top edge. Neither shows in any
  frame.
- **The arch (10)**, behind it as close as the door lets him (the door's zone starts 440 north of the arch's foot;
  he stands 110 short of it, 550 from the foot), in the middle and at the walk's west and east edges: it covers him to the neck
  at the west edge and to the shoulders in the middle and at the east edge, and nothing of him shows through its
  outline. His head is above the lintel on screen, as on the first pass: that is the picture's geometry (the lintel
  is 700 up, 550 south of him), not the sorting. Nobody can stand in front of it: its foot is past the door.
- **The column (11)** is still stood behind by nobody: at the island's east edge the chest's body stops him at
  (769, -1458), and there he is left of the column on screen, clear of it. Its foot is off the island to the south,
  so nobody stands in front of it either. Its slices change nothing a walker can reach; they would matter if the
  chest moved.
- A first run of the same ten trips (`.harness-runs/20261208-144119-probe/`, 10 of 10) showed the root-island and
  the spur's root sunk into the amber cliff behind them, the chest on a dark lump. Their light was put back up, the
  spur's crown made paler and the deep lamp under them lowered; the picture was rendered, cut, checked and deployed
  again (the numbers above are the second render's; it took 43 seconds on a quieter machine) and the trips re-run.
The owner has not looked at it yet.

**Still weak:** the island and the spur read better than on the first run but are still the muddiest part: brown
roots on brown earth before a brown cliff, and the spur's root is hard to tell from the cliff under the third leg.
The amber on the cliff under the third leg is an even wash, more a lit wall than a glow from below, and the great
root that comes up the middle of it is a straight post. The column is a flat amber-brown slab cut by the frame, and
covers nobody. The low arch reads as a lit hollow under roots, seen from above, more than as a doorway, and a walker
is always behind it and never under it. The walk's outline is stepped where the third leg meets the west wall (the
floor's 14-unit grid, as on the first pass). The glowworms are specks of one size at game scale and their hard edges
mark the check's hard-steps row; the side walls nearest the camera are dark slabs. The third leg's floor is still
paler and greyer than what is round it. The descent is still the switchbacks: the floor is flat (see *What is left*).

### Root Chamber (31610)

![the blockout and the art pass](out/lair/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_LAIR/hm_lair.field.toml --mood 707 704 308 --out studies/village-cave-campaign/out/lair/paint_brief
    py studies/village-cave-campaign/artpass/occlusion.py --room lair --tag blockout --inset 80
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/lair.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room lair --tag art --warm 0.0 --violet 0.8 --warm-gain 1.4 --green-gain 1.0 --haze 0.0 --sat-bias 5.5 --value-pos 0.1,0.12,0.18,0.28,0.42,0.52,0.55
    py studies/village-cave-campaign/artpass/occlusion.py --room lair --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room lair --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/lair/flat_art.png studies/village-cave-campaign/HM_LAIR/hm_lair.field.toml --brief studies/village-cave-campaign/out/lair/paint_brief

The render takes a little over 2 minutes (0.20 million faces, 160 samples; the scene builds in about 10 seconds), the finish
under 1. A 24-sample test at full size took under 1.5 minutes, and six were run.

The boss room, and the owner's note for it was the arena: the fight the room starts is staged on its own battle map
(BBG_B316, *The boss arena*), baked from a battle variant of this room's blockout and given a careful look-pass, so the
field picture has to read as the same room. `lair.py` keeps the blockout's camera and ground plan and builds the land round
them anew on the blockout's numbers (the chamber's disc, the throne's spot, the arch's line, the knuckles' notches, the
lamp-stone's place and size, the wall's profile, its low front). Its camera checks to 0.04 game px.

**What it carries from the arena:**
- **Grey-violet layered rock** (`Strata`, as on the Root Stair): one face hung along a wall line that runs up the tunnel's
  west side, round the chamber (standing back in an alcove for the throne) and down the east side, vertical at its foot
  and leaning back 520 by 2600, as the blockout's wall did. Toward the camera it may stand no taller than the camera's line
  over the walk behind it, nor than the blockout's low front: there it is a lip, a bank of the same rock reaching back from
  it with blocks fallen on it. The colour is a breath bluer than the arena's rock: under the stone's amber it lands
  grey-violet (redder, it went mauve and beige). The crack network of the hall's rock material is turned down
  (`mat_cave(cracks=0.3)`): with the beds, it read as masonry.
- **Amber roots with lengthwise bark that ride the wall** (the arena's climbers): thick and thin, meandering up out of the
  floor's edge, a third of their radius proud of the rock and sunk into it at the foot, the rock dark and damp round each;
  cross-roots binding them; four great roots from above the back wall. Far from the stone they are darker in their own
  colour too, so the walls do not carry the light.
- **Roots creeping out over the floor's rim**, half sunk, low enough to lie under a walker's feet.
- **Packed earth with patches and drying cracks** (`mat_earth`, the arena's floor grain). Cracks round every plate read as
  paving; now only some of the plates' edges have opened, in broken lines.
- **Spikes and rubble at the wall's foot** where they hide none of the walk, and **cool crystals** in the walls, deep
  violet-blue (paler, they went white under the light), at the blockout's four places and the arena's extra ones the field
  camera sees.
- **The throne**: a braid of five roots rising up the alcove's wall and opening out over it high up (seven close ones read
  as one smooth pod), two arms each side curling forward to the bowl, tendrils hanging over the stone (looping down to the
  bowl, they read as a birdcage).
- **The lamp-stone** at the blockout's spot and size: a clean sphere, pale gold at its heart, amber, ember at its rim
  (`mat_orb`: the blockout's emitter drew a flat white disc, as the arena's first one did), and a warm glow round it
  (`halo_disc`, additive and see-through to the passes).
- **The three-strand root arch** (front piece 10, the same foot): three roots braided into one arch, parting at its feet
  into roots that grip the floor and spread along the tunnel, away from the walk. The tunnel widens at its mouth (the wall
  line stands back 185 there), so the feet stand on floor. Its face is turned from the stone, so a faint cool light from
  down the tunnel models it.

**What it fixes of the arena's flaws** (the arena itself is unchanged): the **flared feet** read as boots there; here a
root's foot divides into tapering roots that spread over the floor and sink (`root_flare`; long thin ones read as claws,
two short blunt ones as a foot). The **bowl** was a plain lathe; here it is woven: eight roots looping under the stone from
side to side and crossing, a rim coiled round a turn and a half, fingers curling up round the stone's lower half (none
across its face: one there read as a tusk). The **dark slit under the nest**: here the nest is a low mound of the floor
itself (the plan cuts it out of the walk), the stem's three twisted roots go down into it, and roots coiled on it spill over
its edge onto the floor.

**The falloff.** The blockout's even exposure came from its light as well as its finish, and the first tests were even
too: the walls face the stone, so a lamp strong enough to light the floor lit them brighter than the floor it grazes, and
the amber roots on them carried them. The light now is the stone's own (weaker to everything but the camera), a lamp in
front of it for the throne, a warm spot from above pooling on the floor before it, a weak violet fill from above for the
room's ambient, and a cool glimmer down the tunnel. Then the finish: its value match is one tone curve for the whole
picture, so it keeps the values' order, but it pulls each percentile onto the middle of the mood band, and on these renders
it lifted the darkest 2, 10 and 25% from 0.4, 2.4 and 7.7 to 6, 9 and 12: the edges went mid-grey. `finish.py --value-pos`
(new, off by default) pulls the darks low in the band and the lights to its middle; `--violet` (new, off by default) leans
the shadows violet as the arena's grade does, the hue only, each pixel's value kept.

**No light layers.** A light layer is drawn over a walker who stands behind the lamp and under one in front of it. The
lamp-stone sits in the throne's alcove beyond the walk's north edge (the nest is cut out of the walk), so nobody can stand
behind it: every walker is in front of it and would be drawn over the layer exactly as over the plate. The crystals are on
the walls, off the walk. So the plate carries the light, as on the Root Stair.

**The grade.** The brief's mood rooms are two of Gizamaluke's Grotto (its exit, 255, and the bell chamber, 254: a lit
centrepiece in a dark round room, the nearest thing to this one) and an Ice Cavern waterfall (94): cool and teal. This room
is amber by design, so it is graded warmer than the hall and the Root Stair, toward the arena's own look. Four grades on the
final render, side by side (`out/lair/grades_art.png`): the hall's and the Root Stair's lift the darks (the darkest value
7.0, 14% of the picture below value 10) and turn the rock beige; the violet lean (`--warm 0.0 --violet 0.8 --warm-gain 1.4
--green-gain 1.0`) brings back the grey-violet rock and the violet shadows (R minus B in the shadows -6.4); with
`--value-pos 0.1,0.12,0.18,0.28,0.42,0.52,0.55` as well the edges stay dark (the darkest 3.2, 33% below value 10), and that
is the one used. `--haze 0`: the far depth here is the throne, the picture's light.

**What the check says** (against Gizamaluke's Grotto 255 and 254 and Ice Cavern 94): two rows are marked, both inside the
game's band. Warm hues are 89.9% against a band of 0 to 30 (the game's runs to 99.9), and R minus B in the lights is 29.5
against -24.6 to -6.3 (the game's runs to 33.8): the stone's amber on the floor and the roots, which the arena established
and this room is about. The hall's and the Root Stair's grades are marked on the same two rows (94.6% and 32.0; 95.6% and
33.9, that one outside the game's band too). Every other row is inside the mood band: middle value 15.3, 4.9 in the shadows,
3.2 at the darkest, 33% of the picture below value 10, saturation 40.8 (the strongest tenth 63.2), R minus B -3.6 in the
shadows, 43.5% flat blocks (the band tops out at 44). Its last line says no row is outside the band: as on the Old Road,
read the rows.

**The occlusion audit:** the blockout flags 9 reachable spots (`--inset 80`), up to 12% of a walker, all at z -1425, just at
the arch's foot: its south strand, leaning 45 toward the camera, brought the lintel down to a walker's head. The art pass
flags none (the worst 0.3%): the crown is higher (765), so a walker under it is clear. A first test flagged one at 5%: a
thick climber's foot bulged about 40 onto the floor's rim at the east wall, and the climbers now sink into the rock at
their feet. Without the inset, 23 spots at the walk's very edge are over 2% (the worst 28%, the east wall's roots), where
nobody stands.

**The front piece**, read by depth: inside its filled outline the arch (10) has 1.0% that is not the piece, 0.94% of it
farther than the piece (the gaps between the strands and between the rootlets) and 0.09% nearer, and 0.26% single pixels.
It is 161 by 132 game px (the blockout's was 152 by 99): the feet's roots.

**In the game:** deployed in place to 31610 (`deploy_field.py --id 31610 --name HM_LAIR`); the revert is
`tools/scroll_out/revert_deploy_31610.py`. `HM_ROOM=lair` walked it through the harness, 5 of 5 checks, no engine errors.
The trips must not start the battle: the first (the arch) stays well south of the warden_wakes band, and before the others
`boss_down` (8801) is set and the room entered again, so the Warden is gone and the bands are off. The frames: the spawn
in the tunnel; under the arch into the chamber, the Root Warden standing before the throne, the lintel drawn over Zidane's
head and shoulders; the chamber's middle; by the west wall among its roots, in the violet away from the stone; and at the
throne's foot in the stone's press zone, where its "!" comes up under the stone's glow. The picture, the walkmesh and his
feet line up in every frame.

**What the arch taught: the engine depth-tests a character per vertex.** The first run stood him at z -1140, his feet 57
depth units (the kit's `cam.depth`) behind the arch's foot, and he was drawn over the lintel. His head, 440 up, is 65 depth
units nearer the camera than his feet (the camera looks down), so it stood 8 in front of the piece's plane; at -1020 it is
16 behind, and the lintel covers it. This fits every in-game reading so far: the Old Road's signpost boards, at chest
height, failed with his feet 18 behind; the gate's barrels and Cliff Hollow's boulder, which cover his legs, worked at 45
and 60; the Root Stair's arch worked at about 100. For a piece meant to cover a walker's head, his feet want to be 65 or
more behind its foot (on this camera); for his knees a little suffices.

**Left for this room:** the rock's beds on the upper walls still read a little as courses of stone; the climbing roots are
many and alike, more trunks than roots, as the arena's are; the arch, its face turned from the stone, is a dark shape more
than a braid; the floor's middle is a wide even pool of light; a walker stands behind the arch's lintel only once he is well
into the chamber (above). The stone's glow is in the plate, so when the stone is taken it still glows: the room has one
look, as the village has (see *two looks*, above). The owner has not looked at it yet.

**Re-baking the arena from this scene** (the owner's call; not done): the arena would gain the field's three fixes and its
layered rock and woven throne. But this scene is built for one camera: toward it the wall is cut down to a lip, and there
is no canopy and no back to anything; its roots are about three times the arena's triangles; and its light is tuned for a
camera looking down. A re-bake needs a `--battle` mode in `lair.py` (the wall full height all round, roots all round, the
canopy, coarser tubes) and `battle_bake.py` taught this scene's material names (rock, earth, bark, crystal, orb, halo), then
the arena's per-part grade re-tuned and a game round. The cheaper route to the three fixes is to port `root_flare`, the woven
bowl and the nest mound into the arena's own `if BATTLE` dressing in `scenes/lair.py`.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/lair/followup_before_after.png)

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/lair.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room lair --tag art --warm 0.0 --violet 0.8 --warm-gain 1.4 --green-gain 1.0 --haze 0.0 --sat-bias 5.5 --value-pos 0.1,0.12,0.18,0.28,0.42,0.52,0.55
    py studies/village-cave-campaign/artpass/occlusion.py --room lair --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room lair --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/lair/flat_art.png studies/village-cave-campaign/HM_LAIR/hm_lair.field.toml --brief studies/village-cave-campaign/out/lair/paint_brief

A second look, after the Root Stair above it had its follow-up (amber rising through its arch from this room, great
roots in this room's bark) and with the arena and the Elder's cradle as they are. The camera, the plan, the arch's
index and foot, the stone's place and size (radius 200) and the throne's shape are as they were; the arena is not
re-baked and nothing in `blockout/` changed. The grade is the first pass's, flag for flag: it was chosen against the
arena and the room still has to read as that room. The first pass's picture is kept as
`out/lair/flat_art_pass1.png`. The final render took 3 minutes 9 seconds (0.20 million faces, 160 samples; other
sessions were running tests on the machine), the finish under 1; three half-size tests (24 samples, about 35 seconds
each) and three full-size ones for the audit (24 samples, 1 minute 30 each) came first.

**What the critique found** (`out/lair/scratch/critique.md`), ranked:
1. The arch (piece 10) was a dark brown lump: the way in, a fifth of the screen in the game, with no braid and none
   of the stone's light on it (the first pass's own note), and one layer.
2. The floor was an even lit pool under one net of cracks: it read as paving, and nothing led from the tunnel to the
   throne (the first pass's note).
3. The bottom third was two near-black slabs of lumps either side of the tunnel.
4. The climbing roots were a fence of alike trunks, upright and evenly spaced (the first pass's note). They went
   nowhere, in a room whose story is that every root grew to the stone.
5. Under the bowl the throne was a pale smear, the nest's roots pale cut ends.
6. The crystals were flat pale-blue cut-outs, as the Root Stair's were before its follow-up.
7. The rock's beds read as courses of masonry (the first pass's note).
8. No story but the stone: nothing said a light was stolen, or that it had happened before.
9. The stone's glow was small and tight.
10. The stone still glows after it is taken (the plate carries it).

**What changed:**
- **Every root goes to the stone.** Nine roots run out from the throne's nest across the floor, half sunk and flat,
  wandering and branching, the longest to the tunnel's mouth (`build_veins`): they lie under a walker's feet and lead
  him, and the eye, to the throne. The climbers on the walls lean toward the throne as they climb, each by its own
  amount, and differ more in girth (30 to 72 thick, the thin ones 13 to 27; they were 36 to 58 and 18 to 30) with
  wider gaps between the big ones.
- **Dead lanterns in the roots** (`build_lanterns`, `lib.dark_lantern`): six of them hang on the back wall either side
  of the throne, each in the crook of a root that came down the rock for it, their glass dark. The lamp-stone is not
  the first light the roots have taken, only the greatest. Each is tested against the walk before it is hung.
- **The arch** is a looser braid (the strands stand 52 off its line, not 42, and are a little thinner) and the stone's
  light reaches it: a warm spot from the throne's side on its crown and the upper sides of its strands
  (`ArchRim`). Its foot and its line are the same.
- **The banks** either side of the tunnel take a weak spill of the same light on their tops (`BankSpill`), and three
  roots come over the chamber's rim and away over them, each point set on the bank's top.
- **The floor** is darker in its own colour away from the stone's pool, so the falloff starts on the floor and not
  only at the walls; its cracks are larger and come in patches (the mask is broken up), not one net; the nest under
  the throne is dark earth.
- **The crystals** are a fifth smaller and glow less than half as much from within (facets, not cut-outs); the
  spikes at the wall's foot no longer have pale calcite tips (they were white cones beside the throne); the stem and
  the nest's roots are darker in themselves (the stone is right over them).
- **The glow** round the stone is wider and fainter (the disc's radius 880 where it was 640, at under half the
  strength), and the stone shows more of its amber and ember toward its rim.
- **Not changed, tried:** thicker beds with fewer joints (item 7). The wall's shape moved with them and a great root
  beside the throne then stood over a walker at the east wall (6.8% in the audit); the first pass's bedding is back.
  A guard that cut a climber's lean wherever `lib.occluder` said it might hide the walk cut every lean to nothing and
  was taken out: the audit, not the guard, is what passes them.

**What the check says** (against the same three rooms): no row outside the game's band. Three rows are marked high.
Warm hues 90.4% (the band ends at 30, the game's at 99.9) and R minus B in the lights 30.8 (the band ends at -6.3, the
game's at 33.8) are the first pass's two (89.9% and 29.5): the stone's amber, which the room is about. New: hard
steps 9.8% (the band ends at 8.6, the game's at 25.0): the roots on the floor and the lanterns. The rest are inside
the mood band: the darkest 3.0, the shadows 4.8, the middle 15.3, the brightest 71.2, 34.5% below value 10,
saturation 39.1 (the strongest tenth 62.5), R minus B -0.5 in the shadows, 41.7% flat blocks (it was 43.5). The value
step between game pixels is 3.0 and the detail at one game pixel 2.4, each a hair over the mood rooms' (2.6 to 2.7,
2.1) and unmarked.

**The occlusion audit:** no spot over 2% (`--inset 80`; the worst is 0.3%, at the east wall's foot, as on the first
pass). The roots on the floor are low enough to lie under a walker. Without the inset, 23 spots at the walk's very
edge are over 2% (the worst 28.3%, the east wall's roots), as on the first pass, where nobody stands.

**The front piece** is cut with depth slices: the arch (10), 161 by 132 game px, in 13 slices (20 layers, depths 1379
to 1520). It carries no lamp: the stone and its glow are in the plate, 2400 behind it, and the room has no light
layers (nobody can stand behind the stone), so nothing is kept whole (`--slice-keep` is not used). The build's
wrap-line guard is silent.

**In the game:** deployed in place to 31610 (`deploy_field.py --id 31610 --name HM_LAIR`; no relaunch, the id is
registered). `HM_ROOM=lair` walked it through the harness, 13 of 13 checks, no engine errors, no battle started; the
frames are in `.harness-runs/20261208-152542-probe/shots/` (a sheet of them: `out/lair/ingame_sheet_followup.png`).
`probe.py` has eight more trips for this room: seven round the arch, all south of the warden_wakes band with the
Warden standing, and one by the east wall under the dead lanterns after `boss_down` is set. The picture, the walkmesh
and his feet line up in every frame; the roots on the floor lie under his feet; no seam or edge line shows on the arch.
- **In front of the arch** (140 south of its foot, in the middle and 150 to either side): all of him is drawn over
  it.
- **Under it** (100 north of its foot): he stands in its opening, the lintel over his head on screen, clear of him.
- **At (-30, -1140)**, 280 north of its foot, where the first pass's one layer drew him over the lintel: the lintel
  covers the top of his head now, and nothing of him shows through it. At -1020 it covers his head and shoulders, as
  before.
- **Behind each leg** (390 west and east, at the chamber's rim, 280 north of the legs' feet): the leg covers him;
  only his hair's edge and a sleeve show, outside its outline.
- With `boss_down` set the Warden is gone and the walk goes on over the bands to the chamber's middle, the west
  wall, the throne's foot (the stone's "!" comes up; it is not pressed) and the east wall.
The owner has not looked at it yet.

**Still weak:** under the bowl there is still a pale veil with streaks in it, between the bowl's rim and the nest:
the stone's own light on the stem and the alcove's foot, seen through the glow. The arch is better lit on the flat
picture than in the game's frames, where it is still mostly a dark shape, its braid read from its outline and a warm
edge along its crown. One of the banks' roots stands up in a loop at the west bank and one runs east as a straight
pole; the banks are still big plain blocks. The floor's roots are all of one kind and fan out evenly, a little like
rays. The lanterns are small at game size and all hang straight; they read as lanterns, not yet as
taken ones. The rock's beds still read a little as courses (the change was tried and taken back, above). The stone
still glows after it is taken: the room has one look. The stone itself is a flat pale disc with a soft edge at game
size. The arena is unchanged, so the field now has things the arena lacks: the roots on the floor and the lanterns.

### Hollowmere Square (31600)

![the blockout and the art pass](out/square/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_SQUARE/hm_square.field.toml --mood bv_ent bv_csk bv_abr --out studies/village-cave-campaign/out/square/paint_brief
    py studies/village-cave-campaign/artpass/occlusion.py --room square --tag blockout --inset 80
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/square.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room square --tag art
    py studies/village-cave-campaign/artpass/occlusion.py --room square --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room square --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/square/flat_art.png studies/village-cave-campaign/HM_SQUARE/hm_square.field.toml --brief studies/village-cave-campaign/out/square/paint_brief

The render takes about 5 minutes (2.5 million faces, 160 samples; the scene builds in about 35 seconds), the grade and
strokes about 2.5 more (2.1 million strokes: the canvas is twice Pond Lane's). Seven 24-sample tests were run, three at
half size and four at full size (3 to 4 minutes each).

The village's heart, where New Game starts, and the wide screen (768 game px, it scrolls). It is Pond Lane's and the
North Gate's village: the same salmon wood, round board huts under thatched hat roofs, the same sun from behind the
camera's left broken into pools by a leaf canopy the camera never sees, the same paving, grass and weeds, the same grade.
The village is dark: every lantern out, the shrine's cage empty and cold, only the Lantern Inn's windows lit. `square.py`
copies the blockout's land (its height function, the two roads' courses) and re-dresses it; its camera checks to 0.07
game px.

**What changed in the picture, and why:**
- **The shrine** (front piece 10) is the story's centre and reads first: three courses of dressed stone (`stone_ring`)
  stepping up to an octagonal pillar and capital, and on it the iron lantern-cage, empty and cold (`lantern_cage`): the
  stone's seat a cup with its claws bent open, two bars on its east side wrenched outward and one snapped. Round its foot
  a ring of dressed flags, heaved and broken on the north-east where the roots came up, two snapped roots and a churned
  hole there, and a furrow of torn paving running off north-east toward the gate lane: the way the stone was dragged, and
  the way on. Candles never lit and wilted posies on the bottom step. A pool of sun falls on it. The first stone was pale
  and read flat; it is darker now, grainy, with lichen, and moss only on its north side (on the front, the moss read as a
  green shrub).
- **The hat roofs** have more droop and crookedness than the blockout's cones (the art-pass note), each its own: the
  inn's crown has slumped over west under its own weight; the north hut's climbs in an S and flops east; the west hut's
  leans back and hooks east, into the picture; the small hut by the gate lane nods forward; the far east hut's zig-zags
  and curls west; the east hut's flops over east, its tip hanging. Every tip is inside the frame (the inn's crown clears its top
  edge, and its tip hangs 65 game px below it).
- **The Lantern Inn** (back-left) has the most character: two storeys in tiers, the round lower drum, a thatched eave
  round it (`eave`) and the upper drum standing back on it, under the largest hat in the picture, patches sewn into its
  thatch and a crooked stovepipe. Jettied out on joist ends, the first try, the upper storey was hidden by the hat's
  brim; the crown also grazed the frame's top until it came down. Its windows are the only lit ones (four below, four of
  five above), warm, with flower boxes under the lower ones, and a warm spill on the path before it (the upper storey's
  carry it: the lower ones hardly show, see *Left for this room*); its double door is
  where the plan's door is (the Lantern Inn's own room, 31603, is behind it). The sign, a painted lantern
  (`hanging_sign`), is on a post of its own at the foot of the path to the door, its arm out east: the blockout's hung
  before the door's walk, and a walker there was drawn over it; on the wall under the eave, the eave's fringe hid it.
  The eave's fringe is short over the door's path (full length, it hung before a walker beside the door, 8.6% of him).
  Two dark lanterns hang from the eave's edge (from the hat's brim, they dangled into the eave), and barrels, a crate
  and a bench stand by the walls. A lantern post on the rim beside the sign post went: one post too many.
- **The plaza** is old paving of the village's pink-tan flags, worn through to packed earth in patches (more toward its
  rim), with leaves, thatch strips blown off the roofs and weeds in the joints; the light on it is broken into small
  pools through the canopy, not one sunlit slab.
- **The huts:** five round board huts, doors shut, windows dark, a pot or two and a water butt by each door. The south-east hut is
  gone: it stood in the bottom third, cut by the frame's right edge (the gate's lesson: show a building properly or leave
  it out). The east and west huts stand further in and are smaller, so the frame does not cut them and their brims hang
  before no walk (the east one's, the first try, hung over the gate lane's east side: 96 spots, up to 29% of a walker);
  the huts either side of the gate lane moved where their brims and fringes stood before the lane's door zone.
- **The market stall** on the east rim is shut (`stall`): shutters down and barred, a striped awning sagging between its
  posts. The pump (12, `pump`) is a hand pump on a basin of dressed stones; the fence (11) a stick fence along the rim's
  south-west, one panel broken; the south-east lantern post (13) is dark, as all of them are.
- **The bottom third** is grass, low flowering shrubs and the fence only. **The back** is the forest hollow: leafy trees
  behind the huts and a pine wood rising beyond them. Up the gate road at the back right the flat backdrop showed through
  a gap; the pines come in closer there now, with undergrowth.

**No light layers.** A light layer is drawn over a walker who stands behind the lamp and under one in front of it. The
only lights here are the inn's windows, in its walls, and the walk ends at its door: nobody can stand behind them. Every
lantern is dark. So the plate carries the light, the spill before the inn included.

**The grade.** The mood rooms are the three Black Mage Village rooms the lane and the gate used (`bv_ent`, `bv_csk`,
`bv_abr`). Three candidates on the final render, side by side (`out/square/grades_art.png`): A, the lane's and the gate's
default; B, warmer lights and less green (`--warm 0.06 --warm-gain 1.5 --green-gain 0.85`), which hardly moves a row and
moves the warmth ones toward the band's bottom (warm hues 71.6, R minus B in the lights 21.9); C, crisper (`--clarity 1.0
--stroke-clarity 0.3 --soften 0.5`), which takes four surface rows past the band (value step 7.2, hard steps 30.6%,
detail at one game pixel 5.5 and finer than one 4.8, the last outside the game's band too and marked). A is used: the village is one place.

**What the check says** (against the three village rooms): no row is marked. Every value row is inside the band (the
darkest 12.5, the middle 31.9, the brightest 85.0, 0.6% of the picture below value 10), saturation 35.2 (the strongest
tenth 49.7), 73.8% warm hues, R minus B 22.8 in the lights and 2.5 in the shadows, value step 6.7, hard steps 27.9%.
Three rows sit a hair past the band's top without being marked: 4.0% of the picture above value 80 (3.9), 5.1% flat
blocks (4.6; Pond Lane is at 6.6, the Vivi house's outside shipped at 5.6) and detail finer than a game pixel 4.1 (3.9).
On a test, most of the flat blocks were in the top quarter: the wood in shade.

**The occlusion audit:** the blockout flags 3 reachable spots (`--inset 80`), up to 11% of a walker, all on the inn's
door path at z 495: its sign hung before the door. The art pass's tests flagged 96, then 36 and 26 (the huts' brims over
the gate lane, the inn's eave beside its door); the final flags 2, both just over 2%: (-1855, 495), inside the inn's
door zone (a walker there is leaving), and (-1895, 495), 35 west of it, under the eave's edge. Without the inset, 48
spots at the walk's very edge are over 2% (the worst 60%, where the walk's edge runs under the inn's eave), where nobody
stands.

**The front pieces**, read by depth (holes inside each filled outline: farther than the piece, nearer, single pixels):
the shrine (10) 6.6% (5.0, 0.9, 0.4: between the cage's bars), 93 by 173 game px (the blockout's 92 by 139: the pillar
and the cage); the fence (11) 14.2% (11.3, 1.0, 0.8: between its sticks and under its rails), 206 by 91; the pump (12)
2.8%, 47 by 64; the lantern post (13) 0.9%, 54 by 81.

**In the game:** deployed in place to 31600 (`deploy_field.py --id 31600 --name HM_SQUARE`); the revert is
`tools/scroll_out/revert_deploy_31600.py`. `HM_ROOM=square` walked it through the harness, 8 of 8 checks, no engine
errors. The once-only narration is set before the first warp (`PRE`), so
control comes straight back. The frames: the spawn on the plaza's south edge, the shrine ahead with the
Shrine Keeper and the Lamplighter either side and the Child beyond; behind the front fence on the south-west rim (its
posts and top rail reach his boots and no higher: the walk stops 250 short of it); the far west end by the west hut's
woodpile; at the inn's door, short of its zone, the upper storey's lit windows over him and the sign on its post at his
right; behind the shrine, where the pillar draws over his right half; beside the pump (it stands at his right, as
planned: nobody stands squarely behind it); beside the south-east lantern post, the Lamplighter's "!" up (the post is at
his right and covers none of him: the spot behind it on screen is off the walk); and up the gate lane between its two
huts. The picture, the walkmesh and his feet line up in every frame, and the picture holds at the game's scale (it shows
about half the canvas at a time). The harness's New Game lands on stock field 70 before the warp.

**Left for this room:** the inn's lower windows hardly show: the south-east one is behind the sign and the bench, the
south-west one behind the west hut's brim, so the upper storey's three carry the light; moving the sign post east and
the west hut's brim a little would show them. The sign's painted lantern reads as a small yellow square at game size.
The front fence and the lantern post cover a walker's feet or side at most (the walk stops short of both). The lit-village look (lanterns lit and the stone back in its cage, after `stone_returned`) is not made, as for
every village room (see the note on two looks, above). The owner has not looked at it yet.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/square/followup_before_after.png)

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/square.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room square --tag art
    py studies/village-cave-campaign/artpass/occlusion.py --room square --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room square --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/square/flat_art.png studies/village-cave-campaign/HM_SQUARE/hm_square.field.toml --brief studies/village-cave-campaign/out/square/paint_brief

A second look at the village's heart, after its neighbours (Pond Lane, the North Gate, the Lantern Inn's inside) had
their pictures. The camera, the plan and the front pieces' indices and places are as they were; the grade is the first
pass's (the village default, no light layers). The first pass's picture is kept as `out/square/flat_art_pass1.png`.
The render takes about 5 minutes (4 minutes 36 and 5 minutes 23 for the two finals; 2.5 million faces, 160 samples),
the grade, strokes and cut 2 more; two 24-sample tests were run at half size (about a minute each). The 160-sample
final was rendered twice: the second for the sign's paint, the oil cans' colour, the root's line and the way lanterns
up the lane. What the follow-up did not mean to change is the first pass's, stroke for stroke in the model: a thing
taken out is still built, into nothing (`ghost` in `square.py`), so the shared random stream runs on as it did. One
option was added to `lib.py`: `canopy(sprinkle=)`, off by default (every other room's canopy is drawn as before).

**What the critique found** (`out/square/scratch/critique.md`), judged whole and one 384-px screen at a time (west:
the inn and the west hut; middle: the shrine; east: the gate lane and the stall):
1. The inn did not burn, and it is the picture's one warm light and its point. Its lower windows were squeezed between
   their flower boxes and the eave's fringe, the south-east one behind the sign board and the south-west one behind
   the west hut's brim (the first pass's own note); the upper ones were pale discs with no bars; a pool of sun fell on
   the inn's door, so no spill showed.
2. The light was confetti: the same small dapple over the whole plaza, the shrine's pool no stronger than any other,
   fallen leaves as thick in the middle as at the rim. No big value shapes, nowhere for the eye to go.
3. The way on did not read: the gate lane was a dark dappled gap, and the furrow the stone was dragged along a short
   smear that stopped on the plaza.
4. "Every lantern is out" was not shown: three crook posts with lanterns a few pixels big, on the widest screen in
   the village.
5. The inn's sign was a brown board with a yellow square (the first pass's own note).
6. The bottom third was an empty band of grass under even dapple, on every screenful.
7. The front pieces were one layer each (the shrine's pillar, the pump and the lantern post are tall).
8. The inn was not yet the outside of its own room: 31603 is full of the lamplighters' oil cans, and none stood here.
9. Smaller: the pump reads as a plank; the stall crowds the east hut; `plate.png` is 9.4 MB.

**What changed:**
- **The inn burns.** The two lower windows a camera can see stand at 30 degrees west and 36 east of the door (they
  were at 44 both ways), clear of the west hut's brim, and are a fifth bigger; their flower boxes are lower and their
  flowers low. Every lit window is a deep orange pane with a paler heart under a cross of dark bars (`burn_windows`):
  lamps inside, not a white disc. The door has two small lit panes in its leaves and a line of light under it. The
  light the windows throw is about nine times as strong, one lamp before each window a camera sees and one low before
  the door, and the inn's front is in leaf shade: the boards round the windows, the eave's fringe over them, the
  doorstep and the first flags of the path are warm, and nothing else in the picture is. The eave's fringe is shorter
  over the door, and the door's dark lantern hangs nearer the door (it hung before the south-east window).
- **The sign** is a board sawn to a lantern's shape (a ring, a cap, a body of four painted lights and a flame, a
  foot), hung from an iron arm on a taller post of its own on the rim east of the inn, before the dark gap between
  the inn and the north hut: nothing stands before a window now.
- **The lamplighters' oil:** six cans and drums, painted and tinned, stand by the wall east of the inn's door, and a
  seventh lies on its side, empty.
- **The light** is a few big shapes. One great pool lies on the shrine and the plaza's middle (the speckle of small
  leaf shadows is thinned to a fifth inside it), one on the gate lane's mouth and two on the road beyond, one on the
  west lane's mouth, small ones on the pump and the stall. The inn's front, the plaza's south rims and the bottom third
  are in leaf shade. The fallen leaves lie against the rim, thin in the middle.
- **The way on:** the furrow runs on across the plaza and up the gate lane to its door: churned earth, flags thrown
  up along both sides, clods, and a length of root left lying in it. With the sun on the lane's mouth the lane reads
  as a road going somewhere.
- **Every lantern is out, and there are lanterns to be out:** the village's way lantern (the trail's and the road's:
  a taller bent post, stones wedged at its foot, the lantern a third bigger than the lane's) stands at five places:
  the south-east rim (front piece 13, the Lamplighter's), the west rim, by the pump, behind the shrine on the north
  rim, at the gate lane's mouth, and two on up the road past the door. One more would have stood before a walk (the
  camera's test) and was left out; three up the lane's east side, the first try, read as scaffolding against the far
  hut and went.
- **The bottom third:** a root as thick as a thigh has come up out of the grass and through the front fence where
  its panel is broken, a fork of it running off east (the root is the fence's piece, 11, so a walker on the rim
  sorts against it as against the fence); one of the rim's lantern posts lies where it fell, its lantern in the
  grass; flat stones in the grass. All of it low.

**What the check says** (against the same three village rooms): no row is marked. The darkest value 12.6, the shadows
17.1, the middle 31.9, the lights 66.1, the brightest 85.0; 0.6% below value 10; saturation 35.1 (the strongest tenth
49.5); 77.2% warm hues (73.8 on the first pass); R minus B 25.1 in the lights (22.8) and 2.7 in the shadows; value
step 6.0 (6.7); hard steps 24.9% (27.9); detail finer than a game pixel 3.6 (4.1, past the band, on the first pass).
Three rows sit a hair past the band without a mark: 4.1% of the picture above value 80 (the band ends at 3.9), 5.0%
flat blocks (4.6; the first pass had 5.1) and detail at one game pixel 4.6 (the band starts at 4.7).

**The occlusion audit** reads as the first pass's: 2 reachable spots (`--inset 80`), 2.3% and 2.2% of a walker, 355
offending pixels in all: (-1855, 495), inside the inn's door zone, and (-1895, 495), 35 west of it, under the eave's
edge (the audit's walker is a box 520 tall; Zidane is 440, and his head does not reach the fringe). Nothing the
follow-up added is flagged: the next spots are 1.2% and under 1%. Without the inset, 36 spots at the walk's very edge
are over 2% (the worst 20.4%, the gate lane's west edge at its door; the first pass had 48, the worst 60%), where
nobody stands. The build's wrap-line guard is silent.

**The front pieces** are cut with depth slices from the start (*Depth-sliced front pieces*, above; no piece carries a
lamp, so none is kept whole): the shrine (10) 91 by 171 game px in 20 depths, 30 layers; the fence and its root (11)
204 by 151 (the first pass's fence was 206 by 91) in 28 depths, 35 layers; the pump (12) 45 by 62 in 8; the lantern
post (13) 67 by 100 (it was 54 by 81: the taller post and bigger lantern) in 13. 86 front layers where there were 4.
`plate.png` is 9.1 MB (9.4): it is twice the other rooms' canvas at their bytes per pixel, and nothing is wrong
with it.

**In the game:** deployed in place to 31600 (`deploy_field.py --id 31600 --name HM_SQUARE`; no relaunch, the id is
registered). `HM_ROOM=square` walked it through the harness, 15 of 15 checks, no engine errors; the frames are in
`.harness-runs/20261208-160347-probe/shots/` (a sheet of them: `out/square/ingame_sheet_followup.png`). `probe.py` has
seven more trips for this room, each front piece from both sides as close as the walk allows. The frames:
- the spawn: the shrine ahead in its pool of sun, the Shrine Keeper and the Lamplighter either side, the fence and
  the root's hump at the bottom left, the fallen lantern at the bottom right;
- behind the front fence, and at the rim behind its broken panel where the root comes through (the rail reaches his
  boots and no higher; the root's knuckles are below him on screen and cover none of him: the walk stops short);
- the far west end by the west hut's woodpile, the west rim's way lantern over it;
- at the inn's door, short of its zone: the lit windows either side of the door and three above, the door's two
  panes over his head, the oil cans at his right, the sign beyond them;
- **the shrine from both sides:** 460 south of its foot all of him is drawn over the plinth's flags, the "!" up;
  430 and 600 north of it the pillar hides him (he is narrower than it: from 600 only his tail shows, beside the
  pillar, outside its outline; from 430 nothing of him shows). Nothing shows through the pillar or the cage;
- under the inn's sign on the north rim, all of him before it;
- **the pump from three sides:** 230 south of its foot all of him over it; 170 east of it, level with its foot, and
  200 west-north-west of it he stands beside it, clear of it (nobody can stand squarely behind it: the rim is 170
  north of it);
- **the lantern post:** 285 and 320 north of its foot, as near as the rim lets him, the post is at his right and
  covers none of him (the spot behind it on screen is off the walk, as on the first pass); the Lamplighter's "!" up
  (his body held the nearer trip 40 short of its target, inside its tolerance);
- up the gate lane, the furrow underfoot and the two way lanterns on up the road ahead.
The picture, the walkmesh and his feet line up in every frame; no seam or edge line shows on any piece. Each of the
three screenfuls holds something: the inn alight and the west hut; the shrine in its pool; the lane with its furrow,
the pump and the stall. The harness waited 3 minutes for another session's test run before the guard let it start.
The owner has not looked at it yet.

**Still weak:** the sign's painted pane comes out pale, so at a glance the sign reads as a lit lantern hanging
there, in a village where every lantern is out. The oil cans read as sacks and a can: the door's light bleaches
them. The windows are pale yellow at their hearts, not the deep orange of the inn's inside, and the inn's whole front
is a little flat under their light. The fallen lantern in the grass reads as a stool, and its post as a plank. The
pump still reads as a plank with a grey head. The stall still crowds the east hut, which the frame's right edge still
cuts. The furrow's second half is a brown track up a brown lane: it reads in the game's frames more than on the
whole picture. The way lanterns behind the shrine and by the pump stand before huts and are lost against them. The
middle of the plaza still carries a good deal of dapple. The shrine's pillar is as plain as it was. The lit-village
look is not made, as for every village room.

### Lantern Inn (31603)

![the blockout and the art pass](out/inn/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_INN/hm_inn.field.toml --mood bv_inn bv_wpn bv_csi --out studies/village-cave-campaign/out/inn/paint_brief
    py studies/village-cave-campaign/artpass/occlusion.py --room inn --tag blockout --inset 80
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/inn.py -- --tag art --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/inn.py -- --tag noglow --glow 0 --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room inn --tag art --unlit noglow --glow-linear --glow-gain 0.7 --value-pos 0.25,0.3,0.4,0.5,0.5,0.5,0.5
    py studies/village-cave-campaign/artpass/occlusion.py --room inn --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room inn --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/inn/flat_art.png studies/village-cave-campaign/HM_INN/hm_inn.field.toml --brief studies/village-cave-campaign/out/inn/paint_brief

The renders take a little over 2 minutes each (0.70 million faces, 160 samples), the finish about 1. Six tests were run at
24 samples (two at half size, three at full size, about 1.5 minutes each, and one smaller), then three pairs at 160.

The first interior: a round room cut away as Vivi's room is (`../field-painting/vivi-house/bl_room.py`) and as the
blockout stages it. The front of the wall is sawn down to a low stub so the camera sees in over it; the front wall and
the front of the roof are still there for the light, seen by no camera, with the door and the inn's south windows cut in
them, so the daylight comes in their shape. `inn.py` keeps the blockout's camera, plan, wall, sawn edge, roof profile and
beam and re-dresses the room; its camera checks to 0.06 game px.

**The story it tells.** The lamp-stone has gone dark and the lamplighters light the village by hand with oil; the inn
burns oil, the warm heart of a dark village. Every room upstairs is stacked with the lamplighters' oil cans, as the
Innkeeper says, and the cans have spilled out of them: stacked along the landing, on the stair's treads on the way up,
in rows under the stair among the barrels, a crate and a cask with a funnel, and in a crowd inside the stub either side
of the door, where the lamplighters take them from. The door at the top of the stair stands ajar on a lamplit room full
of cans. In the nook under the landing hang four of the village's dark lanterns, brought in to be filled, and the
lamplighters' long poles lean in its corner. The rooms' notice on the landing post has every line struck through; the
key board behind the counter has a key on every hook. The light is the inn's own: the hearth, the two lanterns on the
beam, an oil lamp on the counter, on the stall and on the far table, and the upstairs room through its door. The
square's sun comes in thin through the door, dappled by the canopy outside.

**It is the inside of the building the square shows** (`square.py` `build_inn`):
- **The wall:** the same upright salmon boards (`WOOD_PLANK`) and the same rope band round them. It is in the outside's
  two storeys: a plate where the upper storey starts, joist ends along it, the boards above it darker with lamp smoke.
  The stub's outside face, which the camera sees, is in the outside's weathered boards.
- **The door:** the outside's double door. Its posts are the outside's dark frame, sawn off; its two leaves stand open
  back against the stub, sawn off as the posts are (as the game's own cut-aways saw theirs), with their iron straps and
  the west one's brass ring.
- **The windows:** every one the square shows is on the drum's south half, which the cut-away saws off, so they are in
  the light shell where they are outside (the lower ones at -134 and -46 degrees, the upper storey's five round ones)
  and come in as light. A flower box hangs under each of the two front ones on the stub's outside face, as outside.
  The two at the drum's sides (-10 and -170) would stand on the wall the camera sees: the west one is where the hearth's
  chimney is and the east one behind the stall's south post at the frame's edge, so both are left as wall. Round the
  back, which the square's camera never sees, the same two kinds look out on the dark wood: a square window of the
  lower storey with its shutters open, above the stair's foot, and a round one of the upper storey.
- **The stovepipe:** the hat's crooked stovepipe comes out on its east side; the plan's hearth is on the west wall. So
  the hearth's stone chimney rises up the wall to its top, and from there an iron pipe runs round the back of the roof
  under the thatch, hung on wires from the rafters, rising to go out through the thatch at about 20 degrees, where the
  square sees it.
- **The stair** to the upper storey, its landing and the door into it.

**What changed in the picture, and why:**
- **The value structure first:** the walls at about half value, the floor paler and worn paler again on the ways from
  the door to the counter and the stall, the corners and the roof falling off into dark. The roof's underside is its
  dark lining, the rafters, the battens and the straw's ends between them.
- **The hearth** is fitted stones round an arched firebox with a fire of logs in it, a kettle on a crane, a timber
  mantel with jars, a clock, a candle and a can, and a flagged apron (inside the plan's cut). A firebox built as a solid
  block hid the fire inside it, and the opening read as a white oven; it is hollow now, with deeper orange flames.
- **The counter** is boards under a rounded top with two lanterns carved in its front panels; on it the open ledger,
  the bell, the lit lamp and cans. Behind it, shelves of jars, bottles and cans, an oil cask on its cradle with a tap
  (the first one stood in the counter itself), and the key board.
- **The stall** keeps the blockout's shape (its striped awning, its posts, its sign) and its two pieces, and sells what
  shop 96 sells: blue potions, pots of phoenix downs, green antidotes in racks, drops, screens in paper.
- **The tables** are boards in a round rim (five boards read square), with stools, mugs and a jug; the far one has a lamp,
  the near one bread on a board and a plate. **The rug** is braided rings.
- **The bottom of the picture** is the square's paving on the path from the door, worn grass either side, low flowers
  along the wall's foot and the wall's footing stones. The step stones the square has before its door read as two pale
  blobs on the paving here and are out; the low bushes either side were too tall for the bottom third and are smaller.
- **The sun** is the square's, but thinner: at the square's 8.5, and at 5, the sunlit paving at the door was the
  brightest thing in the picture, brighter than any lamp.

**Light layers: the lanterns' halos, not the hearth.** A light layer is drawn over a walker who stands behind its lamp
and under one in front. The hearth is set in the west wall and the floor behind it (the bay behind its chimney, the
counter's alcove) is cut out of the walk, so nobody stands behind the fire: the plate carries it. The two lanterns hang
from the beam over the walk, and piece 15 draws them over a walker who stands behind the beam; a glow round them in the
plate would be drawn under him, a notch cut in it where his head is, under a lantern drawn over him. So each has a soft
halo (`halo_disc`, see-through to the passes) and the halos are additive layers at the beam's depth, 2 depth units in
front of the piece. `--glow 0` renders the same scene without the halos (the lanterns' glass, flames and light stay), and
`finish.py --unlit noglow` takes the halos from the difference. The difference of the two toned renders carried the
wall's boards behind the glow and went grey-cyan over the warm wood (the tone curve's shoulder compresses the red
channel first), so `--glow-linear` (new, off by default) takes the renders' linear difference and tones it alone; its
mean in the halos is 0.7 of the toned difference's (`--glow-gain 0.7`). The layers are 67 by 61 game px each and touch
2.5% of the picture. They earn their place modestly: the lanterns hang 730 to 860 up, so their halos reach a walker only
at his hair, as far north under them as the walk goes.

**The grade.** The mood rooms are Black Mage Village's inn, weapon shop and the hut by the entrance (`bv_inn`, `bv_wpn`,
`bv_csi`), as for Vivi's room. Three candidates on the final renders, side by side (`out/inn/grades_art.png`): A, the
village default (the square's and the lane's); B, less warm (`--warm 0.04 --warm-gain 1.4`); C, the default with the
darks kept low in the band (`--value-pos 0.25,0.3,0.4,0.5,0.5,0.5,0.5`). They look alike at game size. C is used: an
oil-lit room should fall off into its corners, and it keeps the darkest values at 4.1 (A: 6.2), 8.3% of the picture
below value 10 (A: 5.8), and R minus B in the shadows at 8.2, furthest of the three from the band's top (9.4).

**What check.py says** (against the three village interiors): no row is marked. Middle value 29.7, the darkest 4.1,
11.4 in the shadows, saturation 49.3 (the strongest tenth 64.6), 96.1% warm hues, R minus B 32.0 in the lights and 8.2
in the shadows, value step 4.8, hard steps 17.4%, flat blocks 10.9% (Vivi's room was 17%). Two rows are just outside
the band without a mark: 3.8% of the picture above value 80 (the band tops out at 3.5: the lamps, the hearth's arch and
the paving in the door's sun; at a sun of 5 it was 4.1 and marked) and the brightest value, 85.4 (the band starts at
85.8). Its last line says no row is outside the band: read the rows.

**The occlusion audit:** the blockout passes it (`--inset 80`: no spot over 2%), and so does the art pass (no spot, no
offending pixel). A test flagged two spots just over 2% at the stall's south end: its counter's top board stood 30
further into the room than the blockout's, before a walker there over whom piece 14 (its foot beyond him) is drawn
under him; it is back where the blockout had it. Without the inset, 26 spots at the walk's very edge are over 2% (the
blockout: 13), the worst 48% at the stall's south end and 44% by the counter, where nobody stands.

**The front pieces**, read by depth (holes inside each filled outline: farther than the piece, nearer, single pixels):
the front (10) 0.43% (0.42, 0.01, 0), 384 by 237 game px; the counter (11) none, 103 by 93 (the blockout's 105 by 79:
the lamp and the cans on it); the near table (12) 0.20% (all farther), 92 by 84; the far table (13) 1.8% (1.6, 0.2, 0:
between the stools' legs), 72 by 79 (its lamp); the stall's halves (14, 16) 0.01% each, 67 by 176 and 85 by 160; the
beam (15) 0.27% (between the chains), 328 by 92.

**In the game:** deployed in place to 31603 (`deploy_field.py --id 31603 --name HM_INN`); the revert is
`tools/scroll_out/revert_deploy_31603.py`. `HM_ROOM=inn` walked it through the harness, 8 of 8 checks, no engine errors
(it waited out another session's test suite at the bench guard first). The frames: the spawn inside the door, the
Innkeeper behind his counter (the counter covers him to the waist), the Lamplighter, the save moogle by the hearth's fire
and the Shopkeeper behind the stall; behind the near table, its top and a stool over his legs; behind the far table, its
lamp and jug over his chest; under the east lantern, which hangs above his head, its glow faint over his hair; up to the
stall, where the Shopkeeper's "!" comes up 310 from him; in front of the counter, a "!" up (the Innkeeper is 260 away and
the Lamplighter 320: the frame does not say whose); by the hearth beside the moogle, just out of the save's zone; and
inside the stub east of the door, where the stub, its oil cans and a flower box draw over his legs. The picture, the
walkmesh and his feet line up in every frame, the front pieces draw over him where they should, and no seam or edge line
shows round the pieces or the light layers. The game shows about half the canvas at a time, and the picture holds at
that size.

**Left for this room:** the roof's underside (battens over the straw's ends) reads a little as a lattice, and the value
match lifts it nearly to the walls' value; the hearth's stones read as courses of brick. The double door is two dark
sawn leaves against the stub, the least readable of the carries. The windows the square shows come in only as light,
the two at the drum's sides are not shown, and the two round the back are new (the square never sees the inn's back).
The door upstairs is small, half behind a bundle of herbs and the west lantern's chain, and the lanterns waiting under
the landing are dark on dark. The light layers do little (the halos reach a walker's hair only). The paving outside the
door is a wide even area at the bottom of the picture. The inn looks the same after `stone_returned` (its lamps burn oil
either way; only the Lamplighter leaves), so its cans stay when the village no longer needs them. The owner has not
looked at it yet.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/inn/followup_before_after.png)

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/inn.py -- --tag art --spp 160 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/inn.py -- --tag noglow --glow 0 --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room inn --tag art --unlit noglow --glow-linear --glow-gain 0.7 --value-pos 0.25,0.3,0.4,0.5,0.5,0.5,0.5 --slice-keep hanging
    py studies/village-cave-campaign/artpass/occlusion.py --room inn --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room inn --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/inn/flat_art.png studies/village-cave-campaign/HM_INN/hm_inn.field.toml --brief studies/village-cave-campaign/out/inn/paint_brief

A second look at the inn's inside, after the Square (its outside) had its follow-up. The camera, the plan, the front
pieces' indices and places, the grade's flags and the finish line are the first pass's and the re-cut's; `lib.py` is
untouched (everything new is in `inn.py`). The first pass's picture is kept as `out/inn/flat_art_pass1.png`. A render
takes 40 to 46 seconds (0.70 million faces, 160 samples; the machine was quiet), the grade, strokes and cut a minute.
Three tests were run at 24 samples (one at half size, 17 seconds), then seven pairs at 160: the light was balanced
over four of them, and the last two came from the game's frames (the stall, below).

**What the critique found** (`out/inn/scratch/critique.md`), read as a player on a 384-px screen:
1. It did not burn. The inn is the one warm light of a dark village, and the picture was evenly mid-brown: two
   lanterns high over the room washed the whole floor alike, they lit the roof's underside as strongly as the floor,
   their glass hid the flame (two flat pale blocks), the hearth's mouth was seen side-on as a pale blank, and the
   square outside was in sun, as bright as the room.
2. The hearth was brick courses (the first pass's own note): even rows of equal blocks.
3. The roof's underside was a lattice (own note), with a wide grey stovepipe the brightest cool thing in it.
4. The double door did not read (own note): two dark slabs behind the stub read as crates.
5. It was no longer the inside of the Square's inn: the Square's follow-up moved the two front lower windows to 30
   degrees west and 36 east of the door and made them a fifth bigger, stood the lamplighters' oil by the wall east of
   the door, and put the inn's front in leaf shade with the door's light warm on the step. Here the door's paving was
   a plain sunlit band (own note).
6. The keepers' furniture: the stall was the darkest corner of the room, its top thin and dark, its lamp exactly where
   the Shopkeeper stands; both counters' tops ran under their keepers' bodies.
7. Smaller: the door upstairs and the lanterns under the landing are dark on dark; the two back windows the first pass
   invented.

**What changed:**
- **The light.** The two beam lanterns are down to about half (400 W each from 520, with a cooler fill a fifth of
  what it was) and each has a shade over it that no camera sees, as a lantern's cap is wider than its glass: their
  light goes down and out, not up into the thatch. The low lamps are stronger (the counter's, the far table's, the
  stall's; the room upstairs nearly three times), so the light is pools round lamps and the roof and the wall's top
  fall off into the dark. The lanterns' panes are deep orange with a paler heart toward the camera, as the Square's
  lit windows are. Outside, the inn's front is in leaf shade (a second layer of unseen leaves over the door's path)
  under a little more sky, and a warm light comes out through the door onto the step and the first flags.
- **The hearth** is rebuilt (`rubble`, in `inn.py`): random-coursed fieldstone, each face split again and again
  into stones of their own size, each a little out of true and standing out by its own amount, in cool greys (a warm
  grey stone came out brown, as wood, under the fire's light); an arch of eleven wedge stones round a wider mouth,
  black with soot above it; corbels under the mantel; the chimney breast in the same stone, narrower. It is turned 14
  degrees further toward the camera, so the mouth shows. The fire is bigger (nine flames on a bed of embers) and its
  light is inside the firebox: before the mouth, where the first pass had it, it bleached the arch, the kettle and
  the flames to one pale blob. The kettle is off its crane, on the apron beside the mouth.
- **The roof.** The straw runs long down the slope between four purlins, dark and close in colour, and there are
  nineteen rafters, paler than the straw, fanning up into the dark: beams, not a grid. The stovepipe is thinner and
  sooted.
- **The double door stands open outward.** Its leaves are splayed either side of the doorstep, off the walk, where
  the camera sees their inside faces whole and the door's light falls on them: the outside's boards, two ledges and
  a brace on each, strap hinges, a brass ring, the bolt on the west one; sawn off as the posts are, the cut pale.
  (Folded back against the stub's inside, the camera saw only their tops.) They are piece 10, with the stub.
- **It is the Square's inn again.** The light shell's two front lower windows are at 30 degrees west and 36 east of
  the door and a fifth bigger, with the side ones (they are in the sawn-off front, so they come in as light only, as
  before); the flower boxes on the stub's outside face are under them, lower, their flowers low. Six of the
  lamplighters' cans stand by the wall east of the door and a seventh lies on its side, empty (piece 10: they stand
  between the camera and a walker inside the stub). At the Square's sizes, 130 to 240 tall, this near the camera they
  were the biggest things in the picture, so they are the inside's cans, a little bigger. Fallen leaves lie along the
  path's edges and against the wall's foot, and the paving's edge is ragged, grass and earth biting into it.
  Not carried: the door's two lit panes (they are about 360 up, above where the leaves are sawn), and the lantern-shaped
  sign (by the Square's plan its post stands south-east of the wall, outside this frame's right edge).
- **The stall.** A lit lantern hangs under the awning over the counter, north of the Shopkeeper, so the top, the
  wares and the floor before the stall are in its light. The top is paler and 26 narrower (its back edge is 884 from
  the room's centre, was 910: the Shopkeeper stands at 926, the shelves start at 990), the table lamp is at the
  stall's south end, and a blue cloth lies over the top and down the front before him. The stall's south end is
  closed by a half door (below).
- **The inn counter's** top no longer overhangs inward (it ran to 361 from the counter's centre and the Innkeeper's
  body reaches 395).
- **The back windows** the first pass invented stay: a cool note in the warm wall, and they do the picture no harm.
  It is still the owner's call.

**The Shopkeeper, and what the game showed.** The owner's report was that the keepers "aren't properly seated
behind their desks"; the depth slices mended which is drawn over which. What was left is a picture matter, and only
the frames showed it: the stall is on the east wall and the camera looks north, straight up the aisle between the
counter and the shelves, so the Shopkeeper stood in full view to his feet BESIDE his counter. The first try was a
return on the counter, 85 south of him: in the game its top and the potions on it were drawn over his chest and his
coat and legs over its boards. The engine drew him over the layers at depths 1502 and 1511 and under the one at 1493,
with his feet at 1543: this NPC is drawn over a layer that is less than about 45 depth units nearer than his feet
(it seems he sorts about as his head does, 50 nearer than his feet at this pitch; one case, not a law yet). So the thing he stands
behind is 290 south of him and taller: a half door across the stall's south end, the way he gets in and out, 330
high, its foot at depth 1479. In the frames it covers him to the belt, his chest, arms and hat over its top: he
stands in his stall. The Innkeeper needed nothing: the counter's arc passes 110 south of him and its top covers him
to the chest.
- **Plan changes recommended.** The first was MADE afterwards, on the owner's word (`plans/inn.py`
  `LAMPLIGHTER = (-650, -130)`; rewired, built, linted, redeployed; 13/13 harness checks, frames in
  `.harness-runs/20261208-175337-probe/shots/`: the Innkeeper and the counter's middle are in the clear, the
  Lamplighter by the hearth just north of the save moogle; the `inn-hearth` trip now ends east of the save zone).
  The second is not made. As written before the move: (1) The Lamplighter stands at (-520, 60),
  due south of the Innkeeper at (-523, 523): from the camera he and his hat stand in front of the counter's middle
  and of the Innkeeper in every frame. `LAMPLIGHTER = (-650, -130)` puts him by the hearth, warming his hands (97
  inside the west bay's edge, 83 clear of the hearth's cut, north of the save zone), and the counter and its keeper
  are in the clear. (2) `SHOPKEEPER = (940, 40)`, 14 east, would centre him in the aisle between the counter's top
  (884) and the shelves (990); it is not needed.

**What the check says** (against the three village interiors): no row is marked. The darkest value 4.0, the shadows
11.3, the lower quarter 18.7, the middle 29.7, the upper quarter 44.2, the lights 63.2; 8.3% below value 10;
saturation 47.9 (the strongest tenth 62.4); 96.6% warm hues; R minus B 32.8 in the lights and 4.8 in the shadows
(8.2 on the first pass: the shade outside is cooler); value step 4.5; hard steps 16.1%; flat blocks 12.4% (10.9).
Two rows sit just outside the band without a mark, as on the first pass: the brightest value 83.9 (the band starts
at 85.8) and 3.9% of the picture above value 80 (the band ends at 3.5). The value match is one curve onto the mood
rooms' percentiles, so six grades tried side by side (`--value-pos` lower, `--match` 0.5 and 0.3, a lower exposure)
came out with the same numbers and all but the same picture: the falloff had to be put in the scene, and the grade
is the first pass's.

**The occlusion audit** (`--inset 80`): no reachable spot over 2%; one at 0.2% (53 pixels, beside the hearth's apron:
the kettle). Without the inset, 11 spots at the walk's very edge are over 2%, the worst 6.4% (the first pass: 26, the
worst 48%). The build's wrap-line guard is silent.

**The front pieces** (the beam kept whole, the rest in depth slices): the front (10) 384 by 263 game px (237: the
leaves and the cans outside) in 34 depths, 70 layers; the counter (11) 99 by 91 in 18; the near table (12) 92 by 82
in 11; the far table (13) 73 by 77 in 11; the stall's south half (14) 67 by 174 in 23 depths, 31 layers (the half
door); its north half (16) 83 by 158 in 20 depths, 24 layers (its lantern is paint in the piece: it has no light
layer, so the piece is sliced); the beam (15) 328 by 92, one layer. 166 front layers (152), and the two lanterns'
light layers as before (63 by 60 game px each, 2.5% of the picture). The art folder is 7.2 MB.

**In the game:** deployed in place to 31603 (`deploy_field.py --id 31603 --name HM_INN`; no relaunch). `HM_ROOM=inn`
walked it through the harness three times (once after each of the stall's three states), 13 of 13 checks each, no
engine errors; the last run's frames are in `.harness-runs/20261208-165804-probe/shots/` (a sheet of them:
`out/inn/ingame_sheet_followup.png`). `probe.py` has five more trips for this room, the side of each piece the first
trips do not stand on. The frames:
- the spawn inside the door: the open leaves either side of the step below him, the cans outside at the right;
- **the tables from both sides:** 370 north of the near one its pot and top are over his legs, 370 south of it all of
  him is over it; the same for the far one (its lamp and jug over his chest from behind);
- **the stub from both sides:** inside it east and west of the door, the stub, its cans and a flower box over his
  legs, the west leaf beyond them; in the doorway between the two leaves, all of him over the sill, the leaves clear
  of him either side;
- **the counter:** the Innkeeper behind it, covered to the chest; Zidane in front of it, a "!" up;
- **the stall:** the Shopkeeper behind the half door, covered to the belt, his hat under the awning's lantern; Zidane
  before the south half (a "!" up, 285 from him) and before the north half (318 from him), all of him over the
  counter;
- **the lanterns:** he stands under the east one, which hangs over his head with its glow round it; both read as
  orange panes with a bright heart, and the stall's lantern too;
- the hearth beside the save moogle, the fire in its arch (nothing pressed).
The picture, the walkmesh and his feet line up in every frame; no seam or edge line shows on any piece or light
layer. The harness waited two minutes at the bench guard once. The owner has not looked at it yet.

**Still weak:** the hearth's mouth is still pale at its heart (the flames come out cream, not orange), and its
stones are big for a hearth of its size: blocks, not quite fieldstone. The floor is still an even peach over most of
its area: the pools are there in the render and the value match flattens them. The Lamplighter stands in front of
the Innkeeper (a plan matter, above). The half door hides the Shopkeeper's legs but he is still wedged between the
frame's edge and the stall's post, as the plan has him. The cans outside the door hide the east flower box and read
as a heap of dark jugs. The Square's two lit door panes and its sign are not seen from here. The roof's rafters are
plain poles. The door upstairs and the lanterns under the landing are still small and dark. The left edge of the
picture, outside the wall by the hearth, is a pale patch of footing stones. The inn looks the same after
`stone_returned`, as before.

### Elder's House (31604)

![the blockout and the art pass](out/elder/art_before_after.png)

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_ELDER/hm_elder.field.toml --mood bv_inn bv_wpn bv_csi --out studies/village-cave-campaign/out/elder/paint_brief
    py studies/village-cave-campaign/artpass/occlusion.py --room elder --tag blockout --inset 80
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/elder.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room elder --tag art --warm 0.0 --warm-gain 1.1 --green-gain 0.85 --haze 0.08 --violet 0.2 --value-pos 0.12,0.12,0.15,0.18,0.25,0.5,0.8
    py studies/village-cave-campaign/artpass/occlusion.py --room elder --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room elder --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/elder/flat_art.png studies/village-cave-campaign/HM_ELDER/hm_elder.field.toml --brief studies/village-cave-campaign/out/elder/paint_brief

The render takes about 1.5 minutes (0.72 million faces, 160 samples, the scene's build included), the grade and strokes
about 1 more (0.84 million strokes). Nine 24-sample tests were run, four at half size (25 to 33 seconds each) and five at
full size (about 1 minute each), one of them with the candle out.

The quest giver's house, an interior seen cut-away as Vivi's room is: the front of the wall sawn to a low stub for the
camera, the front wall and the front of the roof still there for the light only (no camera sees them), with the door and
the house's south-east window cut in them. It is an old scholar's study round an empty cradle, and it is meant as the
Lantern Inn's opposite: the inn is the village's warm heart, this house went cold the day the stone was taken. `elder.py`
keeps the blockout's camera, ground plan and five front pieces and rebuilds the room round them; its camera checks to
0.05 game px.

**It is the inside of the house Pond Lane shows** (`lane.py`, `build_elder`): the outside's upright boards in its two
tiers, the salmon lower boards to the belt at 0.47 of the wall's height, the outside's rope belt, the grey upper boards
over it; the stub's outside face the lower boards' salmon on its footing stones; the door's dark frame, sawn with the
stub. The window the lane shows east of the door (-48 degrees) is in the sawn-off front, so it is in the light shell, where
it is outside, and it comes in as a patch of late sun. The hat's crooked stovepipe, which leaves the roof on its east side
(24 degrees), is the hearth's flue: an iron hood at the hearth's back, the pipe up the west wall, round the back of the
roof under the thatch and out where the lane sees it. Outside the door, the lane's yard paving and two clay pots east of
the door.

**What changed in the picture, and why:**
- **The cradle** (front piece 12) is the picture's centre (`carved_cradle`): carved rootwood, the cared-for counterpart of
  the Root Chamber's throne. A turned foot with root-toes; three roots twisted into a stem with gilt bands; a bowl with
  roots carved twining up it, its rim a carved braid (the throne's coiled rim, cut in wood), blackened inside where the
  warm stone sat; in its bottom an old velvet pad in the shape of the stone's underside, a gold cord round it; tassels
  tied to the rim; and eight carved fingers in two cupped hands, knuckled, banded in gilt, curling in over a ball that is
  not there, a gilt talon at each tip pointing at it. It is sized for the lair's lamp-stone (`ORB_R` 200, sitting 70 under
  the rim): the empty seat's middle is at (0, -530) 600 up, canvas (192, 178), and the round window glows behind it on
  screen, where the stone would have hung in the picture. The first cradle read as a goblet with a red lid; a finger in
  front of the stone's face read as a tusk, and one behind the empty seat as a stake, so the hands are at the sides; with
  fingers reaching forward, a walker beside the bowl a little in front of its foot was drawn over them (8.6% of him), so
  none now reaches nearer the camera than the foot.
- **The light tells the story:** the hearth cold (`cold_hearth`: two courses of fitted stones round a sooted firebox,
  grey ash, charred logs fallen in, the pot hung cold on its tripod), the lantern on the beam dark, the round window
  glowing with the dusk (a cool light behind it), a dim cool fill. The only warm light is the candle on the desk and the
  late, low sun lying in at the door.
- **An old scholar's house:** curved bookcases round the back wall either side of the window, full of books and stacked
  scrolls (`round_bookcase`); the desk heaped with maps of the cave (`map_heap`), an open book, inkpot and quill, a lens and
  the candle (`candle`), the Elder's high-backed chair at its north end, his notes on the stone pinned to the wall over
  it; a spyglass on the window's sill pointed north; drying herbs on the beam (11, the collar beam, its lantern dark); the
  cot along the east wall under a quilt of dull squares, a book left face-down on it, his hat and satchel on pegs over it.
- **What went:** the door leaf read as a black hole; firewood by the hearth read as stairs; a step stone at
  the door read as a boulder; a robe hung under the hat read as somebody standing there. The herb bundle in front of the
  window moved aside; the hood first sat right behind the hearth and stood in front of half its ring on screen, so it is
  smaller and a little round the wall to the north. The cot's head first stood 280 tall at the room side (a walker between it and
  the shelves stood right behind it, 6% of him); its room-side corner is cut back now and its post left off.

**No light layers.** The candle is the only lit lamp, and it lights more of the room than it looks (with it out, the west
wall and the desk lose half their light). But a light layer only does anything for a walker who stands behind the lamp,
within its reach (150 to 300 round its foot), and here nobody can: the desk and the shelves keep a walker's centre at
least 253 from the candle's foot, so a layer could only reach him with its faded rim, and in the room's first state the
Elder stands right there. So the plate carries the candle's light.

**The grade.** The brief's mood rooms are three Black Mage Village interiors (`bv_inn`, `bv_wpn`, `bv_csi`). Three
candidates on the final render, side by side (`out/elder/grades_art.png`): A, the village's default, which makes the room
warm and cheerful, the wrong house; C, darker and less warm (`--warm 0.04 --warm-gain 1.4 --value-pos 0.2,...,0.6`); and D,
cooler still, its darks pulled low in the band and the shadows leaning a little violet (`--warm 0.0 --warm-gain 1.1
--violet 0.2 --value-pos 0.12,...,0.8`). D is used: the room is dim and cold round its candle, and still in the band.

**What the check says** (against the three mood rooms): no row is marked. Every value row but one is inside the band
(the darkest 3.1, the shadow 9.8, the middle 26.0, the light 63.3, 10.4% of the picture below value 10, 3.4% above value
80); saturation 47.6 (the strongest tenth 63.8), 85.7% warm hues, R minus B 26.5 in the lights and 4.4 in the shadows,
value step 5.4, hard steps 19.6%, 10.7% flat blocks. The one row outside the mood band, not marked: the brightest value,
83.1 against 85.8 to 87.9 (every grade tried lands at 82 to 83). The window is the brightest thing and it is dusk.

**The occlusion audit:** the blockout flags 3 reachable spots (`--inset 80`), up to 8.0% of a walker: two beside the
cradle's bowl (its prongs) and one by the cot's head. The art pass's tests flagged 5 (the hands' forward fingers, up to
8.6%, and the cot's head, 6.0%); the final flags none (the worst, 1.4%, by the cot's head). Without the inset, 31 spots
are over 2%, all at the walk's very edge, where nobody stands (against the shelves, the cradle's cut and the cot).

**The front pieces**, read by depth (holes inside each filled outline, all farther than the piece: the floor between
fingers and legs): the wall stub and door posts (10) 0.3%, 356 by 233 game px (the blockout's 358 by 227); the beam
(11) 0.6%, 304 by 81; the cradle (12) 4.4% (between its fingers), 92 by 125 (the blockout's 77 by 113); the hearth (13)
3.2% (between the tripod's legs), 89 by 77; the desk (14) 1.0%, 78 by 115 (with the chair and the notes over it; the
blockout's 66 by 63). The beam's herbs and lantern hang above every walker's head on screen, so piece 11 covers nobody,
as in the blockout; the hearth's tripod and pot lean to its south-west, so 13 only reaches the feet of a walker north of
it.

**In the game:** deployed in place to 31604 (`deploy_field.py --id 31604 --name HM_ELDER`); the revert is
`tools/scroll_out/revert_deploy_31604.py`. `HM_ROOM=elder` walked it through the harness, 8 of 8 checks, no engine
errors. New Game is the room's first state: the Elder by his desk, the Apprentice on the east side; nobody was talked to
and the cradle was not pressed. The frames: the spawn inside the door, the cradle ahead between the two of them; at the
wall stub west of the door, where the door post draws over his legs; north of the cold hearth beside the Elder (its
tripod and pot, at its south-west, cover none of him); behind the cradle, where the bowl, the carved hands and the stem
draw over all of him but his hair's crown and his tail; at the desk's north end, as far as the Elder's body lets him (the
Elder stands before him on screen, and the chair covers only his side); at the round window, his head between the hands,
the bowl over the rest of him; under the beam's dark lantern beside the Apprentice (a "!" comes up: he is in the
Apprentice's talk reach; nothing was pressed); and by the cot's head. The first run ended the cradle trip 220 north of the
cradle's foot, and his hair was drawn over the back of the bowl: the engine depth-tests him per vertex, and his head is
nearer the camera than his feet, so at pitch 27 the cradle covers his head only with his feet about 270 behind its foot;
the second run stood him 280 behind it. The picture, the walkmesh and his feet line up in every frame. The co-op status
box in every frame is the co-op mod's, not this room's.

**Left for this room:** the desk (14) does its work only for a walker the Elder's body keeps from it in the room's first
state; it was not walked behind once the Elder has moved to the window or the hearth. The candle's flame is a few game
pixels. The house's south-east window is in the cut-away front, so it is seen only by the light it lets in. The lit-again
look after `stone_returned` (the Elder at ease by his hearth) would want the hearth lit and the lantern too, and is not
made, as for every village room (see the note on two looks, above). The owner has not looked at it yet.

#### Follow-up pass (Fable 5.2)

![the first pass and the follow-up](out/elder/followup_before_after.png)

    blender -b --factory-startup -P studies/village-cave-campaign/artpass/elder.py -- --tag art --spp 160 --save_blend 0
    py studies/village-cave-campaign/artpass/finish.py --room elder --tag art --warm 0.0 --warm-gain 1.0 --green-gain 0.85 --haze 0.08 --violet 0.3 --sat-bias -10 --value-pos 0.1,0.1,0.1,0.05,0.1,0.4,0.9
    py studies/village-cave-campaign/artpass/occlusion.py --room elder --tag art --inset 80
    py studies/village-cave-campaign/blockout/run.py --room elder --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/out/elder/flat_art.png studies/village-cave-campaign/HM_ELDER/hm_elder.field.toml --brief studies/village-cave-campaign/out/elder/paint_brief

A second look at the Elder's house, the last of the eleven, after the Lantern Inn (its opposite), Pond Lane (its
outside) and the Root Chamber (the stone's other seat) had theirs. The camera, the plan and the front pieces' indices
and places are the first pass's; `lib.py` is untouched (everything new is in `elder.py`). The first pass's picture is
kept as `out/elder/flat_art_pass1.png`. The cut is depth-sliced, the first time for this room. A render takes 37
seconds (0.78 million faces, 160 samples; the machine was quiet), the grade, strokes and cut about a minute. Six tests
were run at half size (24 samples, 15 seconds each) and six at full size (24 samples, 30 seconds), then two at 160.

**What the critique found** (`out/elder/scratch/critique.md`), read as a player on a 384-px screen:
1. It was not cold. The room was an even warm peach from wall to wall, the sun at the door and in the yard its
   strongest light: a cosy study in the afternoon, the inn's cousin and not its opposite.
2. The round window was a blank white disc: no dusk in it, and it threw no light.
3. The one candle did not read as the room's only lamp: a flame of a few pixels (own note), no glow.
4. The roof's underside was a lattice over a third of the picture, as light as the floor, with a wide pale stovepipe.
5. The outside competed: sunlit bright-green leaves in both top corners, sunlit paving at the bottom.
6. It was no longer the inside of Pond Lane's house after the lane's follow-up: no firewood, no barrel, no porch
   posts, and a door with no leaf whose posts read as two pipes.
7. The beam's herbs were five fresh green bunches before the shelves; the dark lantern was lost among them.
8. The cold hearth is small and half behind its hood.
9. The cut was one layer a piece, and the desk (14) had never been stood behind (own note).
10. The rug was a saturated target under the cradle.

**What changed:**
- **The light is the hour after sunset, and three lights tell the story.** The dusk comes in at the round window in
  one cool beam (a far spot a little west of north, 29 degrees up, no wider than the window; no tree of the wood
  stands in its way): it lays the window's round and its cross on the floor beside the cradle, across the rug's east
  side, and the cradle's foot cuts its edge. The candle is the only lamp lit: it stands on a brass candlestick now, a
  thick candle with a flame 12 game px tall and a halo that only the camera sees (`lib.halo_disc`), and its pool is
  the maps, the chair and the wall behind the desk. The last of the sun, low and orange, lies in at the door. The
  fill is a third of what it was and blue, so the shadows are cool; nothing lights the roof.
- **Why the scene and not the grade.** The value match is one curve onto the mood rooms' percentiles (the inn's
  follow-up found the same), so a dim render comes back as light as a bright one: six grades of one dark render
  (`--match` 0.12 to 0.85, exposure 1.5 to 3.6) were the same picture. What a pixel gets is its rank. So the floor's
  boards are old grey-brown now (the first pass's were the palest, warmest thing in the room and took the top of the
  curve), the dusk's sky lights the yard and the wood more than the room, and the room's own lights are small. The
  grade is the first pass's D with the warm gain off, the saturation a little under the mood rooms' middle
  (`--sat-bias -10`), the shadows more violet (0.3) and the middle values pulled lower in the band.
- **The round window** is the dusk: the day's last ember low behind the black line of the Thornwood and three near
  trees, rose over it, the night's blue at the top. It is behind the cradle on screen, between the carved hands, where
  the stone would be.
- **The roof** is long straw between a few purlins under nineteen rafters, grey-brown and close in colour (the inn's
  remedy, cooler); the stovepipe is thinner and sooted.
- **Outside is in the evening's shade:** a second layer of unseen leaves over the whole yard but the door's line, the
  hat's brim (the lane's, unseen) over the paving at the door, two unseen screens that keep the low sun off the wood
  behind the house, the wood's leaves blue-green, a far wall of leaves where the bare backdrop showed.
- **It is Pond Lane's house again** (`lane.py` `build_elder()` after its follow-up), as far as a cut-away shows it:
  the door's one leaf stands open outward along the wall west of the door, sawn off with the posts (its ledges, brace,
  strap hinges and iron ring seen from inside); the porch's two posts either side of the doorstep, sawn low, the
  flowering vine round the east one only; the barrel east of the door by the two clay pots; the firewood west of the
  door, three rows with their sawn ends out (lying along the stub's foot it read as a stair, the first pass). All of
  it is piece 10. Not carried: the porch's beam and the dark lantern hung from its west end, the hat and its
  stovepipe's top: all above the cut.
- **The beam** (11) has three bunches, dried to straw and dull sage, out at its ends; the dark lantern is a quarter
  bigger and hangs alone before the east shelves.
- **The rug's** rings are duller. The cradle (`lib.carved_cradle`, the lair's stone's size, the throne's shape) is
  untouched: it is the one warm, cared-for thing in a cold room.

**What the check says** (against the three village interiors): one row is marked, on purpose: R minus B in the
shadows -5.6 (the band 4.0 to 9.4; most of the game -8.3 to 8.7): the shadows are blue, where every other village
room's are warm. The rest: the darkest value 2.2, the shadows 8.9, the lower quarter 15.7, the middle 24.7, the
upper quarter 39.7, the lights 62.3, the brightest 83.2; 11.6% below value 10, 2.6% above 80; saturation 42.0 (the
strongest tenth 69.5); 61.8% warm hues (85.7 on the first pass; the band starts at 64.9); R minus B in the lights
19.1 (26.5); value step 4.5; hard steps 15.9%; flat blocks 14.2% (10.7; the band ends at 13.1: the dark wood
outside). Unmarked but outside the mood band: the darkest two values (a little low), the brightest (83.2 against
85.8, as on the first pass: a higher `--value-pos` gave 83.9 and marked the flat blocks), the warm hues, the lights'
warmth, the flat blocks. It is the one village room meant to sit at the cold edge of its mood rooms.

**The occlusion audit** (`--inset 80`): no reachable spot over 2%; the worst 1.4% (250 pixels, by the cot's head, the
first pass's). Without the inset, 24 spots at the walk's very edge are over 2% (31 on the first pass). The build's
wrap-line guard is silent.

**The front pieces**, all five in depth slices (the beam's lantern is dark and the candle has no light layer: its
light is in the plate, as before, because nobody can stand behind it): the front (10) 354 by 259 game px (the leaf,
the porch posts, the barrel, the firewood) in 30 depths, 75 layers; the beam (11) 302 by 80 in 7 depths, 14 layers;
the cradle (12) 90 by 123 in 11 depths, 13 layers; the hearth (13) 87 by 75 in 11; the desk (14) 76 by 113 in 16
depths, 17 layers. 130 front layers (5 before); the art folder is 7.1 MB.

**In the game:** deployed in place to 31604 (`deploy_field.py --id 31604 --name HM_ELDER`; no relaunch).
`HM_ROOM=elder` walked it through the harness twice, 14 of 14 checks each, no engine errors; the second run's frames
are in `.harness-runs/20261208-174527-probe/shots/` (a sheet of them: `out/elder/ingame_sheet_followup.png`).
`probe.py` has seven more trips for this room and ends in the room's last state. The frames:
- the spawn inside the door, the pool of dusk on the rug ahead and the sun's wedge under his feet;
- **the stub (10) from both sides:** inside it west of the door the west post and the open leaf are over his legs;
  inside it east of the door the east post is; on the sill between the posts all of him is over it;
- **the hearth (13):** 300 south-east of it all of him is over it; north of it, beside the Elder, the tripod and pot
  touch only his feet, as before;
- **the cradle (12):** 215 south of its foot all of him is over it (a "!": its press zone; not pressed). **201 north
  of its foot**, on the edge of its cut, as close behind it as a walker can stand, the bowl, the hands and the stem
  hide all of him: his tail shows outside the bowl and a sliver of an arm beside the stem. The first pass's one layer
  drew his head over the bowl at 220 and needed him 280 back. At the round window his head is between the hands;
- **the beam (11):** under the dark lantern, standing in the pool of dusk (a "!": the Apprentice's reach), it hangs
  over his head and covers nobody, as before;
- **the desk (14), walked behind for the first time.** `stone_returned` and `elder_quest` are set and the room warped
  into again (the hand-over wants `stone_taken`, so no cutscene starts): the Elder is at the hearth, the Apprentice
  at the east shelves. Before the desk all of him is over it. In the corner between the shelves and the desk's cut,
  beside the chair's back, the desk's corner and the chair cover him to the waist. Nobody can stand squarely behind
  the desk or the chair: the shelves' cut starts where the desk's ends.
The picture, the walkmesh and his feet line up in every frame; no seam or edge line shows on any piece. The harness
waited one minute at the bench guard once. The owner has not looked at it yet.

**Still weak:** in the game's frames the wall behind the desk is one pale orange glow and the notes pinned on it are
lost in it; the candle's flame is a white spike. The pool of dusk is pale lavender, not blue, and reads as a patch
of light before it reads as the window's (its cross is faint at game size). The window's trees are three blobs. The
open door leaf, the west porch post and the door post stand close together and read as a heap of boards; the leaf is
single where the lane's door has a round top (above the cut). The barrel and pots are the brightest warm things at
the bottom (the sun's last pool). The cold hearth is as small as it was, and its ash still does not read. The floor
is an even violet-grey away from its three lights, and the shelves are evenly lit. The wood outside is dark and
plain, and a strip of sunlit trunk is still in the top-right corner. The south-east window is not seen at all
now: its patch of sun on the cot is gone under the evening's leaves. The room looks the same after
`stone_returned` (no lit-again plate, as for every village room).

## Splitting an art pass between a cloud session and this PC

The middle of an art pass (the modelling, the renders, the grade and strokes, the layer cut, the occlusion audit) reads
nothing of the game install, so it can run in a Linux cloud session, several rooms at once in several sessions, while
this PC keeps the steps that need the install or the game. This was checked in a clean copy of the tracked files (no
`out/`, no extracted templates) under a Python audit hook that logs every file a step opens. The hook did flag reads of
the install when it was pointed at one, and over the whole lane it flagged none: `wire`, `cams`, the blockout render
and finish, the art-pass render, `finish.py --targets`, `occlusion.py`, the rewire, `lint`, the layout probe and
`check.py --targets`. `build` needs the kit's templates, which are extracted from the install (it stops without
them), and the deploy and the harness need the game.

| Step | Where | Needs |
|---|---|---|
| The paint brief (`brief.py`), its targets (`--export-targets`) | this PC | the install (the mood rooms' art) |
| Modelling, renders, grade and strokes, cut, occlusion audit, rewire, lint, layout probe, check against the targets | cloud | Blender 5.1, numpy, scipy, Pillow; the targets file |
| Build, the check's side-by-side sheet, deploy, the harness | this PC | the install, the game |

### Once: the cloud environment

- **Setup script.** The environment needs Blender 5.1.1 (the version on this PC, so the same renderer) for Linux,
  headless, with the X11/GL libraries its binary links, linked as `/usr/local/bin/blender`; and numpy, scipy and
  Pillow. `tools/cloud_artpass_setup.sh` does all of it, but it cannot be pasted into the environment's setup
  script: a setup script holds at most 100 lines of at most 200 bytes each, and the file is longer. So the setup
  script (it runs as root on Ubuntu 24.04, after the checkouts are cloned) does one of two things:
  - **Calls the repository's script.** The setup script starts in the directory that holds the checkouts:

        bash Dream-World-IX/tools/cloud_artpass_setup.sh || echo "WARNING: art-pass setup failed"

    Keep the `|| echo`: a setup script that fails stops the session from starting, and this one fails in a session
    without the Dream-World-IX checkout, or when no mirror serves Blender.
  - **Carries a short inline version.** The owner's personal cloud environment "Dream-World-IX" does this, in 23
    lines: Blender 5.1.1 from `mirror.clarkson.edu`, checked against its sha256, unpacked under `/opt` and linked as
    `/usr/local/bin/blender`; the X11/GL libraries; `numpy<2.5`, scipy and Pillow. A step that does not work prints
    a warning and the session still starts.

  In a session, `bash tools/cloud_artpass_setup.sh --check` says what is there. `blockout/run.py` takes `$BLENDER`,
  then `blender` on the PATH; also set `BLENDER=/usr/local/bin/blender` in the environment's variables (the owner's
  environment does).
- **numpy.** The cloud image ships numpy 2.5.3, and numpy 2.5 removed `np.cross` on 2-D vectors, which `wire` used
  (`ValueError: Both input arrays must be (arrays of) 3-dimensional vectors`). `blockout/planlib.py` now writes
  those cross products out by hand, so `wire` runs under any numpy: under 2.5.3 it writes every room's walkmesh,
  `scene.toml`, plan and camera byte for byte as under 2.4.6. The square's whole lane ran under 2.5.3 too
  (its CPython steps with numpy's deprecation warnings raised as errors), and its art's occlusion audit found the
  same two spots as below. Both setups still pin `numpy<2.5`, the version the lane was measured on. The Blender steps use Blender's own numpy (2.3.4 in Blender 5.1.1), not this one, and
  every `np.cross` they make is on 3-D vectors: every room's blockout and art-pass scene was built with each call
  logged, and none took a 2-D vector.
- **Network:** download.blender.org answers a script with a browser challenge (HTTP 403). The script downloads from
  Blender's official mirrors instead and checks the file against the release's sha256, pinned in the script. The
  mirrors are not on the environment's default allowlist: add one (`mirror.clarkson.edu`, `mirrors.ocf.berkeley.edu`,
  `ftp.nluug.nl` or `ftp.halifax.rwth-aachen.de`) to its allowed domains. On the first cloud run,
  `mirrors.ocf.berkeley.edu` and `ftp.nluug.nl` were refused and `mirror.clarkson.edu` served the file. The owner's
  environment allows `mirror.clarkson.edu`, and the repository's script now tries it first. PyPI and the Ubuntu
  archive are allowed already.
- **The code must be on GitHub:** a cloud session clones from there.

### On this PC, first: the targets

    py studies/field-painting/brief.py studies/village-cave-campaign/HM_ELDER/hm_elder.field.toml --mood bv_inn bv_wpn bv_csi --out studies/village-cave-campaign/out/elder/paint_brief --export-targets studies/village-cave-campaign/out/elder/targets.json

For a room briefed already, `py studies/field-painting/brief.py --from-brief studies/village-cave-campaign/out/elder/paint_brief --export-targets studies/village-cave-campaign/out/elder/targets.json`
slices the existing `brief.json` and reads nothing else. `targets.json` (about 2 KB; the square's is 2,244 bytes) is
the part of the brief that the grade and the check read: for each number, the band the mood rooms span and the band
most of the game sits in (`style.json`'s, already folded into the brief), the canvas size, and each mood room's folder
name with its two quarter values. Its export leaves out the boards, the mood pictures, the palette and the accent colours. The game's art stays
on this PC. It grades exactly as the brief does: the square's final render, graded in the clean copy from its
`targets.json`, gave a plate pixel-identical to the committed one, and `check.py` prints the same table from either.
How the file reaches the cloud lane is the owner's call (below).

### In the cloud: one room, one session, one branch

The commands use the Elder's House (31604) as the example; another room takes its own key, folder and id. With the
targets file at `studies/village-cave-campaign/out/<key>/targets.json` (Python is `python3` here):

    python3 studies/village-cave-campaign/blockout/run.py --room elder --only wire,cams,render
    python3 studies/village-cave-campaign/artpass/occlusion.py --room elder --tag blockout --inset 80
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/elder.py -- --tag t1 --spp 24 --res 50 --save_blend 0
    blender -b --factory-startup -P studies/village-cave-campaign/artpass/elder.py -- --tag art --spp 160 --save_blend 0
    python3 studies/village-cave-campaign/artpass/finish.py --room elder --tag art --targets studies/village-cave-campaign/out/elder/targets.json
    python3 studies/village-cave-campaign/artpass/occlusion.py --room elder --tag art --inset 80
    python3 studies/village-cave-campaign/blockout/run.py --room elder --only rewire,lint,probe
    python3 studies/field-painting/check.py studies/village-cave-campaign/out/elder/flat_art.png --targets studies/village-cave-campaign/out/elder/targets.json

- **`--only wire,cams,render`, not `finish` as well.** `run.py`'s finish is the blockout's. On a room that has had its
  art pass it writes the blockout picture over the committed `art/plate.png` and front pieces. The art pass's own
  finish puts them back later, but a lane that stops in between leaves the blockout in the art. The blockout's
  occlusion audit needs only `render_blockout.npz`, `plan.npz` and `cam.json`, which these three steps write.
- **A fresh clone's `wire` keeps the layers.** `out/` is gitignored, so a fresh clone has no `pieces.json` or
  `light_layers.json` (finish.py writes them). `wire.py` used to rewrite the room's `scene.toml` without its front
  pieces and lights. It now keeps their boxes from the committed `scene.toml` and says so (`note: no
  out/square/pieces.json: 4 front piece(s) kept ...`). `ff9mapkit/tests/test_artpass_cloud_split.py` checks that a
  fresh clone's rewire gives back every room's committed `scene.toml` unchanged, and that it does not without the
  carry-over.
- **The renders are on the CPU.** `bl_block.py` asks for a HIP GPU and keeps the CPU when there is none. The log says
  which (`render device: CPU: no HIP GPU found; 4 CPU threads`). Measured on the first cloud run (the square, 2.5
  million faces, on a 4-vCPU Linux session):

  | Step | Cloud, 4 vCPUs | This PC |
  |---|---|---|
  | Setup script | 3 min 52 s (3 min 17 s of it the Blender download) | |
  | Blockout `wire,cams,render` | 3 min 46 s | |
  | Test render, 24 samples, half size | 2 min 22 s | 92 s on 4 CPU threads, the GPU hidden (19 s building the scene, 71 s rendering); 54 s on the RX 6600 (34 s rendering) |
  | Final render, 160 samples, full size | 18 min 23 s | about 5 min on the GPU |
  | `finish.py --targets` | 1 min 57 s | |
  | The rest (occlusion, rewire, lint, probe, check) | seconds each | |

  Its occlusion counts and check table matched this README's (the art: 2 spots, (-1855, 495) at 2.3% and
  (-1895, 495) at 2.2%).
- **What the lane commits and pushes on its branch:** the room's script (`artpass/<key>.py`, and any new builders in
  `artpass/lib.py`), `<ROOM>/art/` (plate, front pieces, light layers), the rewired `<ROOM>/<room>.scene.toml`, and
  the room's section here: what changed and why, the check's table, the occlusion counts, the grade used. Nothing in
  `out/` (renders, flat pictures, `pieces.json`, the targets). `walkmesh.obj` and the plan change only when the
  floor moves.
- **It does not build, deploy or run the harness**, and it cannot see the room in the game.
- **Several lanes at once:** each on its own branch, touching its own room's files and its own section here. Two lanes
  that both add builders to `artpass/lib.py` will meet at the merge, so merge the lanes one at a time.

### Back on this PC: the hand-back

    git fetch origin <the lane's branch>
    git merge FETCH_HEAD
    py studies/village-cave-campaign/blockout/run.py --room elder --only rewire,build,lint,probe
    py studies/field-painting/check.py studies/village-cave-campaign/HM_ELDER/art/plate.png studies/village-cave-campaign/HM_ELDER/hm_elder.field.toml --brief studies/village-cave-campaign/out/elder/paint_brief
    py tools/deploy_field.py studies/village-cave-campaign/HM_ELDER/hm_elder.field.toml --id 31604 --name HM_ELDER
    HM_ROOM=elder py tools/play.py studies/village-cave-campaign/artpass/probe.py

- The rewire keeps the committed layer boxes here too (this PC has no `pieces.json` for the lane's art either). It
  changes nothing unless the plan did, and can be left out.
- The check reads the plate. For a room with no light layers the plate is the flat picture: on the square, `art/plate.png`
  and `out/square/flat_art.png` are identical, pixel for pixel. For a room with light layers (Cliff Hollow, the Lantern Inn) the plate
  is the lamps-out picture, so the lit picture's numbers are the cloud lane's table. What this PC adds is the
  side-by-side sheet against the first mood room's art.
- The deploy, the harness walk and the owner's look are as in each room's section.

### Decisions for the owner

1. **Pushing.** Done: the cloud clones from GitHub, and `origin/master` has the art-pass tooling and this campaign
   (the first cloud run cloned it from there).
2. **How the targets reach the cloud lane.** One way is to commit each room's targets to the public repository at a
   tracked path (`out/` is gitignored; for example `artpass/targets/<key>.json`, given to `--targets`). The file holds
   a few dozen statistics of three named game rooms' pictures, plus the game-wide bands. `PROVENANCE.md` speaks of
   identifier numbers such as flag indices, not of picture statistics, and the provenance tripwire does not flag a
   `.json`. The other way is to paste the file into the cloud session's task, for it to write to
   `out/<key>/targets.json`, so that nothing game-derived goes into git.
3. **The network.** Done: the owner's "Dream-World-IX" environment allows `mirror.clarkson.edu`.
4. **Lane branches and pull requests.** Whether a lane pushes a branch to the public repository, opens a pull request
   there, or neither (it is the kit's own art, but each push is public).
5. **The Blender version.** 5.1.1 is pinned to match this PC; 5.1.2 is out. Moving one means moving both, so that
   a room renders the same here and in the cloud.

## In the game

Deployed with `tools/deploy_field.py <toml> --id <id> --name <NAME>` into `FF9CustomMap`, then driven by
the in-game test harness (`py tools/play.py studies/village-cave-campaign/blockout/walk_all.py`):

- **Every arrival** (29 entrances in 11 rooms): the room loads, control comes back, and the player
  stands on the planned spot, 0 units off in every case. The square's once-only entry narration plays.
- **Every door** (20): walked over the room's own deployed walkmesh into the door's zone. Each one lands
  in the right room, on the right entrance's spot (0 off). The gate's road door opens once
  `elder_quest` is set. 102 checks, none failed.
- **The Elder's hand-over:** entering with `stone_taken` set plays the four-box thanks ("Received 1000
  gil and an Ether."), reloads the room, and leaves `stone_returned` set and `stone_taken` clear. The
  Elder stands at the hearth afterwards.
- **The boss:** walking into the Root Chamber starts battle 31611 HM_WARDEN on its own map, BBG_B316
  (`blockout/probe_arena.py` photographs it): the stock opening sweep plays through the chamber and
  settles with Gizamaluke in front of the root throne and the lamp-stone's glow. Zidane alone (105 HP) against Gizamaluke: the
  stand-in enemy is as hopeless as expected.
- **Every frame was reviewed** against the room's planned overlay, one reviewer per room with two
  skeptics per finding. What survived:
  - **Fixed: the inn's counter NPCs.** Placed off the floor behind their counters, the Innkeeper and the
    Shopkeeper were both drawn at one spot on the open floor. The engine snaps every actor whose pathing
    is on onto the walkmesh each frame and resets one with no triangle under it
    (`FieldMapActorController.UpdateActiveTri` -> `ResetPos`). Each now stands on a walkmesh island of
    its own (`Plan.island`), and the harness reads both exactly on their spots.
  - **Fixed in the engine (`memoria-patches/s174-first-entry-field-width.patch`): the first-entry
    width.** On the first entry into a room after a room of a different width (the two wide rooms,
    square and trail, against the rest), the background sat 22 screen px (7 field px) off the characters
    for the whole visit; a second entry was right. Every custom room entered from a room of another width
    was affected, not only these. The background is placed inside the scene load with the half field
    width the PREVIOUS room's frames left behind (199 after a 768 room, 192 after a 384 one), and the
    custom-id width fallback read the previous room's camera while the new room loaded. s174 records the
    new room's camera width as soon as the scene has parsed it and recomputes the widths before the
    background is placed. `blockout/probe_width.py`, frames compared with the second entry: -22 / +22 px
    before, 0 / 0 px after, in both directions.
  - **Fixed: the 1-pixel dark line along a front piece's edge** (the Old Road's trees, Cliff Hollow's boulder,
    the Root Stair's column and arch). It was always on the edge OPPOSITE the one the frame cuts: the engine loads
    each layer's PNG as one texture with Unity's defaults, bilinear and wrap mode REPEAT
    (`AssetManager.LoadTextureGeneric` sets neither), so a piece's edge texels blend with its opposite edge's, and
    a piece that is opaque along the frame's edge drew that edge's dark down its far side. The cut (`artpass/finish.py` and `blockout/finish.py`) now keeps a
    clear ring one game pixel (4 texels) wide round every piece, and the pieces already cut were given it in place
    (the Root Stair, the North Gate, the Old Road, Thornwood Trail, Cliff Hollow, Glowworm Hall and the Inn's
    blockout; Pond Lane's pieces were clear already), all redeployed. In the game (the Root Stair, frames before
    and after at the same spots) the column's line, 288 to 598 dark pixels down one screen column, and the arch's
    line across Zidane's head are gone. A co-op status banner shows in every
    frame; it comes from the co-op mod folder, not these rooms.

## The first playthrough's notes

The owner played the campaign through on 2026-12-08 and sent six notes (`HANDOFF.md` has their words). Four are
fixed; the boss's entrance (note 2) and its battle model (note 3) are open.

| note | what was wrong | the fix |
|---|---|---|
| 1 | the Elder's choice typed on slowly | a kit default: every choice window pops fully drawn, as all 1,313 of stock's do (`instant`, `ff9mapkit/docs/FORMAT.md`) |
| 4 | the Warden stood until the stone was taken and the room re-entered | the battle's `after` table raises `beaten` when the battle returns, and his `die` branch removes him |
| 5 | leaving without the stone brought the fight back | the same `after` table sets `boss_down`; the second walk band that used to set it is gone |
| 6 | a save moogle's talk ended with the save screen | a kit default: a moogle's menu comes back after the save and only Cancel ends it, as stock field 300's does (`ff9mapkit/docs/SAVEPOINT.md`) |

**Checked in the game** by `blockout/check_fixes.py` (`py tools/play.py studies/village-cave-campaign/blockout/check_fixes.py`),
19 of 19 checks, 2026-12-08:
- *The choice.* A frame 6 frames after the Elder's window opens shows the whole prompt and both rows. The control is
  his reply to "Not yet.", ordinary dialogue, photographed 6 frames after it opens: it reads "I understand. But".
- *The moogle (Cliff Hollow).* Save, Yes, the save screen, Cancel out of it: his menu is up again with the same
  text; Cancel there gives control back.
- *The boss.* A New Game party cannot win the stand-in fight, so the win is checked on a TEST COPY of the room: the
  same files with `battle = 31611` swapped for stock scene 67 (the first Evil Forest battle), deployed at scratch id
  31690 and reverted after the run. Before the fight the Warden is listed at (0, 330) and `boss_down` is clear, and
  it is still clear when the battle starts. After a won fight: `boss_down` is set, no actor is listed there, control
  is back, the walk to the throne goes straight through where he stood, and the throne gives the stone. With the
  stone "left" (its two flags cleared), a second visit walks over the band and no battle starts.
- *The real room.* With `boss_down` set the Warden is absent; with it clear he stands and the walk in starts
  battle 31611.

To make the test copy again: copy `HM_LAIR/` somewhere outside the repo, change the battle to 67 and drop the
`[[battle_bgm]]` block, `py tools/deploy_field.py <copy>/hm_lair.field.toml --id 31690 --name HM_LAIRT`, run with
`HM_PARTS=B`, then `py tools/scroll_out/revert_deploy_31690.py`. Once the boss is beatable (note 3) the copy is not
needed: point part B at the real room.

## What is left

**To check in a playtest** (what the harness cannot judge):
- Feel, framing and art. Front-piece depth sorting while walking, especially the inn's split stall and
  the two foreground trunks on Thornwood Trail, which hide the player for a few steps either side of
  the bridge on purpose.
- **Talking across counters (HM_INN).** The two counter NPCs are about 220 units from the nearest spot
  you can stand. In the art pass's harness frames a "!" comes up at the stall (310 from the Shopkeeper) and in front of
  the counter (260 from the Innkeeper, 320 from the Lamplighter), so the reach covers both; neither has been pressed.
- **After the boss:** the Warden is removed when the battle returns (see *The first playthrough's notes*).
  On a LATER visit an [[on_entry]] removes him: check that does not flash. And check the war cry reads
  before the swirl. (Winning the real fight needs a beatable boss first.)

**Known shortcuts in the logic:**
- **The lit shrine (HM_SQUARE)** is read by walking up to it, in the scene that ends the story. Two press
  events on one zone would starve each other (the engine gives a press to the first zone that contains the
  player), and an [[event]] cannot retire its press zone when a flag is set. So after `stone_returned` the
  shrine's old press spot still shows "!" and does nothing once the ending has played. Better: give
  [[event]] the `retire_flag` option [[mechanism]] already has.
- **The Warden's two public flags,** `wake` = 14867 and `beaten` = 14868, are allocated by the behavior
  compiler and copied into the room's event and [[on_entry]] by hand. If the [behavior] block changes,
  re-read them with `ff9mapkit behavior compile`. (The battle's `after` table names `beaten` by name.)
- **Hand copies from the plan:** chest and save-point positions (HM_TRAIL, HM_HALL, HM_DEPTHS, HM_INN,
  HM_MOUTH) and the ending's zone (HM_SQUARE) are copied by hand into the field.toml. A scene.toml joins
  only npc, gateway, event and marker rows by name. Both files carry a comment saying they must move together.
- **The Child (HM_SQUARE)** has one line, so she still asks why the square is dark after the ending.

**For the art pass** (on top of the general notes above):
- (Done in their art passes: the hat roofs' droop and crookedness, in Pond Lane, the North Gate and the square; the
  violet-black falloff away from the stone in the Root Chamber, and the shafts of low sun through the Thornwood canopy. The value match had evened the chamber's falloff out too: `finish.py
  --value-pos` keeps it.)
- (Fixed in their art passes: Glowworm Hall's night-sky tunnel, and the Root Stair's bridge, which read as a
  brown stretch of path and is now a great root over the drop; its follow-up made the root one body, where it read as two logs.)
- **Pond Lane (31601), after its follow-up pass:** the open water is the picture's flattest part (7.0% flat blocks, the one marked row; painted reflections would carry it); the boat's hull and the bucket are pale in the sun; the firewood by the Elder's door reads as stones; hut 2 is cut by the frame's right edge (the plan's place). The porch (piece 10) is not stood behind in the game: the doorstep is the warp. The owner has not looked at it yet.
- **Glowworm Hall (31608), after its follow-up pass:** R minus B in the lights is marked low (-18.7; the glowworms' light is blue-green); the pool's mirrored glowworms read as teal streaks at game size; the arch (piece 13) reads as a mouth with roots over it, not an arch, and covers nobody short of the door's zone; the cut-away rock at the bottom is close to black and the column (10) a silhouette; the back wall's stalagmites are even pale spikes; the roots are thin. The owner has not looked at it yet.
- **The North Gate (31602), after its follow-up pass:** the road through the arch does not itself reach the meadow's sun inside the opening (the hat's brim covers its far end); the meadow's fence shows as two pale posts; the hut is still cut by the frame's right edge and its hat is heavy; the stool reads as a mushroom and the brazier is small and dark; the two near trunks on the left are broad slabs. Close behind either arch post (z 300 to about 520) he was drawn over the post, the one-depth-per-piece fault: mended by the re-cut with depth slices (the east post covers him at (143, 403) in the harness frame). The owner has not looked at it yet.
- **Thornwood Trail (31606), after its follow-up pass:** the sun pools are still blue at their middles (the grade follows the Evil Forest's blue lights; warmer grades fail the check), in the game more than on the flat picture; the rock behind the hollow is dark and cut by the frame's top, a ledge more than a cliff; the top of the west screen is the darkest and emptiest part; the pale mushrooms under the fallen giant are the bluest things in the picture; the two way lanterns are small and dark against dark trunks; the fence reads as fallen poles; the leaning trunks read as an X of logs, not as a door. The owner has not looked at it yet.
- **The Old Road (31605), after its follow-up pass:** the fold's trough reads as a crate and its open hurdle as one more length of fence; the flock's track to the Thornwood is faint; the pine belt's shade reaches only the bottom-right corner and the foot of the road; the meadow is still busy at game size; the way lantern at the wood's mouth reads as a small barrel on a hook; the cart's load is still lumps; the wood above its lit foot is as dark and even as it was. Its cut is depth-sliced: the signpost's boards cover a reader behind them now. The owner has not looked at it yet.
- **Cliff Hollow (31607), after its follow-up pass:** the throat's crystals read as flat blue blobs and its glowworms as a few specks; the giant at the west edge is a dark slab cut by the frame; the thin grass off the trodden ways is speckle at game size; the cliff's middle band is still pale, its beds big blocks; the way lantern's post reads as a crook; there is no shaft of sun now (the haze is off: its box's edge showed); the warm row is still marked (the fire); the lip covers a walker only in the door's zone. Its cut is depth-sliced (neither piece carries a lamp; both glows show). The owner has not looked at it yet.
- **The Root Stair (31609), after its follow-up pass:** the root-island and the spur's root are the muddiest part (brown roots on brown earth before a brown cliff); the amber on the cliff under the third leg is an even wash and the great root up its middle a straight post; the column (piece 11) is a flat slab cut by the frame and still covers nobody (the chest's body keeps a walker clear of it: a plan change); the low arch reads as a lit hollow under roots more than a doorway, and covers a walker to the shoulders or the neck, his head above its lintel on screen; the walk's outline is stepped by the west wall; two check rows are marked (R minus B in the shadows: the amber; hard steps: the glowworms). Its cut is depth-sliced (neither piece carries a lamp); the first pass's two 1-pixel edge lines are gone. The owner has not looked at it yet.
- **The Root Chamber (31610), after its follow-up pass:** a pale veil is still under the throne's bowl; the arch is still mostly a dark shape in the game's frames (a warm edge on its crown); one bank root stands up in a loop and one is a straight pole, and the banks are plain blocks; the floor's roots fan out evenly, a little like rays; the dead lanterns are small at game size; the rock's beds still read a little as courses; the stone glows after it is taken (one look); three check rows are marked (warm hues and R minus B in the lights: the stone's amber; hard steps: the floor's roots). The arena is unchanged and has neither the floor's roots nor the lanterns. Its cut is depth-sliced (the arch carries no lamp): at the first pass's failing spot the lintel covers his head. The owner has not looked at it yet.
- **Hollowmere Square (31600), after its follow-up pass:** the inn's sign, a board sawn to a lantern's shape, reads at a glance as a lit lantern (its painted pane comes out pale); the oil cans by the inn's door read as sacks; the lit windows are pale yellow at their hearts and the inn's front a little flat under their light; the fallen lantern in the grass reads as a stool; the pump reads as a plank; the stall crowds the east hut, which the frame still cuts; the furrow up the gate lane is a brown track on a brown lane; two of the way lanterns are lost against the huts behind them; the audit's two spots under the inn's eave (2.3%, in and beside the door's zone) are the first pass's. Nobody can stand squarely behind the pump or the lantern post (the rim is too near), so the slices of those two are not put to the test. Its cut is depth-sliced (no piece carries a lamp: the inn's light is in the plate). The owner has not looked at it yet.
- **The Elder's House (31604), after its follow-up pass:** the wall behind the desk is one pale orange glow in the game's frames and the notes pinned on it are lost; the pool of dusk beside the cradle is pale lavender and its cross faint; the window's trees are blobs; the open door leaf, the west porch post and the door post read as a heap of boards; the cold hearth is small and its ash does not read; the floor is an even violet-grey away from its three lights; the wood outside is dark and plain; one check row is marked (R minus B in the shadows: the cold room, on purpose). The desk (14) is walked behind now (with `stone_returned` set): its corner and the chair cover a walker to the waist, and nobody can stand squarely behind it (the shelves' cut starts where the desk's ends). The lit-again room after `stone_returned` (the hearth burning, the lantern lit) is not made. The owner has not looked at it yet.
- **The Lantern Inn's keepers stand behind their counters now** (the owner saw them drawn in front, in the game). It
  was the depth margin: each piece was one layer at its foot's depth, the Innkeeper stands 18 north of the counter's
  foot and the Shopkeeper 80 north of the stall's, and at pitch 27 a figure d behind a foot is in front of its plane
  above a height of 2d. The Inn was re-cut with depth slices (*Depth-sliced front pieces*, above), the plan untouched:
  in the harness's frames the counter (11) covers the Innkeeper to the chest. The Shopkeeper still stood in full view
  beside his counter (the camera looks up the stall's aisle); the follow-up pass closed the stall's south end with a
  half door, which covers him to the belt (*Lantern Inn*, its follow-up). The owner has not looked at it yet.
- **The Lantern Inn (31603), after its follow-up pass:** the Lamplighter was moved to the hearth on the owner's
  word (`LAMPLIGHTER = (-650, -130)`; he stood in front of the Innkeeper); he now stands close behind the save
  moogle on screen. One plan change is still only recommended: the Shopkeeper could stand 14 further east
  (`SHOPKEEPER = (940, 40)`; not needed). In the picture: the hearth's mouth is pale at its heart and its stones are
  big; the floor is an even peach (the value match flattens the pools of light); the cans outside the door hide the
  east flower box; the Square's lit door panes and its sign are not seen from inside; the back windows the first pass
  invented are still the owner's call. One case in the game says an NPC is drawn over any layer less than about 45
  depth units nearer than his feet (a counter 85 south of the Shopkeeper came out with its top over his chest and
  his legs over its boards): worth a proper test before the next counter is built. The owner has not looked at it yet.
- **Depth slices: done for all eleven rooms.** Glowworm Hall, the Lantern Inn, Pond Lane, Thornwood Trail and the North Gate were re-cut, and the Old Road's, Cliff Hollow's, the Root Stair's, the Root Chamber's, Hollowmere Square's and the Elder's House's follow-ups are cut that way. No room has one layer a piece any more (only the pieces kept whole on purpose). The commands are under *Depth-sliced front pieces*.
  A piece that carries a lamp with a light layer (the Inn's beam and its lanterns) is kept whole there
  (`--slice-keep hanging`): the light's layer sits at its ground spot's depth, and a lantern sliced at its true depth,
  800 up, comes out nearer than its own glow and covers it. Giving a light layer the lamp's own depth would lift that.
- Each room's reviewer left a list of smaller notes: overlapping props, a too-bright hut window, the
  stand-in hunter standing where he should sit. They are in the workflow's per-room reports, summarised
  here.

**Kit gaps the build turned up** (worked around in this study, not fixed in the kit):
- `planlib.Plan.check` and `tools/field_layout_probe.py` do not know about flag gates. Two NPC rows
  that are never in the room together still report as jammed when they share a spot, so story-gated
  swaps here stand at separate spots.
- `ff9mapkit lint` treats every [[event]] zone as walk-on when checking overlaps. It also does not count
  a [[choice]] option's `set_flags` list as setting a flag, and its behavior public-flag exemption fails
  whenever the behavior has an announce line, so sanctioned flags are reported as blackboard writes.
- [[event]] accepts `set_flags` but compiles only `set_flag`, silently dropping the list.
- A [behavior] unit with `requires_flag_clear` gets past the validator, which refuses only
  `requires_flag`. Supported or not, it is untested.
- `bl_block.stalagmite` leaves its tip open, and `bl_block.crystal` hardcodes a colour that clips to
  white under the glow material. The hall's scene works around both.
- Fixed here: `ff9mapkit lint-campaign` read only each member's field.toml, so it missed the arrival
  rows in the scene.toml and warned that every door collapses onto one spawn. It now overlays the
  sibling scene's `[player]`, as the build does.
- Rendering many rooms at once is very slow: ten at once took 40-90 minutes each on one GPU. One room
  alone takes about 2 minutes. Render rooms one or two at a time.

**Design-level, for any room:**
- The harness has walked it; the owner has not. The owner judges alignment and feel.
- All floors are flat (y = 0). A sloped floor (a real descent on the Root Stair) needs the sign of the
  walkmesh `.obj` height confirmed against an imported field before it is used.
- The boss's battle and arena are Hollowmere's own (31611 on BBG_B316); its ENEMY is still stock Gizamaluke,
  whom a New Game party cannot beat.
- After the ending only the shrine is lit: the village's other lanterns stay dark, in every room.
