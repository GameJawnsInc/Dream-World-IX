# `field.toml` reference

One `field.toml` describes one custom field. The Workspace's Editor forms write it for you; this
page documents the field blocks key by key, for reading what the forms wrote and for the sections that
have no form yet. Specialised blocks documented on their own pages are linked under **Elsewhere** below.

**In the Workspace:** open the field in **Fields ▸ Editor**. The tree has a form for `[field]`,
*Player & entry* (`[player]`), *Dialogue*, *Encounter*, *Music*, *Cutscene*, *Party*, *Startup beat*
(`[startup]`), and a list for NPCs, Props, Gateways, Events, Surfaces, Chests, Flags, Markers,
Choices, Effects (`[[sps]]`) and Playables; saving a form writes the keys below.

The Workspace's **Build & Deploy** compiles it into a Memoria mod folder — from a terminal,
`ff9mapkit build field.toml` (pass several to build a multi-field mod).

```bash
ff9mapkit build my_room.field.toml --out dist --mod-name MyMod --author you
```

## Section index

**Field & scene** —
[`[field]`](#field-required) ·
[`[camera]`](#camera-required) ·
[`[camera.scroll]`](#camerascroll-optional--larger-than-screen-rooms) ·
[`[[camera]]` + `[[camera_zone]]`](#camera--camera_zone-optional--multiple-camera-angles) ·
[`[[layers]]`](#layers-background-overlays-back-to-front) ·
[`[walkmesh]`](#walkmesh) ·
[`[[surface]]`](#surface-optional-repeatable--footstep-surfaces-and-door-strips) ·
[`[photo]`](#photo-optional--player-photo-mode)

**Content** —
[`[player]`](#player-optional) ·
[`[[npc]]`](#npc-optional-repeatable) ·
[`[[prop]]`](#prop-optional-repeatable) ·
[`[[gateway]]`](#gateway-optional-repeatable) ·
[`[[ladder]]`](#ladder-optional-repeatable) ·
[`[[jump]]`](#jump-optional-repeatable) ·
[`[[platform]]`](#platform-optional-repeatable) ·
[`[[savepoint]]`](#savepoint-optional-repeatable) ·
[`[[bed]]`](#bed-optional-repeatable) ·
[`[[chest]]`](#chest-optional-repeatable) ·
[`[[event]]`](#event-optional-repeatable)

**Story** —
[story flags & branching](#story-flags--branching) ·
[`[startup]`](#startup--assert-the-story-beat-preset-state-at-field-entry) ·
[`[[on_entry]]`](#on_entry--fire-a-beat-on-field-entry-gated-once) ·
[`[party]`](#party--addremove-party-members-at-field-entry) ·
[`[cutscene]`](#cutscene--cutscene-optional) ·
[`[journey_menu]`](#journey_menu-optional-repeatable--the-menu-of-a-hub)

**Items & shops** —
[`[[playable]]`](#playable--a-brand-new-custom-playable-character) ·
[`[start_inventory]` / `[[equipment]]`](#start_inventory--equipment--new-game-starting-bag--default-gear) ·
[`[[shop]]`](#shop--a-custom-shop-inventory--opener) ·
[`[[synthesis]]`](#synthesis--a-custom-synthesis-shop-recipes--opener) ·
[`[[synthesis_edit]]`](#synthesis_edit--retune-or-remove-a-vanilla-synthesis-recipe) ·
[`[[weapon]]` / `[[armor]]` / `[[item]]` / `[[equip_bonus]]`](#weapon--armor--item--equip_bonus--tune-existing-item-stats-optional-repeatable) ·
[`[[item_text]]`](#item_text--an-items-menu-name--description-text-optional-repeatable)

**Battle** —
[`[encounter]`](#encounter-optional) ·
[`[[battle_bgm]]`](#battle_bgm-optional-array-of-tables) ·
[`[[summon]]`](#summon-optional-repeatable) ·
[`[difficulty]`](#difficulty-optional--enemy-scaling--hard-mode) ·
[`[rebalance]`](#rebalance-optional--a-global-hp-damage-multiplier) ·
[`[deathrules]`](#deathrules-optional--game-over-rules) ·
[`[lowhp]`](#lowhp-optional--the-lowhp-threshold)

**Misc** —
[`[music]`](#music-optional) ·
[`[behavior]`](#behavior-optional--behavior-trees-compiled-to-field-bytecode) ·
[`[chocobo]`](#chocobo-optional--chocobo-hot--cold-prize-pool--timer)

**Elsewhere** —
`[[sps]]` / `[[sps_edit]]` ([SPS.md](SPS.md)) ·
`[[object]]` ([OBJECT_CARRY.md](OBJECT_CARRY.md)) ·
`[[player_func]]` ([PLAYER_GRAFT.md](PLAYER_GRAFT.md)) ·
`[[carry_text]]` ([TEXT_CARRY.md](TEXT_CARRY.md)) ·
`[verbatim_eb]` ([FORK_FIDELITY.md](FORK_FIDELITY.md)) ·
`[[save_moogle]]` ([SAVEPOINT.md](SAVEPOINT.md)) ·
`[ate]` ([ATE_SYSTEM.md](ATE_SYSTEM.md)) ·
`[[mint]]` ([CUSTOM_MODELS.md](CUSTOM_MODELS.md)) ·
`[[logic_edit]]` / `[[logic_add]]` ([FEATURES.md](FEATURES.md)) ·
the battle tables `[[battle_action]]`, `[[battle_enemy]]`, `[[battle_patch]]`, `[[character_param]]`,
`[[command_set]]`, `[leveling]`, `[[status_set]]`, `[[ability_gem]]` ([BATTLE_DESIGN.md](BATTLE_DESIGN.md))

---

## The `format` line

A new field's file starts with `format = 1`. It says which version of the `field.toml` format the file
is written in, so that a later kit reads it the way it was meant:

- A file with no `format` line is format 1. That covers every file written before the line existed, so
  they build exactly as before.
- When a later kit changes the format, it upgrades an older file as it reads it, and saving the file
  writes the new format.
- A kit older than the file refuses it and says to update the kit, instead of skipping keys it does not
  know and building something else. Kits up to 1.0.0b24 are from before the line and pass over it.

The same line works at the top of a `scene.toml`, `campaign.toml`, `journeys.toml`, `story.toml` or
`battle.toml`. Leave it as the kit wrote it.

Two kinds of file have a format 2 by now. It adds [the numbers that saves go by](JOURNEYS.md#the-numbers-that-saves-go-by):
`flags` in the rows of a `campaign.toml`, and `save` in those of a `journeys.toml`. A file without them stays at format 1.

---

## Two files: scene (spatial) + field (logic)

You can keep everything in one `field.toml`, **or** split *where things are* from *what they do*
(the Godot model — placement in the scene, scripts on the nodes):

- **`<x>.scene.toml`** — owned/overwritten by the Blender add-on: `[[camera]]`, `[walkmesh]`,
  `[[layers]]`, `[player]`, `[[camera_zone]]`, and each entity's **position/zone** tagged by `name`.
- **`<x>.field.toml`** — yours: `[field]` + the **logic** for each entity (dialogue, conditions,
  events, encounters) referenced by `name`.

`build` **overlays** the scene onto the field by entity `name` (scene supplies the spatial keys, your
file supplies the logic), so re-exporting from Blender never clobbers your script. The scene is found
automatically as a sibling `<x>.scene.toml`, or via an explicit `[scene]\nfile = "..."` key. A
single-file `field.toml` (no scene sibling) builds exactly as before — the split is optional and
purely additive. Keep both files in the same folder (asset paths resolve there).

> Give entities a `name` to split them across files (NPCs already take `name`; add it to
> `[[gateway]]` / `[[event]]`). An entity placed in the scene with no matching logic still builds
> (spatial-only); logic with no scene match uses the position in the field file.

---

## `[field]` (required)

| key | required | meaning |
|---|---|---|
| `id` | ✓ | custom field id: 4000–9899 (not 9000–9012), or dev scratch 30000–32767; claim a block for your mod (see below). |
| `name` | ✓ | base name → background folder `FBG_N<area>_<name>` and script `EVT_<name>.eb`. |
| `area` | ✓ | area id, **must be `>= 10`** (the loader reads exactly 2 digits — single-digit areas black-screen). With `borrow_bg` it is the area of that picture; the build refuses any other, because the game would not find the picture. |
| `text_block` | | dialogue `.mes` block id. Default: the field's own `id`, registered automatically (a fork keeps its donor's block). Never point it at a real game block: your text would overwrite that location's dialogue. A registration change needs a relaunch. |
| `register_text_block` | | `true`/`false` overrides whether the build registers `text_block` (default: it registers any block that is not a real game block). |
| `title` | | human title (used as the scene comment). |
| `borrow_bg` | | **BG-borrow:** a real field's bare `MAPID` — the MAPID without the `FBG_N<area>_` prefix (e.g. `"KUIN_MAP310_KM_ENT_0"` with `area = 15`; the build forms `FBG_N<area>_<borrow_bg>`, and a prefixed value is refused) — whose art/walkmesh/camera the engine renders while running *your* `.eb`, with no custom scene shipped. `[[layers]]` are unneeded, but a `[camera] borrow = "camera.bgx"` block is still required (the build refuses a borrow field without `[camera]`): that camera drives movement, scroll and content guidance. `[walkmesh] reference` is optional (validation only). When these files are missing beside the room, a deploy gets them out of your game, and `ff9mapkit fetch-assets <field.toml>` does it without one. Without `borrow_bg` (and no `[field] bgs`) the build ships a full custom scene. The central reuse-a-real-room key; `import` writes it for you. |
| `source_field` | | the real field id this fork mirrors (`import` writes it on a BG-borrow, `--native` or `--editable` fork). Deploy turns it into a `ForkDonorPatch` row so the donor's per-field engine behavior (walkmesh hotfixes, occlusion, menu location) fires on your id. |
| `borrow_field` | | the real field whose picture the room borrows, for a room that is no fork of it. The kit writes it for a new hub. Read the same way as `source_field`. |
| `bgs` | | **NATIVE scene:** a real per-tile-depth `.bgs` (`scene.bgs.bytes`) shipped as the field's scene, rendered through the seamless native path like Moguri. Needs `atlas` and a `[walkmesh]` `bgi`/`obj`. Written by `import --native`; wins over `borrow_bg`. |
| `atlas` | | the native scene's tile atlas PNG (with `bgs`). Repaint it, or round-trip it with `ff9mapkit repaint-native`. |
| `atlas_tile_size` | | the tile size the `atlas` is packed at (`import --native` records it): 32 for the game's own art, 64 with Moguri Mod installed. The game cuts every atlas by one setting, so a room draws scrambled on an install that uses the other size; a deploy and `pack` warn, and `pack --moguri both` converts the rooms into a zip for each. `repaint-native` uses it, else it is derived from the `.bgs`. |
| `mapconfig` | | a donor field's **MapConfigData** (the MCF), shipped as `EVT_<name>.bytes` under any scene type: the per-model blob shadow + tint and the per-floor lights the engine applies to **every** actor -- player, `[[npc]]`s, props, and grafted `[[object]]`s alike. `import --native` / `--verbatim` / `--editable` and a plain (BG-borrow) `import` write it (`mapconfig.bytes`, SE-derived: regenerate, never commit). With it, the MCF sets every actor's shadow size and darkness, so a `shadow` key's one lever is OFF: `shadow = false` (on the player, an `[[npc]]`, a `[[chest]]`, a `[[savepoint]]`, a `[[prop]]`) and a held or stock-dark `[[prop]]` get stock's `DisableShadow` instead, and a `{ size, intensity }` table is ignored (build warning). A walkmesh reshaped through `[walkmesh] obj` keeps its lights: the build re-keys them through the `o floor_<donor index>` names both exporters write. A BG-borrow always ships it verbatim: the engine runs it on the donor's own `.bgi`, so every floor index is the donor's. Delete the line to fall back to the kit's census shadows (player, `[[npc]]`s and casting set pieces; no tint, and nothing on a grafted `[[object]]`). |
| `hide_area_title` | | `true` hides a borrowed room's localized **area-title overlay** from frame 1 (`ShowTile` off) — for a hub/synthesized field that BG-borrows an area-title room (Ice Cavern, Mognet Central) but isn't that place. Range auto-resolved from the borrowed FBG, or set `area_title_overlays = [lo, hi]`. No-op if the borrow has no title. |
| `location` | | the **in-game menu LOCATION** place-name (the card shown bottom-left in the main menu, e.g. `"Prima Vista/Cargo Room"`). FF9's `loc_name.mes` is keyed by the REAL field id, so a custom/forked id shows **blank** without this. Sets a from-scratch field's place-name, or **overrides** a fork's inherited donor title. *(Distinct from `title`, which is only a build-time scene comment — this is what the player sees.)* Emits a `LocationName <id> <text>` directive (a DictionaryPatch line, so it needs a relaunch); needs the Dream World IX engine bundle. |
| `outpost` | | `true` marks this field as an **outpost** for `[deathrules] on_defeat`: on **every entry** the field writes its own id into the kit-reserved "last outpost" var (save-backed; last-write-wins), and a later party wipe warps here instead of the `warp_to` fallback. Semantics: *the last outpost-marked field the player entered*. For a register-on-save/inn policy, skip the tag and write the var (a **UInt16 spanning `gEventGlobal` bytes 1074–1075** — always write it as a whole word; a half-written var reads as a garbage field id and a wipe would warp to nowhere) from an `[[event]]` instead. Works on verbatim forks too (it rides the `[startup]` injection). |

The DictionaryPatch line emitted is: `FieldScene <id> <area> <name> <name> <text_block>` (plus a `LocationName <id> <text>` line when `[field] location` is set).

### Field-id namespace
Custom ids share one namespace across all installed mods. Shipped custom ids are **4000–9899,
except 9000–9012** (the engine's world-map scripts; the build refuses them). Dev scratch is
**30000–32767** (the engine field id is 16-bit, so a higher id is unreachable). Below 4000 is the
real game: refused, except a fork deployed in place on its own donor id. The first deploy of a new
id needs one relaunch. Convention: each mod claims a contiguous 100-id block. `ff9mapkit new <name>` suggests a deterministic block by hashing
the field name; coordinate for a public release.

---

## `[camera]` (required)

Author a camera from a simple spec **or** borrow a real one.

| key | meaning |
|---|---|
| `pitch` | downward tilt in degrees; below 0 the camera looks up. Of the game's own 674 backgrounds 467 lie between 0 and 50; 152 look up, by as much as 51 degrees, and 55 look down by more than 50, as far as straight down. The build warns outside 0 to 50, which is advice only. |
| `distance` | camera distance from the origin (default `4500`). |
| `fov` | horizontal field of view in degrees (default `42.2`). |
| `yaw` | optional rotation about vertical (default `0`). |
| `range` | painted-canvas size `[w, h]` (default `[384, 448]` = one screen). Set wider/taller for a **scrolling** room. |
| `window_width` | the width the `fov` is measured against (default = `range[0]`). For a scrolling room set it to the visible screen width (`384`) so a wide `range` doesn't change the focal length. |
| `proj`, `depth_offset`, `viewport`, `center_offset` | advanced overrides (`proj` = explicit focal length; sensible GRGR-derived defaults). |
| `borrow` | path to a `.bgx` whose `CAMERA` block to copy verbatim (instead of `pitch`/`fov`). |
| `control_direction` | the `SetControlDirection` value that makes the d-pad match the camera. Default: derived from the camera's yaw (a front-facing camera keeps the stock default). `import` writes the donor's own value. |
| `entry_settle` | frames to hold the screen black on field entry before the reveal. **Absent = `"auto"`** (the synthesized-field default — computed from the warp-in delta, and 0/byte-identical when the camera doesn't drift); explicit `0`/`false` = off. See below. |

**`entry_settle` — hide the warp-in camera ease.** The engine runs a smooth-camera follower on *every*
field; on entry it eases the camera from the scene centre to the player over ~a second (scaled by the
user's `Memoria.ini CameraStabilizer`). Real fields hide this because their entry sequence (title card,
cast setup) fills the time before the reveal — a lean synthesized field reveals almost immediately, so on
a large-delta entry you *watch* the camera drift. `entry_settle = <frames>` inserts
`DisableMove; Wait(n); EnableMove` just before Main_Init's reveal fade: the screen is still black there,
so the camera converges unseen — the same black-hold the real game performs naturally. **Every
synthesized build defaults to `"auto"` when the key is absent** (so hand-authored fields look right
without thinking about it; the scaffold and `import` emit the key explicitly); write `0` to opt out.
On an arrive-locked field (`[player] locked_entrances`) the settle's closing `EnableMove` is
entrance-gated, so the locked-arrival contract holds. Explicit values: **~45 is the proven starting
point** (the World Hub ships 45–60). **`entry_settle = "auto"` computes the hold for you**: the build measures the warp-in
delta (the px distance between the camera's pre-player-bind rest position and its spawn-centred
target, replicating the engine's projection + viewport clamp), converts it to frames under the
engine's geometric ease (baked for the default `CameraStabilizer = 85` — it's a per-user setting, so
this is best-effort), and clamps to a sane 20–90 band; the chosen value is printed in the build
output and by `lint`. It needs the *arriving* transition to have faded to black — kit gateways and
`fade = true` choice-warps do; a bare debug-menu (~) warp shows the drift regardless (nothing scripted can hide
that path). A `--verbatim` fork does **not** need it (the donor's own entry sequence is carried); the key
is ignored there and `lint` says so. If the requested settle can't be inserted (no plain reveal fade in
Main_Init), the build warns instead of silently skipping.

### `[camera.scroll]` (optional — larger-than-screen rooms)
A field whose painting is **bigger than the screen** scrolls the view to follow the player (FF9
streets/corridors). The engine does the panning automatically once enabled.

| key | meaning |
|---|---|
| `enabled` | `true` to make this a scrolling field: injects the engine's `EnableCameraServices` and auto-sets the scroll `viewport` so the view can pan across the whole `range`. |
| `frame_count` | frames the camera takes to ease to the player when it activates (default `0` = instant). |
| `scroll_type` | `8` = sinusoidal easing, else linear (default `0`). |

> To author one: set a wide `range` (e.g. `[768, 448]` for 2× width), `window_width = 384`, and
> `[camera.scroll] enabled = true`. Paint the full-`range` canvas (the paint guide auto-sizes to it),
> and make the walkmesh span the painting. Proven in-game on a 768×448 field.

### `[[camera]]` + `[[camera_zone]]` (optional — multiple camera angles)
A field can show the room from **more than one fixed camera** and cut between them as the player
walks (FF9 does this in ~8% of fields — corners, hub rooms). Declare the cameras as an **array**
(`[[camera]]` instead of `[camera]`) — camera **0 is the one shown at load** — and place
**switch zones** that cut to another camera when crossed. Generalizes the real-game convention
(decoded from Gargan Roo/Passage) to **N cameras** via an *area model*: a state flag holds the
current camera index, and each zone owns the floor area where its camera is active — stand in it and
that camera is shown. Scales to any number of cameras (FF9 ships up to 4).

```toml
[[camera]]                 # camera 0 — active at load
borrow = "cam0.bgx"        #   (or pitch/yaw/fov, exactly like [camera])
[[camera]]                 # camera 1
borrow = "cam1.bgx"
[[camera]]                 # camera 2 ... (any number)
borrow = "cam2.bgx"

[[camera_zone]]            # the floor area shown by camera 0
to_camera = 0
zone = [[-1100,-100],[-400,-100],[-400,-900],[-1100,-900]]   # 4 convex (x,z) corners
[[camera_zone]]            # ... camera 1's area
to_camera = 1
zone = [[-300,-100],[300,-100],[300,-900],[-300,-900]]
[[camera_zone]]            # ... camera 2's area
to_camera = 2
zone = [[400,-100],[1100,-100],[1100,-900],[400,-900]]
```

| key | meaning |
|---|---|
| `[[camera]]` | one block per camera (same keys as `[camera]`); index = order, 0 = default at load. |
| `[[layers]] camera = N` | which camera a background layer belongs to (default `0`) — paint a backdrop per camera. |
| `[[camera_zone]] to_camera` | the camera index whose area this zone is. |
| `[[camera_zone]] zone` | 4 convex `(x,z)` corners of that camera's floor area. |

> `entry_settle` works on multicam fields too: it is one **field-wide** black-hold (not per-camera), so
> set it in any one `[[camera]]` block — the build applies the first nonzero value it finds (and `lint`
> flags disagreeing values).

> Partition the floor into one zone per camera. The kit derives each camera's `SetControlDirection`
> from its yaw (so "up" stays up-screen after a cut). **Zones must not overlap** (overlapping zones
> flap). If the field has encounters, the camera is **restored after battle** (the active camera + its
> movement re-apply on battle return). (Engine-validated bytecode; in-game proof pending.)

### `[camera.frame]` (optional)
Used to auto-frame a flat walkmesh and the paint guide.

| key | meaning |
|---|---|
| `back` | painted-canvas row (Y, 0..`range[1]`) the floor's back edge sits on (default `205`). |
| `front` | ... and its front edge (default `432`). |

---

## `[[layers]]` (background overlays, back-to-front)

Each is one painted PNG. `z` is depth: **smaller = nearer the camera** (drawn in front of the
player → use a small `z` for a foreground piece that should occlude the character).

| key | required | meaning |
|---|---|---|
| `image` | ✓ | path to the PNG (copied into the field folder). |
| `z` | ✓ | depth. |
| `position` | | `[x, y]` top-left in logical canvas px (default `[0, 0]`). |
| `size` | | `[w, h]` (default = the camera `range`, i.e. the full painting — `[384, 448]` for a normal field). |
| `shader` | | default `PSX/FieldMap_Abr_None` (respects painted alpha). |

> Painting the layers is a **human** task. `ff9mapkit guide` tells you exactly where the floor
> and its edges land on the canvas for your camera.

> **Keep a clear ring round a front piece.** The game samples each layer's PNG with wrap mode REPEAT, so
> each edge blends with the opposite one. A piece opaque along one edge (where the frame cuts it) and clear
> along the other draws a 1-pixel line down the clear edge. Leave the outermost game pixel of the PNG clear
> all round (4 texels at size x4). `build` and `lint` warn when a layer will draw the line.

---

## `[[tile_animation]]` (optional, repeatable): a painted patch that moves

A flag in the wind, a fire, a turning wheel. FF9's drawn motion is a **flip-book**: every pose is its own painted patch,
and the game shows one at a time. Give the pictures in order and the build starts them the way the game's own looping
animations start: the same three script ops, at the rate they use most. The game's own flags have 4 to 8 pictures at a
rate of 64 to 144, one whole wave in a quarter to half a second.

```toml
[[tile_animation]]
name = "pennant"
images = ["art/pennant_0.png", "art/pennant_1.png", "art/pennant_2.png", "art/pennant_3.png"]
position = [99, 232]              # canvas px, top-left, as in [[layers]]
size = [38, 15]                   # canvas px; every picture is this size x4
z = 3990                          # just in front of a plate at 4000
```

| key | required | meaning |
|---|---|---|
| `name` | ✓ | what messages call it. |
| `images` | ✓ | the pictures in the order they show, two or more. The last runs into the first, for ever. A picture named twice shows twice and counts once. |
| `position`, `size`, `z` | ✓ | as in `[[layers]]`; all the pictures share them. |
| `rate` | | how fast: `128` (default, the game's commonest) is a new picture every second tick, 15 a second; `256` is every tick, 30 a second; `64` every fourth. |
| `start` | | the picture it begins on (default 0, as in most of the game's loops). To keep two flags from moving as one, the game gives them different rates, or paints both into one patch. |
| `shader`, `camera` | | as in `[[layers]]`. |

- **Take the still one out of the plate first.** A flag painted into the background shows behind the moving one.
- **Every picture needs the clear ring** `[[layers]]` art needs, and is checked for it.
- **A scene holds 256 overlays**: `[[layers]]`, these pictures and `[[gauge]]` states together. `build` and `lint` refuse
  more, because the game numbers them in one byte and the next one would replace the first layer.
- Once started it runs by itself: dialogue and cutscenes do not stop it. It starts again on every entry and after a
  battle.
- **A door is the same pictures, played once.** Name the row in a [`[[mechanism]]`](#mechanism-optional-repeatable--levers-lamps-and-bells-that-change-the-room)
  (`anim = [{ name = "gate" }]`) and it no longer runs by itself: it shows its first picture until the mechanism is pulled,
  plays through, and stays where the mechanism leaves it. `rate` and `start` are the loop's keys and are refused there.
- Put the row in the `field.toml`, not the `scene.toml`. It is for fields that ship their own art (novel and `--editable`):
  a `--native`, BG-borrow or verbatim fork draws the game's own scene, and is refused.

---

## `[walkmesh]`

Pick one (or omit all three to auto-frame from `[camera.frame]`):

| key | meaning |
|---|---|
| `bgi` | a pre-built `.bgi.bytes` shipped **verbatim** — e.g. an imported real field's walkmesh. Preserves its exact floors + neighbor/edge connectivity (a multi-floor `obj` rebuild would disconnect floors with disjoint vertex sets). What `import --editable` uses. The file must be **floor-major** (see below; every stock `.bgi` is) — one that is not is refused at build, never repaired. |
| `obj` | a Wavefront `.obj` in FF9 world coords (x, y, z); faces become walk triangles. Use for authoring new geometry, or reshaping a forked field (pair with `links` + `frame = "world"`). Each `o`/`g` object is a floor with a NAME (see below). |
| `links` | an adjacency sidecar (`walkmesh.links.toml`) paired with `obj` to **reshape an imported multi-floor field while keeping connectivity** — rebuild_neighbors links an edge only when its two triangles share both vertex *indices* (on any floor), and imported floors use disjoint vertex sets, so the sidecar re-attaches cross-floor seams by world position (warns on a moved/deleted seam). Floors that share vertices at a seam are linked without it. Written by `import --editable`. See [WALKMESH_EDITING.md](WALKMESH_EDITING.md). |
| `quad` | 4 corners `[[x, z], ...]` for a flat quad floor. |
| `reference` | BG-borrow only: the donor's `walkmesh.bgi` (`import` writes it), used to **validate** content positions. Never shipped — the engine walks the borrowed field's own walkmesh. Without it the build looks for a sibling `walkmesh.bgi`. |
| *(none)* | auto: a quad framed to the painted floor via `[camera.frame]`. |
| `character_offset` | **DEPRECATED — accepted but ignored** (back-compat no-op). The legacy "slide the floor toward the camera" offset was ripped: the engine-measured character ground offset is `0`, so every authored mesh is written in true world coords with no offset (`build.resolve_walkmesh`). |
| `frame` | **Accepted but ignored.** Every authored mesh is written verbatim in true world coords (`orgPos = 0`, every `floor.org = 0`), so what `ff9mapkit guide` / `cam.to_canvas` predict is exactly where the player walks. `ff9mapkit new` and the importers still write `frame = "world"` as a label for that frame; keeping or deleting it changes nothing. (The old `"legacy"` calibrated flat-room path with a character offset is gone.) |

### The frame (how a vertex maps to the screen)

The engine renders a walkmesh vertex at `world = vertex + floor.org + bgi.orgPos`
(`WalkMesh.cs`). The kit's exporter writes **`orgPos = 0` and every `floor.org = 0`**, so the
coordinates you author *are* the in-game world positions — what `ff9mapkit guide` /
`cam.to_canvas` predict on the canvas is exactly where the player walks. (`minPos`/`maxPos` in the
file are loaded but unused by the engine; `charPos` is only the debug spawn.)

### Multiple floors (height levels / re-exported real fields)

A single flat `obj`/`quad` is one floor. To author a **multi-level** room — or to re-export a real
field forked with `ff9mapkit import` (e.g. Gargan Roo's 7 floors) — give the `.obj` one
`o <name>` (or `g <name>`) **object per floor**; each becomes a BGI floor, with the verts carrying
their real world height (`y`). The Blender add-on does this automatically: each material slot on the
walkmesh exports as one floor. As with single-floor meshes, the verts are written verbatim in true
world coords (no offset) — they are already the exact engine positions.

**Floor numbers and names.** Floors are numbered by **first appearance among the faces**: an `o`
with no faces takes no number, faces before the first `o` belong to the first-declared object, a
reopened name rejoins its floor, and `g` is a synonym for `o`. The object's name is the floor's
NAME, kept whole: `o upper deck` and `o upper ledge` are two floors (the old tokenizer kept only
`upper` and silently merged them), and OBJ's multi-group `g a b` names one floor `a b`. An import re-export
writes `o floor_N` in ascending order, so there `floor_N` is floor `N`; a Blender export writes
`o floor_<material slot>` in face order, so there the slot number need not equal the floor number —
`ff9mapkit walkmesh verify <field.toml>` prints the real table.

**Triangle ids are floor-major.** The engine builds its triangle list floor by floor but indexes it
by triangle id, so floor 0 must hold triangles `0..k`, floor 1 the next run, and so on (every stock
`.bgi` does). The build therefore **regroups** the faces floor by floor — a stable sort, the identity
for any OBJ whose floors are contiguous (every import re-export and Blender export). An OBJ that
reopens a floor is regrouped with a warning naming that floor and how many triangle ids moved;
re-check any hand-written triangle id (`[field] walkmesh_tri_toggles`, an `expr:` row). A shipped
`[walkmesh] bgi` that is not floor-major is refused. `ff9mapkit walkmesh verify <field.toml>` (or a `.bgi`) prints the table:

```
  floors: 0 'ground' tris 0-7 | 1 'terrace' tris 8-15   floor-major: yes
```

### Triangle attributes (footstep surfaces and door strips)

Each walkmesh triangle carries an **attribute byte** the engine reads in three places:

| attribute | bit (in the u16 triFlags) | effect |
|---|---|---|
| alternate footstep | `0x1000` | a footfall on it plays the actor's **second** footstep sound (`[player] footstep_alt`) instead of the first |
| closed to the player | `0x8000` | the player cannot step onto it (stock's door strips: `0xA001` across Dali's doorways) — NPCs and the player's scripted walks under a cutscene still can |
| closed to NPCs | `0x4000` | every actor but the player is kept off it |

(`0x2000` marks a normal footstep in stock data but nothing reads it.) The two "closed" bits only take effect while the
field's triangle mask allows them: the mask is 0 when a field loads, the template's Main_Init sets 255 when it grants
control, and the after-battle handler sets it again (127 while the player is locked, 255 with the grant).

- **A fork keeps its donor's attributes.** A `[walkmesh] obj` built next to the donor's `walkmesh.bgi` (every import writes
  one) gets each triangle's attribute from the donor triangle it came from. The `o floor_<N>` name decides first:
  stock sets these per floor, so every face you keep (or add) under a uniform donor floor's name takes its attribute,
  wherever you move it. Otherwise the same face (moved in place or as a whole), else the donor triangles under it.
  `walkmesh verify` prints the counts; a triangle that matches nothing gets none and the build says how many. The
  import also writes the donor Zidane's footstep pair into `[player] footstep` / `footstep_alt`, so the carried
  alternate floor sounds different (Dali: 912 / 907).
- **Tag faces in the `.obj`** with a material name `usemtl ff9_tri_<hex4>` — the raw triFlags, stock's own values: `1001`
  alternate footstep, `a001` / `9001` closed to the player (plain / alternate footstep), `d001` closed to everyone,
  `2001` plain. The last two hex digits must be `01` (the low byte is the engine's state). As in any OBJ, a `usemtl`
  holds until the next one; any other material name ends it. A tag beats the fork carry. The **Blender add-on**
  writes these for you: its Walkmesh box's *Surfaces* section marks selected faces and Export tags them
  (`blender/README.md`, Walkmesh surfaces).
- **Or mark them in the toml** with [`[[surface]]`](#surface-optional-repeatable--footstep-surfaces-and-door-strips) rows,
  which apply last.

---

## `[[surface]]` (optional, repeatable) — footstep surfaces and door strips

Marks walkmesh triangles with an attribute (see [Triangle attributes](#triangle-attributes-footstep-surfaces-and-door-strips)).
Rows apply in file order, after the fork carry and any `.obj` tags, and keep the attribute bits they don't set.
It lives in the `field.toml` (not under `[walkmesh]`, which a Blender `scene.toml` replaces wholesale).

| key | meaning |
|---|---|
| `floor` | OPTIONAL: only this floor — its index (`0`, `1`, …) or its `o` name in the `.obj` |
| `zone` | OPTIONAL: only triangles whose **centre** is inside this world-XZ polygon `[[x, z], …]` (3+ points). A triangle is marked whole; the build warns when the zone cuts through triangles — split the walkmesh where the surface changes for an exact edge. |
| `footstep` | `"alt"` (the alternate footstep) or `"normal"` |
| `blocks` | `"player"` (a door strip), `"npc"`, `"both"`, or `"none"` (open it) |

Neither `floor` nor `zone` marks every triangle. At least one of `footstep` / `blocks` is required. A `[walkmesh] bgi`
ships byte for byte, so rows there are refused (build it from its `.obj`); a BG-borrow field has no walkmesh of its own.

In the Workspace, the Editor tree's **Surfaces** list edits a row's `footstep`, `blocks`, `floor` and `zone`
(`ff9mapkit edit` has the same list). To draw a zone on the room's art, use the Editor's room, **Regions → Surface**: pick
what it marks, click 4 corners, and the triangles the build will mark fill in. A triangle is marked whole, so the fill
can spill past the outline, and the zone is flagged when it cuts through triangles. Right-click a surface to edit it in
the Editor or delete it.

```toml
[player]
footstep_alt = 907          # else the template plays 912 on both: an "alt" surface would sound like the floor

[[surface]]                 # the wooden bridge
zone = [[-300, -900], [300, -900], [300, -1500], [-300, -1500]]
footstep = "alt"

[[surface]]                 # the door strip in front of the back exit: walk out only through the gateway's cutscene
floor = "doorway"
blocks = "player"
```

The build warns when the player's spawn or an arrival sits on a triangle closed to him (he can leave it, never come
back), when a gateway's zone lies only on such triangles, when an NPC stands on a triangle closed to NPCs (on a
BG-borrow fork too, against the real walkmesh), and when the alternate-footstep triangles would play the same sound as
the floor. Kit NPC routing and the cutscene stall check (NPC cutscene walks, `[behavior]` `route = "auto"`) treat a
triangle closed to NPCs as a wall; the player's own cutscene walks do not (only 0x8000 bars him, and the cutscene
lifts it).

---

## `[player]` (optional)

| key | meaning |
|---|---|
| `spawn` | `[x, z]` where the player appears on entry (the DEFAULT arrival — see `[[player.arrival]]` for per-door spots). |
| `face` | OPTIONAL spawn facing (0..255; 0=south, 64=west, 128=north, 192=east — the same compass `[[npc]]`/chest `face` uses). Absent = the template default (0). |
| `model` | **re-skin who you WALK as** — a model **id** or an exact **GEO name** (`"GEO_NPC_F0_MOG"` the Moogle PC, `"GEO_MAIN_F0_FRJ"` Freya; browse with `ff9mapkit models`), the same values `[[npc]] model` takes. A friendly name like `"freya"` is `[[npc]] preset`'s vocabulary, not this key's: `lint` refuses it and names the model to write. Its movement clips (idle/walk/run/turn) auto-resolve, and a `[cutscene]` with `"player"` in its cast resolves the player's gestures by name against this model (in-game checked: Freya and Steiner re-skins played only their own rigs' clips). Synth-only: a verbatim fork ignores it (`lint` says so) -- re-skin one with `import --swap-player`, this key's import-side twin. The free-roam-only caveat is `--swap-player`'s: a FORKED stock scene scripts the donor's own gestures, which glitch on another rig. |
| `footstep` | OPTIONAL sound id each footfall plays on ordinary floor (default **912**, Zidane's; `ff9mapkit sfx-list`). Patches the player's footstep registrations (`RunModelCode` 16). |
| `footstep_alt` | OPTIONAL sound id on an **alternate-footstep** triangle (`[[surface]] footstep = "alt"`, or a fork's carried surfaces) — `RunModelCode` 17. The template's default is 912 too, so set it or those surfaces are inaudible (the build warns); stock pairs 912 with 907, 914 or 923. An import writes the donor Zidane's own pair here. **Synth-only** — a verbatim fork's player is the donor's own (the lint says it is ignored). The registrations are keyed to Zidane's walk/run clip ids, so a `model` re-skin with other clips may play none (read from the engine source, not checked in-game). After a battle the field re-registers them (the engine wipes them on every field load). |
| `locked_entrances` | `[entrance, …]` — arrive with control **withheld** at these entrance ids (the values a warp's `entrance =` sets). Stock's own arrive-locked mechanism: the engine zeroes control on every field load and the field's grant is simply **gated off** for these entrances — race-free, no timing dance. The unlock is an `[[on_entry]]` hook covering each locked entrance (no `requires_*` gates; its `entrance` absent or matching — **prefer `entrance`-gated**, so the beat stays off plain entries), which the build gives a control-grant tail; validate requires coverage, else the player would arrive frozen forever. Use for chained cutscenes: the departing scene sets `then_warp` and `then_entrance`, the destination locks that entrance and plays its own entry beat. Synth-only (a verbatim donor keeps its own grant logic). |
| `shadow` | OPTIONAL blob shadow under the player. Absent/`true` = the **stock** shadow for the model it wears (after any `model` re-skin): the size + darkness the shipping fields' MapConfigData gives that model, census in `_shadowparams.py` (Zidane `(9, 4)`). `false` = none. `{ size = N, intensity = N }` overrides either (size 0–255, the quad is 14·size × 12·size units; intensity 0–15, stock is mostly 3–4). **Intensity stops at 15 because the engine's blob colour wraps after it.** The op carries `intensity << 3` in one byte, but `SetRenderer` draws the blob in colour `(amp × 2) & 0xFF`, so 16–31 would draw exactly as 0–15: 16 draws no shadow at all, and 31 draws the same as 15 (checked in-game; the probe is `studies/actor-shadow/intensity_wrap.py` in the source repo). Validate refuses 16–31 and names the model's census value. The census itself keeps stock's own 16 on two accessory models (200, 488), which wraps the same way in stock, so an absent key still matches stock. Emitted as `SetShadowSize` + `SetShadowAmplifier`, the two engine calls the MCF would make — a kit field ships no MCF, which is why its actors had no shadow. On a field that ships `[field] mapconfig` its MCF shadows every actor itself, so `false` there is stock's `DisableShadow` (kept off after every jump and ladder climb: the engine turns a jumper's shadow back on when it lands, and the kit switches it off again at the end of the move -- during the landing animation it shows) and a `{ size, intensity }` table is ignored (build warning). |

### `[[player.arrival]]` (optional, repeatable) — per-door arrival spots

Real FF9 fields place the player **per entrance**: the departing exit sets the entrance var (`D8:2`)
right before `Field()`, and the destination's player init branches on it to a different (x, z, facing)
per door (Alexandria Main Street has 4). A synthesized field normally collapses this — every door lands
on the one `[player] spawn`. `[[player.arrival]]` compiles the real dispatch:

```toml
[player]
spawn = [0, -1500]        # the default (any entrance without a row below)

[[player.arrival]]
entrance = 1              # matches the [[gateway]]/warp `entrance =` that routes here
pos      = [430, -880]
face     = 128            # optional (0..255 compass, like [player] face)

[[player.arrival]]
entrance = 2
pos      = [-350, -1500]
```

| key | meaning |
|---|---|
| `entrance` | which entrance index this row serves — the value the SOURCE field's `[[gateway]]` / choice-warp / ladder-top wrote (`entrance =`, default 0), or a scene's `then_entrance`. One row per entrance. |
| `pos` | `[x, z]` where the player appears when arriving through that entrance. Placement happens **before** the player object is created (frame 0 — no flash of the default spawn). |
| `face` | OPTIONAL facing on arrival (0..255). Absent = keep `[player] face` / the default. |

The build lints each `pos` against the walkmesh like the spawn. Entering with an entrance value that has
no row (including a fresh New-Game/debug-menu warp) uses `[player] spawn` — the rows are pure overrides, so a
field without them is byte-identical to before.

Coverage is audited automatically. `lint-campaign` (and story lint) reads the doors of every room and
warns when several doors arrive at a member with distinct entrances but no rows (every door lands on one
spawn), when sources all write the same entrance (the destination can't tell them apart), when an inbound
entrance has no row (falls through to the default), and when a row's entrance is never routed (a typo).
Verbatim members are exempt — they carry the donor's real table — and rows *on* a verbatim fork are flagged
as ignored. Field-level `lint` additionally checks self-loop gateways (`to` = the field's own id) against
the rows.

You rarely write these rows by hand for a fork: every **non-verbatim import** (`import` /
`import-chain` members) decodes the donor's real arrival table and emits it as `[[player.arrival]]` rows
automatically, so a forked field keeps its per-door arrivals out of the box.

---

## `[[npc]]` (optional, repeatable)

| key | meaning |
|---|---|
| `name` | label only. |
| `preset` / `archetype` | a built-in **archetype** name → model + auto-resolved animations. Playable cast (`vivi`, `zidane`, `garnet`, …) + **every** field-NPC type (`black_mage`, `guard`, `innkeeper`, `puck`, `chocobo`, …). List with `ff9mapkit archetypes`; full reference with roles + in-game locations in [`docs/ARCHETYPES.md`](ARCHETYPES.md). For any other model use `model`. |
| `model` | explicit alternative to `preset`: a model **id**, *or* an exact **GEO name** (`"GEO_NPC_F0_BAR"` — browse with `ff9mapkit models`) resolved to the id via the Info Hub catalog. **Its animations auto-resolve** from the catalog's model→animation join (idle/walk/run/turn), so a model name *alone* gives a fully-animated NPC — no `anims` needed. A bad name fails the build with a clear error; a raw id outside the model table is a lint warning. |
| `animset` | the model's **head height**: the speech window hangs just above it. Default: the game's own value where the kit has one (all townspeople and creatures, Zidane, Vivi, Steiner; Freya by her size), otherwise 50, a moogle's. A grown person the kit has none for, such as Garnet or Beatrix, needs about `90` to `100`, or the window covers the face. |
| `anims` | OPTIONAL `{ stand, walk, run, left, right }` clip-id **override** — only to hand-pick gestures; if omitted, a `model` auto-resolves its own (see them with `ff9mapkit models <name>`). Values are whole **clip ids**, not gesture names (the `.eb` anim setters take a u16). The build warns on an unknown id, and on an id that is not one of *this* model's own clips (a foreign rig's clip binds by bone name and can pose the model wrong); ids in the mint band `60000-65535` are exempt, since they register at launch. In the Workspace this field has a **Browse…** that previews the rig's clips and fills the whole line — its text form there is `stand=560, walk=571` (blank slot = auto). |
| `pos` | `[x, z]`. Check warns when two solid rows stand closer than their collision reaches add up to -- they jam (a walk that reaches either stops there, and nothing passes between). A reach is the model's own: 56 for Vivi, the moogles and most NPCs and props, 80 for a bigger rig, 96 for the player, 160 for a `[[chest]]`; two rows on opposite gates of one flag, or on beat windows that never meet, are never there together and are not reported, nor is a `hidden` one on the player's spawn or arrival. |
| `face` | OPTIONAL standing facing (0..255; 0=south/toward the camera, 64=west, 128=north, 192=east — the same compass `[player]`/chest/prop `face` uses). Absent = 0. Rides the object's own `TurnInstant`, so the NPC is already turned on frame 0. **Head-tracking cannot override it.** An NPC does turn its *head* to watch the player at 31–2000u (the `SetHeadFocusMask` pairing: it looks at you iff its TargetMask shares a bit with your SelfMask — the kit's default mask does, as do 118 of the 156 catalogued rigs), but head focus never rotates the **body**; that needs `FollowFocus` (`0x91`), which the kit never emits. So `face` is what the NPC's shoulders hold, permanently. In-game confirmed. |
| `shadow` | OPTIONAL blob shadow — same key as `[player] shadow`: absent/`true` = the stock shadow for this NPC's model, `false` = none, `{ size, intensity }` = override. Covers behavior units (they are `[[npc]]`s). |
| `dialogue` | a line shown when talked to (assigned a non-colliding high text id automatically). |
| `text_id` | use an explicit text id instead of `dialogue`. |
| `speaker` | optional attribution, rendered FF9's own way — the name on its own line, then the dialogue in curly quotes. See *Speaker names & the tail* below. |
| `tail` | the dialogue window's pointer corner (`UPR` default). See below. |
| `requires_flag` | GlobBool index (or a `[[flag]]` name) — the NPC only **appears** when that story flag is SET (its Init returns early otherwise: no model, not interactable). For story-gated characters. |
| `requires_flag_clear` | …only appears when the flag is CLEAR (the inverse — e.g. an NPC that leaves once an event fires). |
| `scenario_min` / `scenario_max` | a **story-beat window** — the NPC only appears while `scenario_min ≤ ScenarioCounter < scenario_max` (min **inclusive**, max **exclusive**). Either bound may be a raw beat number or an area name (e.g. `"Dali"`). This is FF9's **rotating-cast** idiom: the NPC self-gates on the story clock, so it's present only during a stretch of the game. Composes with `requires_flag` (both must hold). See *Rotating casts* below. |
| `sheathed` | `true` — what the NPC `holds` starts **out of sight** (attached to the hand, not drawn), and the NPC keeps its ordinary stance. A cast scene's `draw` step shows it and `sheathe` hides it again: a knight who draws his sword when the fight comes. Stock shows a field sword the same way: the weapon is its own object attached to the hand bone (field 554's Steiner: `AttachObject(sword, Steiner, 16)`), not part of the character's model, so no animation alone can draw it. |
| `holds` | a **prop the NPC holds in hand** — a prop-archetype name (`"cup"`, `"sword"`, `"save_the_queen"`) or a model, or a **list** of them. The kit attaches each prop to the right hand-bone *and* poses the prop + the holder correctly, **auto-resolved for this holder's model** from the shipping `AttachObject` catalog (`tools/extract_attach_poses.py` → `_held_poses.py`). So `holds = "save_the_queen"` on a `beatrix` puts the sword in her hand at her real holding pose. A (holder, prop) pair not in the catalog falls back to bone 11 + the prop's resting pose (and leaves the holder's pose alone). |

### Speaker names & the dialogue tail

FF9 has **no speaker name-box**. Who's talking is shown by the dialogue window's **tail** (the little
pointer), and attribution — when shown at all — is authored into the text. The kit renders `speaker`
**exactly the way the real game does** (byte-censused across 12,711 stock entries, 2026-07-18): the
name on its **own line**, then the dialogue wrapped in **curly quotes** on the next —

```
Vivi
“I missed you, Zidane.”
```

— never `"Vivi: …"` (no stock entry uses a colon join). Two optional keys (on `[[npc]]`, `[[event]]`,
`[[savepoint]]`, `[[choice]]`, and cutscene `say` steps) make that ergonomic:

- **`speaker`** — the attribution. Use one of FF9's **renameable name tags** for a party member so it
  tracks the player's chosen name: `speaker = "[VIVI]"` (also `[ZDNE]` Zidane, `[DGGR]` Dagger,
  `[STNR]` Steiner, `[FRYA]`, `[QUIN]`, `[EIKO]`, `[AMRT]`, `[PTY1]`–`[PTY4]`). A dialogue line that
  is **entirely parenthesized** renders as FF9's *silent-thought* form — name line + `(the thought)`,
  no quotes (`dialogue = "(Hmm... She sure is dressed funny.)"`). **No speaker = no name line and no
  quotes** — the stock convention for narration, signs and system windows. You can also just type the
  name and quotes into `dialogue` yourself for full control (e.g. the rare unattributed hushed aside
  `“(Kupo!)”`).
- **`tail`** — which corner the window's pointer comes from: `UPR` (default) `UPL` `LOR` `LOL` upper/
  lower-right/left, `UPC` `LOC` upper/lower-center, the `…F` force variants, or `DEFT` (engine
  default/auto). Handy when the default points the wrong way for an NPC's on-screen position.

```toml
[[npc]]
name = "Vivi"
preset = "vivi"
pos = [300, -600]
dialogue = "I missed you, [ZDNE]."   # renders as the name line + “I missed you, Zidane.”
speaker = "[VIVI]"                    # renameable name; or just "Vivi"
tail = "UPL"                          # pointer from the upper-left
```

Multi-line dialogue keeps **one** quote pair — the auto-wrap opens `“` on the first dialogue line and
closes `”` on the last, exactly as stock does. (Avoid `[PAGE]` inside a *spoken* line with a speaker:
stock never quotes across a page break — give each conversation line its own entry/`say` step.)

### Window styling (style · window · actor · instant · speed · duration · window_pos · box · no_turbo · no_focus · polled)

Every dialogue-bearing block — `[[npc]]`, `[[event]]`, `[[on_entry]]`, `[[choice]]` (+ its options),
and cutscene `say` steps — takes the same optional presentation keys. All default to exactly what the
kit always emitted (an ordinary speech bubble), so omitting them changes nothing.

- **`style`** — which of FF9's window styles to use. Named for the nine forms the stock game ships:

  | name | looks like | stock uses it for |
  |---|---|---|
  | `"bubble"` *(default)* | speech bubble, tail at the speaker | ordinary dialogue |
  | `"plain"` | screen-fixed plain panel | system announces, signs, pickers |
  | `"notail"` | chat frame, fixed, no tail | tutorial pages, HUD toasts |
  | `"transparent"` | frameless floating text | letters, narration overlays, counters |
  | `"mognet"` | plain panel + “Mognet” caption | moogle menus |
  | `"ate"` | plain panel + “Active Time Event” caption | ATE titles and pickers |
  | `"bubble_nopan"` | bubble, camera does **not** pan to the speaker | QTE prompts, rituals |
  | `"bubble_notail"` | attached to the actor but tail-less | off-screen voices, “Zzz…” |
  | `"bubble_transparent"` | frameless text floating on the actor | the Hot & Cold dig number |

  A raw flags byte (0–255) is also accepted. Captions (`mognet`/`ate`) only exist in the non-bubble
  family — the engine drops the caption if the bubble bit is set, which is why there is no
  `"bubble_ate"`. A non-bubble style with no explicit `tail` **centers** like stock's own system
  windows (on a detached window a tail code is a screen-corner anchor, not a pointer — set `tail`
  only if you want that corner anchoring).
- **`window`** — the script window id **0–7** (default 1). Two windows on **different** ids coexist;
  re-using an id replaces that window. Stock's conventions: 0–4 dialogue, 5 announce, 6 HUD, 7 the
  “Received …!” system slot.
- **`actor`** — attribute the window to `"player"` or a named `[[npc]]`: the tail points at them and
  the camera treats them as the speaker (the engine's `WindowSyncEx`, stock's own cutscene form). On
  `[[event]]`, `[[on_entry]]` and **zone** `[[choice]]` (an NPC-attached choice already speaks from
  its NPC; a cutscene attributes lines via its cast). Needs a bubble-family `style`. On a verbatim
  fork only `"player"` resolves.
- **`instant`** — `true` pops the window fully drawn (`[IMME]`, FF9's selector/system convention).
- **`speed`** — typewriter speed 1–255 (`[SPED=n]`; higher = slower reveal, engine tick table).
- **`duration`** — auto-close after N frames (`[TIME=n]`); the player cannot dismiss it early. On a
  blocking window this is a timed beat — stock's “On your mark! / Get set! / GO!” shape without the
  wait-and-close boilerplate.
- **`window_pos`** — `[x, y]` pins the window at an absolute position (`[MPOS]`; top-left corner, y
  measured down, PSX-screen units ~320×224). Pinning **detaches** the window from any speaker and a
  pinned window draws **no tail** (don't combine with `tail`).
- **`box`** — `[width, lines]` sets the `[STRT]` geometry. The engine auto-measures width whenever it
  can, so `width` mostly matters for centering system boxes; `lines` acts as a minimum height.
- **`no_turbo`** — emit `[NTUR]`, so a **turbo-dialog session cannot auto-close this window**. FF9's
  turbo skip (`Memoria.ini [Control] TurboDialog`, **on by default**; latched with **F9**, or held as
  RightBumper/Shift + Confirm) synthesizes a confirm **every frame with no player input**, and the
  engine fans that confirm out to *every* open window, closing each the instant its text finishes
  showing. The symptom is unmistakable and looks like a script bug: the window opens, the text
  appears, and it immediately plays its closing animation and unwinds the whole handler. A choice
  menu is immune already (the engine suppresses turbo while a selector renders), which is why a
  selector survives and every page opened after it dies.

  **Defaults to `true` on a READOUT window** — one whose text renders a live value (`[NUMB=]`,
  `[TEXT=]`, `[ITEM=]`) — because auto-skipping a number the player opened a menu to read doesn't
  speed anything up, it deletes the feature. Narrative dialogue keeps stock behaviour (turbo skips
  it, as it does the base game's); set `no_turbo = true` to protect one line. Setting
  `no_turbo = false` on a readout is refused by `lint` — opting out of this has to be deliberate.

  `[NTUR]` is the **only** inhibitor that leaves the player's own Confirm working. `hold`,
  `duration` and `no_focus` also stop the fan-out, but they do it by setting the engine's
  *button-inhibit* flag — which means the player can't dismiss the window either, and a **blocking**
  window nobody can dismiss hangs the script forever. Nothing is added when one of those is already
  present **and the window is not `polled`** — see the next two keys for why that exception exists.
- **`no_focus`** — emit `[NFOC]`: the engine's button-inhibit flag, so **only the script can close
  this window** (it also stops the window resetting a pending choice answer). On a **blocking**
  window — a `[[choice]]`/`[ate]` option's `reply`, an ordinary `[[npc]]` line, a `[[prop]]` or
  `[[event]]` message, a cutscene `say` — that is an unconditional **softlock**, and `lint` refuses
  it on *every* one of them (the same rule also covers `hold`, and a literal `[NFOC]`/`[TIME=-1]`
  written into the body). Its home is a window the script closes itself: a cutscene `open` step
  (which must carry its matching `close`), or a `polled` reply.
- **`polled`** (`[[choice.options]]` and `[ate]` options — the two lanes that emit the poll) — the
  **turbo-proof page**. Anywhere else `lint` refuses the key rather than ignoring it: it is *read*
  on every dialogue block (it defaults `no_focus` on), so an unwired `polled = true` would ship the
  softlock above with none of the async machinery that makes it safe. The reply is opened
  *asynchronously*, held, watched for a real button press, and closed by the script, instead of the
  ordinary blocking window. Use it for a page the player must actually **read** — a stats screen, a
  completion dashboard, a long readout — because a blocking window cannot be made turbo-proof at
  all: every tag that survives a latched F9 also blocks the player's own Confirm, and then the
  blocking window hangs.

  There are **two** turbo mechanisms, not one, and a polled page has to beat both. The first fans a
  synthesized confirm out to every open window (that's what `no_turbo` blocks). The second fires
  only when every open window is button-inhibited *and* one of them is in the bubble/transparent
  family *and* the script is polling for input — and it writes a confirm straight into the script's
  own input stream, so the poll reads a press nobody made. That second one is beaten by `[NTUR]`
  **or** by a window style outside that family, and the kit ships both guards:

  ```toml
  [[choice.options]]
  text = "Story & treasure"
  reply = """…"""
  polled = true
  style = "plain"      # 0/4/8/64/132 are safe; bubble/transparent (128/16/144/160) are refused
  ```

  `polled` defaults `no_turbo` and `no_focus` to `true`; `lint` re-checks the emitted entry and
  refuses `[IMME]`, `[PAGE]`, `[WDTH=…]`, any `duration`, and an unsafe `style` on a polled row.
  (`[WDTH=…]` is refused because it is **dummied** — the engine consumes the tag and does nothing —
  so on the one entry whose geometry has to be reasoned about exactly it is a dead tag standing
  where the real mechanism is: a polled page bakes its width **once**, at the async open, from the
  values published just before it.) The shape is one of stock's most common idioms (2,034 sites
  across 115 shipping fields — Chocobo's Forest counts your catches this way).
- **`dim`** — wrap the window in one of **stock's reading fade brackets** (censused across all 817
  field scripts; 241 bracket sites). On `[[npc]]`, `[[event]]`, `[[on_entry]]` and cutscene `say`
  steps; pairs naturally with `style = "transparent"`:

  | value | stock source | the feel |
  |---|---|---|
  | `true` / `"letter"` | Mognet mail (100 sites, 50 fields) | warm blackout in, **text bright on top**, restore out |
  | `"voice"` | the Memoria/Oeilvert/Kuja narrations | the text appears **first**, then the room dims under it |
  | `"inscription"` | the Berkmea monument, plaques | a **subtle** grey that cross-fades back — the gentlest |
  | `"blackout"` | Eiko's Ipsen-and-Colin story | hard cut to black; scene and text **fade in together** |

  **`dim_tint = [r, g, b]`** overrides the in-fade colour: the letter ships nine per-field tints in
  stock (`[220,220,250]` Alexandria/Dali · `[150,150,200]` Ice Cavern/Prima Vista · `[100,100,150]`
  Burmecia …), and the voice family spans grey depths (`[32,32,32]` Garland · `[48,48,48]` Soulcage
  · `[100,100,100]` the library eavesdrop · `[128,128,128]` Necron).

  **Faithful text pairings** (from the 12,711-entry speaker census): stock never Name-attributes a
  dimmed window. A **letter** opens with a *"From X to Y"* header line, a **voice**/**blackout**
  line is fully unattributed, an **inscription** is the carved text itself. A character's inner
  thought is NOT a dimmed window in stock — it's a normal speech bubble with `speaker` and a fully
  parenthesized line. Setting `speaker` on a dimmed window builds fine but has no stock precedent.

```toml
[[event]]                       # a sign on a wall: plain panel, pops instantly
zone = [[-300,-1100],[300,-1100],[300,-900],[-300,-900]]
message = "= Lindblum Air Cab =\nTo the Theater District"
style = "plain"
instant = true
once = false

[[cutscene]]
steps = [
  { say = "GO!", style = "notail", duration = 45 },        # a timed race caption
  { say = "(...did it start?)", speaker = "[VIVI]" },
]
```

### Coloured text (`{item}…{/}`)

Any authored line — NPC dialogue, event messages, cutscene lines, choice prompts *and* choice rows —
takes colour markup. Write `{colour}text{/}`; the build expands it to FF9's own tag pair.

**Colour in FF9 is semantic, not decorative.** Counted across the whole shipping script (20,438 colour
pushes, in every one of the game's 64 field text blocks), stock colours the parts of a line it *did not
author*: a substituted name in cyan, a quantity or item in yellow. It is how the game tells the reader
"this word came out of your save, not the script." Emphasis is not what it's for.

| write | colour | stock uses it for |
|---|---|---|
| `{name}` | cyan | a substituted name — a character, a place |
| `{item}` / `{amount}` | yellow | an item name, a quantity, gil |
| `{cyan}` `{yellow}` `{pink}` `{brown}` `{green}` `{white}` | — | direct control, if you need it |

```toml
dialogue = "Bring me an {item}Ore{/} and I'll pay {amount}300 Gil{/}, {name}[ZDNE]{/}."
```

Close every span with `{/}` — the build warns on an unclosed span or a stray close. Braces that aren't
a known colour name are left alone as ordinary prose, and a line with no markup is emitted byte for
byte as before. There is no grey: `909090` is in the engine palette and stock never uses it.

> The system "Received …!" box is deliberately **not** coloured — stock writes it plain (64 sites, one
> per text block) because the whole box is already non-prose. The kit's received box matches that.

Button glyphs pass through as `[DBTN=NAME]` (or `[CBTN=NAME]`, which follows the player's rebinding).
The names stock ships: `SELECT` `START` `PAD` `SQUARE` `CROSS` `CIRCLE` `TRIANGLE` `UP` `DOWN` `LEFT`
`RIGHT`.

> ⚠ **You cannot put a space after a glyph** — the engine discards every space that follows an inline
> image, all of them, not just the first (it is skipped in both the measuring and the drawing pass).
> Thin, hair and zero-width spaces go the same way. So write stock's own shape, a colon straight after
> the glyph:
>
> ```toml
> text = "[DBTN=CROSS]: Confirm"        # stock uses this 128 times
> ```
>
> A glyph mid-sentence (`"Press [DBTN=CROSS] to pick."`) renders flush against the next word no matter
> how you space it; the build warns. Stock never writes that shape — a glyph either leads a legend row
> or ends a phrase.
>
> There is one escape hatch if you really need it: a **no-break space** (`U+00A0`) is not treated as a
> space by the engine, so it survives and renders as a gap. It works, but stock does it nowhere, so
> reach for it only when the legend form genuinely won't do.

### Several windows at once (open · close · wait_window · raise)

A `say` step opens one window and blocks on it. Stock's richer presentations all come from *splitting*
that: open a window, keep running, and close it later — so two speakers can talk in unison, a hint can
hang under rolling dialogue, or captions can stage themselves. These are cutscene steps and work in
both flavors (narration and a cast):

| step | what it emits | notes |
|---|---|---|
| `{ open = "line", window = N }` | `WindowAsync` (`WindowAsyncEx` with an `actor`) | takes every window-styling key above; the scene runs on |
| `{ close = N }` | `CloseWindow` | on a `[PAGE]` entry this turns the page instead — one close per page |
| `{ wait_window = N }` | `WaitWindow` | blocks until that window is gone (the player's dismissal) |
| `{ raise = true }` | `RaiseWindows` | lifts text above a fade filter — needed only inside one |

An open window is **yours to close.** The build refuses a scene that opens a window and never closes,
waits, or re-issues it, because an async window outlives the scene and simply stays on screen. Stock
raises **once per open** and never re-raises an unchanged stack: the engine's raise is clamped per
window, so a third bare raise makes higher window ids draw in *front* of lower ones.

> ⚠ **A confirm press goes to *every* open window, not the topmost one.** So an async window that has
> to survive a line of dialogue must be **held** (`hold = true`, below) — otherwise the same press that
> advances the dialogue closes it too. The build refuses the unheld case. The one exception is the
> window a `wait_window` is waiting on: that one is *meant* to be dismissed, so leave it unheld (and
> holding it would hang the wait forever — also refused).
>
> ⚠ **Two windows on screen at once can overlap, and the engine will not move them.** It only flips
> tails; the lower window id draws in front and clips the other's first characters. Give simultaneous
> speakers real horizontal separation *and* a bit of depth stagger.

### Text-synchronized beats (signal · hold · wait_signal · set_signal)

FF9 has one clock that runs from the *text* back to the *script*: a tag inside a line fires when that
position in the string appears on screen, and the script can block until it does. That is how stock
makes two windows pop in unison, and the same substrate will time a camera cut or a sound sting to a
particular word.

- **`signal = "+"`** on a `say`/`open` line — `[INCS]`, bump the signal when the line finishes typing.
  `signal = n` sets it to `n` instead (`[SIGL=n]`).
- **`hold = true`** — `[TIME=-1]`: the window cannot be dismissed and stands until the script closes
  it. Pair it with `signal` for stock's unison shape; a bare `[INCS]` does **not** inhibit the button,
  which is why stock's own entries carry both tags. (Mutually exclusive with `duration`.)
- **`{ set_signal = n }`** — write the signal from the script (`SetDialogProgression`). Stock always
  zeroes it before a handshake and again after.
- **`{ wait_signal = n, timeout = 250 }`** — block until the signal reaches `n`.

**The wait is always guarded, and there is no unguarded form.** Text is not a guaranteed event — a
shorter translation may omit the tag, a skip may race it — so stock puts a frame countdown beside every
one of these waits and seeds it to 250 frames (~8s). `timeout` is a ceiling, not a schedule: the loop
exits the frame the signal arrives. The build reports a `wait_signal` whose target no line in the scene
can reach, since that wait can only end by timing out.

```toml
[[npc]]                                        # the cutscene's actors are [[npc]]s, named here
name = "zorn"
preset = "zorn"
pos = [-150, -400]

[[npc]]
name = "thorn"
preset = "zorn"                                # one jester rig serves both
pos = [150, -400]

[[cutscene]]                                   # stock's Zorn & Thorn unison, in the kit's spelling
actors = ["zorn", "thorn"]
steps = [
  { set_signal = 0 },
  { actor = "zorn",  open = "We'll be very grateful!",  speaker = "Zorn",  window = 2, signal = "+", hold = true },
  { actor = "thorn", open = "Very grateful, we'll be!", speaker = "Thorn", window = 3, signal = "+", hold = true },
  { wait_signal = 2 },                         # both lines have finished typing
  { wait = 90 },                               # let the player read them together
  { close = 2 },
  { close = 3 },
  { set_signal = 0 },
]
```

### Control locking (lock · lock_menu)

**The engine has no dialog lock.** A window only blocks the script thread of the object that opened
it — the player walks freely under any open window unless the script locks control. Stock locks on
**every** window-bearing talk handler (1,108 of 1,108 — the movement census,
`studies/movement/SURVEY.md` in the source repo), and its only lock-free windows are six passive banners. The kit
mirrors that law with per-lane defaults:

- **`lock`** — hold player control (`DisableMove`…`EnableMove`) around the body.
  - `[[npc]]` dialogue: **default `true`** (the stock talk bracket). `lock = false` is the
    deliberate walk-under opt-out.
  - `[[event]]` `trigger = "action"`: **default `true`** (stock's press-sign shape — a locked read).
  - `[[event]]` `trigger = "walk"` (tread): **default `false`** — the toast/banner idiom (stock's
    passive `WindowAsync` banners; the countdown captions). `lock = true` turns a tread event into
    a held story beat: the body is compiled into a **player function** and dispatched with
    `RunScriptSync` — the delegation shape proven in-game (an inline lock + `Wait` tread body froze
    on a real playtest; the exact engine discriminant is still open, so the kit always delegates).
  - `[[on_entry]]`: **default `true`** (the entry beat already locked); `lock = false` shows the
    message as a free banner during the entry.
  - A `[[choice]]` is **always** locked (without the bracket the d-pad would move the character
    under the menu) — it takes no `lock` key.
  - ⚠ **One lock-holding entry beat at a time.** An `[[on_entry]]` message and a load `[cutscene]`
    are separate concurrent entries, each with its own bracket — dismissing one fires its
    `EnableMove` and frees the player in the middle of the other. Keep them disjoint: gate the
    hook (`entrance` / `requires_*`), or give it `lock = false`.
- **`lock_menu`** — additionally hold the main menu shut (`DisableMenu`…`EnableMenu`, the save
  point's proven double bracket) for the body. On `[[npc]]`, `[[event]]` and `[cutscene]`. Note a
  bare `lock` already suppresses the menu *while movement is locked* (the engine couples them);
  `lock_menu` keeps the suppression explicit and stock-macro-shaped. Needs the lock.
- **After a battle, the grant is restore-not-grant.** The after-battle handler (`Main_Reinit`)
  re-enables control **only if control was on before the battle** — the engine restores the
  pre-battle state and the kit's handler reads it — so a scripted battle that fires in the middle
  of a locked scene returns *still locked* and the scene's own bracket hands control back. (Stock's
  Reinit has the same semantics via its flag macro.) Nothing to author; stated here because it is
  the contract `stay_locked` and scripted battles rely on.
- **Partial control** (`[[event]] mask_buttons` / `unmask_buttons`) — stock's tutorial/minigame
  lane (`AddControllerMask`): the named buttons simply stop arriving, and masking the
  **directions** freezes walking *independently of the lock*, leaving button presses live.
  ⚠ Masking **any** direction bit stops *all* walking (the engine's movement mask is all-or-nothing,
  `EventInput.CheckPlayerControl`) **and kills the main menu** — `EnableMove`'s menu re-grant is
  `IsMenuON && IsMovementControl` (`DoEventCode.cs:1076`), so a direction mask suppresses the menu
  even after control returns. What survives is button presses, which is exactly stock's tutorial
  shape (you can only press what the tutorial wants). Design accordingly: **while a direction mask
  is up the player cannot reach anything**, so whatever removes it must be triggerable from where
  they stand (or be in the same body).
  Names: `select start up right down left l1 l2 r1 r2 triangle circle cross square`, plus the
  group `"directions"` (stock's own 240 — the Marsh/Chocobo tutorial walk-freeze). A mask is
  **standing state**: pair the masking event with an unmasking one — it does not auto-restore,
  though any scene transition (a field warp, a battle) clears it (`SceneDirector.ReplaceNow` →
  `ClearPadMask`), so it cannot leak across fields. Because the mask **outlives the lock bracket**,
  the natural shape is a normal *locked* event: when its window closes control returns — menu,
  Action and talking all work — and the feet stay dead until something unmasks them.
  ⚠ **Clearing the mask does not, by itself, restore walking** — the *controller-deactivation law*.
  A movement mask makes the player's actor controller switch **itself** off
  (`FieldMapActorController.cs:170-173`), `RemoveControllerMask` re-activates nothing, and the only
  script-reachable revive is **`EnableMove`** (`DoEventCode.cs:1068`). A **locked** body self-heals
  (its closing `EnableMove` revives it); an **unlocked** one would freeze the player permanently, so
  the kit emits the `EnableMove` for you after an unlocked `unmask_buttons`. What is **refused** is
  an unlocked body that masks and *never* unmasks — nothing in the field could undo it.

### Rotating casts (story-event fields)

Real FF9 town/story fields don't have a fixed roster — the cast **rotates by story progress**. The
shopkeeper in a shop is a different character on disc 1 vs. disc 4; a guard is at his post only during a
siege. The engine does this by having each actor self-gate on the **ScenarioCounter** (the ordered story
clock): the object's Init returns early — no model, no interaction — unless the story is inside its beat.

`scenario_min` / `scenario_max` author exactly that. Put two NPCs **at the same spot** with **adjacent
half-open windows**, and the cast swaps at the boundary — a rotating shopkeeper in four lines:

```toml
[[npc]]
name = "keeper_disc1"
model = "GEO_NPC_F0_BAR"
pos = [120, -400]
opens_shop = 4
scenario_min = 2600     # appears from the Dali beat (ScenarioCounter >= 2600) …
scenario_max = 10930    # … until the Pandemonium beat (< 10930)

[[npc]]
name = "keeper_disc4"
model = "GEO_NPC_F1_BBA"
pos = [120, -400]       # SAME spot
opens_shop = 4
scenario_min = 10930    # takes over at 10930 onward — the two windows tile seamlessly
```

Because the window is **half-open** (`[min, max)`), adjacent members never overlap (no stacked pair) and
leave no gap. A one-sided window is fine: `scenario_min` alone = "from this beat on"; `scenario_max` alone
= "until this beat". Combine with `requires_flag` for a member gated on both a beat *and* a story bit. To
find the right beat numbers for a real field you're forking, `ff9mapkit fork-report <field>` prints the
field's ScenarioCounter gates and (for a rotating field) a beat→cast table. The authored gate is the exact
byte shape `fork-report` reads back, so a forked-then-reauthored roster round-trips through the analyzer.

> This is the **authoring** side of fork-fidelity gap #13 (story-event director / rotating cast). Carrying a
> real field's rotating cast faithfully is `--verbatim` + `[startup] scenario = N`; *authoring* a new one (on
> a from-scratch or edited field) is these keys.

### Line breaks & pages

FF9 dialogue windows are **not** one screen — they take multiple lines and multiple pages. In any
`dialogue` / `message` / `say` string:

- **auto-wrap (default ON).** FF9 itself does **not** word-wrap: the window grows to fit the widest
  line, so an unbroken long line runs off the screen. ff9mapkit therefore breaks long lines for you at
  build time. You can just write a whole sentence and it will be wrapped to fit:
  ```toml
  dialogue = "It's so good to see you again — I have so much I want to tell you about everything."
  ```
- **manual line break** = a `\n` — wrapping respects your breaks (it only re-flows a line that is still
  too long), so use `\n` when you want the breaks in an exact spot:
  ```toml
  dialogue = "First line.\nSecond line."
  # or a multi-line string:
  dialogue = """First line.
  Second line."""
  ```
- **new page** = the `[PAGE]` tag — the window shows a ▼ and advances on confirm (each page wraps on
  its own): `dialogue = "Page one.[PAGE]Page two."`

#### `[dialogue]` — wrap control (optional)

| key | meaning |
|---|---|
| `wrap` | max line width in *width units* (≈ average characters). Default **28** (conservative — never overflows). `wrap = false` (or `0`) turns auto-wrap **off** (you hand-break every line). |

```toml
[dialogue]
wrap = 32          # allow fuller lines; or `false` to wrap nothing
```

> **Why "width units" and not pixels.** FF9's dialogue font is a *runtime dynamic TrueType* font (the
> bundled `TBUDGoStd-Bold`, or whatever you set in `Memoria.ini [Font]`), measured by Unity at a
> configurable size — so there's **no fixed pixel width** to target and the exact fit differs per
> install. ff9mapkit models *relative* glyph widths (a `W` costs ~3× an `i`) and wraps at a safe
> budget, erring toward wrapping a hair early. If you want fuller lines, do one in-game check and raise
> `wrap` to your install's true maximum. A single word too wide to fit a line is reported as a build
> warning.

> **Multi-page sizing gotcha.** FF9 sizes the window **once** to fit the *biggest* page (widest page's
> width, tallest page's line count) and reuses that size for every page (`Dialog.cs`) — so a short
> page shows blank space below its text. For clean results, **keep pages balanced** (same number of
> `\n` lines each), or just use a single page with `\n` breaks (the most predictable). Most FF9 field
> dialogue is single-page.

(These pass straight through to FF9's text engine; entries are delimited by the `[TXID=]`/`[STRT=]`
markers, so a newline inside a line is safe, and the `.mes` is written with LF.)

---

## `[[prop]]` (optional, repeatable)

A static **set-dressing object** — a chest, tent, save point, barrel, ladder, sign. Unlike an `[[npc]]`,
a prop is **not a character**: it does NOT turn to face the player (no head-tracking) and just holds a
fixed pose. Placed via the real FF9 prop recipe (`SetModel` + a static `SetStandAnimation` +
`EnableHeadFocus(0)`), grounded byte-for-byte in shipping fields — not emulated. A `motion` table sets
it moving on a computed path instead ([Computed motion](#computed-motion-motion)).

```toml
[[prop]]
prop = "chest"            # a built-in prop archetype: model + its canonical pose (see docs/ARCHETYPES.md)
pos  = [120, 150]
# face = 64               # optional facing (0=south, 64=west, 128=north, 192=east)

[[prop]]                  # OR place any model directly:
model = "GEO_ACC_F0_TBX"  # a prop model id or GEO name (browse `ff9mapkit models`)
pos   = [-200, 150]
pose  = "close"           # optional pose (see below)
```

| field | meaning |
|---|---|
| `prop` | a built-in **prop archetype** → model + its canonical resting pose (`chest`, `tent`, `save_book`, `feather`, `balloon`, `ladder`, `book`, `cask`/`barrel`, `lever`, `vat`, `pickaxe`, `aircab`, `letter`, `cactus`, `sword`, …). Full list with locations: [`docs/ARCHETYPES.md`](ARCHETYPES.md). For anything else use `model`. |
| `model` | explicit alternative to `prop`: a prop model **id** or exact **GEO name** (`"GEO_ACC_F0_TBX"`). |
| `pose` | OPTIONAL static pose — an **action name** (`"close"`, `"save_open"`) resolved via the model→anim catalog, **or a raw clip id**. Omitted → a sensible resting pose. A held pose is a **one-shot**, so a name resolves against the model's **own form first**; a name only the cross-form join answers still builds (backward compat) but `lint` names the trap and the own-form alternatives — a different form code is a different skeleton. A prop's *true* pose is often a raw clip the name-join doesn't list (the save book rests at `1872`); `tools/extract_prop_poses.py` harvests the canonical one from shipping fields (already baked into the archetypes). In the Workspace, **Browse…** previews this prop's own clips. |
| `pos` | `[x, z]` world position (on the walkmesh). |
| `face` | OPTIONAL facing (0..255; 0=south, 64=west, 128=north, 192=east). With a `motion` that turns, `face` is an offset added to the computed facing (see [Computed motion](#computed-motion-motion)). |
| `requires_flag` | OPTIONAL GlobBool index (or a `[[flag]]` name) — the prop only appears when that story flag is set (same gating as `[[npc]]`). |
| `motion` | OPTIONAL **computed motion**: the prop orbits a point, shuttles between two points, bobs, spins or swings, on its own, from the field's first frame. A table (`{ radius = 300, period = 128, turn = "travel" }`) — see [Computed motion](#computed-motion-motion). |
| `collision` | OPTIONAL, default `true`. `false` = a **walk-through** prop (`SetObjectFlags(7)` — show + both collision-EXEMPT bits, the pattern 3345 shipping objects use for held items/effects/render-only set dressing): the player passes straight over/through it. For floor markers (a `[[coop]]` plate stone, a painted-circle stand-in) and dense scenery. Talk/dialogue still works. A `motion` prop that changes position must set `false` (see [Computed motion](#computed-motion-motion)). |
| `attach_to` | OPTIONAL — the **`name` of an `[[npc]]`** to *attach* this prop to (a held item: a cup, a sword). The prop binds to that NPC's `bone` and follows it (the engine's `AttachObject`). Give it the **held** `pose` — props often have a per-holder held orientation (the cup has `dom`/`zdn`/`jjy` poses), so pick the one matching the carrier. |
| `bone` | OPTIONAL attachment bone index (default **11**, the right hand the shipping cup uses; e.g. 13/19 for other models). |
| `shadow` | OPTIONAL blob shadow. Absent = **what stock does with this model**: stock's own scripts switch the shadow OFF (`DisableShadow` in the object's Init) for most set dressing — 68 of the 84 accessory models it shows standing free: the tent, the save book, the letter, the cactus — and leave it on for the rest (every chest, the cask/barrel, the aircab), so the prop casts only where stock's does (census `_shadowparams.STOCK_CASTS`). A model no stock object shows standing free (custom / minted / only ever held) casts none. `true` = cast anyway at the census size, `false` = none, `{ size = N, intensity = N }` = cast with an override (the ranges of `[player] shadow`: intensity stops at 15). A composite applies an explicit value to every part; absent, each part follows its own model (a `save_point` composite's moogle casts, its book does not). **A held prop (`attach_to`) never casts** — stock disables 139 of its 140 held objects, and the engine takes a held item's blob height from its bone-local offset — so `shadow = true`/a table there is a validate error. On a field that ships `[field] mapconfig` the MCF shadows every actor at its own size, so the one lever is OFF, as stock's is: a part that must not cast (held, a stock-dark model, or `false`) gets stock's `DisableShadow` in its Init, one that casts gets nothing, and a `{ size, intensity }` table is ignored (build warning). This holds on a verbatim fork too. An airborne `motion` prop must set `false` (see [Computed motion](#computed-motion-motion)). |

A prop is non-interactive by default. Composite set pieces (a full **save point** = `moogle` + `save_book`
+ `feather` + `balloon`) are just several `[[prop]]` / `[[npc]]` at one position. An **attached** prop
(`attach_to`) is the held-item path — `[[npc]] name = "barkeep"` + `[[prop]] model = "GEO_ACC_F0_CUP",
attach_to = "barkeep", pose = <held>` puts the cup in the barkeep's hand.

### Computed motion (`motion`)

A `[[prop]]` with a `motion` table moves on its own: it can **orbit** a point, **shuttle** between two
points, **bob** up and down, and **spin** or **swing** its facing. The channels combine — a balloon can
orbit, bob and face along its path at once. The build adds ONE small script per field that re-places
every moving prop each tick from the engine's own sine and cosine. Its only state is that script's own
private counters: no flags, no Map or Global variables, nothing that reaches a save. The build computes
the motion with the same integer math the engine runs, so it knows every prop's exact position on every
tick and prints it.

The prop's `pos = [x, z]` anchors the motion: the orbit's centre, the shuttle's start, or the spot a
bob, spin or swing happens on. `motion` is an inline table or a `[prop.motion]` sub-table (with
`[prop.motion.bob]` for the bob).

```toml
[[prop]]                  # orbits (0, -800) at radius 300, 150 units up, facing along its path
prop = "balloon"
pos = [0, -800]
collision = false         # required: a prop that changes position is walk-through
shadow = false            # required: an airborne prop casts no blob
motion = { radius = 300, period = 128, height = 150, turn = "travel" }

[[prop]]                  # the same orbit half a lap behind, bobbing ±150 four times a lap
prop = "cask"
pos = [0, -800]
collision = false
shadow = false
motion = { radius = 300, period = 128, phase = 0.5, height = 200, turn = "travel", bob = { amp = 150, period = 32 } }

[[prop]]                  # slides from (-1000, -1600) to (-302, -1600) and back, easing at each end
prop = "chest"
pos = [-1000, -1600]
collision = false         # a mover at floor level keeps its shadow
motion = { to = [-301, -1600], period = 150 }

[[prop]]                  # turns in place, counter-clockwise, once every 64 ticks
prop = "sword"
pos = [750, -350]         # turns only, so it may stay solid
motion = { turn = "spin", period = 64, reverse = true }

[[prop]]                  # rocks ±40 facing bytes (±56 degrees) either side of north
prop = "fish"
pos = [750, -1350]
face = 128
motion = { turn = "swing", swing = 40, period = 75, phase = 0.25 }
```

| key | type | default | meaning |
|---|---|---|---|
| `radius` | integer, 1..8191 world units | — | **Orbit**: a circle of this radius around `pos`. Not with `to`. |
| `to` | `[x, z]` integers | — | **Shuttle**: back and forth between `pos` and `to`, sine-eased (slow at each end, fastest midway). Each axis at most 16382 from `pos`; not equal to `pos`. The far end is reached exactly when `period` is even at phase 0 (1 unit short of `to` on an axis with an odd difference); otherwise the clock never lands on the half cycle and the prop turns back a little short. The build prints the far end the prop actually reaches. |
| `period` | integer, 2..8192 ticks | — | One full cycle: an orbit lap, a shuttle round trip, a spin turn, a swing there and back. Required with `radius`, `to` or `turn`. |
| `phase` | number in [0, 1) | `0` | Where the cycle starts at tick 0, as a fraction of a cycle along the direction of travel (resolution 1/4096). Needs `radius`, `to` or `turn`; a bob takes its own `phase`. |
| `reverse` | boolean | `false` | Counter-clockwise seen from above. Only for an orbit or `turn = "spin"`. On an orbit it reverses the one shared angle, so a `turn = "swing"` on that orbit swings counter-clockwise first too. |
| `height` | integer, within ±16383 world units | `0` | The path's height: **absolute** world height, up-positive (the `y` of `[[jump]] to` and `[[platform]] land`), NOT height above the floor. `0` is the floor of a flat novel field (the y-0 plane). Only that flat floor is proven in-game: `ff9mapkit lint` warns when a mover's path runs over walkmesh at another height. A non-zero `height` on its own, with no other key, is a **hold**: the prop stays put at that height (`motion = { height = 300 }`). |
| `bob` | table `{ amp, period, phase }` | — | A vertical sine added to any motion: `amp` 1..8191 world units either side of `height`; `period` 2..8192 ticks (default: the motion's `period`); `phase` in [0, 1) (default 0). It rises first. On an orbit, or a shuttle toward or away from the camera, a small slow bob folds into the path's own on-screen up-and-down and cannot be seen (see **A bob that reads**). |
| `turn` | `"travel"` / `"spin"` / `"swing"` | absent | The facing channel. `travel` faces along the orbit (needs `radius`). `spin` turns in place, one full turn per `period` (not with `radius`: an orbiter already turns once a lap — use `travel` plus a `face` offset). `swing` rocks either side of `face` (with any path, or none). Absent = the prop keeps its `face`; the motion never touches its facing. |
| `swing` | integer, 1..127 facing bytes | — | How far `turn = "swing"` rocks either side of `face` (32 = 45 degrees). Required with, and only with, `turn = "swing"`. |

At least one of `radius`, `to`, `bob` or `turn` is required, or a non-zero `height` alone (a hold). A
hold takes no `period`, `phase` or `reverse`: nothing about it repeats. It is still a mover: walk-through,
shadowless, re-placed every tick by the same script (which carries on after a battle), and one of the 16.
A hold draws at its height both beside other movers and as a field's only mover (proven in-game).

**Ticks.** A tick is one pass of the field's event engine: 30 a second at Memoria's default
`FieldTPS = 30` (`Memoria.ini` `[Graphics]`), faster with a higher `FieldTPS` or the game's High Speed
Mode. Periods are exact in ticks, with no rounding: a prop returns to exactly the same pose every
period, and props that share a period stay in step for the whole visit.

**Compass.** At phase 0 an orbiter sits due north of its centre (+z, the far side of an unyawed room)
and moves clockwise seen from above: north, east, south, west (`reverse` goes the other way). Facing
bytes also increase clockwise: 0 south (facing the camera), 64 west, 128 north, 192 east — so a
forward `spin` turns clockwise. The `travel` facing is the orbit angle (as a facing byte, 256 a
turn) plus 192: at north, heading east, it faces 192. A shuttle starts at `pos`, a swing starts at
`face` and turns clockwise first (counter-clockwise on a `reverse` orbit), and a bob starts at `height`
and rises first.

**`face` is an offset.** With a `turn`, the prop's `face` (0..255) is added to the computed facing:
`spin` turns from `face`, `swing` rocks ±`swing` about `face`, and `travel` adds `face` to the
along-the-path facing. An orbiter that **faces the centre** is `turn = "travel"` with `face = 64`
(`face = 192` with `reverse`); one that **faces outward** is `face = 192` (`64` with `reverse`).

**A bob that reads.** The height and the bob are drawn exactly (proven in-game), but a bob can still be
invisible. The camera looks down at the floor, so a path that moves toward or away from the camera (an
orbit, or a shuttle with any depth in it) already carries the prop up and down the screen: at a 48°
pitch a unit of depth moves it about 1.45 times as far as a unit of height. A bob that is small and slow
next to that up-and-down folds into it and reads as a slightly reshaped loop. `ff9mapkit lint` counts a
bob as reading when it moves the prop at least one field pixel and either its own up-and-down is
**faster on screen than the path's** at every point of the lap (so it can turn the prop around
anywhere), or it **out-travels** the path's own up-and-down -- judged on the part of the path each
camera actually shows. That rule is the kit's model; the one owner observation behind it is the
invisible cask below. Neither the phase nor the direction changes the verdict, and a slightly faster
or larger bob never reads worse. On a radius-300, 128-tick orbit at that
pitch the orbit's up-and-down peaks at about 1.5 field px a tick: ±60 every 256 ticks (0.1 px a tick)
could not be seen, ±60 every 32 ticks (0.8) does not read either, and ±120 every 32 (1.6) and ±150
every 32 (2.0) do. A sideways shuttle, a small orbit under a big bob, or a bob-only prop has little or no
up-and-down to fold into, so its bob reads once it moves the prop a visible amount. A bob period of 2 or
3 ticks is a flicker, never a bob. lint judges every bob through each of the field's cameras that shows
the prop and gives one note per prop, naming the cameras it fails on and only fixes it has checked on
every camera that shows the fixed prop: the longest bob period that reads (a period the field already
runs, or one another prop's note names, when a new one would pass the field's 8 -- so any mix of the
notes' fixes stays within them), or a larger amp with the height that keeps the bob's lowest point (above the
floor, if it was). A fix never snaps, never carries the prop behind a camera, and never takes it
further off a camera's canvas than the author's own bob goes.

**Rules.** `ff9mapkit lint`, `ff9mapkit motion` and the build refuse each of these with the same message:

- **Novel fields only.** A field with `[verbatim_eb]` or a donor (`[verbatim_eb] donor`,
  `[field] source_field`, `[field] borrow_field`) is refused: the engine runs per-field fixes inside
  these opcodes, keyed on the donor's id. `lint-campaign` refuses a campaign member the manifest forks
  from a real field the same way. A novel field that borrows only art (`[field] borrow_bg`) is fine.
- **A prop that changes position is walk-through**: `radius`, `to`, `bob` or a non-zero `height` needs
  `collision = false`. A prop that only turns, at height 0 (a spinning statue), may stay solid.
- **An airborne prop casts no shadow**: a non-zero `height` or a `bob` needs `shadow = false` (the engine
  draws the blob at the prop's own height, a dark disc hanging in mid-air, never on the floor below). A mover
  at floor level keeps whatever shadow it declares.
- **No airborne mover on a field that ships `[field] mapconfig`**: after a battle the engine rebuilds
  the actor and the MapConfigData gives it a shadow again.
- **A mover exists for the whole visit**: no `requires_flag` / `requires_flag_clear`, no `attach_to`,
  and not a composite archetype (`save_point`). The prop's other keys work as usual.
- At most **16** moving props and **8** distinct periods per field (a bob's own period counts).
- `motion` is a `[[prop]]` key; on an `[[npc]]` it is an error (the engine re-grounds a walker every
  frame).

The build also re-checks the script it compiled and refuses rather than move the wrong thing: each
mover's object must be the prop the toml names, its setup must finish in one frame, and the motion
script must start after every mover exists.

**When it runs.** The motion starts on the field's first frame, already at its tick-0 pose (no pop
into place), and restarts from tick 0 on every field entry. After a random battle it carries on from
where it was, mid-cycle. (All three are proven in-game.) By the engine's rules it also restarts on
~ → Reload field and when a save is loaded in the field, and it keeps running through fades, dialogue and
cutscenes (read from the engine source; not yet observed in-game). In co-op each machine
runs its own motion from its own entry, so the two players can see a prop at different points of its
cycle.

**What the build prints.** Among its `warning:` lines, `ff9mapkit build` (and every deploy)
prints one summary line and one line per mover: the path, the period in ticks and seconds, the
x/z/height ranges, the largest step per tick (`max <= N u` when it is only a bound: a mover whose
periods' joint cycle is over 16384 ticks), and the exact pose (x, height, z, facing byte; `-` = no
facing written) of ticks 0-3. The build's lines also name the entry slots (the motion script's, and
each mover's `uid`). As `ff9mapkit motion` prints them for the balloon and chest above plus a fast
orbiter (`motion = { radius = 8191, period = 64 }`):

```
[[prop]] motion: 3 mover(s) on 3 clock(s) (128, 150, 64 ticks; 30 ticks = 1 s at the default FieldTPS)
[[prop]] 'balloon' motion: orbit r 300 about (0, -800); height 150; period 128 (4.27 s), phase 0; turn travel; x -300..300 z -1100..-500 h 150; max 15.3 u, 2 bytes/tick; ticks 0-3 (x,h,z,face): (0,150,-500,192) (14,150,-501,194) (29,150,-502,196) (44,150,-504,198)
[[prop]] 'chest' motion: shuttle (-1000, -1600) -> (-302, -1600); height 0; period 150 (5.00 s), phase 0; x -1000..-302 z -1600 h 0; max 15.0 u, 0 bytes/tick; ticks 0-3 (x,h,z,face): (-1000,0,-1600,-) (-999,0,-1600,-) (-998,0,-1600,-) (-997,0,-1600,-)
[[prop]] 'hand_bell' motion: orbit r 8191 about (0, -800); height 0; period 64 (2.13 s), phase 0; x -8191..8191 z -8991..7391 h 0; max 804.7 u, 0 bytes/tick; ticks 0-3 (x,h,z,face): (0,0,7391,-) (801,0,7351,-) (1597,0,7233,-) (2377,0,7037,-) -- SNAPS: over the smoother's 400 u / 45 deg per tick
```

Memoria's frame smoother interpolates a step under 400 world units and a turn under 45 degrees (32
facing bytes) per tick. A prop past either limit visibly jumps: its line ends in `SNAPS` (`MAY SNAP` when only the
bound is over), and `ff9mapkit lint` repeats it as an advisory. Slow it with a longer `period` or a smaller `radius`.

**`ff9mapkit motion <field.toml>`** runs the same checks (an error exits 1) and prints the same lines
without building (no templates, no install; the entry slots are left out because the build assigns
them). `--csv OUT` writes every mover's pose tick by tick (`prop,label,tick,x,height,z,face`; `prop` is
the `[[prop]]` index, `face` is blank for a prop that does not turn): one full cycle of each mover by
default (capped at 8192 ticks, with a note), or `--ticks N` for all of them.

---

## `[photo]` (optional — player photo mode)

A **photo mode** for the player: a button press stops the player, and the view pans across the painting on the
d-pad. The player can hide characters and set pieces one at a time, and lay a warm tint over the screen. The close
button puts everything back and eases the camera back onto the player. A bare `[photo]` turns it on with the
defaults below:

```toml
[photo]                               # minimal: Select opens, d-pad pans, R1 hides, L1 tints, Cancel closes
```

```toml
[photo]                               # everything
open_button  = "select"               # select l1 r1 l2 r2
close_button = "cancel"               # cancel select l1 r1 l2 r2 -- may equal open_button (one button toggles it)
hide_button  = "r1"                   # each press hides the next step of `hide`
grade_button = "l1"                   # toggles the tint
hide  = ["guard", "lamp", "player", "all"]
grade = true
```

| key | type | default | meaning |
|---|---|---|---|
| `open_button` | button name | `"select"` | opens photo mode: one of `select`, `l1`, `r1`, `l2`, `r2` |
| `close_button` | button name | `"cancel"` | closes it: `cancel`, `select`, `l1`, `r1`, `l2` or `r2`; the same button as `open_button` makes one button a toggle |
| `hide_button` | button name | `"r1"` | each press hides the next step of `hide`; a press after the last step does nothing |
| `grade_button` | button name | `"l1"` | turns the tint on and off |
| `hide` | list of names | `["player", "all"]` | what the hide button hides, one step per press: `"player"`, the `name` of an `[[npc]]` or a `[[prop]]` (a prop is matched by its `name` key, and a composite hides every part), and `"all"` (every character and set piece left, except chests), which must be last. At most 8 steps and 15 objects. `[]` turns hiding off |
| `grade` | bool | `true` | the tint (a held warm grade: white becomes (235, 171, 107)); `false` turns it off |

These button names are **logical**: the game's own Select/Cancel/L1/R1/L2/R2, wherever the player has bound them. `[[event]]`
`mask_buttons` uses different, physical names. On the default keyboard, Select is **1**, Cancel **C**, L1 **G**, R1 **H**,
L2 **F** and R2 **J**. On the Japanese build the engine swaps Cancel and Confirm for scripts (not for talking), so
that language's script tests the swapped bit: the player's own Cancel press closes photo mode everywhere.

**How it plays.** Photo mode opens only after the player has had control for a second. So it cannot open during a
cutscene, a dialogue that stops the player (every dialogue does by default) or the moment one ends.
- **Opening.** The camera stays exactly where it is, with no jump. The player stops, and the menu cannot open.
- **The d-pad** pans 4 px of the painting per tick, and never past the painting's edge. How far a room can pan is
  the camera's own scroll box: a 768-wide room pans sideways on every screen, while the default 384-wide room pans
  only up and down under widescreen (the build prints both boxes).
- **Hide steps** take effect one press at a time.
- **Closing** undoes them in reverse order, and anything that was already hidden when photo mode opened stays
  hidden. It clears the tint and gives control back. The camera then eases back to the player over about half a
  second, following the player if they walk off straight away, so it lands on them with no snap.
- **Hand-off.** If anything else takes over while photo mode is open (a scene starting, a script giving control
  back, a camera switch), photo mode closes itself exactly as the close button would. A script that *locks* the
  player while photo mode is open cannot be seen (the player is already locked), and closing gives control back.
  A conductor scene re-locks within a tick.

**How a hide step works.** A named step runs a small function the build places on that object's own entry. The
function switches the object's "show" flag, so its blob shadow goes with it. It still blocks the path while
hidden, but the player cannot move anyway. `"all"` is the engine's own hide-everything. So every hide target must
exist, unchanged, for the whole visit: a hidden-until-flagged NPC does not.

**Rules.** `ff9mapkit lint` and the build refuse each of these with the same message:

- **Novel fields only.** A field with `[verbatim_eb]`, a donor (`[verbatim_eb] donor`, `[field] source_field`,
  `[field] borrow_field`), a `[camera] borrow`, `[field] bgs` or `[field] borrow_bg` is refused: a donor's own camera
  scripts, other cameras and widescreen width are invisible to the build. `lint-campaign` refuses a campaign member
  the manifest forks from a real field the same way, and a deploy refuses a live ForkDonorPatch row
  for the id.
- **Buttons.**
  - `start` pauses, `menu` opens the main menu, and the d-pad pans.
  - `confirm` and `special` would also talk to whoever the player faces in the same tick.
  - Held Cancel is the walk modifier, so it cannot open photo mode.
  - Every role needs its own button; only the close button may share the open button.
- **No button fight.** `open_button` may not be a button another feature already polls on this field:
  - `[ate]`'s Select;
  - a `[[behavior.pool]]` hire button, including one written as a physical int (a shoulder press sets both, so
    `button = 1024` is L1);
  - `[siege]`'s council button.
  (The build, but not `lint`, also scans the finished script for any other poll of it.)
- **Hide targets exist all visit.** A target is refused if it is any of these:
  - `requires_flag` / `requires_flag_clear` / `scenario_min` / `scenario_max` gated;
  - a `[behavior]` unit (its loop would re-show it) or a pooled unit;
  - an NPC that `holds` or carries an `attach_to` prop;
  - an attached prop;
  - an `[[npc]]` with `lock = false`, or an actor (including `"player"`) of a `[[cutscene]]` with
    `owns_control = false`. Photo mode can open while such an object is busy talking or walking, and a hide
    waits for it to finish.

  A name must match exactly one `[[npc]]` or `[[prop]]`.
- **The steps.** `"all"` last, no step twice, at most 8 steps and 15 objects, and no `hide_button` with
  `hide = []` or `grade_button` with `grade = false`.
- **Something must pan.** A field where no camera can pan either axis at 16:9 is refused. So is a `viewport` that
  reaches past the painting (`viewport` must lie inside the `range`'s scroll bounds), because photo mode pans to the
  engine's own box. A camera's `range` must be two integers and its `viewport` four.

The build also re-checks the script it compiled. Each hide target's entry must set a model (for a prop, the model
the toml names), finish setting up, and be created under its own slot number. Photo mode's script must start after every hide target exists. No other script on the field may
move the camera (`MoveCamera` / `ReleaseCamera` / `CalculateScreenOrigin`), switch the camera services off
(`EnableCameraServices(0)`), or change the camera's scroll box.

**What it never does.** It never writes a story flag or a field variable: its state is its own script's. It never
reads a button with the edge test that arms Memoria's dialogue turbo. It never switches the camera services off,
which silently stops every scripted camera move (the engine's `Active` flag).

**What the build prints.** Among its `warning:` lines, `ff9mapkit build` (and every deploy) prints one
summary line, one line per hide step naming the function tags it placed, and each camera's pan box for both screen
shapes:

```
[photo] daemon entry 7 (30 B of locals, 1387 bytes): open select after 30 ticks of control, pan 4 px/tick, hide r1 (balloon-l, balloon-c, guard, player, all), grade l1, close cancel + tracking release; state = the daemon's own locals
[photo] hide 1 'balloon-l': flags (tags 96/97 on entry 4)
[photo] hide 5 'all': HideAllObjects / ShowAllObjects (chests stay)
[photo] camera 0 768x448: 4:3 X 160..608 (448 px), Y 112..336 (224 px) | 16:9 X 199..569 (370 px), Y 112..336 (224 px)
```

It also notes a camera whose X pans at 4:3 but not under widescreen, a field with several cameras, and a
`[behavior]` / `[siege]` field (units keep moving while photo mode is open).

`ff9mapkit lint` exits 1 on any note, so it adds only what to act on: an `[[event]]` / `[[on_entry]]`
`mask_buttons` that masks Select (the open button) or the d-pad, and `"all"` on a field that spawns pooled units,
which could come back hidden at the close. A valid `[photo]` alone adds nothing to `lint`.

---

## Battle maps (`battle.toml`) — a SEPARATE project from `field.toml`

A custom **battle background** ("BBG") is authored in its own `battle.toml`, *not* a `field.toml`. A
battle map is a real textured **3D mesh** (the camera moves through it during combat), unlike a field's
flat painted plane. Memoria loads a loose **FBX** from your mod folder instead of the bundle, so a custom
map ships on **stock Memoria, no engine rebuild**. Loop (the battle analogue of the field import→build):

    ff9mapkit battle-list                          # browse the real BBGs you can fork
    ff9mapkit battle-import BBG_B013 --out my_map   # fork one -> battle.toml + BBG_B013.fbx + image#.png
    # edit my_map/BBG_B013.fbx in Blender (KEEP the meshes named Group_0/2/4/8) and/or repaint the PNGs
    ff9mapkit battle-build my_map/battle.toml --out dist
    ff9mapkit battle-deploy my_map/battle.toml      # reversible install into your mod folder

**For a battle that a room of a campaign starts**, let the campaign bring it: `ff9mapkit add-battle campaign.toml
--fork-scene EF_R007 --name MOTH` makes one with a free number and a map of its own. It is then built, checked, installed
and packed with the rooms. See [Battles of its own](CAMPAIGN_IMPORT.md#34-battles-of-its-own).

```toml
[battlemap]
bbg = "BBG_B013"        # the slot this map ships as; keep = the forked slot to OVERRIDE that real map
fbx = "BBG_B013.fbx"    # the geometry file in this dir (edit in Blender, re-export over it)
# repoint_scene = 67    # OPTIONAL: point an EXISTING battle scene's bg at `bbg` (via BattlePatch.txt)
```

| key | meaning |
|---|---|
| `bbg` | the battle-bg slot the map ships as (`BBG_<letter><digits>`). If it equals an existing real slot, the FBX **overrides** that map for every battle that uses it — proven in-game, no relaunch. |
| `fbx` | the FBX geometry in the project dir. Its mesh objects MUST stay named `Group_0/2/4/8` (= additive / ground / minus / sky, per `battlebg.getBbgAttr`); `battle-import` names them for you, and the import recipe sets each group's PSX shader so the SkinnedMeshRenderer import renders correctly. |
| `repoint_scene` | OPTIONAL existing battle-scene id whose background becomes `bbg` (emits a `BattlePatch.txt` `BattleBackground` line; needs one relaunch). |
| `scene_id` + `scene_name` | OPTIONAL — **mint** a brand-new, independently triggerable battle (`BattleScene <id> <name> <bbg>`), in-game proven. Make it with `ff9mapkit battle-import <BBG> --fork-scene <DONOR>` (e.g. `--fork-scene EF_R007`; list donors with `battle-list --scenes`): the fork writes both keys plus a `scene/` folder with the donor's gameplay, sequence, text and its working camera, so no camera authoring is needed. Trigger it from a field `[encounter]` pointing at `scene_id`, or from a scene's `battle` step. The number is one like a room's (4000 up), and no room may have it. Set only one of `scene_id` and `repoint_scene`. |
| `source_map`, `source_scene` | OPTIONAL — which of the game's maps and battles the files here were made from (`"BBG_B013"`, `"EF_R007"`). A fork writes both. `ff9mapkit fetch-assets battle.toml` then makes the files that are missing again, from the install of whoever runs it. Once you have changed the map, take `source_map` out and keep the map's files yourself. |

A map with a number above `BBG_B177` is a map of its own, and the game's stays as it is. Nothing in it moves by itself:
water or a sky that moves in the game's map stands still in the copy.

Textures are the `image#.png` files beside the FBX (forked from the real map — repaint them in place). The
geometry/textures are extracted from **your** install at runtime and are gitignored — never committed.

---


### Recording the fight — `[scene.ledger]`

A minted battle can write a field's `persist = true` table from its enemies' AI — `on = "init" |
"reaction" | "dying"`, a `slot`, a `cell` (or a `[[flag]]`), `set`/`add`. The table's id and length are
read from the field named by `declared_in`. Full reference: [BATTLE_DESIGN.md § (b′)](BATTLE_DESIGN.md).

## `[[gateway]]` (optional, repeatable)

A region the player walks into to warp to another field.

| key | meaning |
|---|---|
| `to` | target field id — or the string **`"worldmap"`**: the walk-out region returns the player to the **world map** via the base game's own shared exit cascade (carried verbatim at build time; the story-correct `wldMapNo` is selected by ScenarioCounter band × region key, and the overworld position persists like leaving any real town). In a story that a hub starts, also **`"hub"`** or **`"end"`**: [the way home](#the-way-home-to--hub-to--end). |
| `region_key` | *(worldmap only, default `62`)* the `D8:2` region key. `62` = the game's generic-return arm: every story band runs `D8:2=0; WorldMap(9009)` — the all-vehicle free-roam superset, arriving **exactly where the player stood** (the persisted-position arrival). Other cased keys are the real-town pattern (the key stays set and the destination world teleports you to its hardcoded door). `0`/un-cased keys DO NOT WARP (the cascade's switch default is a bare return) — the build refuses them. |
| `arrive` | *(worldmap only, optional)* `[x, z]` world coordinates — pin the world **arrival point deterministically**, returning to the **same world state the player entered from** (the entrance trigger records it; the exit presets the engine's position vars and warps back computed). Place it **≥ ~8u clear of the entrance's trigger tiles, facing away** — an arrival adjacent to a tread trigger makes accidental instant re-entry likely (in-game proven). Without `arrive`, the exit runs the generic cascade and lands at the routed world's default point. `arrive_face` (0–255, default 0=south) sets the facing. |
| `world` | *(worldmap only, optional)* a world id: the exit goes **straight to that world** (`WorldMap(world)`), with no recorded state and no cascade — the way into a **blank world** (`9013`–`9099`, registered by `ff9mapkit world-blank`; needs the custom engine). Requires `arrive` (a blank world's own arrival point is open sea); `region_key` does not apply. |
| `entrance` | which entrance to arrive at in the target (default `0`; not applicable to `"worldmap"`). |
| `zone` | 4 corners `[[x, z], ...]` (auto-made IsInQuad-safe) or 5 explicit points. Order: the `q0→q1` edge is the walk-out direction (put the front edge first). |
| `requires_flag` / `requires_flag_clear` | GlobBool index (or a `[[flag]]` name) — the exit only **fires** when that story flag is SET / CLEAR (a locked door that opens once a switch flag is set). |
| `later` | *(optional)* where the door leads **instead** once a story flag is set: `[{ requires_flag = <index or name>, to = <field id>, entrance = <n> }, …]`. See [A door that leads elsewhere later](#a-door-that-leads-elsewhere-later-later). Not on a `"worldmap"` or `ate = true` exit. |
| `set_scenario` | *(optional)* on taking this exit, set the **ScenarioCounter** — an int (`0`–`32767`) or an area name (`"Dali (underground)"`). Advances the story so the **next** field boots at the right beat. |
| `set_flags` | *(optional)* on taking this exit, set/clear story bits: `[{flag = <index|name>, value = 0|1}, …]`. |

> `set_scenario` / `set_flags` are the **write-side complement to `[startup]`** (which asserts the beat on
> *entry*): they let a forked field **chain** progress the story as you move through it. The writes fire only on
> an actual walk-out (gated by `usercontrol`) and only when the exit is open (after any `requires_flag` gate),
> committing to the save-backed `gEventGlobal` just before the warp. A write into a reserved flag band is
> flagged by `lint`.

### A door that leads elsewhere later (`later`)

One door, a second destination once the story has moved on: a street that comes back damaged, a hall lit at night.
It is still one `[[gateway]]`:

```toml
[[gateway]]
to = 4002                                                # the street as it is at first
entrance = 2
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]
later = [
  { requires_flag = "bells_down", to = 4015 },           # the damaged street, by the same entrance
  { requires_flag = "dawn", to = 4016, entrance = 1 },   # the street at dawn
]
```

| key (in a `later` row) | meaning |
|---|---|
| `requires_flag` | the story flag that turns the door (index or `[[flag]]` name). |
| `to` | the field it leads to from then on (or [home](#the-way-home-to--hub-to--end)). |
| `entrance` | the entrance to arrive at there. Default: the door's own `entrance`. |

- **Rows go in story order, and the last row whose flag is set wins.** Story flags stay set, so at dawn `bells_down`
  is still set.
- **The flag is read as the player walks in.** A flag raised in the room turns the door at once, without a reload.
- **The rest of the row still covers the whole door.** `requires_flag` / `requires_flag_clear` and `blocked` decide
  whether it opens at all, and `set_scenario` / `set_flags` are written whichever way it leads. They are written after
  the `later` flags are read, so a door that sets its own `later` flag leads to `to` that once.
- It works on a `--verbatim` fork too, for a door you add.

### The way home (`to = "hub"`, `to = "end"`)

A **hub** is the room where the player picks one of your stories ([JOURNEYS.md](JOURNEYS.md)). In a room of such a story,
an exit can lead back there. Write `"hub"` where the field id goes, or `"end"` when the story is over:

```toml
[[gateway]]                                # a door home
to = "hub"
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]

[[choice]]                                 # a row of a menu ([ate] rows can say it too)
npc = "Ferryman"
prompt = "Where to?"
options = [{ text = "Home", warp = "hub" }, { text = "Nowhere yet" }]

[cutscene]                                 # the last scene of the story
steps = [{ say = "And that was that." }]
then_warp = "end"
```

- **`"hub"` keeps the story where it is.** *Continue* in the hub's menu brings the player back to this room, by the way
  they came into it, with the party and the story point of that moment.
- **`"end"` does the same and marks the story as finished** in the hub's menu.
- **It only works for a player who came from the hub.** In a story that a New Game starts, or whose campaign is installed
  without the hub, the door stays shut, the row is not on its menu, and the scene gives control back in this room. So
  you build a room once. `lint` says which exits are waiting for a hub.
- **A door can lead somewhere else for those players:** `to = 4002` with `later = [{ to = "hub" }]`. A `later` row that
  leads home needs no `requires_flag`. With one, both must hold.
- `entrance` / `then_entrance` is an entrance of the hub, `0` to `999` (default `0`): its `[[player.arrival]]` row says
  where the player stands.
- **Save points have a *Go home* row by themselves** (see [`[[savepoint]]`](#savepoint-optional-repeatable)).
- A `[[ladder]]`, a `[[platform]]` and an `ate = true` exit can't say it: there may be no hub to go to, and they can't be
  shut.

**The last room.** When only scenes lead out of a room and one of them leads home, *Continue* brings the player to the
room before it. If they walk into the last room again after its scenes have played, they go home at once: nothing else
leads out of it.

**Two gateways on one spot do not work, whatever flags they carry.** The game asks only the first zone that holds the
player, and a shut gate still answers, so one of the two never opens. Which one depends on what else is in the room:
adding an NPC can swap them. **Check** warns about two rows with the same corners, and about a `later` row that can
never win. This is the game's own shape as well: one zone, and a script that picks the exit.

**Two placements Check warns about.** On a fork, a zone that overlaps one of the original room's own doors: that door
still works and can take the player first, so move the zone, or `retarget` that door to your room. (Walk-on `[[event]]`
and `[[choice]]` zones are checked the same way.) On any field, an `[[npc]]` or `[[chest]]` standing inside the zone:
walking up to it can send the player out of the room.

### Closed exits (`blocked`)

A closed exit **turns the player back** instead of warping: he says a line (optional) and walks back out of
the zone. No story flags are involved. Use it to fence a forked map down to the rooms you've built, or to stage a
short scene that shouldn't let the player leave yet. This is the game's own idiom: after the inn in Dali, the
village's world-map exit says *"I can't leave by myself..."* and walks Zidane back. Works on every exit,
`to = "worldmap"` included.

```toml
[[gateway]]
to = 350
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]
blocked = true                          # closed: turn the player back
blocked_say = "I shouldn't leave yet."  # optional: what he says as he turns back
```

| key | meaning |
|---|---|
| `blocked` | `true` closes the exit. This is **the one switch**: the keys below only shape the turn-back and do nothing without it, so deleting this line (or unticking *Closed* in the Workspace) re-opens the exit and keeps the line for later. |
| `blocked_say` | the line the player says, in a bubble on him, while he turns back. Leave it out for a silent turn-back. |
| `blocked_back` | `[x, z]`, the floor point he walks to. Default: **straight back** from the front edge (the `q0→q1` edge he walks out across), 90 units past the zone. The build checks that this point is on the floor, clear of walls, and reachable without crossing a gap; otherwise it searches round the zone for the nearest point that is. It refuses to build when there is none, and warns when your own `blocked_back` is off the floor or inside the zone. |
| `blocked_scenario_min` / `blocked_scenario_max` | optional: close it only while `min ≤ ScenarioCounter < max` (an int or an area name; either bound alone is fine). This is Dali's exact shape, for forks that follow the story. |

**With a flag gate:** `requires_flag` (or `requires_flag_clear`) plus `blocked = true` gives a door that
**says it's locked** while the flag keeps it shut, instead of silently doing nothing:

```toml
[[gateway]]
to = 4002
zone = [[-200, -100], [200, -100], [200, -400], [-200, -400]]
requires_flag = "has_cellar_key"        # opens once this is set...
blocked = true                          # ...and until then turns the player back
blocked_say = "It's locked."
```

When both a flag gate and a beat window are given, the exit is closed while **either** holds.

**Closing a whole forked map:** `ff9mapkit import <field> --editable --close-exits` (or `--native`) writes
`blocked = true` on every imported exit, so a fresh fork can't leak into the live game. Then re-open the ones
you've retargeted. Not available on a `--verbatim` fork: its exits are the donor's own script, not `[[gateway]]`
blocks. A forced-ATE exit (`ate = true`) can't be closed.

How it builds: the exit stays one region. Its trigger checks the closed condition first; while closed, it locks
control and runs a player function (`SetWalkSpeed(30)`, `WindowAsync`, turn, `Walk`, `WaitWindow`), the same
shape as stock's Dali turn-back. Walking out of the zone is what stops it firing again.

---

## `[[ladder]]` (optional, repeatable)

A ladder the player **climbs** — FF9's real ladder mechanism (decoded from Treno/Residence and
in-game-verified): walk to the base and a floating **"!" prompt** appears; press the **action button**
to climb to the destination.

```toml
# BIDIRECTIONAL (from-scratch, no real ladder to copy) -- a zone + landing at EACH end:
[[ladder]]
top    = [-50, 450]      # top end: trigger zone centre + where "climb up" lands
bottom = [64, -348]      # bottom end: trigger zone centre + where "climb down" lands
# zone_radius = 150      # optional, half-size of each auto-made square zone (default 150)
# animation  = 7302      # optional climb gesture (a one-shot anim id)

# FAITHFUL (a real ladder, from `ff9mapkit import`) -- exact perspective-correct jump arcs:
[[ladder]]
zone  = [[9016, -16722], [9574, -17758], [9791, -17674]]  # auto-widened by import to span both ends
climb = "MYFIELD.ladder0.climb.bin"

# EMULATED ONE-WAY -- a single zone that teleports you to one destination:
[[ladder]]
zone = [[9016, -16722], [9574, -17758], [9791, -17674]]   # the base (3–5 points)
to   = [7053, -14226, -6003]                              # where the climb lands: [x, z] or [x, z, y]
```

The coordinates above are examples from different rooms (the faithful ones come from a real field). Put
yours on your own walkmesh: `lint` does not check that a ladder's ends or landing points sit on a floor.

Four modes (pick one per ladder; the keys present select the mode, so an unknown key is refused):

| keys | mode |
|---|---|
| `navigable = true` + `bottom` + `top` | **NAVIGABLE** — FF9's real ladder, recreated from two endpoints: stand at the base, press action, then **hold the d-pad** to climb up or down, snapped onto the painted vine, and step off at either end. `bottom`/`top` are `[x, z, y]` world points (height included). See the key list below. |
| `top` + `bottom` | **BIDIRECTIONAL** (generic, no real ladder needed): a square trigger zone at each end (centred on `top`/`bottom`, half-size `zone_radius`, default 150); the top zone teleports you down, the bottom zone teleports you up — your location picks the direction, so it climbs both ways. Each end is `[x, z]` or `[x, z, y]`. |
| `zone` + `climb` | **FAITHFUL**: a `"<name>.ladderN.climb.bin"` sidecar (the real ladder's exact climb), written by `ff9mapkit import` (which also auto-widens `zone` to span both climb ends). |
| `zone` + `to` | **EMULATED ONE-WAY**: 3–5-corner trigger (4 are auto-made IsInQuad-safe) that teleports to a single `[x, z]`/`[x, z, y]`. |
| `animation` | (emulated modes) optional climb gesture — a **one-shot** anim id — played before the move. |

**Navigable keys** (all optional except `bottom`/`top` or `rungs`):

| key | meaning |
|---|---|
| `rungs` | `[[x, z, y], ...]` (≥2, bottom first): a bent vine; overrides `bottom`/`top`. |
| `zone` | the mount trigger (3–5 corners). Default: a square of half-size `zone_radius` (default **200**) at `floor_landing`, else at the bottom's x/z. |
| `floor_landing` / `top_landing` | where you step off at the bottom / top. |
| `top_action` | what the top does: `"floor"` (step off onto a floor), `"field"` (warp; needs `top_field`, optional `top_entrance`) or `"worldmap"` (needs `top_worldmap`). |
| `two_way_mount` + `top_zone` | also mount from the top floor (`top_zone` is a centre `[x, z]` or a quad). |
| `reentry_entrance` / `reentry_frac` | arriving through this entrance puts you on the vine, `reentry_frac` of the way up (default 0.85), to climb down. |
| `step`, `climb_frames`, `climb_anim`, `mount_anim`, `dismount_anim`, `face_angle`, `dirs`, `up_mask`/`down_mask`, `right_alias` | climb speed, animations and which d-pad directions climb. |

How it works: the kit adds a climb function to the **player** entry and a region whose tread shows
`Bubble(1)` and whose action func runs `DisableMove ; RunScriptSync(2, 250, <tag>) ; EnableMove`.
`RunScriptSync` runs the climb **in the player's own context** (so the move moves the player) and
waits for it — sidestepping the fact that the controlled player's script loop is suspended while you
have control.

Two climb modes:
- **Emulated (`to`)** — a clean teleport to the destination. Generic; works for any ladder you author
  from scratch. **One-way**; for up-and-down add a second `[[ladder]]` with the zone/`to` reversed.
- **Faithful (`climb`)** — what `ff9mapkit import` emits when you fork a real field: the game's exact
  climb, grafted **verbatim** (perspective-correct jump arcs, the per-rung jump animations, and the
  `SetPitchAngle` forward-lean). It reads your height to climb **up or down** from one zone, so it's
  inherently bidirectional. The climb launches its lean via `STARTSEQ` helper entries; `import` writes
  those as companion `<name>.ladderN.seqN.bin` sidecars and the build grafts them at free entry slots,
  remapping the climb's `STARTSEQ` args automatically — you don't touch them. (A `climb` sidecar with a
  missing `.seqN.bin` companion is a hard build error.)

---

## `[[jump]]` (optional, repeatable)

A navigable **ledge / gap hop** — FF9's Ice-Cavern-style jump (the ladder mechanism minus the climb
loop). A trigger zone fires the player's jump arc: either a **verbatim real arc** grafted from a real
field by `ff9mapkit import`, or a **from-scratch generated arc** built from just the landing point
(the census-modal Ice Cavern hop template — byte-identical to the real arcs for the same inputs).

```toml
[[jump]]
zone = [[9016,-16722],[9574,-17758],[9791,-17674]]   # 3-5-point take-off trigger
jump = "MYFIELD.jump0.bin"                            # FAITHFUL: the real jump-arc sidecar (from `ff9mapkit import`)
# trigger = "action"                                  # "action" (press, default) or "tread" (auto on walk-in)

[[jump]]                                              # FROM SCRATCH: generated from the landing point
zone = [[-100,100],[100,100],[100,-100],[-100,-100]]
to = [-301, -4548, 251]                               # landing point [x, z] or [x, z, y] (y = the landing floor's height)
# via = [[142, -2137, 863]]                           # optional mid-ledge landing(s) for a multi-hop crossing
# steps = 11                                          # frames per hop (or a per-hop list); tune to the gap like the real game (5-16)
```

The coordinates above are per-room examples. `lint` does not check that a landing point sits on your
walkmesh, so take `to`/`via` from your own floors.

| key | meaning |
|---|---|
| `zone` | the **take-off trigger** — `3`–`5` `(x,z)` corners (4 are auto-made IsInQuad-safe). |
| `jump` | a `"<name>.jumpN.bin"` sidecar holding the real jump arc — written by `ff9mapkit import` (the file must exist, else a build error). Exactly one of `jump` / `to`. |
| `to` | the landing point `[x, z]` or `[x, z, y]` (`y` = the up-positive height of the landing **floor** — the engine floor-snaps after the arc, so it must land on the walkmesh). The engine arcs from the player's *current* position, so no take-off point is needed. |
| `via` | optional list of intermediate landing points (same shape as `to`) — a multi-hop crossing, like the real two-hop Ice Cavern gaps. |
| `steps` | jump duration in **frames per hop** (default `11`, the game-wide mode); a scalar or a per-hop list. Longer gaps read better with more frames (the real game uses 5–16). |
| `trigger` | `"action"` (default) = stand on the zone and **press** to hop; `"tread"` = auto-hops the moment you walk in. |

Like a `climb` ladder, the kit splices the player's jump animation in once and runs the arc in the
player's own context via `RunScriptSync`. A jump is **one-way**; for a hop-across-and-back gap author
two `[[jump]]` blocks (a zone + landing point per direction), exactly like the real Ice Cavern pairs.

---

## `[[platform]]` (optional, repeatable)

A rideable **carry platform / lift** — FF9's Pandemonium-elevator mechanism (decoded from fields
2712/2713): a boarding trigger locks control and carries the player frame-by-frame to the destination,
then hands control back (or fades + warps to another field — an inter-floor elevator). Optionally a
**visible platform model** rides with the player in lockstep.

```toml
[[platform]]
zone = [[-200, -160], [200, -160], [200, -320], [-200, -320]]   # 3-5-point boarding trigger
land = [0, 450, 300]        # ride to this landing floor [x, z, y]  (OR rise = <units> for a vertical lift)
prop = "cask"               # OPTIONAL: a visible platform model that rides under the player
# model = "GEO_..."         #   (or an explicit model id/GEO name instead of a prop archetype)
# model_offset = 40         # world units the model's ORIGIN sits below the player's feet
# trigger = "action"        # "action" (press, default) or "tread" (auto on walk-in)
# warp_to = 4005            # end the ride in a fade + Field() warp (an inter-floor elevator)

[[platform]]
entry = true                # ON-ARRIVAL rise: plays at field load (an elevator you arrive ON)
land = [0, 0, 300]          # the let-off floor
rise = 600                  # the shaft depth below it (you rise up out of the hole)
```

The coordinates above are per-room examples. `lint` does not check that `land` sits on your walkmesh, so
take it from your own floors.

| key | meaning |
|---|---|
| `zone` | the **boarding trigger** — `3`–`5` `(x,z)` corners (4 are auto-made IsInQuad-safe). Not used with `entry = true`. |
| `land` | the landing floor `[x, z]` or `[x, z, y]` — ride from wherever the player boards to here. |
| `rise` | alternative to `land`: lift the player `<units>` vertically in place (positive = up; needs a real floor at the top). With `entry = true`, the shaft depth below `land`. |
| `speed` / `duration` | ride tuning: world-units/frame (`land` mode, default 30) / total frames (`rise` mode, default 32). |
| `entry` | `true` = the **on-arrival elevator**: at field load the player drops to the hole bottom and rides up to `land`. No zone/press. |
| `trigger` | `"action"` (default) = press to board (with the "!" bubble); `"tread"` = auto-board on walk-in. |
| `warp_to` / `warp_entrance` | end the ride with a fade + `Field(warp_to)` (sets entrance `D8:2` first) — the inter-floor elevator, the way the real game changes floors. |
| `prop` / `model` | OPTIONAL **visible platform**: a prop archetype (`"cask"`, `"vat"`, …) or an explicit model id/GEO name. The model is placed walk-through (collision comes from the walkmesh) and **tracks the player's live position** during the ride — perfect lockstep, and one model serves a bidirectional zone pair (it rests wherever the last ride left it). At most **4** per field. |
| `model_offset` | world units the model's origin sits **below the player's feet** (default 0). |
| `model_pos` | the model's rest spot `[x, z(, y)]` — defaults to the zone centroid (or the hole bottom with `entry = true`). |
| `animation` | OPTIONAL ride gesture clip for the player (cosmetic). |

⚠ **Visibility is engine-governed**: a LONG visible vertical ride pushes the player's `psxDepth` out of
range on a pitched-down camera (he goes invisible mid-ride) and the scroll camera can't leave its
authored band. Keep visible rides SHORT (small y, in-band) and do big floor changes with `warp_to` —
exactly how the real game does it. For a tall faithful elevator, fork a real one `--verbatim`
(Pandemonium 2712/2713, proven).

---

## `[[savepoint]]` (optional, repeatable)

A **synthesized save point** — a **visible save Moogle** (talk to it → the save menu, FF9's actual
idiom) plus a press-to-interact zone. Both run the same faithful flow: an **option menu**, a **Yes/No
confirm**, then the `GLOB(184)`-latched `Menu(4, 0)` — the spine every real save point in FF9 uses.
(See [`docs/SAVEPOINT.md`](SAVEPOINT.md) for the byte census behind it.)

```toml
[[savepoint]]
zone = [[-400,-900],[400,-900],[400,-500],[-400,-500]]   # the press area (4 or 5 corners)
# moogle = true                                          # the visible save Moogle (default true)
# pos = [0, -700]                                        # the Moogle's spot (default: the zone centre)
# bubble = true                                          # the floating "!" prompt (default true)
# dialogue = true                                        # the menu + confirm (default true)
# prompt  = "What would you like to do?"                 # the option-menu question
# confirm = "Save your progress?"                        # the Yes/No question
# save_row = "Save"   ; cancel_row = "Cancel"            # the option-menu rows
# yes_row  = "Yes"    ; no_row     = "No"                # the confirm rows
# speaker = "Mog"                                        # attribution on the questions (name line + curly quotes)
# latch = true                                           # the GLOB(184) bracket (leave on)
# act = true                                             # the Moogle's save CHOREOGRAPHY (default true)
# act_text = "Here we go, kupo!"                         # its line while the book is open
# act_hop_to = [300, -400]                               # optional landing spot for the hop (an example; use a spot on your floor)
# reveal_style = "barrel_pop"                            # "instant" (default) or "barrel_pop" (pops out of a cask)
# reveal_height = 360                                    # with "barrel_pop" only: how far above the cask it stands
```

| key | meaning |
|---|---|
| `zone` | `4` or `5` `(x,z)` corners of the press-to-interact area (place where the player stands). |
| `moogle` | a **visible save Moogle** at `pos` whose TALK opens the save menu — default `true` (an invisible zone reads as "no save point here"). `false` = the zone only. |
| `pos` | `[x, z]` for the Moogle (default: the zone's centre; keep it on the walkmesh). |
| `bubble` | the floating **"!"** prompt on the zone — default `true`. |
| `dialogue` | the option menu + Yes/No confirm — default `true`. `false` opens the save menu immediately on touch (no real save point does this; kept as an escape hatch). |
| `prompt` / `confirm` | the two questions. Defaults are neutral wording, not FF9's own strings (the kit ships no Square-Enix text). |
| `save_row` / `cancel_row` / `yes_row` / `no_row` | the menu rows. **Cancel is row 1 in both menus** and must stay bodiless — see `SAVEPOINT.md`. |
| `speaker` | optional attribution on the menu questions — rendered FF9's way (name line + curly-quoted line; see *Speaker names & the tail*). The act line deliberately ignores it (stock's is unattributed). |
| `latch` | the `gEventGlobal[184]` bracket around the save — default `true`; every real save point sets it. |
| `tent` | `true` adds the **Tent** row: the confirm with a live remaining count, or "you don't have any tents"; resting restores **half of maximum HP and MP** (rounded up) to every living party member — a KO'd member is not revived — and consumes one Tent. Wording: `tent_row` / `tent_prompt` / `tent_yes` / `tent_no` / `no_tent`. |
| `shop` | a `[[shop]]` id — adds the **Mogshop** row, opening that shop's inventory (`Menu(2, id)`). The `[[shop]]` must exist in the same field. Label: `shop_row`. |
| `party` | `true` adds the **Switch party members** row (`Party` + `UpdatePartyUID`). `party_locked` = bitmask of character slots the player may not remove (default 1 = slot 0). Label: `party_row`. |
| `party_min` | how many characters the player must select (0–4). **Leave it unset** — the default emits a runtime clamp to the party's live size, which is the only softlock-safe form: the party screen's sole exit is `selected >= party_min`, so a fixed `4` with fewer than four characters available traps the player (stock never hits this — its party row only appears late-game with a full roster). With a full party the clamp equals stock's own `Party(4, 1)`. |
| `home` | the **Go home** row, in a room of a story that a hub starts: it asks, and takes the player back to the hub. *Continue* there brings them back to this save point's room. Default `true`; `false` leaves it out here, and `[hub] savepoints = false` in the `journeys.toml` leaves it out of every save point. A player who did not come from the hub doesn't see it, and a room of no story never has it. Its wording: `home`, `leave`, `leave_yes` and `leave_no` in `[hub] words`. |
| `act` | the Moogle's **save choreography** — default `true`. On the confirmed Yes it hops (clip 6503 + the real SFX), the **book + feather** props appear and open, the Moogle opens its book (4645) while `act_text` shows, the save menu runs, then everything reverses (the census-invariant template of all 57 real save moogles — `SAVEPOINT.md`). Needs `moogle` and `dialogue`. `false` = the still moogle. |
| `act_text` | the line during the act — shipped stock-shaped: `[IMME]` + your text + `[TIME=20]` (immediate, auto-dismiss), NO speaker and NO quotes, mirroring the real field-300 entry byte-for-byte. |
| `menu_pos` | where the Moogle's windows sit (`[MPOS=x,y]` = the window's **top-left** corner, y measured down from the top). Defaults to `"stock"` — FF9's own pair, the option list at `(20, 16)` and every sub-window at `(30, 26)` — because that top-left pin is what real moogles use *and* what leaves headroom for the **MOGNET caption** above the frame (an auto-placed menu clips it). Give `[x, y]` to pin them all somewhere else, or `false` for the engine's auto-placement. A pinned window draws **no tail** (the engine never places one on the absolute path), so those entries ship tail-less, exactly like stock's. |
| `act_hop_to` | `[x, z]` (or `[x, z, y]`) — a landing spot: the Moogle traverses there and back with the donor's 15-frame lerp (for a moogle perched off its save spot). Default: hop in place at `pos`. |
| `reveal_style` | how the Moogle first appears — `"instant"` (default; visible from spawn, byte-identical to every build before this key existed) or `"barrel_pop"` (spawns hidden inside a cask, pops out on a press — `SAVEPOINT.md`'s "The cask reveal"). Any `reveal_*` key below is a **lint error** unless this is `"barrel_pop"`. |
| `reveal_height` | how far **above** the container the moogle stands once it pops (positive int, default `360` — field 407's own lift). The hop is **vertical**, so this replaces any landing coordinate: the destination is the container's own `x`/`z` raised by this. |
| `reveal_from` | `[x, z]` — where the cask prop sits. Default: the Moogle's `pos`. |
| `reveal_steps` | `SetupJump` duration in frames. Default **10** (the donor MODAL value — fields 407 and 853 both use it; field 253 uses 15, field 351 uses 6 — per-scene tuning, not a universal default). |
| `reveal_sfx` | a `RunSoundCode3` sound id to play just before the jump, or `false`/omitted (the default — **2 of the 4** census donors emit no sound at all; a universal default would invent a law the bytes don't support). |
| `reveal_container` | `true` (default) ships a cask prop (`GEO_ACC_F0_CSK`) the player presses to trigger the reveal. `false` ships no cask — wire your own trigger scenery to `content.savepoint.cask_trigger_body()` (`SAVEPOINT.md`). |
| `shadow` | OPTIONAL blob shadow under the save point's Moogle — the `[[npc]] shadow` semantics (absent/`true` = the census, the moogle's `(6, 2)`: 58 of 58 stock save moogles keep theirs; the act's own `DisableShadow`/`EnableShadow` hop pair, verbatim from the donor, hides it mid-air). `false` turns off the Moogle's AND the `barrel_pop` cask's (which otherwise casts, as stock's casks do); a `{ size, intensity }` table sizes the Moogle's only. The act's book + feather never cast (their donor Init disables it). On a field that ships `[field] mapconfig`, `false` is stock's `DisableShadow` on the Moogle and the cask, and the act's landings keep it off; a table is ignored. |

The menu shows only the rows you configure, in FF9's own order — **Save · Tent · Mognet · Mogshop ·
Switch party members · Cancel** — so a bare `[[savepoint]]` is still Save/Cancel and a fully-dressed one
matches a real save moogle (minus stock's `Debug` row, which is never emitted). In a story that a hub starts, the kit's
own **Go home** comes before Cancel.

### `[savepoint.mognet]` — join FF9's real Mognet network as a NEW moogle

Give the save Moogle a **42nd network identity**: a real roster name, and a menu that grows the
**Mognet** row (Save / Mognet / Cancel). Picking Mognet runs the letter act — the moogle **accepts** a
held letter addressed to it, **offers** its own letter for delivery to a real moogle (a stock save
moogle completes the delivery, no engine change), or reports **nothing** — against the game's real
mailbox in `gEventGlobal`. (Byte protocol + safety invariants: [`docs/SAVEPOINT.md`](SAVEPOINT.md).)

```toml
[[savepoint]]
zone = [[-100,-100],[100,-100],[100,100],[-100,100]]
[savepoint.mognet]
name = "Mogwai"                  # the new identity -- appended as roster row 41
accept = [{ variant = 55, letter = "So good to hear from you, kupo!", from = "Kumop", title = "A Warm Hello" }]   # deliverable TO this moogle; from+title -> re-readable
give = { variant = 56, to = "Kupo" }   # its own letter: variant 49..63, to = a roster name or id
received = [{ variant = 57, from = "Kuppo", title = "News From The Mines", letter = "The mines are quiet again, kupo.", requires_flag = 8720 }]  # story auto-arrival
```

The roster ships in the field's own text block, so no `text_block` line is needed. TOML keeps an inline
table `{ ... }` on one line; for long letters use `[[savepoint.mognet.accept]]`-style tables instead.

| key | meaning |
|---|---|
| `name` | **required** — the moogle's roster name (identity id 41). One network moogle per field. |
| `accept` | letters this moogle takes delivery of: bare variant ids (`49..63`) or `{ variant, letter = "..." }` tables. A `letter` body is shown on the REAL full-screen letter (the stock header — moogle portrait + "From <sender> to <recipient>" — is added for you; line breaks are yours). Add **`from` + `title`** (both) and the delivered letter also joins the **Read mail** list, re-readable forever. |
| `received` | **auto-arriving** letters — the moogle's own pen-pal mail, no player delivery involved. Each entry needs `variant` (`49..63`), `from` (a roster name/id), `title` (its Read-mail row), `letter` (the body); optional `requires_flag` / `requires_scenario` gate the arrival (neither = arrives on the first Mognet open), and optional `announce` gives the letter its **own** arrival line (stock announces each letter with bespoke text; omitted = the shared `arrive_line`). Arrival announces, shows the letter once, and latches — after that it lives in Read mail. Up to **10** Read-mail rows total (titled accepts + received — stock's payload budget). |
| `give` | `{ variant, to }` — the one letter it hands out (one-shot; a declined offer re-offers). `to` = a real roster name (`"Kupo"`) or id. Building resolves names against **your install's** roster. |
| `mognet_row` / `accept_prompt` / `accept_yes` / `accept_no` / `thanks` / `give_prompt` (`{to}` = the recipient) / `give_yes` / `give_no` / `give_line` / `nothing` / `erase` | wording overrides; all have neutral defaults. `thanks` may use `[TEXT=0,0]` — the sender's roster name. `status_none` overrides the no-mail line of the persistent mail-STATUS box (the bottom-left "You have a letter from X to Y" every real moogle shows while Mognet is open; the list lines are structural). |
| `menu_prompt` / `accept_row` (`{name}` = this moogle) / `read_row` / `cancel_row` / `read_prompt` / `arrive_line` | wording for the 3-row Mognet submenu (**Give \<name\> a letter / Read mail / Cancel** — shown only when a delivery is pending or a letter is known, rows masked like stock), the "which letter" list, and the arrival announcement. |

Requires the FF9 install at **build** time (the 41 real names are extracted from your own game files —
the kit ships none). On stock fields the new name renders blank (their 41-row tables); everything else
— including a real moogle accepting our letter — works on stock Memoria.

---

## `[[bed]]` (optional, repeatable)

A place where the party **rests and gets everything back**, the way an inn does: the player presses at a
spot (or talks to someone), answers **Yes**, the screen and music fade, and every character's **HP and MP
are full** and their lasting statuses are gone. A bed is free unless you give it a price.

```toml
[[flag]]                                  # the story flag that closes the NPC's bunk
name  = "hunters_landed"
index = 8730

[[bed]]                                   # a cot the player presses on
zone = [[-400,-400],[-200,-400],[-200,-200],[-400,-200]]

[[npc]]
name = "Quartermaster"
preset = "innkeeper"
pos = [300, -300]
dialogue = "No bunks tonight. The hunters are in."   # what they say while the bed is closed

[[bed]]                                   # a bunk offered by an NPC, for a price, until a story flag is set
npc = "Quartermaster"
price = 50
prompt = "A bunk is {price} gil. Rest?"
speaker = "Quartermaster"
requires_flag_clear = "hunters_landed"
```

| key | meaning |
|---|---|
| `zone` | `4` or `5` `(x,z)` corners of the press area: the player stands in it and presses the action button. |
| `npc` | the `name` of an `[[npc]]` in this field: talking to them offers the bed. Give a bed a `zone` **or** an `npc`, not both. That NPC can't also have a `[[choice]]` or `opens_shop` (a talk does one thing), and offers one bed. |
| `bubble` | *(zone only)* the floating **"!"** over the press area — default `true`. |
| `prompt` | the question. Default `"Rest here?"`, or `"Rest here for {price} gil?"` when there is a price. `{price}` is replaced by the price. |
| `yes_row` / `no_row` | the two answers — default `"Yes"` / `"No"`. The cancel button answers No. |
| `price` | gil per rest, `0` to `32767` — default `0` (free). With a price, **Yes** takes the gil (with a coin sound) and rests the party; a party that can't pay sees `no_gil` instead and nothing changes. |
| `no_gil` | the line shown when the party can't pay — default `"You don't have enough gil."` Only with a price. |
| `speaker` | optional name shown on the question and the `no_gil` line (name line + quotes, as in *Speaker names & the tail*). |
| `requires_flag` / `requires_flag_clear` | a story flag (an index or a `[[flag]]` name): the bed is offered only while that flag is SET / CLEAR. A closed zone bed shows no "!" and does nothing; a closed NPC bed makes the NPC say their own `dialogue` instead (or nothing, without one). One or the other, not both. |
| `name` | an optional label, used in lint messages. |

**What a rest does** is what FF9's own inns do, command for command (read from the stock inn scripts —
Dali, the Black Mage Village, and the others): the music fades out, the screen dims to black with the
inn's rest chime, then for **every character** (in the party or not): HP to maximum, MP to maximum, and the
lasting statuses cleared — Petrify, Venom, Silence, Darkness, Trouble and Zombie. **Virus stays**, as at
every inn in the game. A **fallen (KO'd) character is revived**: the inn sets HP straight to maximum, and so
does the bed (the save moogle's Tent row, by contrast, skips a KO'd character). Custom characters added with
`[[playable]]` are healed too. Then the screen and music come back.

- **Scope:** like `[[savepoint]]` and `[[shop]]`, a bed is added on the **synthesize** path. On a
  `--verbatim` fork it is not wired (the lint says so) — put it on a synthesized field.
- **In-game only:** the rest itself (the fade, the chime, the full bars afterwards) has to be checked in the
  game; the kit checks the commands it writes, not how they look.

---

## `[[chest]]` (optional, repeatable)

A real **openable treasure chest** — a model the player walks up to and **presses** to open: it plays the
lid animation + SFX, gives a fixed **item or gil**, shows FF9's centered *"Received …!"* box, and **latches a
save-persistent flag** so the chest stays open across saves and reloads. Byte-grounded on FF9's real chests
(fields 200/407, model 75 `GEO_ACC_F0_TBX`); it works on a from-scratch field **and** a `--verbatim` fork.

```toml
[[chest]]                 # an item chest
pos = [-160, 80]          # where the chest model sits (on the walkmesh; usually placed in Blender)
item = ["Potion", 1]      # [item id-or-name, count]
flag = "chest_potion"     # REQUIRED: the opened-flag (a [[flag]] name, recommended)

[[chest]]                 # a gil chest, 320 from the first (two chests need 160 each)
pos = [160, 80]
gil = 250
flag = 8721               # ...or a raw safe-band index (>= 8712)

[[flag]]                  # define the named opened-flag
name  = "chest_potion"
index = 8720
```

| key | meaning |
|---|---|
| `pos` | `[x, z]` — where the chest model sits on the floor. It has **solid collision** (the player can't walk through it); place it where the player can reach to press it. It reaches 160 from its centre (the real chest's box), so Check warns on a character standing within 160 + its own reach (256 for the player, 216 for most NPCs). |
| `model` | OPTIONAL chest **variant** — `"F0"` (default), `"F1"`, `"F2"`, `"F3"` (or a raw id `75`/`91`/`701`/`702`). Each carries its own lid animation + open/closed poses (decoded from the real game). FF9 ships these as per-zone duplicate IDs, so there are really only **two distinct looks**: extracting the models confirms **F1 ≡ F3** (byte-identical mesh + textures) and **F0 ≡ F2** (same mesh; F2 only differs by an *unused magenta dummy* texture, so it renders the same as F0). Use `F0` and `F1` for the two real looks; `F2`/`F3` exist for fidelity to the game's IDs. |
| `item` | `[item, count]` — the reward; `item` is an **id or a name** (`"Potion"`, also gear), `count` 1 to 99 (the bag holds 99 of an item). Set **`item` OR `gil`**, not both. **A full bag:** when the bag cannot take the whole count, the chest opens, shows FF9's own *"Cannot carry another …"* box, shuts its lid again and stays unopened -- its flag is not set, so the player can come back with room. That is the real chest's own arm (field 407). A gil chest needs no check: gil stops at 9,999,999 on its own. |
| `gil` | gil reward instead of an item. |
| `flag` | **REQUIRED** — the save bit that records the chest as looted (it re-poses OPEN from then on). A **`[[flag]]` name** or a free **safe-band index**; the Workspace fills one in when it adds a chest. It has to be *written in the row*: the build will not work one out, because a number counted off the row order moves when a chest is added or removed, and a saved game would then open the wrong chest. **One bit per chest** — two chests on one flag open together. An `index` is one global save bit whatever it is named, so two fields that each pick `8712` share it: in a campaign give a field's flags bits of that field's own block (`lint-campaign` reports a flag that lands on a row's automatic once-flag, in a sibling's block, or on a bit another field names differently). An index inside a region the kit keeps for itself (compiled behavior state, the co-op cells …) is refused. |
| `requires_flag` / `requires_flag_clear` | OPTIONAL story gate (a `[[flag]]` name or index) — the chest only **appears** while that flag is SET / CLEAR (a quest-reward chest that materializes after a beat). Distinct from `flag` (the opened bit). Same gating as `[[npc]]`/`[[event]]`. |
| `face` | OPTIONAL facing `0–255` (`0`=south, `64`=west, `128`=north, `192`=east) — rotate the chest model. |
| `shadow` | OPTIONAL blob shadow — the `[[npc]] shadow` semantics: absent/`true` = the stock shadow for the variant's model (every TBX chest casts in stock: 221 of 224; F0 = `(10, 4)`), `false` = none, `{ size, intensity }` = override. On a field that ships `[field] mapconfig`, `false` is stock's `DisableShadow` and a table is ignored. |
| `message` | OPTIONAL — replace *"Received \<item\>!"* with your own text (you own the `[WDTH]`/window codes). |
| `box` | OPTIONAL `[width, lines]` — centers a custom `message` (the `[STRT]` geometry FF9 auto-centers from; the built-in item/gil boxes already carry the real field's). |
| `tail` | OPTIONAL window-pointer corner (default `DEFT`, the centered system box). |

> **`[[chest]]` vs the `[[event]]` chest-behavior.** `[[event]]` with `received = true` + `require_space = true`
> is a *barebones* reward **zone** — no model, no animation, you just walk over an invisible trigger.
> `[[chest]]` is the **real contraption**: a visible, solid, openable chest model with the lid animation + SFX
> and a savable open state. Use `[[chest]]` for an actual treasure chest, the `[[event]]` form for an invisible pickup.

---

## `[[event]]` (optional, repeatable)

A region that fires authored logic — show a message, give an item / gil, set a story flag —
optionally **once** (a looted chest, a one-time line, an ATE). By default the player **walks into**
it; `trigger = "action"` makes it **press-to-fire** instead (walk up, press the action button — the
repeatable sign/readable). Built on the same flag-gated conditional region as the camera switch; any
number of events share one arming slot.

```toml
[[event]]                 # a treasure: give a Potion + a message, once
zone = [[300,-400],[700,-400],[700,-800],[300,-800]]   # 4 convex (x,z) corners
give_item = [232, 1]      # [item_id, count]
gil = 500                 # (optional) also add gil
message = "Got a Potion!" # (optional) popup dialogue

[[event]]                 # a readable sign: press to read, any number of times
zone = [[-700,-400],[-300,-400],[-300,-800],[-700,-800]]
trigger = "action"
message = "= NOTICE =\nBeware of falling moogles."
style = "plain"
instant = true
once = false              # edge-triggered by the press -> repeatable, and consumes NO flag
```

| key | meaning |
|---|---|
| `zone` | 4 convex `(x,z)` corners of the trigger region (place where the player walks). |
| `message` | text shown in a dialogue window when triggered (added to the field's `.mes`). |
| `speaker` / `tail` | optional — same as `[[npc]]` (the faithful name-line + quotes form + the window pointer); see *Speaker names & the tail*. Usually omit `speaker` for an unsigned popup. |
| `give_item` | `[item, count]` — `item` is an **id or a name** (`"Potion"`, also weapons/armor like `"Excalibur"`); `AddItem`. List names + stats with `ff9mapkit items`. |
| `remove_item` | `[item, count]` — **take** items from the bag (id or name); `RemoveItem`. The symmetric counterpart of `give_item` — pair the two for a **trade**, or use alone for a quest-item consume. |
| `received` | *(give_item only)* `true` = show the canonical FF9 **item-get window** ("Received \<item\>!", window type 7) instead of a plain message — `SetTextVariable(0, item)` + `[ITEM=0]`. |
| `require_space` | *(give_item only)* `true` = **chest behavior**: skip the whole event (and don't set the `once` flag, so it's retryable) if the bag cannot take the whole count — `if (GetItemCount(item) < 100 - count) { … }` (`< 99` for one item). `give_item`'s count is 1 to 99. |
| `gil` | gil to give; **negative subtracts** (e.g. `gil = -100` charges 100). `AddGil` / `RemoveGil`. |
| `set_flag` | `[var, value]` — set a GlobBool story flag (gate other content on it). |
| `trigger` | `"walk"` (default) = fires on tread. `"action"` = fires on the **action button** while standing in the zone — edge-triggered by the press, so it can never loop; the natural form for signs, plaques, and inspectables. |
| `bubble` | *(action only)* `true` = show the floating **"!" prompt** while the player stands in the zone (the save-moogle-cask shape — a tread companion arms `Bubble(1)` per frame). Default `false`: stock's *silent* readable, discovered by pressing — both conventions are authentic; pick by how discoverable the spot should be. Also on a zone `[[choice]]` with `trigger = "action"`. |
| `lock` / `lock_menu` | hold player control (and optionally the main menu) for the body — default **on** for `"action"` (stock locks every press-read), **off** for `"walk"` (the toast idiom); a locked walk event compiles its body into a player function (the tread-safe dispatch). See *Control locking* above. |
| `mask_buttons` / `unmask_buttons` | **partial control** (stock's tutorial lane, `AddControllerMask`): the named buttons stop/resume arriving — `"directions"` freezes walking while every other button stays live. A list of button names (or one name); the mask is standing state, so pair a masking event with an unmasking one. See *Control locking* above for names + semantics. |
| *(re-firing a repeatable press)* | The Action button both **advances dialogue** and **fires presses**, so re-triggering a `once = false` action event while its own window is still open takes **two** presses — one closes the window, one re-fires. In-game confirmed (bench 30602); it is the lock's signature (control is off while the window is up, so the closing press can't reach the trigger). |
| `once` | `true` (default) = fires once ever, then never again (a GlobBool persists the state — a looted chest). `false` on a **walk** trigger = fires **continuously while the player stands in the zone** (FF9's region trigger is *level*-triggered, not edge-triggered — a `false` message re-pops the instant you close it if you're still inside; suits a continuous effect only). `false` on an **action** trigger = re-fires once per press — the repeatable readable, and it consumes **no** gate flag. A walk-triggered "once per visit" (re-fires only after leaving and re-entering) isn't supported yet — it needs a leave-detecting re-arm zone. |
| `flag` | explicit (save-persistent) flag index for the `once` guard (default auto from `14664`, the kit's event auto band — clear of ALL real-FF9 usage, and the allocator skips indices your project uses explicitly; override for a shipped mod to avoid cross-field clashes). The Workspace writes one into every event it adds: a number left to the build is counted off the row order, so deleting an earlier event moves it and a saved game then remembers the wrong event as fired. |
| `requires_flag` / `requires_flag_clear` | GlobBool index (or a `[[flag]]` name) — the event only fires when that story flag is SET / CLEAR (gate one event behind another). |

> An event needs at least one action. The same conditional-region primitive underlies chests, story
> flags, and one-time triggers. An invisible **reward zone** is `give_item` + `received = true` +
> `require_space = true` + `once = true` — which compiles to FF9's exact chest shape
> `if (GetItemCount < 99) { if (!opened) { opened = 1; AddItem; SetTextVariable; window-7 "Received …!" } }`
> (effects before the acknowledgement; dedup flag first; verified byte-for-byte against real fields). For a
> real openable chest **model** (lid animation, solid collision, the centered box), use [`[[chest]]`](#chest-optional-repeatable) instead.

### Story flags & branching

A **story flag** is a single bit in FF9's **save-backed** event memory (the engine's *Global*
variable scope — `gEventGlobal`) that an event SETs (`set_flag = [N, 1]`) and other content reads
(`requires_flag = N`). Being save-backed, it **persists across field reloads and saves** — so a
looted chest stays looted, a one-time scene stays played. (The kit uses the persistent *Global* bool,
not the transient per-field *Map* bool.) That's how the world gains state: hit a switch (event
`set_flag`) → a guard appears (`[[npc]] requires_flag`) and a door unlocks (`[[gateway]]
requires_flag`). The kit's auto `once` flags occupy per-lane bands at the top of the safe band (event **14664+** /
cutscene **14704+** / choice **14744+** / on_entry **14784+** / ate **14824+**, 40 bits each). **Pick your
explicit flag indices in the provably-safe band [8712, 16048)** — in practice from 8712 up: above 14664
most of the band is the kit's own state, and an index inside one of its regions is refused. Real FF9 uses the Mognet lock band (bits **8376–8511**) and the
read-mail payload bytes (bits **8512–8711**, whole-byte-written by ordinary play at any moogle), so an index there silently corrupts the
player's save. The lint enforces this. For unbounded mod state beyond simple flags, Memoria also
provides save-backed vector/dictionary stores; the kit reaches them through `[behavior]`'s persistent
tables (`[[behavior.table]] persist = true`).

**Name your flags (optional `[[flag]]` table).** Instead of tracking raw indices, declare a name once
and gate by it — readable, and the kit checks both sides resolve to the same bit:

```toml
[[flag]]
name  = "lever_pulled"
index = 8720            # must be in [8712, 16048), clear of real-FF9 usage

[[gateway]]
to = 4002
requires_flag = "lever_pulled"      # a NAME or a raw int both work
```

In a **campaign**, put shared cross-field flags in a `[[flag]]` table in `campaign.toml`, with numbers that
no room's `flags` cover — every member can then gate by that name (`field A` `set_flag`,
`field B` `requires_flag`), and `lint-campaign` verifies the producer exists. Beside a hub there are names that nobody
declares: `"<story>.finished"` says whether the player
[has finished that story](JOURNEYS.md#what-waits-for-a-story-to-be-finished). Browse the built-in
registry of FF9's known flags / reserved regions / scenario milestones with **`ff9mapkit flags`**.

**Inspect a save:** **`ff9mapkit flags-inspect <save.json>`** decodes a save's `gEventGlobal` — the
ScenarioCounter (+ nearest story beat), FieldEntrance, treasure-hunter points, opened-chest count, and
set story bits grouped by region. (Reads the open JSON/Base64 form; an encrypted on-disc save must be
decrypted first.)

**Check your logic before building:** `ff9mapkit lint <field.toml>` (or the GUI's *Check logic*
button) reports schema errors plus story-flag lints — a `requires_flag` that no event ever sets (dead
content), an explicit flag index that collides with an auto-allocated `once` flag, an index inside the
reserved Mognet lock / read-mail bands (8376–8711), and duplicate entity names. `build` runs the same lints and shows them as warnings.

### `[startup]` — assert the story beat (preset state at field entry)

A **forked** real field boots with a **zero `gEventGlobal`**, so every story-gated NPC/door/event takes
the not-yet-happened branch and the room plays in its scenario-zero state. `[startup]` lets you **assert
the beat the field represents** — set the ScenarioCounter and/or specific story bits, unconditionally, at
field load (they're prepended to Main_Init, so every gate evaluated afterwards sees the asserted state):

```toml
[startup]
scenario = 7200                      # the ScenarioCounter value, OR an area name: scenario = "Alexandria Castle"
flags = [
  { flag = 3712, value = 1 },        # a REAL story bit (an Alexandria-town event flag) — asserts it happened
  { flag = "lever_pulled", value = 1 },  # or a [[flag]] name
]
words = [
  { byte = 236, value = 4 },         # a save-backed 16-bit WORD write (e.g. the ATE-availability mask) — arms ATE menus
]
```

- **`scenario`** — an int (`0`–`32767`; every real beat is ≤ 12000) or an area name resolved against the
  registry (`ff9mapkit flags` lists them). Writes the save-backed ScenarioCounter (`gEventGlobal` byte 0).
- **`flags`** — a list of `{ flag = <index|name>, value = 0|1 }`. Unlike authored `set_flag` (which must use
  the safe `[8712, 16048)` band), a `[startup]` preset is **meant** to assert REAL FF9 story bits (below
  8712) — that's the point — so the safe-band rule does **not** apply. The lint still flags a preset into a
  genuinely *reserved* region (the Mognet lock band + payload, the byte-23 menu handshake, worldmap-unlock bits, the
  choice scratch), which would corrupt engine/save state rather than assert a beat.
- **`words`** — a list of `{ byte = N, value = V }` save-backed **16-bit WORD** writes into `gEventGlobal`
  (`byte` = `0`–`2046`, `value` = `0`–`65535`). Use it to seed a multi-bit avail-WORD — e.g. the ATE-availability
  mask at byte 236 (each bit arms one Press-SELECT ATE menu row). `byte 0` is the ScenarioCounter — use `scenario`
  for that instead.
- **`bytes`** — a list of `{ byte = N, value = V }` save-backed **single-byte** writes (`byte` = `0`–`2047`,
  `value` = `0`–`255`), which leave the neighbouring byte alone. The Startup beat form calls it *Byte writes
  (advanced)*.
- **`reveal_markers`** — overworld minimap location markers to mark as discovered: a list of location ids
  (0–63) or names (a name repeated across slots reveals all of them). It sets the same discovery bits the
  game's own exits set.
- **`once`** — a sentinel flag (a `[[flag]]` name or an index in the safe band, 8712+). The first entry
  stamps the beat and sets the sentinel; every later entry leaves the running story alone. New Game clears
  it, so a fresh run stamps again.

Without `once`, the presets **re-assert on every field entry** (idempotent — right for a fork that stands
for one beat). In a multi-field chain that rewinds the player's own progress at every door, so either put
`[startup]` on the **entry** field only or give the chain's members one shared `once` sentinel. v1 is author-side (you assert the beat —
you have the game knowledge); per-door spawn is its own vocabulary, `[[player.arrival]]`. To **fire** a beat on
entry (rather than just preset state) — e.g. re-author an entry cutscene for a synthesize fork — use
`[[on_entry]]` below. See `docs/FORK_FIDELITY.md`.

**Not for an in-place deploy.** `[startup]` is for a fork at its **own id**. Deployed in place on the real
field (the Build tab's *In-place* route, or `ff9mapkit deploy --id <donor>`), the room is reached in ordinary
play, and `[startup]` (with `once` or without) writes over the story progress of every save that walks in.
Lint notes it, the deploy prints a warning, and the Build tab neither picks In-place for such a fork nor
deploys there without saying so. Remove `[startup]` before deploying in place: the save's own progress picks
the room's beat.

### `[[on_entry]]` — fire a beat on field entry (gated, once)

A real field's **entry cutscene** runs from the field's own `.eb` (entry-0 + actor sequences), so a
**`--verbatim`** fork already carries it. `[[on_entry]]` is for the **synthesize** path (which doesn't ship
the donor `.eb`) and for **adding** a new gated entry beat: fire a narration **message** and/or
**story-state writes** the moment the player **enters** — but **only when the story state matches**. That
gating is what `[startup]` (unconditional, every entry) and `[cutscene]` (it needs a cast and steps) can't express:

```toml
[[on_entry]]
requires_scenario = "Dali (underground)"   # fire ONLY when the ScenarioCounter == this beat (int or area name)
requires_flag = "met_the_elder"            # ...and/or only when this story bit is set (requires_set = false → clear)
message = "The village lies deserted..."   # a narration window (control-locked, shows during the entry fade)
set_scenario = 2710                         # advance the beat on this (first) entry (int or area name)
set_flags = [{ flag = "saw_intro", value = 1 }]
items = [["Potion", 5], ["Tent", 1]]        # SCRIPTED, once-gated give (the per-journey starting bag)
gil = 1000                                  # gil to add (negative subtracts)
# top_up = true                             # items and gil fill up to these amounts instead of adding to what is there
levels = { freya = 22, steiner = 22 }       # set these characters straight to a level, at full HP and MP
learn = { freya = ["Lancer"] }              # abilities they know from now on, without the gear that teaches them
equip = { freya = { weapon = "Mythril Spear", head = "Gold Helm" } }   # put these pieces on, once
remove_items = [["Ether", 2], "Javelin"]    # take these out of the bag again, if they are in it
once = true                                 # default: fire once ever (a save-persistent once-flag). false → every entry
# flag = 8712                               # explicit once-flag index (REQUIRED in a campaign member; auto 14784+ otherwise)
```

- It's a **list** — author several entry beats, each independently gated. They start in the order of the file, so a later one
  finds what an earlier one did. One with a `message` waits for its window, and the ones after it do not wait for that.
- Each hook needs at least one of **`message`** / **`set_scenario`** / **`set_flags`** / **`items`** / **`gil`** / **`levels`** / **`learn`** / **`equip`** / **`remove_items`**.
- **The order inside a hook** is the message, story point and flags, `levels`, `learn`, `items` and `gil`, `equip`, `remove_items`, however the file lists them.
- **`levels`** = `{ character = level }` sets a character **straight to a level** (1 to 99): the **starting level** of a campaign that begins mid-story. Experience becomes exactly that level's threshold and strength, speed, magic, spirit, maximum HP/MP and magic stones are rebuilt for it (Memoria's `SetCharacterLevel`), then HP and MP are filled. Names as in `[party]`. It is once-only by nature, so `once = false` is refused: a second run would put a character who has levelled up since back to the start. It does not need the character to be in the party yet, so it works beside a `[party]` add on the same field. The fill is sent for the eight main characters; Beatrix, Cinna, Marcus, Blank and a custom character get the level alone (rest them at a save point). It teaches no abilities: that is `learn`, below. **It skips the growth a real level-up gives.** Each real level-up adds to a hidden pool per stat (3 for strength and for magic, 1 for spirit, 5 for magic stones, plus the stat bonuses of the gear worn), and every 32 in a pool is one more point; a character set straight to a level has empty pools. At level 22 that is 1 to 3 strength and magic, up to 1 spirit and 3 magic stones behind a character who levelled there. And one quirk, read from the engine's source and not yet seen in the game: loading a save while a character's magic-stone pool is still empty fills it as if they had levelled (3 more stones at level 22), so a player who loads before their first level-up ends up with more stones than one who does not. **Played in the game** (2026-12-09): level, maximum and current HP and MP, magic stones and the experience on the next result screen all read as that level's, and leaving the room and coming back did not put the level back.
- **`learn`** = `{ character = ["Ability", …] }` lets a character **know an ability for good**, without the gear that teaches it (the engine's `LearnAbility`: its AP is full at once). It holds for this save. [`[[learn]]`](BATTLE_DESIGN.md) is something else: it changes what a character can learn, for everybody who plays the mod folder. Names as `ff9mapkit items --abilities` lists them, or `AA:n` and `SA:n`. The ability has to be on the character's own list: the game skips any other without a word, and lint says so when it can read the install. A support ability is known but not switched on. That stays the player's choice, with magic stones. Read in the engine's source, not yet played.
- **`equip`** = `{ character = { slot = "Item" } }` puts a piece of gear on a character: the **starting gear** of a campaign, set by the room's own script and not by a per-folder table. The slots are `weapon`, `head`, `wrist`, `body` and `accessory`; names as in `[party]` and as in `items`. It sends Memoria's `SetCharacterEquipment`: the piece that was worn goes into the bag, one of the new piece comes out of the bag (if the bag holds none it is worn all the same), and the character's stats and the abilities the gear lends are worked out again. It runs after `items` and `levels` in the same hook, so a piece the hook gives is there to be worn. Once-only by nature, so `once = false` is refused: a second run would undo whatever the player has changed. The engine checks neither that the piece fits the slot nor that the character can wear it; lint does, when it can read the install's item tables. Played in the game (2026-12-09): the skills the new pieces lend were in the battle menu.
- **`items`** = `[[id|name, count], …]` and **`gil`** (negative subtracts) are a **scripted, once-gated** give (`AddItem`/`AddGil`) — the **starting bag of one story**, distinct from the mod-global `[start_inventory]` CSV: it's `.eb` logic that fires on this entry only when the gates match, so it's per-fork-clean.
- **`top_up = true`** makes `items` and `gil` the amounts that the party has **at least** afterwards. What is there already counts, and nobody loses anything. It is for a start in a save that has a bag: a New Game brings 500 gil, 7 Potions, 2 Hi-Potions and a few things more, and another story of the same hub may have left anything. An item's amount is 1 to 99 and gil 1 to 9,999,999. Played in the game (2026-12-25).
- **`remove_items`** = `[[id|name, count], …]` takes things **out of the bag**, as many as there are and no more. It comes last, so it finds the pieces that `equip` has just taken off. What somebody wears stays on. An item can't be in `items` and here. Played in the game (2026-12-25).
- The gates (`requires_scenario` / `requires_flag`) sit *outside* the once-check, so a hook whose condition
  isn't met yet returns without spending its once-flag — it can still fire on a **later** entry once the beat
  is reached.
- **`entrance`** — an entrance id (or a list) gating the beat on **how the player arrived** (the `D8:2`
  arrival var every kit warp/gateway sets): the beat fires only for a matching arrival, burning no
  once-flag otherwise. The natural per-door entry beat, and the right shape for a
  `[player] locked_entrances` unlock hook (it keeps the beat off plain entries, where its control
  bracket would interleave with a load `[cutscene]`'s — see *Control locking*).
- `set_scenario` / `set_flags` follow the same band rules as `[startup]` (assert REAL story bits below the safe band;
  the lint flags a write into a genuinely *reserved* region). `message` shares the field's `.mes` block.
- A campaign member's per-member flag block is fully reserved, so a `once` hook there needs an explicit
  `flag = N` (the build raises a clear error otherwise).

### `[party]` — add/remove party members at field entry

Change **who's in the party** (the MENU + BATTLE roster) when the field loads. This is the authoring
complement to `import --swap-player` (which changes who you **walk as**): field *control* and party *state*
are decoupled — `[party]` touches the roster, not the character you move.

```toml
[party]
add    = ["steiner", "vivi"]   # add these existing playable characters (B_PARTYADD)
remove = ["zidane"]            # optional: remove these (RemoveParty)
```

- Names are case-insensitive: `zidane vivi garnet steiner freya quina eiko amarant beatrix cinna marcus
  blank` (aliases `dagger`→garnet, `salamander`→amarant); a bare `0`–`11` CharacterOldIndex also works.
- The adds are FF9's real **JOIN** form (in-game proven): an added member arrives with their normal starting
  equipment (the 12 character structs exist at boot). `remove` runs first (free a slot), then `add`. Adding a
  character already in the party, or past the 4-slot cap, is a harmless no-op. **Don't `remove` every member** —
  an empty party hangs the menu/leader cursor (the build can't see runtime party state, so this is on you).
- Prepended to **Main_Init**, so it applies at field load. **`.eb`-only, no DLL.** FF9 renders only the party
  **leader** in the field, so an added member shows in the menu/battle, **not** as a walking follower. Adding
  a brand-new *custom* playable character is the `[[playable]]` block (DLL-free; worked example:
  `examples/thirteenth-character/`).
- ★ **Caveat:** if the field's own Main_Init runs `SetPartyReserve` (rebuilds the roster) **after** the kit's
  prepend, it can wipe the add — the build **warns** on a verbatim fork where this is the case. A synthesized
  field never resets the party. Pair with `[startup]`/`[[gateway]]` to also set the story beat.

---

### `[[playable]]` — a brand-new custom playable character

Mint a **genuinely new engine `CharacterId`** — a 13th (14th, …) party member alongside all 12 canon
characters, with its own name, stats, battle model, and ability kit. **Zero DLL** (CSV deltas + `.eb`
recruit op), *except* a custom battle **formula** (`script`, see below) which uses the Scripts-DLL channel.
Full worked example: [`examples/thirteenth-character/`](../examples/thirteenth-character/iviv.field.toml)
(Iviv + Steiniv).

> **Relaunch + New Game.** The new `BaseStats`/`CharacterParameters` rows and the name directive load at
> **startup / New-Game init** — ~ Reload won't pick them up. So: deploy → **relaunch** → **New Game** (so
> the engine inits the party with the new id present) → reach the field (Main_Init recruits it).

```toml
[[playable]]
name   = "Iviv"          # the menu/battle name (no ';' or '#')
borrow = "vivi"          # REQUIRED: clone stats + rig from a base character (name, or a 0–11 id)
recruit = true           # B_PARTYADD(id) prepended to Main_Init -> joins the party at field load
id     = 12              # the CharacterId; OPTIONAL, defaults to 12 (the first custom slot). >= 12.
stats  = { magic = 40 }  # override cloned stats (below)
portrait = "art/iviv_portrait.png"   # OPTIONAL custom menu avatar (132×190 PNG)
```

**Core keys**

| key | meaning |
|---|---|
| `name` | REQUIRED — the menu/battle name. No `;` or `#` (they'd corrupt the CSV row). |
| `borrow` | REQUIRED — a base character (`"zidane"`…`"amarant"`, or a `0`–`11` id) to clone BaseStats + CharacterParameters (command-set / equip-set / stats / rig) from. |
| `id` | the new `CharacterId`, `12`–`63` (up to 52 custom characters; past 63 the engine's per-character equip bit would wrap onto a canon character's). Optional; default `12` (the first custom slot). A second custom character takes `13`, etc. — the kit auto-allocates distinct CSV/preset/command/ability bands so they don't collide. The Playable Character Pack mod uses `12`–`25`: pick ids above 25 if your players may run both. |
| `recruit` | `true` → the character JOINS the party at field load (real `B_PARTYADD`, prepended to Main_Init). Arrives with its normal starting gear. Omit to define it without adding it yet. |
| `names` | per-language name overrides: `names = { jp = "…", fr = "…" }` (the base `name` is used for any language not listed). |
| `stats` | override cloned stats — any of `strength`, `magic`, `dexterity`, `will`, `gems`. (Magic drives BOTH spell damage AND the MP pool — to weaken one spell, use its `power`, not this.) |
| `params` | CharacterParameters overrides — `equip_set`/`equipment_set` (a name or id), `row`, `category`, `win_pose`, `name_keyword` (auto-unique). `menu_type`/`preset`/`serial_formula` are owned by `[playable.abilities]` / the battle-model keys — don't set them by hand. |
| `portrait` | a custom menu avatar (a 132×190 PNG) → a loose Face-Atlas sprite override. Implies a new battle serial (below). |

**Equipment** (optional — what the character can EQUIP; zero-DLL). Stock `Items.csv` has one equip column per
canon character and none for a custom id, so the kit writes Memoria's `Data/Items/ItemEquipPatch.txt` for you
(read at launch → relaunch). By default the character equips **everything its `borrow` can**, as this mod
leaves that character (an `[[item]] equippable_by` that changes the borrow's gear is followed).

| key | meaning |
|---|---|
| `equip_like` | whose equipment list to copy: `true` (default, the `borrow`), a base character name / `0`–`11` id, or `false` (no inherited gear: the character keeps its starting set and equips only `equip_add`). |
| `equip_add` | extra items it may equip (names or ids), e.g. `["Excalibur", "Mythril Gloves"]`. |
| `equip_remove` | items to take off the inherited list. |

**Bench place** (optional — **needs the custom engine**, patch s172; stock Memoria ignores it). By default a
recruited custom character stays on the bench for good. `available_when` hands that to a story flag instead: the
character is on the bench exactly while the flag is set, recruited or not. Set the flag to bring the character
in, including when the party is full (where `recruit`/`[party] add` fails silently); clear it to send the
character away. A character in the active party is left alone: take it out with `[party] remove` as well.

| key | meaning |
|---|---|
| `available_when` | a story flag: a `[[flag]]` name or a bit index (`8712`+ for your own flags, or a real stock story bit). The build writes `Data/Characters/BenchFlags.txt` (read at launch → relaunch). The engine applies it at field load, after the story's party resets, and when the Party menu or a shop opens. |

```toml
[[flag]]
name  = "pell_in_guild"
index = 8712

[[playable]]
id = 26
name = "Pell"
borrow = "freya"
available_when = "pell_in_guild"   # set this flag from any script to put Pell on the bench
```

`recruit = true` sets no flag, so a recruited character with `available_when` leaves the bench the first time it
leaves the active party unless a script sets its flag. The build warns when nothing in the mod does.

**Rename screen** (optional — zero-DLL). A `[[choice]]` row with `rename = <id>` opens the stock rename screen for a
custom character. The screen looks up its background art and profile text by id, and the game has none past 11, so
the build writes both for every custom character: a background (`FF9_Data/EmbeddedAsset/UI/Sprites/name<id>`) and a
`CharacterProfile<id>` line in Memoria's `StreamingAssets/Data/Text/LocalizationPatch.txt` (read at launch → relaunch).

| key | meaning |
|---|---|
| `profile` | the screen's top-right lines, e.g. `"Race: Marsh Folk\nGender: Male\nAge: 31\nDominant Hand: Left"` (the canon screens use those four). Every language shows the same text. Omit it for none. |
| `rename_art` | a background image, shown at 1048×720 (other sizes are stretched). Keep its right ~40% light: the name field and buttons are dark. Default: the `portrait` on the left, fading into a light panel; without a portrait, the light panel alone. |

**Custom battle model + animset** (optional — the look; a separate pillar, see [CUSTOM_MODELS.md](CUSTOM_MODELS.md))

| key | meaning |
|---|---|
| `custom_battle_model` | `true` → mint an INDEPENDENT, editable copy of the borrow's battle model bound to this character (its own serial + BattleParameters row), so reshaping it in Blender never touches the donor. |
| `battle_model_id` / `battle_model_from` | (with `custom_battle_model`) the minted model id / a `GEO` name to build it from. |
| `custom_battle_anims` | `true` (needs `custom_battle_model`) → also give the minted model its own editable animset (faithful clip copies + registrations), so editing its poses never touches the donor. |
| `anim_edits` | a path to a Blender-edited `.glb` (from `playable-anims … --export`) the build ships onto the animset, so edits PERSIST across re-deploys. Needs `custom_battle_anims`. |
| `battle_serial` / `battle_borrow_serial` | the minted BattleParameters serial / a donor serial `0`–`18` to clone. Auto-assigned when `custom_battle_model`/`portrait` is set — only override if you know why. |

**`[playable.abilities]`** — the character's own battle command menu + learn list (optional; zero-DLL, its
own `CharacterPresetId` in band 20–71, one per custom character). Deep mechanism: [BATTLE_DESIGN.md](BATTLE_DESIGN.md).

| key | meaning |
|---|---|
| `preset` | `"custom"` (default → auto-allocate a preset id 20–71: 20 + the character's slot) or an explicit custom-band id. |
| `menu_from` | a base preset `0`–`15` (a canon character) to clone the command menu + seed the learn file from. Defaults to the `borrow` for a MAIN character (0–7); **required** when `borrow` is a guest (8–11). |
| `command1` / `command2` | the two command slots. Either a stock `BattleCommandId` name (`"Black Magic"`) **or** an inline `[playable.abilities.command1]` table to MINT a unique command (below). |
| `command1_trance` / `command2_trance` | the trance-mode slots (default: mirror the regular slots). A stock command only — can't mint here (put the mint on `command1`/`command2`; it applies in trance too). |
| `learn` | a list of `{ ability, ap }` — the learnable abilities (`ap = 0` = usable now). A minted command's pool auto-seeds this at `ap = 0`, and your explicit entries win on AP. |

**Minting a unique command** — an inline `[playable.abilities.command1]` table:

| key | meaning |
|---|---|
| `name` | the command's display label (a `com_name.mes` overlay renames just this command). Minted ids come from `46`, `35`–`40`, then `100`–`255` (Memoria's open range above its reserved `48`–`99`), so every custom character can mint both slots. |
| `abilities` | the ability POOL — a list mixing stock spells (a bare name, e.g. `"Blizzard"`) and **custom abilities** (inline `{ name, from, … }` tables, below). Shown under the command = its pool ∩ the learn list. |

**Minting a custom ability** — an inline `{ … }` in a command's `abilities` pool (its own new AA id in
`192`–`383`, shared by the whole mod; cloned from a stock donor and retuned):

| key | meaning |
|---|---|
| `name` | the ability's display name. |
| `from` | REQUIRED — a stock ability to clone its ANIMATION + damage formula (e.g. `from = "Fire"`). (FF9 doesn't recolor by element, so the on-screen VFX is the donor's — clone from the matching element for a matching look.) |
| `power` / `element` / `mp` / `rate` / … | `Actions.csv` overrides that retune the clone (e.g. `power = 55`, `element = ["Thunder"]`, `mp = 18`, `rate = 50` for a status hit-rate). |
| `status` | a list of statuses the ability inflicts — stock names (`["Silence"]`, auto-mints a StatusSets row) and/or **custom-status** tables (below). Lands only if the donor formula applies statuses AND `rate` is non-zero. |
| `effect` | a power-user `AbilityFeatures` `[code=TAG] … [/code]` NCalc body keyed on this ability (`Power`/`Element`/`MPCost`/`HitRate`/`Status`/…). E.g. `effect = "[code=MPCost] 0 [/code]"` makes it free. |
| `script` | a NEW battle FORMULA no data edit can express — `script = { template = "drain_hp" }` (or `{ body = "<C#>" }`), minted into a mod `Memoria.Scripts.<Mod>.dll`. Needs a C# compiler + a **relaunch**. A paired field-menu effect: `script.field = { template = … }`. Full detail: [SCRIPTS_DLL.md](SCRIPTS_DLL.md). |

**Minting a custom status** — an inline `{ … }` in an ability's `status = [ … ]` list (a minted
`[StatusScript]` behaviour; [SCRIPTS_DLL.md §2, "And a custom STATUS behaviour"](SCRIPTS_DLL.md#and-a-custom-status-behaviour-p7)):

| key | meaning |
|---|---|
| `name` | the status name. |
| `template` | a built-in behaviour (`auto_life`, `auto_attack`) — OR set `body = "<C#>"` + `hooks = [ … ]` (the lifecycle interfaces it implements) for a hand-written one. |
| `icon` | a vanilla status name to borrow its HUD panel icon from (`"AutoLife"`, `"Regen"`, `"Berserk"`). Defaults to the template's icon. |
| `over_model` | a vanilla status name to borrow its ON-MODEL visual (chevron / particle / tint), e.g. `"Haste"`. Defaults to the `icon` donor. |
| `power` | a template knob — for `auto_life`, the revive % of max HP (1–100). |

Compact example (a mixed-school caster with a unique "Spark" command holding a stock spell + a custom one):

```toml
[[playable]]
name = "Iviv"
borrow = "vivi"
recruit = true

[playable.abilities]
preset    = "custom"
menu_from = "vivi"
command2  = "White Magic"          # a stock command in slot 2
learn = [ { ability = "Protect", ap = 0 } ]

[playable.abilities.command1]      # slot 1: a NEW minted command
name = "Spark"
abilities = [
  "Blizzard",                      # a stock spell in the pool
  { name = "Voltflare", from = "Fire", power = 1, element = ["Thunder"], mp = 18, status = ["Silence"], rate = 50 },   # a custom spell (own AA id); an inline table stays on one line
]
```

**Known limits** (engine behaviour, not kit choices; review: `studies/playable-characters/REVIEW.md` in the source repo):

- **On stock Memoria, story party changes drop a custom character from the bench.** Real FF9 fields rebuild
  the available roster with `SetPartyReserve` before a party change, using fixed masks that never include an
  id ≥ 12. An active custom member keeps its slot, but once swapped out it won't appear in later party menus
  until a field recruits it again. Fields the kit builds never do this; forks and stock fields do. **The
  custom engine fixes it** (patch s171): the reset leaves custom characters where they were, or puts them where
  their `available_when` flag says (s172). (With Memoria's
  `[Hacks] AllCharactersAvailable` on, the Party menu lists everyone anyway, so the gap never shows there.)
- **Saves keep a custom character only while its mod is installed.** Saving and reloading keeps everything
  (level, EXP, HP/MP, gear, AP, bench place; checked in game for ids 12, 26, 40 and 63). But loading a save while
  the mod that defines the character is missing drops that character, and the next save loses it for good.
- **Open the rename screen through a `rename` choice row, never with a raw custom id.** The row sends `12 + id`.
  The screen reads a number under 12 as a canon character's first naming and 12 and up as "rename `n - 12`", so a
  raw custom id renames someone else (12-23 a canon character). Until renamed, the name comes from `name`/`names`.
- FF9 draws only the party **leader** walking in a field, so a custom member shows in the menu and battle.

---

### `[start_inventory]` / `[[equipment]]` — new-game starting bag & default gear

Set what the player **starts a New Game with** — the starting inventory and each character's default
equipment. Unlike `[startup]`/`[party]` (which are `.eb` field-load ops), these are emitted as **mod-global
CSV deltas** at build time (`StreamingAssets/Data/Items/InitialItems.csv` + `…/Data/Characters/DefaultEquipment.csv`),
engine-independent (stock Memoria). They're read **once at new-game init**, so they affect a true **New Game**
only (not a debug-warp / campaign mid-game entry) and compose with story_flags' seamless New-Game entry + `[startup]`/`[party]`.

```toml
[start_inventory]                              # the FULL starting bag (REPLACES the base bag entirely)
items = [["Potion", 20], ["Phoenix Down", 5], ["Tent", 3], ["Ether", 10]]

[[equipment]]                                  # a character's starting loadout (partial: only the chars you list)
character = "steiner"
weapon = "Excalibur"
head   = "Genji Helmet"
armor  = "Genji Armor"
# wrist / accessory omitted -> those slots start EMPTY
```

- These are **mod-global** (one per mod) — put them on the **ENTRY field's** `field.toml` only (the field New
  Game lands in; for a chain, the entry member). The build **warns** if they land on more than one field.
- **`[start_inventory]`** → `InitialItems.csv`, which the engine reads **highest-priority-wins** (not merged):
  it **replaces the base starting bag**, so list the complete inventory. A stacked mod folder that also defines
  `InitialItems.csv` would shadow it (the build warns). Items by name or id; counts clamp to 99; dup ids sum.
- **`[[equipment]]`** → `DefaultEquipment.csv`, which the engine **merges** low→high: a partial delta overrides
  only the characters you list (others keep the base game's). Each `[[equipment]]` is a character's COMPLETE
  loadout — slots `weapon` / `head` / `wrist` / `armor` / `accessory` (name or id; **an omitted slot starts
  empty** — the row replaces the whole default set, it's not a per-slot patch). Characters `zidane`..`beatrix`
  + `marcus2`/`beatrix2`/`blank2`. Per-character gear is applied when a character joins, so it composes with
  `[party]` (an added member arrives wearing its `[[equipment]]` gear).
- **In-game only:** verify a real New Game starts with the right bag/gear (the kit can't see the running game).

---

### `[[shop]]` — a custom shop (inventory + opener)

Define a shop the player can buy from. A shop has two parts — its **inventory** (the items it stocks) and an
**opener** (how the player opens it) — and both are engine-independent (stock Memoria, no DLL).

```toml
[[shop]]
id = 40                                        # the shop slot (>= 32; 0-31 are the base game's shops)
comment = "Hut Item Shop"                      # a label (optional; for the CSV + your own reference)
sells = ["Potion", "Hi-Potion", "Phoenix Down", "Tent", "Ether"]   # the stock (item names or ids)

# --- open it from a shopkeeper NPC (the authentic "talk to the merchant" UX) ---
[[npc]]
name = "Shopkeeper"
preset = "townsman"
pos = [-300, -400]
dialogue = "Welcome! Care to buy something?"   # an optional greeting shown before the shop opens
opens_shop = 40

# --- OR open it from a standalone press-region (walk up to a counter, no NPC) ---
[[shop]]
id = 41
sells = ["Ether", "Tent"]
zone = [[-400, -900], [400, -900], [400, -500], [-400, -500]]   # the press area
bubble = true                                  # the floating "!" prompt (default true)
```

- **Inventory** → a `StreamingAssets/Data/Items/ShopItems.csv` delta, written once at build time. The engine
  **merges** shops by id over the base file (which supplies shops 0-31), so the delta lists only your custom
  shops. Items by name or id; duplicates within a shop collapse; the order you list is the order shown.
- **Shop ids** are **`>= 32`** (0-31 are vanilla; a clash **overrides** that vanilla shop — allowed, but the
  build warns). An id is also the `Menu` sub-id, so it is **`<= 255`**. Ids must be unique across the mod
  (a duplicate is warned, last-wins — the engine's own merge rule). Shops may live on **any** field's
  `field.toml` (unlike the entry-only new-game state) — they all collect into one `ShopItems.csv`. Because the
  engine **merges** `ShopItems.csv` by id across stacked mod folders, two **mod folders** that both pick the same
  custom id collide silently (the higher-priority folder wins) — give each mod its own shop-id sub-band,
  the way field-id bands are split.
- **Opener** → `Menu(2, id)` (the same op family as the save point's `Menu(4, 0)`). Either:
  - **`[[npc]] opens_shop = N`** — talking to that NPC opens shop `N`. `N` may be a **vanilla** shop (0-31)
    too (e.g. open Dali's weapon shop). Its `dialogue`, if any, is the greeting shown first.
  - **`[[shop]] zone = [...]`** — a press-to-interact region opens the shop (place a cosmetic
    `[[npc]]`/`[[prop]]` merchant over it for the visual, like the save moogle). `bubble = false` hides the "!".
- A `[[shop]]` with **neither** an `opens_shop` reference nor a `zone` still writes its inventory CSV — useful if
  another field opens it — but nothing in-game opens it on its own.
- **Scope:** the inventory CSV ships for **any** build (single field, campaign, or verbatim fork). The synthesized
  **opener** (NPC/region) is injected on the **synthesize** path (like `[[savepoint]]`/`[[event]]`); a `--verbatim`
  fork carries the donor's own logic, so wire the opener with the kit's blocks on a synthesized field.
- **In-game only:** verify the shop opens and stocks the right items (the kit can't see the running game).

---

### `[[synthesis]]` — a custom synthesis shop (recipes + opener)

A **synthesis shop** combines ingredient items + gil into a new item (the Black-Mage-Village / Treno synthesist).
Like `[[shop]]`, it's two parts — **recipes** (the data) and an **opener** — and both are stock-Memoria, no DLL.

```toml
[[synthesis]]
shop = 42                                      # the synth-shop id (NOT a [[shop]] buy id; 32..255)
recipes = [
  { result = "Butterfly Sword", ingredients = ["Dagger", "Mage Masher"], price = 300 },
  { result = "The Ogre",        ingredients = ["Mage Masher", "Mage Masher"], price = 700 },  # need 2 Mage Mashers
]
# open it from an NPC (opens_shop = the synth id) OR a standalone press-region:
zone = [[-400, -900], [400, -900], [400, -500], [-400, -500]]
```

- **Recipes** → a `StreamingAssets/Data/Items/Synthesis.csv` delta. Each recipe = `result` (the item produced) +
  `ingredients` (the items consumed — **duplicates matter**: `["Mage Masher", "Mage Masher"]` needs two) + `price`
  (gil). The kit **mints** each recipe an id **above the base max** and the engine **merges** by id, so your delta
  only **adds** recipes (never clobbers a vanilla one). A shop's recipes are every row whose synth-shop id matches,
  so several `[[synthesis]]` blocks on the same `shop` combine.
- **The synth-shop id** is what makes a shop a *synthesis* shop: the engine opens id `N` as Synthesis **iff `N` is
  not in `ShopItems.csv`** (`ff9buy.FF9Buy_GetType`). So the `shop` id must be **`>= 32`** (0-31 are base buy
  shops), **`<= 255`** (the `Menu` sub-id), and must **not** also be a `[[shop]]` id — a shop id present in
  `ShopItems.csv` opens as a **buy** shop and your recipes won't show (the build **errors** on the collision
  within a field, and **warns** when the two live on different fields). You *may* target a vanilla synth id
  (32-39) to **add** a recipe to an existing synthesist.
- **Opener** → the **same** `Menu(2, id)` as a buy shop (the engine decides buy-vs-synthesis from the id alone):
  - **`[[npc]] opens_shop = 42`** — talk to the synthesist (works unchanged; `42` opens the synthesis shop because
    it isn't a buy shop).
  - **`[[synthesis]] zone = [...]`** — a standalone press-region (place a cosmetic merchant over it). `bubble = false`
    hides the "!".
- **Scope:** the recipe CSV ships for **any** build (incl. verbatim); the synthesized opener is injected on the
  **synthesize** path only (a `--verbatim` fork carries the donor's own logic).
- **★ RELAUNCH to apply:** `Synthesis.csv` loads once at startup (`ff9mix`) — ~ → Reload won't pick it up.
- **Needs a reachable FF9 install at build time** (it reads the base `Synthesis.csv` header + recipe ids; the repo
  commits no game data).

---

### `[[synthesis_edit]]` — retune or remove a VANILLA synthesis recipe

The engine merges `Synthesis.csv` by id **whole-row**, so a base recipe (ids 0-63 vanilla) can be **overridden**:
the kit re-emits the base row with only the cells you change. `[[synthesis]]` *adds* recipes; `[[synthesis_edit]]`
*changes* the 64 the game ships.

```toml
[[synthesis_edit]]
recipe = "Butterfly Sword"        # the base recipe: its RESULT item's name, or the recipe's integer Id (0-63)
price = 500                       # any of these four, each optional (at least one):
ingredients = ["Dagger", "Dagger"]   # FULL replacement — duplicates matter (need 2 Daggers)
result = "Mythril Sword"          # change what it produces
shops = [37, 38]                  # FULL replacement of which synthesists list it (32..255)

[[synthesis_edit]]
recipe = "Pumice"                 # too strong for your campaign?
remove = true                     # unlist it from EVERY synthesist (exclusive with the other keys)
```

- **Selector:** a **string** = the recipe's *result item* name (unambiguous in vanilla — each of the 64 recipes
  produces a distinct item); an **integer** = the recipe's own `Id` column. Lint checks the selector against your
  install's base file when reachable (unknown / ambiguous selectors are flagged).
- **`remove` mechanism:** the override row ships an **empty `Shops` cell** — `CsvParser.Int32Array("")` parses to
  an empty list and `ShopUI.InitializeMixList` only shows rows whose `Shops` contains the open shop's id, so no
  synthesist offers it (the row itself stays defined — harmless to every other engine reader).
- **`shops` values** must be synth ids (`32..255`): `0-31` are base buy shops and never open as Synthesis, and a
  value that is also a `[[shop]]` id would open as a *buy* shop there (both linted). You may point a vanilla
  recipe at your own custom synthesist — e.g. `shops = [40]` moves Save the Queen to *your* shop only.
- **Edits coalesce:** the same recipe edited in several blocks/fields merges (later blocks win per key — warned).
- Same footing as `[[synthesis]]`: mod-global CSV, **RELAUNCH to apply**, needs a reachable install at build time.

---

## `[[weapon]]` / `[[armor]]` / `[[item]]` / `[[equip_bonus]]` — tune EXISTING item stats (optional, repeatable)

**Rebalance gear** — change a weapon's power, an armor's defence, an item's price, or an item's **equip stat bonus**.
A pure data patch (**no DLL**). Don't confuse these with the `[[equipment]]` *loadout* slots above: those say *who
wears what at New Game*; these change *what the gear DOES*.

```toml
[[weapon]]
name = "Mage Masher"        # the item (a name or 0-254 id); must be a weapon
power = 30                  # 0-255  (Weapons.csv Power)
elements = ["Fire"]         # any of Fire/Ice/Thunder/Earth/Water/Wind/Holy/Dark (or a 0-255 bitmask)
category = ["short-range", "throw"]   # weapon class: short-range/long-range/throw/offset (throw = Amarant-throwable)
status_index = 9            # the StatusSets.csv row it inflicts on hit (an existing status-set id)
rate = 30                   # 0-100 percent chance to inflict that status (physical hit itself is always 100)

[[armor]]
name = "Bronze Armor"       # must be an armor
p_def = 20                  # P.Def      ┐
p_eva = 10                  # P.Eva      │ 0-255 each (Armors.csv); set only the ones you want
m_def = 5                   # M.Def      │
m_eva = 0                   # M.Eva      ┘

[[item]]
name = "Excalibur"          # any item (weapon/armor/consumable)
price = 5000                # buy price  (0-9,999,999)
sell = 2500                 # sell price (optional; otherwise unchanged)
equippable_by = ["Steiner", "Beatrix"]   # REWRITE who can equip it (exactly these; everyone else cleared)
teaches = ["Soul Blade", "Auto-Reflect"] # REWRITE the abilities it teaches (names, or AA:X / SA:X tokens)

[[equip_bonus]]
name = "Bone Wrist"         # any EQUIPPABLE item (weapon/wrist/head/body/accessory/gem)
speed = 0                   # the 4 growth-stat bonuses (dex/str/mgc/wpr) ─┐ 0-255 each (Stats.csv);
strength = 3                #   Speed=Dexterity, Spirit=Will                │ the input the level-up
magic = 0                   #                                               │ stat-growth accumulator
spirit = 0                  #                                              ─┘ reads (~32 levels = +1)
attack_element = ["Fire"]   # STRENGTHEN your Fire attacks/magic (dmg boost) ─┐
weak_element = ["Ice"]      # take extra damage from element(s)             │ element name list or a
absorb_element = []         # absorb (heal from) element(s)                 │ 0-255 bitmask; set only
half_element = []           # take half damage from element(s)             │ the ones you want
guard_element = []          # nullify (immune to) element(s)               ─┘

[[item_effect]]
name = "Potion"             # any item with a use-effect (a consumable -- or a Tent / gem that has one)
power = 300                 # the heal/damage magnitude (0-9999)
rate = 100                  # status chance (0-100), where the effect rolls one
element = []                # the effect's element (name list or a 0-255 bitmask)
status = ["Poison"]         # the BattleStatus mask it concerns -- INFLICT or CURE follows the item's behaviour
for_dead = false            # usable on a KO'd target (Phoenix-Down style)
```

- **How it works:** each block emits a **partial CSV delta** into the mod (`Data/Items/{Weapons,Armors,Items,Stats,ItemEffects}.csv`).
  The engine **merges** these by id, **whole-row-wins** — so the kit reads the base row from **your install**, changes
  the one field, and writes the complete row back. **Needs a reachable FF9 install at build time** (it reads the base
  columns); without one the patch is skipped with a warning.
- **Mod-global:** any field may tune any item — the deltas are collected across every built field, not tied to where
  the block sits. The same item tuned in two blocks **merges** (later overrides per field; a warning is emitted).
- **`[[equip_bonus]]` and the shared `Empty` row:** an item's bonus lives in `Stats.csv`, keyed by its `BonusId` —
  but **~100 items share the all-zero `Empty` row 0**, so editing that row would buff every other no-bonus item. The
  kit detects this: an item with a **dedicated** bonus row (used by it alone) is edited **in place**; otherwise it
  **mints a fresh `Stats.csv` row and repoints the item's `BonusId`** (in the same `Items.csv` delta as any `[[item]]`
  price edit), isolating the change to that one item. The bonus shows immediately in the status menu on equip
  (`elem = base + bonus`) and drives permanent level-up growth.
  **★ Stacked folders:** the `Items.csv` repoint is per-id whole-row-merged across `FolderNames`, so a *higher*-priority
  stacked mod folder that ships its own row for the same item shadows the repoint — the bonus then silently doesn't
  apply (the minted `Stats.csv` row is orphaned). Deploy equip-bonus edits to your **highest-priority** folder (the
  same rule as the new-game bag / custom shop ids).
- **Weapon `category` / `status_index` / `rate`:** `category` is the weapon class (`short-range`/`long-range`/`throw`/
  `offset`, by name or a 0-255 bitmask) — adding `throw` makes a weapon eligible for Amarant's **Throw**. `status_index`
  is the **`StatusSets.csv` row** the weapon's status effect points at (an *existing* status-set id — it indexes the
  shared battle status-set table, validated against your install). **★ How it triggers:** in Memoria the live consumer
  is **Soul Blade** (Zidane's Skill, restricted to his thief-swords — Butterfly Sword, The Ogre, Exploda, Rune Tooth,
  Angel Bless, Sargatanas, Masamune, The Tower, Ultima Weapon), which applies the weapon's status directly; the
  **normal-attack "Add Status" path is dummied** (`BattleCalculator.TryAddWeaponStatus` has no callers), so a *plain
  Attack does not roll a weapon's status* in the stock build. `rate` (**0-100**) is the infliction chance where a
  formula rolls it — Soul Blade ignores `rate` and inflicts directly, so today `rate` mainly feeds custom NCalc battle
  formulas (`WeaponRate`). An out-of-range `status_index` is a **lint error** (it would be a KeyNotFound battle crash).
- **Item `equippable_by`:** a list of party-character names (`Zidane`/`Vivi`/`Garnet`/`Steiner`/`Freya`/`Quina`/`Eiko`/
  `Amarant`/… incl. `Beatrix`) that **REWRITES** the item's 12 equip-by-character bits — *exactly* the listed
  characters can equip it, everyone else is cleared (it's a replace, not an add). An unknown name is a lint error.
- **Item `teaches`:** a list of abilities the gear teaches. Each entry is an ability **name** (`"Soul Blade"`,
  `"Auto-Reflect"`) or an explicit **`AA:`** (active) / **`SA:`** (support) token — e.g. `["AA:104", "SA:0"]`. It
  **REWRITES** the item's `AbilityIds` cell (a replace, not an add); `teaches = []` clears it. Names resolve against
  your install's ability pools (run `ff9mapkit items --abilities` to list them); an unknown name or malformed token
  is a lint error. (The AP *cost* to master each ability lives on the character pools — the battle/character lane.)
  - **★ Per-character gate (engine):** a taught ability only takes effect for a character whose **own learnable
    pool already contains it** — the engine matches each `AbilityIds` entry against the wearer's pool. An active
    ability surfaces in that character's command list; a support ability activates only if its passive is in their
    pool. Teaching an ability *outside* the wearer's pool writes the cell faithfully but is **silently inert**
    in-game (so pick an ability the equipping character can already learn). The kit can't lint this — an item has
    no single wearer.
  - A few display names are ambiguous (currently only **"Auto-Life"**, which is both `AA:100` and `SA:4` and
    resolves to the support form); use the explicit `AA:`/`SA:` token to pick a specific one.
- **`[[item_effect]]` — a usable item's use-effect:** tune what a **consumable** does (`ItemEffects.csv`): `power`
  (heal/damage, 0-9999), `rate` (status chance, 0-100), `element`, `status` (a `BattleStatus` mask by name —
  `["Poison", "Silence"]`), `for_dead` (usable on a KO'd target). The item is located by its `EffectId`, which is
  **1:1** with a usable item (no shared `Empty` row — edited in place). The effect's **behaviour** (`ScriptId`, the
  VFX, the target type) is left untouched, so `status` sets *which* statuses the effect concerns — whether it
  **inflicts or cures** them follows that existing behaviour. Any item with a use-effect is fair game (consumables,
  Tents, effect-bearing gems); a plain weapon/armor (no `EffectId`) is a lint error.
- **Values are clamped** to their range (stats 0-255, price 0-9,999,999, rate 0-100, effect power 0-9999). An unknown
  item name, the wrong type (`[[weapon]]` on a non-weapon, `[[equip_bonus]]` on a non-equippable, `[[item_effect]]` on
  a non-usable), a bad element/category/character/ability/status name, or an out-of-range `status_index` is a **lint
  error** (`ff9mapkit lint`).
- **★ RELAUNCH to apply:** item CSVs load once at game **startup** — ~ → Reload field will NOT pick up a stat
  change. Deploy, then relaunch.
- **Item NAME / DESCRIPTION text** is its own block — see [`[[item_text]]`](#item_text--an-items-menu-name--description-text-optional-repeatable) below (a text channel,
  not a CSV: e.g. a retuned Potion's `[[item_effect]] power` changes how much it heals, while `[[item_text]]`
  changes the menu text that *says* so).
- **Deferred (a later follow-up):** minting **net-new** item ids (>254, needs a DLL).

---

<a id="item_text"></a>

## `[[item_text]]` — an item's menu NAME + description text (optional, repeatable)

Rename an item or rewrite its description. This is the text companion to the `[[item_effect]]`/`[[weapon]]`/…
stat tuners: those change what an item *does*, this changes what its menu name and help/battle text *say*.

```toml
[[item_text]]
name = "Potion"                       # the item to retext (a name or id; the RegularItem space, 0-254)
display_name = "Mega Potion"          # optional — the menu name
description  = "Restores 15 HP."      # optional — the help + battle description (see the caveat below)
# at least one of display_name / description is required.
```

- **Channel:** a drop-in **`TextPatch.txt`** at the mod-folder root (the same per-folder patch-file mechanism as
  `DictionaryPatch.txt` / `BattlePatch.txt`), a `>DATABASE` find/replace gated by NCalc on the item id. The kit
  writes **only your strings + the resolved id** — it reads nothing from the game bundles (fully provenance-clean).
- **★ One description, not two:** the engine flags the menu-**help** desc and the in-battle desc **identically**
  (`IsHelpEntry`), so `description` sets **both** — they cannot be targeted separately through this channel.
- **Multi-line** descriptions are fine — a real newline in your string is carried as `\n` and rendered on multiple
  lines. (A *literal* backslash-`n` in your text is a **lint error**: the engine reserves `\n` for a line break and
  can't show it literally — use a real line break.)
- **Scope:** normal items only (the `RegularItem` space, ids 0-254; `NoItem`/255 is rejected). **Key items** (a
  separate `KeyItem` text database) and net-new item ids are not covered yet.
- **Mod-global + repeatable:** any field may carry `[[item_text]]` blocks; they aggregate into one `TextPatch.txt`.
  An unknown item name, or a block that sets neither field, is a **lint error** (`ff9mapkit lint`).
- **★ RELAUNCH to apply:** `TextPatch.txt` is read once at engine startup (~ → Reload field will NOT pick it up).

---

## `[[folklore]]` — a codex entry the player collects (optional, repeatable)

Adds a page of lore the player discovers: a new **key item** with a name, a help line and a longer lore
text. The entry exists once the block is in any field of the mod; the player gets it when an `[[event]]`
with `give_folklore` fires.

```toml
[[folklore]]
id = 80                       # 80-254, unique across the whole mod (0-79 are the game's own key items)
category = "bestiary"         # "bestiary", "places" or "lore" (the default)
name = "Mist Wraith"          # the Key Items row (required)
help = "A restless shape glimpsed where the Mist pools thickest."
lore = "A pale figure drifts at the edge of lantern-light, never nearer, never further."
display = "GEO_MON_B3_009"    # optional: a model shown beside the entry (a creature name or a GEO model)

[[event]]                     # where the player learns it
zone = [[-950,-650],[-550,-650],[-550,-1050],[-950,-1050]]
give_folklore = "Mist Wraith" # the entry's name or id
message = "A chill hangs here... (Folklore added to Key Items.)"
```

| Key | Meaning |
|---|---|
| `id` | The key-item id, 80–254, one per entry. Lint refuses a repeat in one field; across fields the later one wins, with a build warning. |
| `name` | The row's name in Key Items. Required: without it the row is blank. |
| `help` | The one-line help shown under the list. Optional. |
| `lore` | The long text in the item's popup. That panel holds about six lines (some 190 characters) and does not scroll; lint flags a longer one. Optional. |
| `category` | `bestiary`, `places` or `lore`: the page the entry sits on in the Folklore screen. Default `lore`. |
| `display` | A model shown with the entry on the Folklore screen: a creature or archetype name (`"moogle"`), a GEO model name, or its number. Lint checks it exists. |
| `idle` | Which of the `display` model's own animations plays (a full clip name or its number suffix, `"003"`). Only with `display`. |

`give_folklore` on an `[[event]]` grants the entry silently: no window, no sound. Pair it with a
`message` so the player knows. Owning it is saved with the game's key items, so it needs no story flag.
The text is the same in every language.

**Where it shows.** On any Memoria, the entries appear in **Key Items**, with their help line and lore.
The Dream World IX engine also has a dedicated **Folklore** screen on the main menu, with the three
category pages and the `display` models. It is off by default: set `Enabled = 1` under `[Folklore]` in
the game's `Memoria.ini` (relaunch). The Journal (`[Journal] Enabled = 1`) takes the same menu row, so
the Folklore screen shows only while the Journal is off.

## `[[ferry]]` (optional, repeatable)

**Boat travel booked through a PERSON** — stock FF9's own idiom (the Blue Narciss captain's
"Where to?"). Talk to an NPC, pick a port, sail to the **overworld** at that port's landing.

Use this instead of one walk-on `[[gateway]]` per destination whenever the art does not *paint* a
distinct, readable door for each one. Four unmarked trigger zones in one corridor are mutually
adjacent and unreadable — a menu is self-describing and cannot be entered by accident. (Learned the
hard way: the Lantern Hall shipped four invisible east-wall berths and the playtester could not tell
what to do, only that they "randomly triggered 1 of 2 warps".)

```toml
[[npc]]
name = "Purser"
pos = [130, -1650]
model = 220                          # no dialogue: the ferry menu is what talking to the Purser does

[[ferry]]
npc = "Purser"                       # must name an [[npc]] (or use zone = [...] for a booth)
prompt = "Where shall we sail?"      # the line above the rows
decline = "Not yet."                 # REQUIRED -- the stay-ashore row
decline_reply = "The ferry keeps her berth."   # optional line after declining

[[ferry.destination]]
name = "Ashvale"                     # the menu row
arrive = [60.0, -1168.0]             # where you land on the overworld
arrive_face = 192                    # 0=south 64=west 128=north 192=east
reply = "The Lantern Quay it is!"    # optional line before the fade
```

| key | meaning |
|---|---|
| `npc` / `zone` | the trigger — exactly one, same semantics as [`[[choice]]`](#choice-optional-repeatable). |
| `prompt` | the "Where to?" line above the rows. **Required.** |
| `decline` | the stay-ashore row's text. **Required** — it is appended LAST because the engine's CANCEL (B) returns the last row, so without it a cancelled menu would sail you to the final destination. |
| `decline_reply` | optional line shown after declining. |
| `instant` | default `true` — the menu pops fully drawn instead of typing on (a travel menu wants to snap). |
| `destination[].name` | the menu row. |
| `destination[].arrive` | `[x, z]` — the overworld landing. Keep it **≥ 8 u** from the quay's own entrance tile or stepping out re-fires the entrance you just used (THE ARRIVAL-CLEARANCE LAW). |
| `destination[].arrive_face` | raw facing byte 0–255 at the landing. |
| `destination[].reply` | optional line before the fade. |
| `save` | *(optional)* text for a **save row** — opens the real save menu (latched `Menu(4,0)`), so one NPC can be ferry *and* save point instead of standing beside a twin save-moogle prop. Inserted before the decline row. |
| `save_reply` | optional line after saving. |
| `destination[].depart_code` | *(optional)* int 1–255 — makes this a **departure arm**: the arm writes the code into the pending-departure byte and lands at the ferry's `stage_arrive` instead of its own `arrive`; a world-side departure director (see the scene-ladder study) consumes the code, plays the sail-away scene, and completes the story to the real `arrive` point. Codes must be distinct per ferry. |
| `stage_arrive` / `stage_face` | `[x, z]` (+ facing byte) — the home-quay landing where departure arms stage their scene. **Required when any destination carries `depart_code`.** |
| `depart_byte` | *(optional)* the `gEventGlobal` byte index the codes are written to; defaults to `flags.FERRY_DEPART_BYTE` (the kit-world-flags band). The world-side director must read the same byte. |

> **How it compiles.** A `[[ferry]]` desugars into an ordinary `[[choice]]` whose destination rows
> carry a worldmap-exit action, so it inherits the whole choice pipeline — the one-text-entry
> prompt+rows assembly (and with it the window-geometry law), CANCEL-picks-last, the runtime
> availability mask, flag gating. Each destination arm emits the **same body a walk-out worldmap
> gateway does** (`worldexit.worldmap_exit_body`): usercontrol guard → fade → *both* position blocks →
> `POSITION_PRESET_KEY` 35 → computed `WorldMap`. So a ferry row and a door behave identically once
> taken. The decline arm emits no transition at all.
>
> ⚠ **Do not also give the NPC a `dialogue` line** — the ferry prompt *replaces* the talk window, so that
> line would be allocated a txid and never shown. Lint rejects it.
>
> ⚠ **Why the arm is emitted with `gate=False`** (`worldexit.worldmap_exit_body`): a walk-on exit region
> opens with `ifnot (IsMovementEnabled) { return }`, but a talk handler has *already* disabled movement,
> so that prologue would return early, skip the exit, and leave the player frozen with no window — a
> softlock. It shipped that way once; there is a regression test.
>
> The underlying capability is also available directly as `[[choice]]` `options[].worldmap =
> { arrive = [x, z], face = N }` for hand-built menus; `[[ferry]]` is the productized surface and the
> one that gets linted (≥1 destination, a decline arm, and arrive/face validated like a gateway's).

## `[[mechanism]]` (optional, repeatable) — levers, lamps and bells that change the room

A switch that changes the room **visibly** (tile layers shown or hidden, a painted door played open; on a `--native`
fork, the donor's own tile animation) and **physically** (walkmesh triangles opened or closed), sets a save flag, and **keeps its end state on
every later entry**. This is how FF9's own doors and switches work (the Ice Cavern's melting wall, the Gizamaluke bell
doors, Fossil Roo's track switches).

| key | meaning |
|---|---|
| `name` | required: the name a `[[choice]]` option's, or a scene step's, `mechanism = "…"` uses |
| `flag` | required: a `[[flag]]` name or an index — the **save** bit that holds the state (set = ON) |
| `mode` | `"once"` (default: pulled once, it stays) or `"toggle"` (each pull flips it; an animation plays backwards to go back) |
| `zone` | optional: 4 `[x, z]` corners — the mechanism's own press region (walk up, press Confirm). Without one, only a `[[choice]]` option or a [scene's step](#cutscene--cutscene-optional) pulls it. A `once` mechanism's zone **retires** with its flag: the zone ends the moment it is pulled (its "!" goes with it), and later visits create no zone at all (stock's rule for a solved puzzle) |
| `bubble` | optional (needs a `zone`): the kit's "!" bubble in the zone. Without it the engine may still show its own "!" over the zone (as over any press region) |
| `show` | overlays visible only when ON: `[[layers]]` images (`"bridge.png"`, by file name or the path as written) or overlay indices. On a `--native` or BG-borrow field, indices only (the donor's overlays are not `[[layers]]`) |
| `hide` | overlays visible only when OFF |
| `anim` | pictures played once on the pull. In a room with its own art, `{ name = "gate", speed = 128, settle = "hidden" }`: `name` is a `[[tile_animation]]` row, and `range` may be left out (all its pictures, in order). On a `--native` fork, the donor's: `{ index, range = [first, last], speed = 256, settle = "last" }`. `range` may run either way (`[4, 0]` plays backwards); every frame must exist in that animation. `speed` is 16–256 (256 = one frame a tick; stock plays at 80–256): a faster rate can skip the frame the animation must stop on, and a slower one can stall outright under the speed booster, either way it never stops. One animation belongs to one mechanism, and the animation draws its own frames: a `show` / `hide` overlay may not be one of them (use `settle`). `settle` is the ON resting state: `"last"`, `"hidden"` (every frame hidden — for a last frame that is the open doorway, as in 704) or a frame number |
| `open` | walkmesh triangles walkable only when ON: `{ floor = …, zone = [[x, z], …] }` (picked by centre, exactly as `[[surface]]` picks) or `{ tris = [ids] }` |
| `close` | walkmesh triangles walkable only when OFF (same pickers) |
| `sfx` | optional sound id played on the pull (`ff9mapkit sfx-list`) |

A row needs at least one of `show` / `hide` / `anim` / `open` / `close`. Other keys are refused: a mechanism has no
`requires_flag` of its own; to gate a lever, gate the `[[choice]]` option that pulls it. An option that pulls a
mechanism must not also write that mechanism's flag (`set_flag` / `set_flags`): the write would land first, and the pull
would see the lever already pulled (a clear makes every pick pull it from OFF). For the same reason a walk-trigger
`[[choice]]` that pulls one needs its own `flag`, not the mechanism's. An overlay is in `show` or `hide`, never both.

**Every entry replays the end state.** The engine rebuilds the scene and the walkmesh on every field load, the return
from a battle included; only the save flag survives. So the build puts the replay at the top of Main_Init (after
`[startup]`'s presets, so a preset state shows) and, on a field that can start a battle, in the after-battle handler
after a two-tick wait, as stock does. The replay sets the state directly against how the scene LOADS: it hides what
the state hides, shows what the state shows if the scene loads it hidden (a donor `.bgs` ships most animation frames
hidden), puts each animation on its resting frame, and closes what the state closes (or opens a triangle the walkmesh
ships closed, where the state wants it walkable). The animation is never played again.

**The pull** (in the locked press handler, or a `[[choice]]` / `[ate]` option) plays the sound, closes what closes,
plays the animation and waits for it, puts it on its `settle` frame, swaps the tiles, opens what opens, then sets the
flag (a toggle going OFF clears it). Each play first restores the donor's own hold on both of its end frames, so a play
cut short (the speed booster, an animation on another camera) never leaves a stop marker behind for the next one. An option with `mechanism` pulls after its own flag and item writes and before
any warp.

**Every index is checked at build.** No engine op checks its index, and a bad overlay, animation, frame or triangle
throws in-game. An overlay index must be below the layer count (novel and `--editable` fields), the `.bgs` header's
count (`--native`), or `[field] borrow_scene_counts = [overlays, anims]` (BG-borrow, where it is required). Triangle
ids are checked against the built walkmesh; an animation's index, every frame of its `range` and a frame `settle`
against the `.bgs`, and a named one against its `images`. `walkmesh verify` and `lint` report a refused index as an error too. Pick triangles with `floor` /
`zone` where you can: ids change when the walkmesh is rebuilt. Not supported on a verbatim fork yet (the donor's
script ships whole).

```toml
[[flag]]
name = "bridge_lowered"
index = 8800

[[mechanism]]                     # the lever by the chasm
name = "bridge"
flag = "bridge_lowered"
zone = [[-900, -600], [-700, -600], [-700, -800], [-900, -800]]
bubble = true
show = ["bridge.png"]             # the lowered-bridge layer
hide = ["gap.png"]                # the chasm layer
open = { floor = "bridge" }       # the bridge's own walkmesh floor

[[choice]]                        # or pull it from a menu: a keeper who lowers it
npc = "Keeper"
prompt = "Lower the bridge?"
options = [{ text = "Lower it", mechanism = "bridge" }, { text = "Not now" }]
```

**A painted door.** FF9's doors are mostly five opaque pictures of the doorway at its own depth, played once at 256 (a sixth
of a second) or 128 (a third). Paint the shut door and the ones on the way as a `[[tile_animation]]`, and let the open door
be what the room already has: ordinary `[[layers]]` a player can walk between.

```toml
[[tile_animation]]
name = "gate"
images = ["art/gate_0.png", "art/gate_1.png", "art/gate_2.png", "art/gate_3.png"]   # shut, then three on the way
position = [183, 100]
size = [76, 88]
z = 2022                          # behind the door posts, in front of the plate

[[mechanism]]
name = "gate"
flag = "gate_open"
zone = [[80, -240], [420, -240], [420, 100], [80, 100]]
anim = [{ name = "gate", speed = 128, settle = "hidden" }]
show = ["leaf_west.png", "leaf_east.png"]                       # the open leaves, hidden while it is shut
open = { zone = [[80, 112], [420, 112], [420, 600], [80, 600]] }   # the floor through the gate
```

While it is shut nobody can be behind it, so one layer is enough for the moving pictures however deep the door swings. A
`toggle` going back takes the open door away first and then plays the pictures in reverse.

The first example assumes the rest of the room: an `[[npc]]` named `Keeper`, an `obj` walkmesh with a floor named
`bridge` (`o bridge`), and `bridge.png` and `gap.png` as `[[layers]]`.

The build warns when the player's spawn, an arrival or an NPC stands on a triangle a mechanism closes in either state
(he can walk off it, never back on), when a mechanism's own zone lies on triangles closed while it can be pulled, when
a picker picks nothing, when the flag is a stock save bit (below 8712: right only with its stock meaning, such as a
`--native` fork's own door flag, given as an index), and on a multi-camera field. There the engine keeps a walkmesh copy
per camera, and a triangle op reaches only the current camera's copy. Walking stays right because it reads the shared
table, but an NPC's `PathTo` and click-to-move on another camera may not see the change. On a `--native` fork it also
warns when a `hide` overlay loads hidden in the donor (the OFF state would show it, which the donor never does), and
when a toggle's animation shows more than its first frame at load (its way back ends on one frame). It warns when an
`open` / `close` triangle is a door strip closed to the player (`EnablePathTriangle` cannot lift a strip), and when a
stranded spawn, arrival or NPC sits over a closed floor stacked above an open one, it says the point is ambiguous.
`lint` notes a mechanism nothing pulls and nothing sets (it never changes), two
mechanisms sharing one flag (pulling either replays both), and another writer of a mechanism's flag (an `[[event]]`,
a `[[choice]]` option's `set_flag`, a `[[chest]]`, a cutscene step): the room then changes only on the next entry, so
pull the mechanism from the option instead. A flag in a reserved band is a flag-band error, as for any writer.

## `[[choice]]` (optional, repeatable)

A **dialogue choice** — pick from a menu and **branch** on the answer. This is the interaction /
puzzle primitive: a merchant, a "Yes/No" lever, a quest-giver. A choice is triggered **either** by
talking to an NPC (`npc = "<name>"`) **or** by walking into a zone (`zone = [...]`, a lever / sign) —
set exactly one.

```toml
# (A) talk to an NPC:
[[npc]]
name = "Merchant"
preset = "vivi"
pos = [-300, -400]

[[choice]]
npc = "Merchant"                       # the NPC you talk to (must match an [[npc]] name)
prompt = "Buy a Potion for 100 gil?"   # the question
[[choice.options]]
text = "Yes, please."                  # the menu row the player selects
reply = "Here you go!"                 # (optional) a line shown after picking it
give_item = ["Potion", 1]              # (optional) [item, count] — id or name
gil = -100                             # (optional) charge 100 gil
set_flag = [8721, 1]                   # (optional) raise a story flag (safe band: 8712+)
[[choice.options]]
text = "No, thanks."                   # put the "decline" option LAST (cancel/B picks the last row)
reply = "Come again!"

# (B) a zone (a lever): stand on it and PRESS the action button (default trigger = "action"):
[[choice]]
zone = [[300,-400],[700,-400],[700,-800],[300,-800]]   # 4 convex (x,z) corners
prompt = "Pull the lever?"
[[choice.options]]
text = "Pull it."
reply = "*kachunk*"
set_flag = [8720, 1]
[[choice.options]]
text = "Leave it."                     # non-destructive: press again to retry (re-usable)
```

| key | meaning |
|---|---|
| `npc` | the `[[npc]]` name to talk to (talk-triggered). **Exactly one of `npc` / `zone`.** |
| `zone` | 4 convex `(x,z)` corners — a zone trigger (lever/sign). **Exactly one of `npc` / `zone`.** |
| `trigger` | *(zone only)* `"action"` (default) = stand on the zone and **press** to open it — re-usable, "decline" is non-destructive (like an FF9 lever/sign). `"walk"` = auto-pops the moment you tread the zone. |
| `once` | *(zone + `trigger="walk"` only)* `true` (default) = once ever (persistent flag); `false` = once per field visit. A `walk` menu must be flag-gated to avoid re-popping every frame, so a `walk` decline still consumes that arming — prefer `action` for a re-usable lever. |
| `flag` | *(zone + `walk` only)* explicit gate-flag index (default auto from `14744`, GLOB). The Workspace writes one in when a choice becomes a walk trigger, for the reason given under `[[event]]`. |
| `prompt` | the question text (added to the field's `.mes`, above the option rows). |
| `speaker` / `tail` | optional — same as `[[npc]]` (the faithful name-line + quotes form + window pointer). |
| `instant` | *(optional, bool, default `true`)* FF9's `[IMME]` tag: the menu **pops fully drawn** with no character-by-character type-on. This is what the game does: every stock choice window carries the tag. `false` types the prompt and rows on at the player's text speed instead. |
| `options` | a list (`[[choice.options]]`) of **≥ 2** rows the player picks from. |
| `default` | *(optional)* option index highlighted when the menu opens (0 = top row; default 0). |
| `cancel` | *(optional)* option index B/Cancel picks (`-1` or omit = last row, the FF9 default). |
| `options[].text` | the menu row shown for that option (kept short — it's one line). |
| `options[].disabled` | *(optional)* `true` = the row is always **removed** from the menu (no widget). |
| `options[].requires_flag` | *(optional)* hide this row **until** story flag N is set (flag-gated). |
| `options[].requires_flag_clear` | *(optional)* hide this row **once** story flag N is set. |
| `options[].reply` | optional line shown after the player picks it. |
| `options[].give_item` / `remove_item` / `gil` / `set_flag` | optional actions, same as `[[event]]` — `give_item`/`remove_item = ["Potion", 1]` (id or name; a trade row gives one item and takes another), `gil` negative charges, `set_flag` raises a story flag. |
| `options[].set_flags` | *(optional)* several story bits at once, set or cleared: `[{ flag = <index\|name>, value = 0\|1 }, …]` (a bed that ends the night sets the morning's flag and clears the night's). `set_flag` takes one. |
| `options[].mechanism` | *(optional)* a `[[mechanism]]` **name** — picking this row pulls that lever (after the row's flag and item writes, before any warp). |
| `options[].rename` | *(optional)* a character — a canon name (`"vivi"`, `"dagger"`…) or an id, custom `12`–`63` included — whose **rename screen** this row opens, starting from the current name, then returns here. Stock's own renamer sequence (Daguerreo's `Wait(5); Menu(1, 12 + id); Wait(10)`); a custom character's screen shows its `[[playable]]` `profile` and `rename_art`. |
| `options[].warp` | *(optional)* a **field id** (a positive int) this row **warps to**. In a story that a hub starts, also `"hub"` or `"end"`: [the way home](#the-way-home-to--hub-to--end). |
| `options[].set_scenario` | *(optional)* a ScenarioCounter value (`0`–`32767`) set alongside the `warp` (seed the destination's story beat as you enter it). |
| `options[].set_words` | *(optional)* 16-bit words of the save to write: `[{ byte = <0–2046>, value = <0–65535> }, …]`. |
| `options[].party_add` / `party_remove` | *(optional)* who joins and who leaves the party: a list of names or ids, as in `[party]`. |
| `options[].journey` | *(optional)* the `id` of a `[[journey]]`: this row stands for that story of the hub. See [`[journey_menu]`](#journey_menu-optional-repeatable--the-menu-of-a-hub). |
| `options[].original_game` | *(optional)* `true`: this row [starts the original game](JOURNEYS.md#the-original-game) from its beginning, after asking the player. |
| `options[].input` | *(optional)* a `[[numeric_input]]` **name** — picking this row opens that number stepper (modal; blocks until Confirm/Cancel). It runs FIRST, so the row's `reply` can echo the entered number with `[NUMB=0]`. |
| `options[].recall` | *(optional)* a `[[numeric_input]]` **name** — re-loads `[NUMB=0]` from that input's **saved result** before this row's `reply`. Required on any row that renders the number at a *later* time than the input itself: slot 0 is transient display state shared by every stepper's echo, so without `recall` a readback row shows whatever number was displayed last (possibly another stepper's). |
| `options[].values` | *(optional)* a list of up to 8 `"expr:<RPN tokens>"` sources (e.g. `values = ["expr:const(1)"]`); value *i* is published to `gMesValue` slot *i* before the `reply` opens, so the reply can show it with `[NUMB=i]` or pick a `[[text_table]]` row with `[TEXT=<bank>,i]`. |
| `options[].qte` | *(optional)* a `[[qte]]` **name** — picking this row plays that button-prompt minigame (modal). It publishes the score to slot 0 (and the gil paid to slot 1), so the `reply` can show them. |
| `options[].save` | *(optional)* `true` — this row opens the real save menu (the latched `Menu(4,0)`) and returns here, so an NPC can double as a save point. |
| `options[].worldmap` | *(optional)* `{ arrive = [x, z], face = N }` — this row leaves for the **overworld** at that landing (not with `warp`). `[[ferry]]` is the linted form of the same thing. |
| `options[].entrance` | *(optional)* the entrance value written before a `warp` (see `[[player.arrival]]`). |
| `options[].style` / `polled` / `window` / … | *(optional)* dress the row's `reply` window — the keys under *Window styling*. `polled = true` makes the reply a turbo-proof page the player must dismiss. |

**Pre-choose config (default / cancel / disable).** `default` sets the initially-highlighted row,
`cancel` sets which row B/Cancel picks, and `options[].disabled = true` **removes** a row from the menu
(FF9 builds no widget for a masked row — it disappears, it isn't greyed-and-visible). Disabling does
**not** renumber the others — a hidden row keeps its index and `GetChoose()` (and your per-option
branch) still uses the **absolute** index. The kit emits the `EnableDialogChoices` opcode + a
`[PCHC]`/`[PCHM]` text tag (Memoria `Dialog.SetupChoose`); a plain choice with none of these set is
byte-identical to before. Grounded + in-engine-probe-verified against the field-100 ATE menu.

> **Engine limitation (16 rows):** the game reads which rows to show from 16 bits. A menu that can leave rows out
> (`disabled`, `requires_flag`, `requires_flag_clear`) can't have more than 16 rows; the build refuses it. A menu that
> always shows every row has no such limit, but the window doesn't scroll: about 12 lines fit on the screen, the question
> included.

> **Engine limitation (default + disable don't combine):** `default` and `cancel` work on their own,
> and `disabled` works on its own. But a `default` that sits **at or after** a `disabled` row is **not
> honored** — FF9's `SetChooseParam` converts the default to an available-row index while `Dialog`
> reads it as absolute, so it falls back to the first available row. The build **warns** when you hit
> this. Use `default = 0`, or don't hide rows before your default.

**Flag-gated options (hide until a story flag).** An option can carry `requires_flag = N` (shown only
once flag N is **set**) or `requires_flag_clear = N` (shown only while flag N is **clear**) — e.g. a
shopkeeper's *"Use the Gate Key"* row that appears once you've picked the key up, or a *"(ask again
later)"* row that disappears after a quest flag flips. The kit builds the availability mask at runtime
in a scratch word (`set_var` the always-on rows, `if(flag) or_var` each gated bit) and passes it to
`EnableDialogChoices` as an expression — the exact pattern FF9 itself uses for the moogle-mail menu
(Dali/Storage), verified byte-for-byte. As above, keep `default = 0` (or before any gateable row) so
the default highlight is honored; the build warns otherwise.

**How the pick is read (engine fact):** the choice window is synchronous, so the picked row index
(0-based) is finalized before the script continues; the kit branches on it with `GetChoose()` (the
engine's `ETb.sChoose`). Player movement is **locked while the menu is open** (`DisableMove` →
`EnableMove`, as a real FF9 shop does) so the d-pad navigates the menu without also walking the
character. **Cancel (B) selects the LAST row** by default — so make the last option the "decline" /
safe choice. An option's `set_flag` feeds the same story-flag system above (`requires_flag` on
NPCs/gateways/events), so a choice can unlock a door, reveal an NPC, or gate a later event. (Grounded
byte-for-byte in a real FF9 shop choice; in-game verified.)

**One-shot vs re-usable.** An `action` zone-choice is re-usable by default (correct for a merchant
you buy from repeatedly). To make a **one-time lever**, gate the choice on a flag the consuming option
sets — the SAME flag that drives whatever it triggers:

```toml
[[choice]]
zone = [[300,-400],[700,-400],[700,-800],[300,-800]]
prompt = "Pull the lever?"
requires_flag_clear = 8720          # only offered while not yet pulled
[[choice.options]]
text = "Pull it."
set_flag = [8720, 1]                # marks it pulled -> the lever stops responding (and opens the door)
[[choice.options]]
text = "Leave it."                  # sets nothing -> still pullable
```

The door it opens would then use `[[gateway]] requires_flag = 8720`. Once spent, the lever **fully
disappears** — the consuming option removes the region (no leftover interaction prompt), and the Init
won't re-create it on later visits while the flag is set. (Want an "it won't budge" message instead?
Add an `[[event]]` on the same spot gated `requires_flag = 8720`. Not a second `[[choice]]`: of two menus on one spot the one
written last is asked first, open or shut, and the lever would never answer.)

---

## `[journey_menu]` (optional, repeatable) — the menu of a hub

A **hub** is the room your stories start from and lead back to. This table gives the room its menu: a
row for each `[[journey]]` of the `journeys.toml`. Put that file beside the room's own file, or one or two folders up.
[JOURNEYS.md](JOURNEYS.md) says what goes into it, and how a campaign says how its story starts.

```toml
[[npc]]
name = "Narrator"
preset = "vivi"
pos = [0, -400]

[journey_menu]
npc = "Narrator"                                   # talk to them to open the menu
# prompt   = "Kupo! Which journey will you take?"  # the question (this is the default)
# stay     = "Stay here, kupo..."                  # the last row, also for Cancel
# journeys = ["highgale", "village"]               # only these, in this order
# original_game = true                             # a row that starts the original game
```

What a pick does depends on the story:

| the story | its row |
|---|---|
| not begun yet | begins it. With a `blurb` on the campaign's card, that text comes first, with *Begin* and *Not now*. |
| under way | *Continue* goes back to the room the player left, by the same way in, with the party and the story point they had. *Start over* asks once more and then begins it again. |
| ended | the name has "(finished)" behind it. The player can still continue it or start it over. |
| `resume = false` on its card | begins it anew at every pick. A story made of the game's own rooms does so unless you say otherwise. |
| a row with an `entry` | goes to that room with the start its row describes, at every pick. |

| key | meaning |
|---|---|
| `npc` / `zone` / `trigger` / `bubble` / `once` / `flag` / `requires_flag` / `requires_flag_clear` | who or what opens the menu, and when: as on a `[[choice]]`. |
| `prompt` / `stay` | the question, and the last row. |
| `journeys` | a list of `id`s. Without it the menu has every story of the file, in the file's order. |
| `original_game` | `true` adds a row before the last one that asks the player, and then [starts the original game](JOURNEYS.md#the-original-game). |
| `speaker` / `tail` / `style` / `window` / `window_pos` / `box` / `actor` / `instant` | the look of the window, as on a `[[choice]]`. The questions that a pick asks look the same. |

- **More than one menu:** write `[[journey_menu]]` with two brackets, each with its own `npc` or `zone` and a `journeys`
  list. That makes one door or one painting per story, for example.
- **Rows of your own among them:** write a `[[choice]]` instead. `journey = "highgale"` on a row stands for the story.
  Such a row can have its own `text`, a `requires_flag` or a `requires_flag_clear`, and nothing else. The same goes for a row
  with `original_game = true`.
- **A story that opens later:** `requires_flag = "highgale.finished"` on its row. It is
  [a flag that the hub sets](JOURNEYS.md#what-waits-for-a-story-to-be-finished), and any condition can use it.
- **Any room that is in no story can have this menu**, not only the hub: a moogle in a town, for example. The player
  comes back to the hub whichever room they set out from. A room of a story can't have one.
- **"(finished)" takes a second row for each story**, and the game only reads 16. So a menu shows it for up to 7 stories.
  Past that `lint` says so, and the names stay plain.

---

## `[[text_table]]` (optional)

A **string bank** this field owns: a list of rows a dialogue line can pick from at runtime with
`[TEXT=<name>,slot]`, where `slot` is a `gMesValue` slot (0-7) holding the **row index**. Use it for
any value that is a *word* rather than a number — a rank letter, a winner's name, a state label.

```toml
[[text_table]]
name = "th_rank"
rows = ["H", "G", "F", "E", "D", "C", "B", "A", "S"]
```

```toml
# ...and anywhere a line is authored (npc dialogue, an event message, a choice reply):
reply = """Treasure Hunter rank  [TEXT=th_rank,0]"""
values = ["expr:const(1)"]   # (on a [[choice]] option) slot 0 = the row index; const(1) shows "G" -- use your own RPN expression
```

| key | meaning |
|---|---|
| `name` | how `[TEXT=<name>,slot]` refers to this bank. Letters/digits/`._-`, starting with a letter or underscore. **Not** a bare number — that is the raw txid form. |
| `rows` | the strings, in index order. Row *i* is what renders when the published slot value is *i*. A row may not contain a newline (rows are newline-separated inside the entry). |

**Why a name and not a number.** The bank operand the engine wants is a **TXID in this field's own
`.mes`**, and the build assigns txids **by position** — so a hand-written `[TEXT=612,2]` bakes an id
that moves the moment a line is added above it. Worse, every failure is silent in-game: a wrong bank
renders another table's row, and a bank with no entry renders an empty string (a **blank line**, no
error, no log). So you name it, and the build substitutes the id it actually allocated. A reference to
a bank you did not declare is a build error.

A numeric bank still works and is left alone (`[TEXT=0,0]` is the Mognet roster idiom), so nothing
that already emitted a raw tag changes.

**Publishing the index.** The slot is an ordinary `gMesValue` slot — fill it from a `[[choice]]`
option's `values` list, exactly like a `[NUMB=]` slot. The kit wraps a non-negative clamp around any
slot a `[TEXT=]` tag reads: the engine bounds the *upper* row but not the lower one, and a negative
index throws once per rendered frame.

⚠ **The word is read once, when its window opens.** `[TEXT=]` is a *constant* tag — the engine
substitutes it at open and never re-renders it (only `[NUMB=]`/`[ITEM=]` update live). That is fine
for a choice page, whose values are published before it opens, but it means a word can never *tick*:
a `[[behavior.hud]]` strip (opened once, with placeholder values) would show it blank forever, so the
kit refuses `[TEXT=]` in a HUD strip — show that value with `[NUMB=]` instead
([BEHAVIOR.md § HUD strips](BEHAVIOR.md#hud-strips--behaviorhud-the-live-counter-substrate)).

⚠ Do **not** put `[WDTH=]` on an entry that carries a `[TEXT=]` — the engine's width pass has a
second, divergent decode of the tag behind that path.

---

## `[[numeric_input]]` (optional)

The game's own **number-entry widget** — the Treno auction's 3-digit bid stepper (nine shipping
fields carry it byte-for-byte), re-emitted with the digit count, step ceiling, and texts as
parameters. The player picks a digit with Left/Right (the selected digit renders **pink**, FF9's own
highlight), steps it with Up/Down (held keys auto-repeat, stock's ramp), and Confirm submits /
Cancel aborts. Movement is locked the whole time (the stepper only opens from a `[[choice]]` row).

```toml
[[numeric_input]]
name = "bid"                    # what a [[choice]] option's `input = "bid"` opens
result = 2000                   # gEventGlobal BYTE offset 4..2004: Global.Int16[2000] <- the value
                                # on submit (both bytes must clear the reserved save regions;
                                # 2006-2017 are the kit's nameplate-explored words, 2018+ the
                                # game's own scratch / the co-op cells)
digits = 3                      # 1..4 digit places
multiplier = 100                # 1/10/100/1000 — display-only trailing zeros (a x100 bid, stock's shape)
max = 999                       # (optional) ceiling in STEPPED units (default all-nines)
start = 1                       # (optional) initial stepped value (shows 100 with multiplier 100)
gil_ceiling = true              # (optional) ALSO clamp to the party's current gil (live, stock's clamp)
label = "Bid"                   # (optional) heading on the button-legend window
suffix = " Gil"                 # (optional) literal text after the digits
echo = "You bid [NUMB=0] Gil."  # (optional) ack line on submit ([NUMB=0] = the full value)
flag = 8712                     # (optional) story-flag BIT raised on submit
```

| key | meaning |
|---|---|
| `name` | unique — the `[[choice]]` option `input =` target. |
| `result` | **the contract**: a `Global.Int16` gEventGlobal byte offset receiving the **stepped** value on submit (the multiplier is display-only — a `999` bid with `multiplier = 100` stores `999`). Untouched on cancel. |
| `digits` / `multiplier` / `max` / `start` | the number's shape — `max`/`start` are stepped units; `multiplier` renders literal trailing zeros exactly like stock's ×100 bid. |
| `gil_ceiling` | `true` = the up-step also clamps against current gil ÷ multiplier, live (the stock bid guard). |
| `label` / `suffix` / `echo` | texts — all minted on the field's own text block. `echo` (shown on submit only) and any option `reply` can render the value with `[NUMB=0]`. |
| `flag` | *(optional)* a story-flag bit raised on submit — gate follow-up content on it. |
| `window` / `pos` / `help` / `help_pos` | *(advanced)* window id + screen placement on the 320×224 dialog grid (defaults are stock's: the digits at (33,80), the legend below). The stepper uses windows `window-digits..window` + the legend on window 1 + the ack on window 0. |

**Slots note:** the digits drive gMesValue slots `8-digits..7` and the submit loads slot 0 — a field
can't carry both a stepper and a `[[behavior.hud]]` strip yet (they share the engine's one 8-slot
bank; validate refuses the combination). Synthesized fields only for now (not verbatim forks).

---

## `[[qte]]` (optional)

The game's **button-prompt reaction minigame** — the Blank sword duel's core (FF9's one QTE),
re-emitted with the round count, reaction window, prompt set, and texts as parameters. Random
button prompts (stock's own glyph lines, never the same twice running), a per-prompt reaction
countdown, and stock's two-channel scoring: a hit banks the **countdown leftover** (speed IS
the score) plus the current combo; a miss or timeout breaks the combo. The finale shows a
1–100 score, a tiered verdict, and optionally pays stock's gil-purse formula with the
gold-lettered shower line. Opened from a `[[choice]]` option's `qte = "<name>"` (modal — the
choice bracket holds movement; re-picking the row replays with fresh state).

```toml
[[qte]]
name = "duel"                   # the [[choice]] option's `qte =` target
result = 1998                   # gEventGlobal byte offset 4..2004: Global.Int16 <- the 1..100
                                # score (both bytes must clear the reserved save regions — the
                                # Mognet mailbox/lock/read-mail bytes 1024-1088 are refused;
                                # 2006-2017 are the kit's nameplate-explored words, 2018+ the
                                # game's own scratch / the co-op cells)
rounds = 10                     # 1..99 prompts per bout
window = 50                     # reaction frames per prompt (stock: 50; 30 = its hard mode)
par = 65                        # (optional) % of the THEORETICAL max that scores 100 —
                                # default 65, tuned for short bouts (stock's forgiveness is
                                # its combo channel, which only pays over stock's 48 rounds;
                                # raise toward 80+ for stock-length bouts). 100 = merciless.
buttons = ["cross", "circle"]   # (optional) the prompt set, >= 2 of the 8 stock names
gil = true                      # (optional) pay stock's purse at the finale
flag = 8712                     # (optional) story-flag BIT raised when a bout completes —
                                # safe band [8712, 16048) only, like a [[flag]] index (16048 up is
                                # the kit's nameplate words, QTE scratch, co-op cells and choice mask)
verdicts = ["...", "...", "...", "..."]   # (optional) the 4 score tiers (<25/<50/<75/75+)
```

Holding **Start** bails the current beat (a deliberate miss — stock's courtesy). The score is
always written (there is no cancel). Synthesized fields only; a field can't carry both
`[[qte]]` and `[behavior]` yet (belt-and-braces — the blackboard's byte band now tops out
at 2005, below the qte scratch). Deferred theater, by design: per-prompt actor
choreography, hit/miss SFX, the stock combo-gated difficulty ramp.

---

## `[[gauge]]` (optional)

A **live value bar drawn in the background art** — the DLL-free gauge. FF9 has no gauge
opcode; this is built from the game's own tile vocabulary: the kit generates `segments+1`
fill-state PNGs (a complete self-backed bar per state) as scene overlays plus one
script-controlled tile ANIMATION over them, and a looping daemon drives it with **one
`SetTileAnimationFrame` per tick** (an out-of-range frame hides the whole bar — that's how
`requires_flag` works). Low values can shimmer with the game's own Sin color pulse (field
64's glow, carried verbatim). The bar is **world-anchored** scene furniture in canvas
pixels (the `[[layers]]` frame) — perfect on a single-screen minigame arena; on a
scrolling field it stays where the art is (there is no screen-anchored HUD path).

```toml
[[gauge]]
name = "cistern"
source = "global:2000"          # what drives it: "global:<byteoff>" = a save-backed
                                # Global.Int16 your scripts write; "item:<name-or-id>" =
                                # live inventory count; "gil" = the party's gil
max = 100                       # the value that reads FULL (values clamp to 0..max)
segments = 10                   # 2..24 cells (= segments+1 generated art states)
pos = [140, 24]                 # canvas px, top-left of the bar
width = 96                      # bar art size in canvas px
height = 10
color = "#40c8ff"               # (optional) filled-cell color; back_color = empty cells
pulse_below = 2                 # (optional) level <= this -> the field-64 shimmer (0 = off)
requires_flag = 8720            # (optional) GLOB bit; CLEAR -> the whole bar hides
depth = 1                       # (optional) overlay z: smaller = nearer the camera
```

The generated art ships at 4× resolution on canvas-size quads (crisp under the engine
upscale) with **content-hashed filenames** — the engine's overlay-texture cache is static
and path-keyed, so same-name art edits would survive a field reload; hashed names make
gauge art changes true hot reloads.

Several `[[gauge]]` blocks share ONE daemon entry whose state lives in **entry locals**
(stock's `allocate 2`), so gauges coexist with `[behavior]` — a fort-condor field can carry
both. Three scene hosts: **novel scenes** (the states append to the field's own `.bgx`);
**native scenes** (`[field] bgs` + atlas — the preferred minigame-arena path: the build adds
an own-scene `USE_BASE_SCENE` `.bgx` that re-loads the shipped `.bgs` first, so per-tile
depth is untouched and the base indices come from that header automatically); and
**BG-borrow** fields — the borrow ships the `USE_BASE_SCENE` `.bgx` under the *donor
scene's* name and needs `[field] borrow_scene_counts = [<overlayCount>, <animCount>]` (the
donor `.bgs` header's counts, via `ff9mapkit.scene.bgs.parse_header`). ⚠ Borrow gauges are
scene-name keyed: any field borrowing the same donor sees the overlays — keep them to
scratch benches. Verbatim forks: not yet supported.

---

## `[household]` (optional)

A whole **life sim in one block** -- the Manor game shape (the sims arc, rungs 1-6, proven in-game on benches
30430-30435), productized. One Sim lives in your room with five **needs** (hunger, thirst, energy, hygiene, fun)
that drift down on a day clock and a prop for each. Left alone she looks after herself: she serves the most
pressing need, turns in at night and sleeps, yawns when tired and laughs when merry. You are the **steward**:
stand at an object, press Confirm at its "!" bubble and order her ("Bilba, eat something."). **Orders queue** --
a directive raises the same flag an urge does, so she finishes the object she is at, then walks to the next. A
need at 0 makes her **faint** (a frozen collapse; the need creeps back, she gets up) -- never die.

A bare `[household]` is the whole needs-and-moods household. Add `[household.job]` for a workday (she sorts mail
at the desk; a shift pays real gil, cashed at the household ledger; studying raises a **persistent** skill that
survives the save and the day) and `[household.shop]` for buy mode (SELECT anywhere, or walk up to the moogle:
buy a toy that appears where you stand and fills her fun faster than the puppet).

A complete, buildable example ships at [`examples/household/`](../examples/household).

```toml
[household]
sim = "bilba"                       # the npc's name (default "bilba"); `label` is how menu rows address her
model = "GEO_MAIN_F0_VIV"           # any model with the gestures the poses use (dine_1, sleeping, laugh, yawn, hiza_1)
home = [-200, -700]                 # her idle anchor (she ambles within 200u of it)
# --- the clock + thresholds (every key optional; the tuned Manor values are the defaults) ---
hour_ticks = 150                    # ticks per in-game hour: a day is 2 minutes at 150
start_hour = 6                      # the clock reads 06:00 at entry; night = 18:00-06:00
urge_at = 40                        # a need at/under this raises its task on its own
full_at = 95                        # ...and a task ends when the need reaches this (must be > urge_at)
night_sleep_at = 70                 # at night, energy this low already sends her to bed
faint_pose = "hiza_1"               # the frozen collapse; revive_at = 25, faint_regen = 10 (+1 per N ticks)
tired_at = 55                       # idle emotes on a `beat`: a yawn at/under this energy
merry_at = 80                       # ...and a laugh at/over this fun

[household.need.hunger]             # any of the five; every key optional
prop = "pot"                        # the object, by prop name (the Info Hub's prop catalogue)
pos = [600, -250]                   # where it stands; the steward's press zone is CENTRED on it
spot = [600, -520]                  # where SHE stands to use it
seed = 80                           # the need's starting value, 0..100 (100 = met)
decay = 45                          # ticks per -1
use = [2, 8]                        # while she is at it the meter climbs [by, every]
pose = "dine_1"                     # a gesture NAME on her own model; omit to stand at the spot
verb = "eat something"              # the menu row reads "<label>, <verb>."
prompt = "The soup pot."            # the menu's headline

[household.job]                     # optional: the workday + economy (the HUD strip becomes needs/SKILL/hour/GIL)
skill_table = 6430001               # PERSISTENT save identity, 6000000..6999999 (default 6000000 + the field id)
desk = [300, -1150]                 # the prop (default "shelf") the ledger menu sits ON
desk_spot = [80, -1150]             # where she sits to work / study
shift_len = 60                      # progress units per shift (+1 per 10 ticks); study_len = 40
wage_lo = 60                        # paid below skilled_at (50); wage_hi = 150 at/over it
study_gain = [1, 15]                # skill +1 every 15 ticks while studying; work_fun / study_fun cost fun
work_ready_at = 50                  # she goes to work on her own by day with energy at/over this

[household.shop]                    # optional (needs [household.job]): buy mode
name = "toy"                        # the pooled npc ("<name>s" is its pool); `label` reads in the catalogue
model = "GEO_ACC_F0_TSM"            # a preset prop: `pose` is a raw clip id (1105)
price = 50                          # real gil
catalogue = [-500, -1650]           # a VISIBLE place to shop (the moogle); SELECT opens it anywhere
fun = [3, 6]                        # playing with it: fun +3 every 6 ticks
request_flag = 14960                # the spawn-request GLOB bit (default the kit's request lane)
```

**What it generates:** the sim `[[npc]]`, a prop and a use-spot `[[marker]]` per need, the `[behavior]` block (need
table, day clock, drifts, the ONE HUD strip, the sim's tiered tree: all-nighter wake / faint / job / finish / use /
go / urge / emote / amble home, and the shop pool) and one `[[choice]]` menu per object plus the ledger and the
catalogue. `[household]` **owns** the field's `[behavior]` (a field cannot carry both, nor a `[siege]`) and is
refused on a verbatim fork. The Workspace's Behavior tab renders the generated tree read-only.

**Honest limits.** The defaults place objects for the Manor room (x +-1220, z 257..-1931, FRONT = -z); in another
room give every `pos`/`spot` yourself and heed the crowding warnings the Check button and `build` print (two NPCs jam under 112u, an NPC and the player under 152u). The
five needs are fixed in name and order. There is one Sim; the visitor / relationship / falling-out layer (sims
rung 5) is not in the block. Buy mode is a priced pool, not the native shop UI (net-new items need an engine
patch), and pooled purchases do not persist across field entries. Needs are re-seeded at entry (`~ Reload` = a
fresh day); only the job skill persists. First deploy of a new id needs a RELAUNCH.

## `[siege]` (optional)

A whole **tower-defense minigame in one block** — the fort-condor game shape (proven across
seven bench rounds on field 30400), productized. You declare the clock, the waves, one
`[[siege.ally]]` class per hireable troop type, one `[[siege.raider]]` block per attacker
type, and the base to defend; the build generates everything the game needs: the data-table
wave clock, the two rosters with alive-headcount scans, the live war-room HUD strip, priced
hire pools, every unit's behavior tree (raiders march their lane, PIN onto whoever blocks
them, and commit to the base; allies fight by **stance**), the win/loss machinery in the
proven detect-then-pay shape (two endings, ONE payout), and the WAR COUNCIL — press
**Select** anywhere to deploy a troop **on the very spot you stand**, with hire rows that
vanish while unaffordable or sold out.

A complete, buildable example ships at [`examples/siege/`](../examples/siege) — start there
if you'd rather read a working field than a reference table. The coordinates below are that room's
(its base, entrances and routes); a scaffolded room's floor is far smaller, so take yours from your own walkmesh.

```toml
[siege]
brains = true                      # (optional, THE DEFAULT) per-class Seq brains: each ally
                                   # type / raider group is ONE shared brain, the ending
                                   # theater runs inline — same game, far smaller bytecode,
                                   # headroom for bigger armies. `brains = false` is the
                                   # escape hatch back to the original central-ticker
                                   # emission (e.g. if the field's entry layout collides
                                   # with the brains' +64 uid band)
timer = 60                         # the siege clock, seconds
waves = [55, 40, 20]               # wave start times in REMAINING seconds (descending)
stipend = 3000                     # (optional) opening war chest, paid + announced at boot
win_gil = 2000                     # (optional) the purse for holding to 0:00 / the rout
win_item = "Phoenix Down"          # (optional) rides the same single payout
win_sfx = 108                      # (optional) fanfare on the purse (`ff9mapkit sfx-list` ids;
                                   # 108 = the item-get jingle)
win_flash = true                   # (optional) win screen-wash: true = white, or [r, g, b].
                                   # THE REVEAL BEAT: the wash fires FIRST (it rides the
                                   # detect branch) and the cry, purse, and jingle land
                                   # right at its release instead of under the white-out
hit_sfx = 636                      # (optional) impact cue every strike plays (both sides)
text_waves = ["North road!", "", "HEAVIES!"]   # (optional) one cry per wave ("" skips one)
wave_sfx = 683                     # (optional) cue on every wave arrival
alarm_sfx = 638                    # (optional) cue with the breach alarm
loss_sfx = 1942                    # (optional) loss sting — rings ~1s CLEAR before the loss
                                   # cry / the loss_battle transition (the sting branch holds
                                   # selection until it delivers, and its built-in sustain
                                   # holds the dispatch level while the cue rings)
loss_battle = 35                   # (optional) battle scene when the base falls
                                   # (absent = an announce-only loss)

[siege.base]                       # the thing to defend
model = "GEO_NPC_F4_CSO"
pos = [1687, -539]
hp = 24

[[siege.ally]]                     # one block per HIREABLE CLASS
name = "soldier"                   # units minted soldier0..count-1
label = "Soldier (chases, melee)"  # the council row (price auto-appended)
model = "GEO_NPC_F0_CSO"
count = 8                          # the cap (pool size)
price = 300
hp = 4
stance = "chase"                   # "chase" = pursues into melee; "hold" = artillery
radius = 2000                      # acquire range (a "hold" unit NEVER leaves its post)
speed = 65

[[siege.raider]]                   # one block per ATTACKER TYPE
name = "mu"
model = "GEO_MON_F0_MUU"
count = 2
wave = 1                           # released by this wave (1-based index into waves)
hp = 3
entrance = [[-2900, 2600], [-3100, 2650]]   # one stage point per unit
route = [[-1200, 800], [800, -300]]         # the march lane toward the base
speeds = [50, 45]                  # (optional) per-unit stagger; or one `speed`
leash = 750                        # (optional) counter-engage radius (THE PIN)
```

Optional dials: `warmup`, `button = false` (no Select council — author your own hire
`[[choice]]` zone), `council_prompt`, `hud = false` / `hud_text` (the strip's `[NUMB=0..3]`
= gil / troops / raiders / base hp), `alarm_radius`, per-text overrides (`text_win`,
`text_rout`, `text_loss`, `text_alarm`, `text_stipend`), `flag_base` (request-flag mint,
default 14960, the kit's siege request lane), per-class `contact`/`damage`/`interval`/`reply`, and
per-raider `contact`/`damage`/`interval`/`dialogue`. `autoroute = false` is a **per-raider** key (in a
`[[siege.raider]]` block, not `[siege]`): that raider marches your `route` waypoints verbatim instead
of walkmesh routing.

**Fight theater:** each `[[siege.ally]]` / `[[siege.raider]]` takes `anim` (its strike
clip), `death_anim` (its collapse) and `linger` (corpse hold in frames, default 60) — gesture names
resolved against that class's own model, so `ff9mapkit models <name>` tells you what a rig
can actually play (field monster rigs generally own no attack clip).

**The wave herald:** without `text_waves` / `wave_sfx` a siege's waves arrive in silence —
the player discovers a wave instead of being told. Each entry heralds its wave off the
(monotonic) wave counter: the cue first, then the line. `alarm_sfx` does the same for the
breach alarm.

**Staged ending text:** `text_win` / `text_rout` / `text_loss` (and `text_alarm`) also take
a **list of lines**, paged at `text_pace` frames each (default 120). Win/rout lines page *after* the
cry → purse → jingle beat (the first line is the cry); loss lines page *before* the loss
battle or final cry, with the last line held long enough to be read before the battle
takes the screen. A plain string keeps the single-window shape exactly.

`[siege]` **owns the field's `[behavior]` table** (a hand-written one is a build error —
drop to raw `[behavior]` authoring for anything the block can't express). It composes with
everything else: `[[gauge]]` bars (`gil` makes a live war-chest bar), `[[npc]]` flavor cast,
`[[numeric_input]]`, shops. Positions are yours to author — heed the build's crowding warnings
before trusting a layout. Synthesized fields only.

---

## `[cutscene]` / `[[cutscene]]` (optional)

An ordered, **control-locked** scripted sequence that plays on field entry — the one thing the
declarative content can't express (steps run *in order*). The player can't move while it runs.

A field can carry **several** — write repeated `[[cutscene]]` blocks (the **story-event dispatch**: each
scene gated to its own beat via `requires_scenario`, so one field plays a different scene at each stage of
the story). The dispatch rule: every block needs a **distinct gate** (two scenes that could fire on the
same load are a build error). Auto once-flags are per-block (`14704`, `14705`, …); in a campaign member only
the *first* block has a reserved flag slot — give later blocks an explicit `flag`. A single `[cutscene]`
table is exactly the one-block case, unchanged.

Two flavors, by whether the scene declares a **cast**: no `actors` = **narration** (windows/waits/flag
writes only); `actors = ["<npc>", …]` = a **cast scene** — the scene drives those NPCs (and/or
`"player"`): walk, animate, turn, speak — see *Cast scenes* below.

```toml
[cutscene]
once = true          # play once, then never again (default; save-persistent flag). false = every entry.
# flag = 8712        # explicit GlobBool for the once-guard (default auto 14704+, save-backed)
steps = [
  { say = "The hut is silent..." },   # a window; blocks until the player dismisses it
  { wait = 30 },                        # pause 30 frames
  { say = "...for now." },
  { set_flag = [8720, 1] },             # advance/record story state mid-scene
]
```

| step (one key each, plus optional modifiers) | meaning |
|---|---|
| `say` | a dialogue/narration window (added to the field's `.mes`). A `say` step may also carry `speaker` and `tail` (e.g. `{ say = "...", speaker = "[VIVI]", tail = "UPL" }`) — same as `[[npc]]`. |
| `wait` | pause this many frames. |
| `set_flag` | `[var, value]` — set a GlobBool story flag mid-scene. |
| `shake` | shake the screen for this many frames (1-240; 30 is a second). Optional `strength` = how many pixels it moves each way (1-16, default 2, the game's own). The scene waits until it stops. Stock's own shake: the camera bounces up and down a few frames at a time from wherever the view is, then glides back to follow the player. Works in a room that does not scroll. |
| `flash` | light the screen up toward white over this many frames (1-120; 8 is quick, 24 the game's usual), then fade it back. Optional `back` = the frames back (default the same) and `color` = `[r, g, b]` (default `[255, 255, 255]`). The scene waits until it is back. Stock's own pulse: `FadeFilter` mode 4 (add) up, mode 5 back to nothing. Repeat it with `wait`s between for a pulsing light. |
| `camera` | **move the camera** to look at a place: a `[[marker]]` or `[[npc]]` name, or `[x, z]`. Optional `frames` = how long the move takes (1-255, default 30) and `height` = how far above the floor to look (world units; the floor is the walkmesh's, under the place, so a room built at another height aims right). The camera eases there and **stays** until the next `camera` step; `camera = "player"` glides it back to following the player. A scene that ends with the camera still away brings it home itself (16 frames) before the player gets control back. The view can only go where the room's camera can scroll: the build clamps the target to the camera's box (`viewport`, or the painting's scroll bounds), so in a one-screen room a pan barely moves. In a cast scene a `camera` step can run `with_prev` beside a walk. Photo mode's engine laws (`MoveCamera` takes and holds the view, `ReleaseCamera` gives it back). |
| `draw` / `sheathe` | `true` — show / hide what the actor **holds** (`[[npc]] holds`, one prop; with `sheathed = true` it starts hidden). Instant; put `draw` beside the stance that goes with it (`{ actor = "Steiner", draw = true }`, then `stand = "kamae_swd_2", via = "kamae_swd_1"`). The kit attaches held props again after a battle, as stock's after-battle handler does, so a drawn sword is still in the hand when the room comes back. |
| `battle` | **start a fight** in the middle of the scene: a battle scene's id (a forked scene's own, or a stock one). The game's own swirl takes the screen, and when the fight is **won** the scene goes on with its next step, still holding control, with its cast where they stood: the talk before a boss, the boss, and the talk after it are one scene. A lost fight never returns (a Game Over, or `[deathrules] on_defeat`); use a scene that cannot be fled, or the steps after it also follow a flight. The room gets its after-battle handler from this step alone. |
| `mechanism` | **work one of the room's [`[[mechanism]]`](#mechanism-optional-repeatable--levers-lamps-and-bells-that-change-the-room) rows**, by its `name`: a door swings open, a lamp lights. It does what pulling it from its zone or a menu does: its sound, its pictures, its floor, and its flag, which this step sets. The scene goes on when it has stopped moving. It is told once: a `once` mechanism whose flag is already set does nothing, so do not set that flag yourself before the step (`lint` refuses it). One flag can hold the scene and the door together: `requires_flag_clear = "gate_met"` on the scene, `flag = "gate_met"` on the mechanism, and no `set_flags`. |
| `sound` | play a sound effect by id (`ff9mapkit sfx-list` lists them). Fire and forget: the scene goes on at once, so put it just before the line or the move it goes with. The same sound op the kit's chests and inns play. |

The scene auto-locks control (`DisableMove`…`EnableMove`) unless `owns_control = false`; with
`once` it won't replay on re-entry. A **walk-bearing** locked cast scene (any `walk`/`path` step)
also brackets the walkmesh attribute mask like stock's own lock macro — `SetTriangleFlagMask(127)`
under the lock so scripted routes can cross RESTRICTED triangles (cutscene-only bridges/stairs on
forked real fields), `255` restored with the enable (a `then_warp` exit skips the restore; the
engine resets the mask on field load).

Cutscene-level keys (alongside `steps`):

| key | meaning |
|---|---|
| `once` | `true` (default) = play once ever (save-persistent flag); `false` = every entry. |
| `flag` | explicit GlobBool index for the once-guard (default auto `14704+`). The Workspace writes one into every scene it adds or duplicates; in a campaign member that is the flag a second scene needs. |
| `owns_control` | `true` (default) = the scene holds player control (a cast scene adds the grant-catch spin + the shared watchdog; narration uses the reorder-wait). `false` = the scene plays with the player **free** — a background narration / ambient choreography (no lock, no spin, no watchdog). |
| `warmup` | frames a **cast** scene waits for actors to spawn when `owns_control = false` (with the lock, the grant spin doubles as the settle and `warmup` is unused). |
| `lock_menu` | additionally hold the **main menu** shut for the scene (`DisableMenu`…`EnableMenu`, the stock macro's menu pair — stock players can't open the menu mid-cutscene only because stock scripts lock it). Needs `owns_control`. On a `then_warp` exit the menu mask clears with the transition. |
| `stay_locked` | the scene ends with the player **still locked**, and latches the one-way stay-locked flag (stock's own index 156, the Festival-timeout idiom) so nothing re-grants — not even a scripted battle's after-battle handler. For a timed sequence / point-of-no-return ending where a *later* scene or warp owns what happens next. Needs `owns_control`; redundant with `then_warp` (a warp already leaves without re-granting). Per-visit: a field re-load clears the latch. |
| `requires_scenario` | **the story-event director GATE**: the scene only plays when the **ScenarioCounter `== N`** (an int or an area name, e.g. `"Dali"`). Outside its beat the scene simply doesn't exist — and its `once` flag isn't burned, so it still plays when the story reaches the beat. |
| `requires_flag` / `requires_flag_clear` | the scene only plays while this GlobBool (index or `[[flag]]` name) is SET / CLEAR. Stacks with `requires_scenario` (both must hold). One or the other, not both. |
| `set_scenario` | **the story-event director ADVANCE**: at scene end, set the **ScenarioCounter** (int or area name) — the story moves to the next beat, exactly once, only when the scene actually played (the write sits inside the once-guard). |
| `set_flags` | `[{ flag = <index\|name>, value = 0\|1 }, …]` — story bits written at scene end (same only-when-played semantics). |
| `after_battle` | `true` — the scene is also offered on the **return from a battle** in this room, not only when the room is entered. A scene is armed when the room loads, and a battle's return is not a load, so a scene whose gate the fight itself opens (a `[behavior]` battle's `after` table setting its `requires_flag`) would otherwise wait for the next visit. Its gates are checked as on entry. The room must start battles (`[encounter]` or a `[behavior]` `battle`). |
| `actors` | the **cast** — a list of `[[npc]]` names (and/or `"player"`) the scene drives. Absent = narration. See *Cast scenes* below. |
| `then_warp` | a **field id** (positive int) to `Field()`-warp to (after a fade) when the scene ends — how a forced-ATE scene returns you. Works on both flavors. In a story that a hub starts, also `"end"` or `"hub"`: [the way home](#the-way-home-to--hub-to--end). |
| `then_entrance` | the entrance to arrive at in `then_warp`'s field (`0`–`32767`; a [`[[player.arrival]]`](#playerarrival-optional-repeatable--per-door-arrival-spots) row there places the party). Leave it out and the party comes in where the last door they used points. |
| `trigger` | `{ npc = "<name>" }` — a **talk-started scene**: instead of playing on entry, the scene waits until the player talks to that `[[npc]]`, then locks control and plays. `{ zone = [[x, z], …] }` — a **zone-started scene**: it plays when the player steps into the zone (`on = "walk"`, the default) or presses the action button in it (`on = "press"`; `bubble = true` shows the "!" there while the scene waits). See *Scenes that wait for the player* below. Cast scenes only. |
| `ate` | `true` styles the cutscene as a compulsory **Active Time Event** (the grey banner flavor) — `ATE(mode)…ATE(0)` HUD arm + a winATE caption. |
| `ate_mode` | *(needs `ate = true`)* the ATE HUD mode `0`–`255` (default **6** = the grey **UNSKIPPABLE** banner; `1` = quiet no-icon auto-ATE). See `docs/ATE_SYSTEM.md`. |

### Scenes that wait for the player (`trigger = { npc = ... }` / `{ zone = ... }`)

A cast scene can wait for the player instead of playing on entry: it plays when the player talks to the named
`[[npc]]`, or steps into (or presses the action button in) a floor zone, with no reload between that moment and the
scene. Its story keys work as on any scene (`requires_*` gate it,
`set_*` advance the story when it played, `once` plays it once ever), and `then_warp` warps only after it played.

```toml
[[npc]]
name = "Hilde"
preset = "alexandria_soldier"
pos = [0, -500]
dialogue = "Go up to the tower."     # what she says once the scene has played, or while it can't

[[cutscene]]
actors = ["Hilde", "player"]
trigger = { npc = "Hilde" }
requires_flag = "konrad_met"           # offered only once this is set (read when the room loads)
set_flags = [{ flag = "hilde_confessed", value = 1 }]
steps = [ { actor = "Hilde", face_player = true }, { actor = "Hilde", say = "Sit if you like." } ]
```

How it runs: when the room loads, the scene checks its gates and once-flag the way an entry scene does, and if it
could play it **waits**. While it waits, talking to the NPC locks control and starts it; otherwise the NPC says its
own `dialogue`. So the scene is offered only while it could actually play: a played `once` scene, a closed gate, or
a gate that opens later in the same visit all leave the NPC talking normally (a gate opened mid-visit offers the
scene from the next load, like every NPC and scene gate). Several talk scenes may name the same NPC; the first one
waiting, in author order, takes the talk. A talk scene never fires on the load, so it is exempt from the
one-scene-per-load rule. A zone works the same way: a walk zone (`on = "walk"`) starts the scene the first frame the player stands in it with
control (so a zone under an arrival point fires as he arrives), a press zone (`on = "press"`) on the action button in
it; while no scene waits the zone does nothing (and shows no "!"). Talk and zone scenes share one count: up to 8 per
field (two transient Map bits each, 112-127). Synthesized fields only.

```toml
[[cutscene]]                         # the first gust: walking onto the stair's landing starts it
actors = ["player", "Steiner"]
trigger = { zone = [[-300, -800], [300, -800], [300, -1000], [-300, -1000]] }
steps = [ { actor = "Steiner", say = "Gah--! The wind!" } ]
```

### The story-event director (beat-gated, story-advancing scenes)

`requires_scenario` + `set_scenario` turn a cutscene into FF9's **story-event director** idiom — the loop a
real story field runs: *enter at a beat → the scene plays once → the story advances → the world re-gates.*
They compose with the other story keys into a fully declarative story arc:

```toml
[startup]                # (optional) assert the campaign's opening beat on the entry field
scenario = 2600

[cutscene]               # enter THIS field at beat 2600 -> Vivi's scene plays once -> beat becomes 2610
actors = ["vivi"]
requires_scenario = 2600
set_scenario = 2610
steps = [ { walk = "@player" }, { say = "...something's wrong." } ]

[[npc]]                  # the cast rotates at the same boundary (rotating casts, above)
name = "guard"
scenario_min = 2610      # the guard only appears AFTER the scene has advanced the story
# ...

[[gateway]]              # or advance on walking OUT instead (the write-side complement)
to = 4001
set_scenario = 2620
# ...
```

Works on both flavors (narration and cast scenes, including a cast scene on a verbatim fork). The gate
means the scene *belongs to* its beat: at any other ScenarioCounter
it doesn't fire and doesn't consume its `once` flag. The advance runs inside the once-guard, so the story
moves exactly once — and only if the scene actually played. For several scenes on ONE field, write repeated
`[[cutscene]]` blocks, one per beat (the dispatch rules above) — a field can then re-stage itself across the
whole story, exactly like FF9's own town screens:

```toml
[[cutscene]]                     # first visit, beat 2600: the mage warns you -> 2610
requires_scenario = 2600
set_scenario = 2610
actors = ["mage"]
steps = [ { walk = "@player" }, { say = "Something's wrong at the mill." } ]

[[cutscene]]                     # return visit, beat 2700 (a gateway/quest advanced it): the aftermath
requires_scenario = 2700
set_scenario = 2710
steps = [ { say = "The village is quiet now." } ]
```

### Cast scenes — `actors = ["<npc name>", …]`

Declare a **cast** to make the cutscene drive those NPCs (and/or `"player"`): walk, animate, turn,
speak. One central **conductor** (FF9's real multi-actor idiom, decoded from 9 real fields) owns the
control lock and sequences every cast member by id; movement runs in each actor's own context so it
animates. This is the iconic "a character walks in and talks" — and scales to full multi-actor scenes.

```toml
[[npc]]
name = "vivi"
preset = "vivi"
pos = [0, -300]            # where Vivi RESTS (and where he is on a replay visit)
dialogue = "..."

[cutscene]
actors = ["vivi"]         # the cast. ONE name = untagged steps below default to it
once = true
steps = [
  { teleport = [-2000, -300] },   # snap off-screen (instant) so he can walk IN
  { walk = [0, -300] },           # walk to his resting spot (= his pos)
  { face_player = true },          # turn to face the player
  { animation = "glad" },          # a gesture BY NAME (run: ff9mapkit animations vivi)
  { say = "...hi." },              # a dialogue window (untagged = narration voice)
]
```

With **several** cast members, tag each actor step (and optionally each `say`) with the actor it drives —
and `with_prev = true` runs a walk/path/animation/turn/camera beat **in parallel** with the one before it:

```toml
[cutscene]
actors = ["vivi", "guard", "player"]
steps = [
  { actor = "vivi",  walk = "@player" },
  { actor = "guard", walk = "gate", with_prev = true },   # the guard walks WHILE Vivi walks
  { actor = "vivi",  say = "We have to go." },             # tagged say -> the window points at Vivi
  { actor = "player", animation = "surprised_1_1" },
]
```

Actor steps (each needs its `actor` tag — omitted only with a cast of ONE, where it defaults):

| step (one key each) | meaning |
|---|---|
| `walk` | a **target** to walk to — a marker/entity **name** (`"fountain"`, `"@player"`, `"@Steiner"`) or raw `[x, z]`. Uses the NPC's walk animation; blocks until it arrives; turns tight (no orbit). **Auto‑routes** around walls/characters if the straight line is blocked (see *Reliability*). Optional `speed = N`. See *Movement targets* below. |
| `path` | a **list** of targets to walk through in order — `path = ["door", "fountain", "altar"]` (names or `[x,z]`). Each leg is a straight walk, stall‑checked but **not** auto‑routed — use it to force an exact route (a plain `walk` already routes itself). |
| `teleport` | a target to **instantly** move to (name or `[x, z]`). Put it **first** to start a walk-in from off-screen. |
| `animation` | a gesture **by name** (`"glad"`, `"angry"`, `"yawn"`, …) resolved against that actor's preset model, **or** a raw numeric id. Played, then held ~40 frames (no hang on a looping clip). See *Character gestures* below. |
| `turn` | angle (`0`=south, `64`=west, `128`=north, `192`=east) — an **animated** turn (the actor plays its turn clip, stock speed), then held ~24 frames so the next beat starts facing-settled. Softlock-safe: the hold is a fixed wait, never a blocking `WaitTurn`. |
| `face_player` | `true` — turn to face the player. |
| `stand` | a clip **by name** (or id) the actor **holds** from now on: its idle becomes that clip (`SetStandAnimation`, stock's way to keep a character kneeling or sitting). An `animation` plays once and falls back to the idle; add `via` = the clip that takes the actor into the pose, played first: `{ actor = "player", stand = "hiza_2", via = "hiza_1" }` kneels and stays down, `{ actor = "player", stand = "idle", via = "hiza_3" }` gets up again (stock's own two sequences). Without `via` the pose changes at once. Give the player its idle back before the scene ends. |
| `hide` | `true` — the actor **vanishes**: not drawn, walked through by everyone, no talk prompt (`SetObjectFlags(14)`, stock's despawn idiom — the most common argument in the game's field scripts). Instant. Works on `"player"` too. The actor stays hidden until a `show` step or the room loads again. Stock's "a companion falls in behind the leader": walk the companion to `"@player"`, then `hide`. |
| `show` | `true` — the actor **comes back into view**: drawn, solid and talkable again (`SetObjectFlags(5)`, the engine's own actor default, which every kit NPC and the player carry, and stock's own "show" argument). Instant. |

**Folding a party member back into the leader: `into = true`.** On a `walk` to a character
(`{ actor = "Steiner", walk = "@player", into = true }`) the actor does not stop short: it walks INTO that
character's own spot, passing through everyone, and vanishes the frame it arrives. This is the stock game's own
idiom, in one function as stock writes it (`SetObjectFlags(7)`, the walk, `SetObjectFlags(14)`), so no `hide`
step follows it and it may run `with_prev`. The actor stays hidden until a `show` step or the room loads again.
A walk that clears a standing character's box by under 40 units is warned about (the game's walker drifts off
the straight line the build judges).

**Keeping the camera with a walker: `follow = true`.** The field camera follows only the player, so a plain
`camera` step beside a long walk glides straight to where the walker will end while he goes somewhere else on the
way. `{ camera = "Corvin", follow = true, with_prev = true }` beside Corvin's `walk` or `path` keeps the view with
him: the build emits one timed, linear pan per leg of his route (stock's own way), each lasting the leg's length
over his walk speed (30 a tick unless the walk gives `speed`). The camera holds on him at the end; a
`camera = "player"` step brings it home. Not for a walk to a character (`"@player"`) or `into` one.

**A walk must go by a stair's ends.** A leg is refused with a warning when it crosses an edge the floor does not
join: the side of a stair or ramp, a ledge. There is floor on both sides of such an edge, but the game's walker
stops against it. Put several legs in ONE `path` step to keep the walker moving; each new step is a short pause.

**A party member stepping out of the leader: `out_of`.** The reverse of `into`, for a scene that starts in the
middle of a room (a zone or a press), where the other party member cannot already be standing about. Give his
`[[npc]]` row `hidden = true` (he starts out of view and stops nobody), and in the scene
`{ actor = "Steiner", walk = "steiner_mark", out_of = "player" }`: he appears on the player's own spot, wherever
she stands, walks out to the point passing through everyone, and is solid and talkable when he arrives. Stock's
own sequence, in one function. Send him back with `walk = "@player", into = true`.

`hide` / `show` are sequential (never `with_prev`). A hidden NPC still stands in the room's NPC list: on a later
visit it is back in view at its `pos` unless its row is gated off (`requires_flag_clear` on the scene's flag), and
the build's walk router still steers other walkers round its spot. A scene's steps start only once its lock settles (after the fade-in),
so an actor hidden by the first step is drawn until then: a `hide` is for the middle or the end of a scene, not for an
actor that must never be seen (that flash is the conductor's design, not measured). Checked in the game:
`studies/aerie-campaign/checks/check_hide.py` (source repo), 14/14.

`say` / `wait` / `set_flag` / `shake` / `flash` / `sound` / `camera` also work in a cast scene (interleaved in order): a `say` **with** an `actor`
tag is attributed to that actor (its window tail points at them); untagged it's a narration line. The
scene locks control with a **control-grant spin** (it waits out the field's entry settle, then locks —
no warmup tuning needed). An NPC ends where its last `walk`/`teleport` leaves it on the first visit; on
a replay visit it's at its `pos`, so end its last `walk` at `pos` to stay consistent.

> **Migrating from the old forms (pre-beta.16):** `actor = "vivi"` → `actors = ["vivi"]` (steps unchanged
> — they default to the sole cast member); `actor = ["a", "b"]` → `actors = ["a", "b"]`; the step key
> `anim` → `animation`; `exit_warp` → `then_warp`. The build names each rename in its error message.

#### Movement targets (`walk` / `teleport` by name)

Instead of typing coordinates, give a walk/teleport a **name** so you place the point once (in Blender
or the toml) and reference it everywhere:

- **`[[marker]]`** — a named point: `name = "fountain"`, `pos = [x, z]`. Pure authoring reference (no
  in-game object). Place these visually in Blender, or list them in the toml. A marker may also carry
  a **route**: `path = [[x,z], ...]` (+ `closed = true` for a ring) — the polyline a scripted walker
  travels. The Behavior tab's **Sweep routes** (or `ff9mapkit behavior lint`) **sweeps**
  route legs for walkability offline, and `[behavior]` `patrol`/`march` verbs reference them by name.
- **`@player`** / **`@spawn`** — the player's spawn point.
- **`@<npc name>`** (or just the name) — that NPC's position, or another marker.

> **Walking *up to* a character.** A `walk` to a live object (`@player` / `@<npc>`) automatically stops
> **just short** of its collision box — you walk up to the character, you don't overlap it. (Walking
> *onto* an object stalls: the game stops a walker closer than the two collision reaches added, so the
> actor would press into the box forever.) The stop is those two reaches plus a 40‑unit margin: Vivi
> walking to the player stops 56 + 96 + 40 = 192 away. A plain `[[marker]]` / `[x, z]` is an exact point
> and is **not** offset.

```toml
[[marker]]
name = "altar"
pos = [0, -600]

[cutscene]
actors = ["vivi"]
steps = [
  { walk = "altar" },     # walk to the named point
  { walk = "@player" },   # walk to the player's spot
]
```

**Reliability — walks auto‑route; the build checks the rest.** A FF9 walk is straight‑line and
*synchronous* (the scene blocks until the actor arrives), so a blocked walk would press into the
obstacle forever and **hang the scene**. So the kit **auto‑routes**: when a `walk`'s straight line is
blocked (it crosses a wall or passes through a standing character, a solid prop or a chest), the kit
finds a route *around* the obstacle over the walkmesh (A\* + string‑pulling, staying clear of walls and of
each obstacle's box: the walker's collision reach plus the obstacle's) and walks it as a series of legs —
`walk = "goal"` just works. It only **warns** when the *target itself* is bad (off the floor, or inside an
obstacle's box) or when **no route exists at all** (e.g. a character or a chest fully plugs a corridor).
Use an explicit `path` when you want to force a specific route. (An explicit `path`'s legs are checked but
not auto‑routed.) The obstacles are the player (unless the player is the one walking), every other NPC
that can be on the field when the scene fires, and every solid `[[prop]]` and `[[chest]]`. A prop or chest
gated on a flag counts as there, because the build cannot know which flags the scene fires under; a
walk‑through prop (`collision = false`) and a held one (`attach_to`) take no room.

#### Character gestures (`animation` by name)

Every playable character has a catalog of field gestures. Pick one by name instead of a numeric id:

```
ff9mapkit animations              # list characters (vivi, zidane, garnet, steiner, freya, quina, eiko, amarant)
ff9mapkit animations vivi         # Vivi's gestures (angry, glad, jump_1, yawn, talk_3_1, ...)
ff9mapkit animations vivi -f talk # filter; add --ids to see the numeric id of each
```

Then `{ animation = "glad" }`. The name is matched against the actor NPC's `preset` (so a `vivi` actor
draws from Vivi's set). A name that doesn't exist for that character is a build error (with
suggestions), and a raw id always works.
The catalog comes from Memoria's open-source `AnimationDB` (the same source as the field registry).

**Names work for *every* actor, not just the playable presets.** An actor with a plain `model =` (or an
`archetype`), and the `"player"` actor, resolve a name against **that rig's own clips**:

* the model's **own-form** gestures first — a different form code is a different *skeleton*, and a
  one-shot played across forms poses the model wrong in-game, so a cross-form name is **refused** with
  the own-form alternatives listed (use a raw id if you really mean it);
* then the five **movement slots** (`stand` `walk` `run` `left` `right`), which are the one place a
  sibling form's clip is proven safe;
* `"player"` resolves against `[player] model` — absent means the cloned stock avatar (Zidane).

These **alias words** mean the same gesture on either kind of actor (one shared table):

| you write | it means |
|---|---|
| `idle`, `stand` | the model's idle clip |
| `walk` / `run` | the walk / run clip |
| `turn_left`, `turn_l`, `left` | turn left |
| `turn_right`, `turn_r`, `right` | turn right |

In the Workspace, an `animation` step's **Browse…** previews the clips that step's actor can actually
play (rendered frames, play/pause/scrub) and writes the name for you — it scopes itself off the same
model precedence the build uses, so what you preview is what ships.

---

## `[encounter]` (optional)

| key | meaning |
|---|---|
| `scene` | battle scene **id or `BSC_` name** (e.g. `67` or `"BSC_EF_R007"` — Evil Forest, the first/weakest battles), or the number of a battle of your own ([bring it with the campaign](CAMPAIGN_IMPORT.md#34-battles-of-its-own)). A name resolves through the catalog (`ff9mapkit scenes` lists them); an unknown one fails `lint` with did-you-mean candidates, naming the field and the key. |
| `freq` | encounter frequency `0..255` (default `255`, very often). FF9's own rooms mostly use 40 to 120; `64` is the most common. The chance also builds up as the player walks, so halving the number makes battles only somewhat rarer. |
| `pattern`, `scenes` | advanced: pattern + an explicit pool of **exactly 4** scene ids/names. |
| `battle_music` | BattlePatch song-play id (default `0` = normal battle theme). `import` auto-detects the donor field's real battle song (from the install's `BtlEncountBgmMetaData` `(field, scene)→song` map) and prefills this when it's non-default — a fork to a custom id loses the engine's own `(fldMapNo, scene)` lookup, so the kit reproduces it via the scene-keyed `Music:` line. It is a BattlePatch line, so a change needs a game relaunch. |
| `requires_flag_clear` | a story flag (a [`[[flag]]`](#story-flags--branching) name or an index): the random battles run while it is **clear** and stop once it is **set**. |
| `requires_flag` | a story flag: the random battles run only once it is **set**. Use one of the two keys, not both. |

Adding an encounter automatically adds the after-battle handler the field needs (otherwise the
player freezes on battle return) -- the same one a `[behavior]` `battle` action gets: field-BGM
resume, multi-camera restore, and the `[deathrules] on_defeat` wipe-warp check.

**Switching the battles with a story flag.** The birds on a mountain path should stop attacking once
their mother is beaten:

```toml
[encounter]
scene = 67
freq = 64
requires_flag_clear = "stormroc_down"   # birds until the Stormroc falls
```

The room checks the flag when it is entered or loaded from a save, when it comes back from a battle,
and on every frame while the player is in it, so a flag set in the room itself (for example by a
`[behavior]` `battle` action's `after` table, which runs after the room has come back from the fight)
stops the battles at once, not on the next visit. While the battles should not run the room's rate is
0, which is how the game's own rooms turn theirs off. `lint` refuses an unknown flag name, and warns
when `requires_flag` names a flag nothing in the room sets (in a campaign, a flag another member sets
is fine). The key does nothing on a block with no `scene`, and lint says so.

---

## `[[battle_bgm]]` (optional, array-of-tables)

Per-scene battle music, keyed on the **battle scene id** (not the field). Each block emits a
`Battle: <scene>` / `Music: <song>` line into `BattlePatch.txt`, which the game reads at launch, so a change needs a relaunch.

| key | meaning |
|---|---|
| `scene` | the battle scene **id or `BSC_` name** this song applies to — the same values [`[encounter]`](#encounter-optional) takes, resolved the same way (an unknown name fails `lint`, naming the row). |
| `song` | the akao song-play id (e.g. `35` = a boss/special battle theme). Integers only — a song-play id has no name catalog. |

Why it exists: FF9 picks a field battle's song by `(fldMapNo, scene)`, so a fork to a custom id loses
the donor's *scripted* (boss) battle theme — the custom `fldMapNo` isn't in the engine's map. This
block reproduces it via the **scene-keyed** `Music:` override (`BtlBgmPatcherMapper`), which wins
regardless of the field id. `import --verbatim` auto-emits one per donor `Battle()`/`BattleEx()` scene
whose real song is non-zero (the standard Battle Theme, song `0`, is the build default and is skipped).
The lines are deduped by scene across the whole mod (the patch is scene-keyed and mod-global).

⚠ An `[encounter]` with a `scene` always writes its own `Battle:`/`Music:` pair for that scene (its
`battle_music`, default `0`), and the first pair the build reaches for a scene wins, mod-wide. So a
`[[battle_bgm]]` row for the encounter's own scene is dropped (the build warns when the two songs
differ). To change an encounter's song, set `battle_music` on the `[encounter]` instead.

---

## `[[summon]]` (optional, repeatable)

*Experimental — the **hybrid** lane needs the custom `memoria-patches` engine bundle (the s58
`SfxHybridDrive` feature); `summon-deploy` refuses to arm it on stock Memoria. The **overlay** lane
is DLL-free.* Wear a stock FF9 summon's real cast — its live bones, its native camera, its damage
timing — with your **own** retargeted model, instead of the donor creature. Unlike every other
block on this page, `[[summon]]` emits **no `.eb` bytecode** — it compiles to asset artifacts (the
model, a private sequence host, optional baked clips) plus a printed engine-arm manifest. Full
narrative + the Blender round-trip: [`docs/SUMMONS.md`](SUMMONS.md) /
[tutorial 11](tutorials/11-summon-transplant.md).

```toml
[[summon]]
# --- identity: which cast, which model, which lane ---
donor      = 227                    # REQUIRED. numeric SpecialEffect id OR its name ("Bahamut__Full").
                                    #   The native cast whose live bones/camera/staging we inherit.
model      = "thomas_skinned.fbx"   # REQUIRED. your OWN retargeted mesh on the bone000..bone09N rig
                                    #   summon-rig-ref --rest clip0 exported (a path; a bare name
                                    #   resolves under the field's asset dir).
lane       = "hybrid"               # "hybrid" (the s58 drive, DEFAULT) | "overlay" (DLL-free)

# --- the mint (reuses models/mint.py's band + validator; naming is this pillar's own) ---
# id         = 6201                 # mint GEO id. default = next free id >= 6000 in your mod folder.
# name       = "GEO_MON_B0_M201"    # GEO name. default = GEO_<group>_<form>_M<id-6000:03d>.
# group      = "MON"                # silhouette-family token -> ModelType (MON=3, MAIN=2, SUB=5, ...). default MON.
# form       = "B0"                 # the FORM token in the minted name (rarely need to change). default B0.
# textures   = ["thomas_d.png"]     # explicit texture PNGs to deploy beside the FBX. default: every
                                    #   *.png already sitting next to the model file.

# --- the sequence host: a PRIVATE, stock-ABSENT effect id (never the donor's own folder) ---
# private_ef = 84                   # default = the first free one of 80, 84, 91 and the other absent
                                    #   ids. Set it: a later deploy without it can take another id.

# --- hybrid-lane engine knobs (map 1:1 onto [SfxHybrid] -- see SUMMONS.md) ---
# hide_native        = true         # -> HideNative (default true)
# hide_mask          = "0x3"        # -> HideMask (default "0x3" -- Bahamut's 2 meshes; raise for a
                                    #   donor with a different mesh count, e.g. "0x7" for 3 meshes)
# node_count         = 93           # -> NodeCount (default 93 -- Bahamut's bone count; set to your
                                    #   donor's own bone count if it differs)
# apply_column_scale = false        # -> ApplyColumnScale (default false -- writing it DOUBLES the
                                    #   creature; the node-position spread already carries the scale)

# --- optional data-path body hide (defense-in-depth for hybrid; the practical body hide for overlay) ---
# hide_meshes = ["0033B990", "0033B9D0", "0035BAD0", "0035BA90", "0034BA10", "0034BA50", "0097BD02"]
                                    #   all seven of Bahamut's body meshes (leave one out and part of
                                    #   him still shows). Mesh KEYS, spliced as HideMeshes=0x.. on the
                                    #   host .seq's PlaySFX line. Default: omitted (hybrid's HideNative
                                    #   already hides the body; overlay has no fallback, so set this there).

# --- overlay-lane-only keys (ignored when lane = "hybrid") ---
# clips   = "all"                   # which decoded donor clips to bake to .anim: "all"|"none"|index list
# staging = "donor"                 # the donor's camera and timing play, and your model stays in one
                                    #   place in the arena. To move, turn or resize it, write a
                                    #   [summon.staging] table of curves instead
```

| key | meaning |
|---|---|
| `donor` | **required unless `sequence` is set** (an ORIGINAL summon has no donor). The stock summon whose cast you inherit — a numeric `SpecialEffect` id (`227` = Bahamut) or its enum name (`"Bahamut__Full"`); resolved through a verified name→id catalog (`content/summon.py:SUMMON_DONORS`). Must be a real donor with creature content — one of the 24 stock-absent ids (see `private_ef`) is refused. |
| `model` | **required.** Your own retargeted FBX/glTF, skinned onto the `bone000..bone09N` rig `summon-rig-ref --rest clip0` exported for this donor (same names + hierarchy — renaming/reparenting breaks Unity's by-path clip binding). Smooth multi-bone weights are legal for *your* mesh (only the *donor* creature is rigid one-bone-per-vertex). |
| `lane` | `"hybrid"` (default) — the s58 drive poses your model from the donor's live per-frame bones; needs the custom engine. `"overlay"` — DLL-free: your model plays the donor's motion clips, decoded once to loose `.anim` files in your mod folder, no live bone read. |
| `id` / `name` / `group` / `form` | the mint identity, in the same ≥6000 band `[[mint]]` uses. `id` defaults to the next free id; `name` defaults to `GEO_<group>_<form>_M<offset:03d>` (reproduces `GEO_MON_B0_M201` for id 6201/group MON); `group` sets the silhouette-family token that drives `ModelType` (default `MON`); `form` is the form token, rarely changed (default `B0`). |
| `textures` | explicit list of texture PNGs to deploy beside the model. Default: every `.png` file already sitting next to the model FBX. |
| `private_ef` | the stock-**absent** `SpecialEffect` id that hosts the cast's `.seq` (and, overlay-only, the `.sfxmodel`/`FileList.txt`). **Never** the donor's own `ef{donor:D3}/` folder — a `FileList.txt`/`Model` line there silently replaces the WHOLE native cast (the donor-FileList replacement law), which is fatal to the hybrid lane. Default: auto-picked from the 24-id absent set; declare it explicitly to pin a value or to share one id across several `[[summon]]` blocks. Refused if it collides with `donor`, isn't actually absent, or already has real content. |
| `hide_native` / `hide_mask` / `node_count` / `apply_column_scale` | **hybrid-only**, map 1:1 onto `[SfxHybrid]`'s `HideNative`/`HideMask`/`NodeCount`/`ApplyColumnScale` (see [SUMMONS.md](SUMMONS.md)). The `hide_mask`/`node_count` defaults (`0x3`/`93`) are Bahamut's own values — override them for a different donor. Leave `apply_column_scale` off unless your rig's bind pose is not a clean scale-1 rest — the node-position spread already carries the donor's authored scale sweep, so applying it again doubles the creature. |
| `hide_meshes` | mesh **key** strings spliced onto the host `.seq`'s `PlaySFX` line as `HideMeshes=0x..`. Optional defense-in-depth for hybrid (`HideNative` already does the real hide); for overlay there's no engine feature to lean on, so this is the practical way to hide the donor's body. The seven keys above are Bahamut's; the kit has no list for other summons. |
| `clips` | **overlay-only.** Which decoded donor clips to bake to `.anim`: `"all"` (default), `"none"`, or an index list — **or a list of AUTHORED `.anim` file paths** (the two forms are told apart by content: all-numeric = donor indices). Authored clips are copied verbatim to `Animations/{id}/{key}.anim` with no `3DModelAnimation` line (the SFX path resolves clips by literal path), so they are recast-only. The key is the file stem when it is numeric, else a mint-band key the manifest is written from — the two can never disagree. |
| `staging` | **overlay-only.** Where your model is and how it moves through the arena (the baked clip alone carries no meaningful root travel — every axis of every stock clip stays under ~250 units). `"donor"` (default) plays the donor's camera and timing, and holds your model in one place in the arena, at its own size, turned to `(0, 180, 180)`. It does **not** follow the donor's fly-by. A **`[summon.staging]` table** instead (its presence selects curve mode) emits AUTHORED `Start`/`End` + `Movement`/`Rotation`/`Scaling` pieces + the `Animations` playlist — see [SUMMONS.md → An original summon](SUMMONS.md). Sub-tables: `[[summon.staging.move]]` / `.turn` / `.scale` (`duration`, `from`, `to`, `ease`; an omitted `from` inherits the previous piece's destination) and `[[summon.staging.play]]` (`clip`, `speed`, `repeat`). Without `play` rows, a donor's own clips play once each, in order; with them, only the clips you list play. A donor's clips are named by number: `clip = "0"`, `clip = "1"` and so on, and a name the donor doesn't have is refused. `move` is REQUIRED: without it the model would sit at the world origin. `turn` is optional: without it the kit writes `[0, 180, 180]` for the whole cast, which keeps the model upright. `scale` is optional too (the model keeps its own size). Every row needs a `duration` of at least 1. `ease` on a creature curve is `Constant` \| `Linear` \| `Sinus` \| `SinusIn` \| `SinusOut` — `Turning1`/`Turning2` are sprite-only and REFUSED (they read a `customParam` dict the FBX path passes as `null`, crashing every render frame). `anchor` = `caster` \| `target_average` \| `world` — a bare `target` is REFUSED (a multi-target cast nulls the target and every `TargetPosition*` becomes 0). |
| `sequence` | an AUTHORED `PlayerSequence.seq`, copied verbatim into `ef{private_ef}/` instead of splicing a donor's. Makes `donor` optional; nothing stock is read. The file is linted first (`summon-seq-lint`) — the engine drops an unknown operation, and ignores an unknown argument key, with no log at all. |
| `particles` | **overlay-only.** Sprite `.sfxmodel` files copied verbatim beside the manifest, so a `CreateVisualEffect: … SFXModel=Data/SpecialEffects/ef{private_ef}/<name>` line in your sequence resolves. Every `SFXModel=` the sequence names must be in this list. |
| `manifest` | the bare `.sfxmodel` file name `FileList.txt` reveals (default `creature_manifest.sfxmodel`). Must not contain a path separator — `FileList.txt`'s grammar splits on single spaces and the name resolves relative to the ef folder itself. |

**Wiring the cast trigger is a separate, existing step.** `[[summon]]` does not touch
`Actions.csv`. Set both effect numbers of the ability that should cast it to this block's `private_ef`:

```toml
[[battle_action]]
action = "Bahamut"   # the ability's name
vfx1 = 84            # the [[summon]] block's private_ef
vfx2 = 84
```

The game plays `vfx2` for the short version it often picks after a summon's first cast, and when an
ability that can hit one or many is aimed at a single target. (With `short_sequence`, set `vfx2` to
`short_private_ef` instead.) The ability table is read at launch, so deploy the field and relaunch.
`lint` **reminds** you until an ability in the same file has both numbers. The other keys of the block:
[BATTLE_DESIGN.md](BATTLE_DESIGN.md).

**`build`/`lint` only validate this block** (schema, lane, donor/`private_ef` sanity) — deploying
the model + `.seq` + DictionaryPatch line, and (hybrid lane) arming `[SfxHybrid]`, is the separate
`summon-deploy` CLI verb (`summons.deploy.deploy()`), which mutates the user's live `Memoria.ini`
on arm and needs a relaunch, and **refuses** to arm unless the deployed engine actually contains
the s58 `SfxHybridDrive` feature. See [SUMMONS.md](SUMMONS.md) for the full relaunch/recast law and
the provenance rules.

---

## `[difficulty]` (optional — enemy scaling / "hard mode")

Scales every **enemy** once per battle, at battle init. Players are never touched. Compiles into the mod's
scripts DLL (needs a C# compiler at build time — `lint` names it if missing) and loads once at title, so
**relaunch** after deploying a change. Full story: [SCRIPTS_DLL.md §12](SCRIPTS_DLL.md).

| key | meaning |
|---|---|
| `enemy_hp` | × every enemy's max **and** current HP (`0.05`–`20.0`; unset = `1.0`). Clamps at 9,999,999. |
| `enemy_attack` | × every enemy's Strength (physical). Byte stat — clamps at 255. |
| `enemy_magic` | × every enemy's Magic. Clamps at 255. |
| `flag` | optional gate: scale only while this `gEventGlobal` **bit** is set — a `[[flag]]` name or a bit index. Omit = always on. Seed it from `[startup]`/an event for a hard-mode story; toggle live with the debug menu (~) → Flags while testing. Bit clear = vanilla. |

The block is **mod-global** (one scaling hook per deployed folder): a campaign may repeat an *identical*
block on several members, but two members with *different* settings refuse at build. At least one scale must
differ from `1.0`.

---

## `[rebalance]` (optional — a global HP-damage multiplier)

Scales the **final HP-damage number** by the caster's side. Where `[difficulty]` scales enemy *stats* (which
feed the formula), this is a flat post-formula multiplier — and the only way to scale what the **party**
deals. Same Overload/scripts-DLL plumbing as `[difficulty]`: compiles at build (needs `csc`), **relaunch**
to load. Full story: [SCRIPTS_DLL.md §12](SCRIPTS_DLL.md).

| key | meaning |
|---|---|
| `player_damage` | × HP damage dealt **by players** (`0.05`–`20.0`; unset = `1.0`). |
| `enemy_damage` | × HP damage dealt **by enemies**. |
| `flag` | optional gate on a `gEventGlobal` bit (a `[[flag]]` name or index), read fresh per battle — same as `[difficulty]`. Omit = always on. |

Only **pure HP damage** is scaled (healing / recovery / MP untouched). Two honest limits: the engine clamps
damage to **9999** right after this hook unless you set `[Battle] BreakDamageLimit = 1` in `Memoria.ini`
(the kit won't force a global engine config from a mod), and the `IsDmg9999` cheat forces player damage to
9999 regardless. Mod-global, at least one scale must differ from `1.0`. Composes with `[difficulty]`.

---

## `[deathrules]` (optional — game-over rules)

Owns the **party-wipe verdict**: when the last player goes down, decide whether the game over proceeds.
Same Overload/scripts-DLL plumbing as `[difficulty]`/`[rebalance]`: compiles at build (needs `csc`),
**relaunch** to load. Full story: [SCRIPTS_DLL.md §12](SCRIPTS_DLL.md).

| key | meaning |
|---|---|
| `second_wind` | `true` = cancel the wipe **once per battle** with a party revive. Recharges each battle; a second wipe in the same battle is a normal game over. Default `false`. |
| `chance` | percent chance the second wind fires (whole `1`–`100`; default `100`). Only legal with `second_wind = true`. |
| `animation` | `"full"` (default) = the revive is the engine's own Rebirth Flame command (the same mechanism as Eiko's vanilla auto-revive) — the **full Phoenix summon** plays and the ability decides the revive HP. `"short"` = **no choreography**: the fallen party simply stands back up (the engine's death-changer revive recipe), at `revive_hp` × max HP. Only legal with `second_wind = true`. |
| `revive_hp` | `"short"` only: revive HP as a fraction of max HP (`0 < x <= 1`, floored at 1 HP; default `0.2`). The `"full"` variant's HP is decided by the Rebirth Flame ability. |
| `keep_rebirth_flame` | default `true`: Eiko's vanilla auto-Phoenix is kept (the kit transcribes the displaced engine default). `false` **removes** it — with no `second_wind`, wipes become strictly final (hardcore). |
| `flag` | optional gate on a `gEventGlobal` bit (a `[[flag]]` name or index). Bit clear = **fully vanilla** — Eiko's auto-revive still fires even with `keep_rebirth_flame = false` (the rule is asleep, not half-applied). Toggles **live**: the next wipe obeys the new state. Omit = always on. |
| `on_defeat` | inline table `{ warp_to = <field id>, hp = 0.2, gil_loss = 0.1, flag = ... }`: instead of a game over, the fallen party revives at `hp` × max (quietly — no summon, no get-up; the battle ends instantly), optionally loses `gil_loss` × its gil once, and the field's after-battle handler warps to **the last `[field] outpost = true` field the player entered** — or to `warp_to`, the fallback for a wipe before any outpost. In a campaign `warp_to` is a member's id or one of the game's own fields: `lint-campaign` reports any other, and `reid` moves a member's id. The same keys may stand in a `[deathrules.on_defeat]` section. With `second_wind` too, the wind fires first; spent / a failed roll falls through to the warp. `flag` overrides the kit-reserved wipe-marker bit (8508). Works on **verbatim forks** too (the check prepends into the donor's existing after-battle handler). ⚠ Every field where a battle can happen — kit `[encounter]` fields, fields whose `[behavior]` fires a `battle`, *and* battle-donor verbatim forks — must carry the identical `[deathrules]` block (the build warns about gaps — an uncovered field's wipe revives + flees but can't warp). |

Mod-global like its siblings; the block must change *something* (`second_wind = true` and/or
`keep_rebirth_flame = false`). Fail-safe by construction: any runtime hiccup degrades to a vanilla defeat,
never a canceled game over with nobody revived.

---

## `[lowhp]` (optional — the LowHP threshold)

Reparameterizes when a player counts as **"HP is low"** (vanilla: at or below **1/6** of max HP): the point
where the HP number turns **yellow** and the engine's `LowHP` status applies — the status that HP-is-low
supporting abilities and AI key on. Same Overload/scripts-DLL plumbing as its siblings: compiles at build
(needs `csc`), **relaunch** to load. Full story: [SCRIPTS_DLL.md §12](SCRIPTS_DLL.md).

| key | meaning |
|---|---|
| `threshold` | the LowHP fraction of max HP — a `"N/D"` string (kept exact; denominator ≤ 100) or a number in `(0, 1)` (snapped to the nearest ≤ 1/100-granularity fraction). Required; `1/6` refuses (that's vanilla). The comparison is exact integer math, the same shape as the engine's. |
| `flag` | optional gate on a `gEventGlobal` bit (a `[[flag]]` name or index). Bit clear = the vanilla 1/6. Toggles **live** (the check runs on every HP/MP change). Omit = always on. |

Players only, like vanilla; the MP color rule (yellow at ≤ 1/6 max MP) is untouched. Mod-global; a wipe
rule this is not — a unit at 0 HP is dead before this check runs.

---

## `[music]` (optional)

| key | meaning |
|---|---|
| `song` | field BGM song-play id (e.g. `9` = Vivi's Theme). Plays on entry, and resumes after battle if there's an encounter. |
| `file` | **your own track**: a path to an audio file (wav/mp3/ogg/flac/… — anything ffmpeg decodes), relative to this `field.toml`. The build transcodes it to Ogg Vorbis, adds it to the game's songs and wires the field to play it. **Its song number is the room's own field id**, so it never meets another room's song, and another room can play it with `song = <that id>`. (A fork deployed in place of a real field, whose id is below 4000, gets 10000 + the id.) Needs `ffmpeg` on PATH (or `$FFMPEG`). Only consulted when `song` is **absent** — if both are set, `song` wins and `file` is ignored. Custom audio loads at game **startup**, so hear it after a restart (~ reload isn't enough). |
| `loop_start` | with `file`: the loop point, in **samples**. Blank = the whole track loops. |
| `loop_end` | with `file`: the loop end, in samples. Blank = the track's end. |
| `stop` | **synthesize fields only.** `true` force-stops whatever field/battle BGM is currently resident on room entry — `RunSoundCode(265, 0xFFFF)` (`FF9SOUND_SONG_STOPCURRENT`), prepended as the literal first instruction of Main_Init. Kills the carried-in track from the *previous* field/battle unconditionally (no song id needed — it doesn't matter what was playing). Composes with `song`: `stop` fires first, then this field's own `song` (if any) starts on top. Without it, a field with no `song` of its own inherits whatever was already playing — FF9's normal resident-BGM behavior, which is usually what you want, but not for a field that must be silent (e.g. a `battle_music = -1` bench). |

Works on **synthesize** *and* **verbatim** forks, by different mechanisms:

- **Synthesize** (from-scratch field): appends a tiny init entry `{RunSoundCode(0, song); return}` and activates it on room entry (+ a tag-10 copy so it resumes after battle).
- **Verbatim fork**: **REPLACES** the donor's own field BGM in place. Every immediate field-BGM `RunSoundCode` of the donor's song — both the **PLAY** (`code 0`) *and* the **LOAD** (`code 1792`), in Main_Init and any after-battle/tag-10 resume — is rewritten to `song`, a length-preserving operand swap. Rescoring the LOAD is essential: patch only the PLAY and the engine keeps the *old* song resident and keeps playing it. The new track replaces, never stacks. A call referencing a *different* song id (a cutscene track, an SFX) is untouched. If the donor is silent or scores its BGM by a computed value (no immediate `RunSoundCode(0, song)`), there is nothing to replace — the build errors and `lint` flags it (author a synthesized field to *add* music to a silent room).

## `[behavior]` (optional — behavior TREES compiled to field bytecode)

Give named `[[npc]]`s real AI — patrols, notice-and-chase, mutual combat, flee-at-low-HP,
alarms, wandering — as **priority-ordered branches** compiled to pure field bytecode (zero DLL,
runs on stock Memoria). Full guide: [BEHAVIOR.md](BEHAVIOR.md). Offline tools:
`ff9mapkit behavior compile|lint|view <field.toml>`.

```toml
[behavior]
warmup = 45                                    # frames after field entry before anyone wakes
alternators = [{ name = "shift", frames = 400 }]   # a flag that FLIPS every N ticks (patrol shifts)
public_flags = ["raid"]                        # set from OUTSIDE (a [[choice]] lever); indices
                                               # print at build + `behavior compile`

[[behavior.unit]]
npc = "guard"                                  # binds to a named [[npc]]
hp = 5                                         # optional: an HP byte (enables swing_at/die)
speed = 40                                     # default walk speed

  [[behavior.unit.branch]]                     # branches in PRIORITY order; each tick the
  when = [{ hp_le = 0 }]                       # first branch whose conditions ALL hold
  do = { die = true }                          # selects its action

  [[behavior.unit.branch]]
  when = [{ near = ["player", 400] }]
  do = { chase = "player", speed = 65 }        # per-action speed applies MID-walk

  [[behavior.unit.branch]]                     # the last branch: unconditional, a static feed
  do = { patrol = "ringA" }                    # a [[marker]] with `path=` — the SAME route
                                               # the layout probe sweeps for walkability
```

**Condition verbs** (each `when` row = one dict): `hp_le` / `hp_gt` (int = own HP, `["unit", n]`
= another's) · `near` / `not_near` (`[target, r]`; target = a unit or `"player"`; Chebyshev) ·
`near_point` / `not_near_point` (`[point, r]`) · `flag` / `not_flag` / `any_flag` · `active` /
`not_active` (a unit lives) · `any_near` (`[[units...], r]` — the watcher idiom, actives gated) ·
`any_active` (`[units...]`) · `time_below` / `time_above` (remaining seconds on the field-level
`timer = <seconds>` countdown HUD — timed wave bands) · `counter_ge` / `counter_le` /
`counter_eq` (`["counter", n]`) · `table_ge` / `table_le` / `table_eq` (`["table", index, n]`;
`index` = an int or a **counter name** — a runtime-computed table lookup) · `on_floor` (a walkmesh
floor index or an OBJ floor NAME, or a list of up to 8; optional `who` = `"player"` / a unit / a class
member, default the row itself) · `same_floor` / `other_floor` (`"who"` — both floors known and
equal / different). Floors read the engine's own walkmesh floor through ticker mirrors; UNKNOWN (−1:
warm-up, not spawned, dead, pathing off) is never a floor, and `not_*` floor forms are refused —
see [BEHAVIOR.md § Floors](BEHAVIOR.md#floors--on_floor--same_floor--other_floor).

**Action verbs** (the `do` dict: one verb + its options): `walk_to` / `hold` (point; `speed`) ·
`chase` (target; `standoff` — pursuers stop short, never phase onto the target — `speed`) ·
`patrol` (loops its points) / `march` (walks them ONCE and holds the last; both: a route-marker
name or an inline point list; `arrive_r`, `speed`, and `route = "auto"` — at build time any leg
the walkability sweep finds off-mesh is re-routed through the walkmesh pathfinder, detours
spliced in, clear legs untouched; walls-only, 8-point ceiling — see
[BEHAVIOR.md](BEHAVIOR.md)) · `flee` (threat; `to` = refuge points in
priority order — the first the threat is NOT within `avoid_r` of; `speed`) · `wander` (centre;
`radius`, `every` = ticks between random re-targets, `speed`, `seed` = N — targets from a private
seeded [roll stream](BEHAVIOR.md#roll-streams--seeded-randomness-you-can-predict), the same sequence
every entry) · `swing_at` (a unit with `hp`;
`damage`, `interval`) · `die` (`true`, or a **counter name** — `die = "kills"` bumps that
counter once) · `battle` (a battle SCENE id — a REAL fight, one-shot per
field load by construction; the build auto-installs the SAME after-battle Main_Reinit an
`[encounter]` gets -- BGM resume, multi-camera restore, `[deathrules] on_defeat` wipe-warp; use a
stock scene = no BattlePatch) · `award` (gil int; `+ item`/`count` — pays the
player EXACTLY ONCE via the event-Once lane; requires `once` on the branch) · `announce`
(a text line, minted into the field's `.mes`) / `announce_npc` (reuse that NPC's own
`dialogue` line).

**Branch extras:** `once = "name"` / `cooldown = frames` (sticky decorators — `once` fires
through one engagement then latches forever; `cooldown` re-arms N ticks after the behavior
*ends*). Exception: **`once` over an `announce` is an EVENT** — it fires the line once and
releases the branch immediately (edge-latched request lane), because announce conditions are
usually monotonic and a sticky hold would starve every branch below forever.
`raise_flags` / `clear_flags` (flag writes ride the selection — the alarm mechanism).
`adjust = { counter =|table = + index =, by =, clamp = [lo, hi], every = }` — a CLAMPED
numeric write applied while the branch is selected (one row or a list; `clamp` is
mandatory; `index` is an int or a counter name — the computed-index write; `every` = a
byte rate divider, 0 = every selected tick; refused on `engage` branches). See
[BEHAVIOR.md § Adjust and drift](BEHAVIOR.md#adjust-and-drift--the-numeric-write-lane).
`roll = { stream =, counter =, range = [lo, hi] }` — draws once from a declared roll stream into a
counter (`lo + S % n`, n = 2..256), run before the branch's `adjust`. Refused unless the branch rides
the edge idiom: its `when` requires a public flag this branch clears and nothing else raises or
clears. A `roll` inside `when` is refused.
A `point` anywhere is `[x, z]` or a marker/NPC name. Everything resets on field reload.

**Brains + classes:** `brains = true` in `[behavior]` moves each unit's branch logic into its
own coroutine entry (identical semantics, headroom for very large rosters — see
[BEHAVIOR.md](BEHAVIOR.md#brains--true--the-per-unit-brain-backend)). With brains on, a
`[[behavior.unit]]` row may bind `npcs = ["kn0", "kn1", ...]` (+ optional `class = "name"`)
instead of `npc =`: **one row's branches drive every listed NPC through ONE shared brain**,
with per-member state (posts, targets, latches, the engage register) strided automatically.
Class rows take the unit vocabulary (feeds, `engage`, `swing_at`, `hold_ground`, `die`, sticky
`once`/`cooldown`) **and the one-shot family** (`battle`/`sfx`/`flash`/`stop_timer`/`announce*`,
with once-PER-MEMBER latches); only the payout verbs (`award`/shop) refuse a class row (once per
member would be N payouts), and a class name cannot be a condition target — name a member.
`hp`/`speed`/`pooled`/`pool` apply to every member; `speeds = [..]` (mutually exclusive with
`speed`) gives each member its OWN walk speed — a class feed with no `speed=` then walks every
member at its preset, so marchers keep their anti-lockstep jitter.

**Pooled units (runtime activation):** `pooled = true` on a `[[behavior.unit]]` keeps its NPC
**out of the field at boot** (the entry is seated dormant — no spawn, no reveal flag needed) and
puts it in a named `pool` (default `"pool"`). Each pool gets a **spawn-request flag** (index
printed at build + `behavior compile`): wire a `[[choice]]` row's `set_flag = [<index>, 1]` to
it, and the next never-spawned unit of that pool **materializes at the player's feet** — the
press-time position becomes its *placement post*. The companion action verb `hold_post = true`
(a valid unconditional fallback) holds that post, so `pooled` + chase/swing branches +
`hold_post` = a **placement defender**: it guards wherever you dropped it and returns there
after a fight. One spawn per request; an exhausted pool consumes the request silently; a died
pooled unit does not respawn; field reload refills the pool. A pooled unit's NPC may not carry
`requires_flag` (the build owns its non-spawning) or be a prop `attach_to` target.

```toml
[[behavior.unit]]
npc = "recruit0"
hp = 4
pooled = true
pool = "recruits"                              # spawn-request flag index prints at build
  [[behavior.unit.branch]]
  when = [{ hp_le = 0 }]
  do = { die = true }
  [[behavior.unit.branch]]
  when = [{ active = "raider" }, { near = ["raider", 250] }]
  do = { swing_at = "raider" }
  [[behavior.unit.branch]]
  do = { hold_post = true }                    # hold wherever the player placed me
```

**Pool economy (`[[behavior.pool]]`):** `name` (a pooled unit's pool) + optional `price`
(gil-gated hires: `RemoveGil` compiles into the activation block and charges ONLY on an
actual spawn — broke or pool-empty consumes the request free) + optional `button = true`
(or a PSX button-mask int): a press-anywhere hire poller. `button` requires an explicit
`request_flag = N` (a GLOB bit outside the behavior blackboard band) and a PARKED zone
`[[choice]]` — its zone far off-mesh, its Hire row `set_flag = [N, 1]` — which the build
matches by that flag and the poller opens remotely. Every pool also publishes a
**`pool.<name>.hireable`** flag (ticker-refreshed: affordable AND not sold out) — put it in
the Hire row's `requires_flag` and the row vanishes instead of lying "Deployed!". See
[BEHAVIOR.md § Price and the buy-anywhere button](BEHAVIOR.md#price-and-the-buy-anywhere-button).

**Data tables (`[[behavior.table]]` / `counters` / `[[behavior.schedule]]`):** named int
arrays in the save's `gScriptVector` (the engine's 0xD3 computed-array-indexing lane),
**re-seeded at every field entry** — deterministic per-session state. `[[behavior.table]]`:
`name`, `values` (1..64 ints, ±26-bit), optional `id` (vector id; default allocates from
1000; never inside the reserved band 6000000..7999999), optional `persist = true` — a
**persistent table**: NOT re-seeded, but guarded (it seeds only when stale — New Game, a lost
Memoria extra save file, a rename or length change), so play's writes survive field entry and
save/load. A persistent table REQUIRES `id` in 6000000..6999999 (its save-global identity;
T + 1000000 holds its guard word) and values within ±1000000. See
[BEHAVIOR.md § Persistent tables](BEHAVIOR.md#persistent-tables--state-that-survives-the-save). `counters = ["wave", "kills"]`: runtime cells seeded 0 — read them with the
`counter_*` verbs, bump one with `die = "<counter>"`. `[[behavior.schedule]]`
(`counter` + `table`; needs `timer =`): THE WAVE CLOCK — `counter += 1` while the countdown
HUD sits below `table[counter]`; when the counter walks off the table's end the read fails
soft to 0 and the clock stops itself. Wave bands become data instead of unrolled
`time_below` branches. See [BEHAVIOR.md § Data tables](BEHAVIOR.md#data-tables-counters-and-the-schedule-clock).

**Roll streams (`[[behavior.stream]]`):** a seeded generator in one vector cell
(`x' = 236·x mod 65537`, full period). Keys: `name` (`[A-Za-z0-9_]+`), `seed` (REQUIRED,
1..2147483647 — hashed with the name to the start state; never time-seeded), optional
`persist = true` + `id` (REQUIRED with persist, 6000000..6999999; guarded like a persistent table,
so a reload cannot re-roll it; without `persist` the stream re-seeds at every field entry and `id` is
refused). Drawn by a branch `roll`; every declared stream must be drawn; v1 ticker only (not on
class rows or `brains = true`). The build prints each stream's start state and first states — the
offline oracle. HUD source `"stream:<name>"` shows the state (and `"floor:<who>"` a walkmesh-floor
mirror, [BEHAVIOR.md § Floors](BEHAVIOR.md#floors--on_floor--same_floor--other_floor)). See
[BEHAVIOR.md § Roll streams](BEHAVIOR.md#roll-streams--seeded-randomness-you-can-predict).

**Drift (`[[behavior.drift]]`):** a field-level periodic clamped write — the metabolism
lane (need decay, regeneration, upkeep). Keys: one target (`counter =` | `table =` +
`index =`), `by =` (signed delta), `clamp = [lo, hi]` (mandatory), `every =` (REQUIRED,
1..30000 frames — the Int16 timer seeds to `every` at entry, so the first write lands one
full period in), optional `flag =` (gates the WRITE, not the cadence; must name a flag an
alternator/public flag/`raise_flags` raises — a never-raised gate refuses at build).
Drift runs with the ticker's clocks, independent of any tree's selection — the selector
fires ONE branch per unit per tick, so decay as branches would compete; as drift rows it
just ticks. All operands (and every seed of an adjusted table) are fenced to ±10^6: the
26-bit CalcStack wraps an overflow silently mod 2^26 (a wrong value, never an error), so the fence is hard.

**Pick (`[[behavior.pick]]`):** every ticker pass, write into counter `into =` the INDEX of table
`table =`'s lowest cell (`mode = "min"`, the default) or highest (`"max"`) — ties keep the lower
index, so table order breaks them. Runs after drifts and scans, before the trees. Gate branches on
`counter_eq = [into, i]` ("serve the most urgent need"). `into` is overwritten every pass, so it must
be a declared counter nothing else writes (no scan, schedule, drift, `adjust` or `roll`). See
[BEHAVIOR.md § Picks](BEHAVIOR.md#picks--argmin--argmax-over-a-table).

## `[chocobo]` (optional — Chocobo Hot & Cold prize pool & timer)

Re-author the **Chocobo Hot & Cold** minigame's dig **prize pool** and **timer** on a **verbatim fork
of a forest field** — 2950 (Chocobo's Forest), 2951 (Lagoon) or 2952 (Air Garden). Start from an
export of the field's real pool, then edit values:

```
ff9mapkit chocobo-export 2950        # or: ch_fst, or a path to your fork's field.toml
```

paste the printed block into the fork's `field.toml`, and change the slots you care about:

```toml
[chocobo.tuning]
timer = 120              # in-game seconds = timer * difficulty + 1  (vanilla 60)

[[chocobo.prize]]        # slot 12 -- tier 4
slot = 12
item = "Elixir"          # what this slot awards when the RNG lands on it
```

| key | meaning |
|---|---|
| `[chocobo.tuning]` `timer` | the game-clock seed (seconds; the engine shows `timer * difficulty + 1`). |
| `[[chocobo.prize]]` `slot` | which of the **35 prize slots** (the export lists them all, tier-annotated). |
| … `item` | award an item, by name or id (`"Elixir"`, `239`). |
| … `gil` | award gil instead (1–28999) — paid out immediately at the dig. |
| … `nothing = true` | the dig finds nothing. |
| … `value` | raw escape hatch (the engine routes `<1000` = item id, `1000+N` = N gil, `30001` = nothing). |

Slots you **omit stay vanilla**; applying an unedited export is byte-identical. Because the game reads
one runtime prize variable for the award **and** the *"You found X!"* popup **and** the end-of-game
tally, a slot edit changes all of them together — the popup can never announce a different item than
you receive. Drop **odds** and dig-spot **coordinates** are not on this lane (they live in RNG jump
tables / coordinate formulas). Only meaningful on a **verbatim** forest fork (`lint`/Check flags it
elsewhere); deploy **in-place onto the real field id** (e.g. `ff9mapkit deploy <field.toml> --id 2950 --text-block 945 --apply`, or the Build tab's **In-place** destination) to keep the
minigame's engine-drawn HUD.

**In the Workspace app:** expand a forest fork's **Script (verbatim .eb)** node — a
**Chocobo Hot & Cold — prizes & timer** entry appears at the top (only on the three forest fields; hidden everywhere
else). It opens a form with the timer and all 35 prize slots grouped by tier; **Edit…** on a slot picks
Item / Gil / Nothing, each change dry-run-validated before it's written into the `[chocobo]` block.
