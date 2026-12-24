# Overworld recipes — the proven command sequences

> **In the Workspace:** **Maps ▸ World** ▸ **Edit the map** does most of this on a deployed overworld;
> [tutorial 16](tutorials/16-custom-continent.md) shows which steps still need the command line.
> This page is the command-line recipe book.

The overworld pillar's working recipes, lifted from the shipped
[`examples/continent-v1`](../examples/continent-v1/README.md) build. Read the
`authoring-ff9-overworld` guardrails first if you are editing coasts or anything
under a spawn — bad geometry under the player bricks the save silently.

All of these need the custom engine bundle (the `WorldMeshOverride` patch); the
overworld lives in its own stacked mod folder (`FF9CustomMap-world`) so campaign
deploys cannot wipe it.

## Apply loop (~1 second, no relaunch)

Geometry edits apply via the world-scene rebuild — press `~ → Go → "Reload
overworld on a state"` (on the world map), or exit to any field and return. The rebuild re-reads every
loose `.ff9mesh` override from disk (playtest-proven 2026-08-04; `Memoria.log`
prints a `[WorldMeshOverride] loaded` line per block each time). RELAUNCH only
for: a new DictionaryPatch/BattlePatch line, a `Memoria.ini` FolderNames change,
or an engine DLL rebuild.

## A continent from real coast pieces (the flagship path)

```bash
py -m ff9mapkit world-fuse continent_v1.toml --mod-folder FF9CustomMap-world --dry-run
```

```bash
py -m ff9mapkit world-fuse continent_v1.toml --mod-folder FF9CustomMap-world
```

```bash
py -m ff9mapkit world-minimap --mod-folder FF9CustomMap-world
```

Validate first (`--dry-run`), deploy, then refresh the big map. (In the Workspace these are
**Maps ▸ World**'s **Deploy a world layout…**, which checks before it writes, and **Edit the map** →
**Redraw world map**.) To carry a real coast onto open ocean in another ground family, add `--ground`
to an ordinary `world-transplant`: the target cell, the donor block, and the family. This one carries the
proven beach island (7,17) onto cell (3,18) as desert:

```bash
py -m ff9mapkit world-transplant --mod-folder FF9CustomMap-world --cell 3,18 --donor 7,17 --ground desert --dry-run
```

Drop `--dry-run` to deploy. A donor with a beach retiles only to a ground with a measured sand family, which
today means desert: `--ground snow` on (7,17) is refused (`'snow' has no measured sand family`). A family whose
cliff wall stock never puts on the open sea (scrub, brush, dunes, canyon) is refused on a donor with sea cliffs.

## A real river on a new island

`world-river` carries a stock river whole onto open ocean: its banks, its bridge,
the beached cove it runs into and the island in that cove, every byte as the game
ships it. A kit island is minted round them, joined at the two cliff columns and
knitted to the open sea across the cove's mouth. Check first, then deploy:

```bash
py -m ff9mapkit world-river --mod-folder FF9CustomMap-world --at auto --dry-run
```

```bash
py -m ff9mapkit world-river --mod-folder FF9CustomMap-world --at 512,128
```

`--at` is a translation in world units, with no rotation, and it moves whole 64u
blocks. `512,128` is the placement played in game; `--at auto` picks the nearest
open-ocean spot that no folder in the stack already overrides. Write a negative
offset with `=`, as in `--at=-1024,0`.

The dry run runs every gate, the written-bytes audit included: it writes the island
to a temporary folder outside the install, audits it there and deletes it. A real
run deploys exactly those audited bytes through the same ledgered, backed-up write
as every other world verb, then mirrors them to disc 4. It refuses rather than
overwrite, and names the gate: `T0`/`T1` (the placement), `B1` (a target cell is
not open ocean, or a stacked folder already overrides it), `W1` (the water seam),
and the geometry gates `J1`-`J4` and `G1`-`G6`. Deploying again at a new `--at` does not move
the river: it makes a second one. To move it, give the placement it is at now with `--move-from`:

```bash
py -m ff9mapkit world-river --mod-folder FF9CustomMap-world --at DX,DZ --move-from 512,128 --dry-run
```

Every gate judges the new placement as if the old river were gone, so the two may overlap. Only when every gate
is green is the old river taken out (parked and ledgered, as `--remove` does) and the new one deployed; a refused
move changes nothing. Drop `--dry-run` to do it. In the Workspace this is **Edit the map → Move the river**: click
where it goes, and the card runs the same check.

To take a river back out, or to redeploy it at the same spot, remove it first with
the placement the deploy printed:

```bash
py -m ff9mapkit world-river --mod-folder FF9CustomMap-world --at 512,128 --remove
```

`--remove` deletes only files whose bytes the folder's deploy ledger says `world-river`
wrote on those cells at that placement, on disc 1 and the disc-4 mirror. It parks each
one beside itself as `<name>.bak-<time>` first. It is all or nothing. A hand edit,
another verb's file, or another placement's file on those cells refuses `R1`, and
nothing is removed. Cells that hold nothing refuse `R0`. Other folders in the stack
are never touched, and the next deploy still refuses them. Add `--dry-run` to list
what would go. Then run the ordinary command again to redeploy.

v1 ships one river, `cluster-c`, the lowland river and its cove (`ff9mapkit
world-donors --class river`). Its source ends in open lawn, and the verb warns and
prints where. In the original map every river rises at the foot of the mountain or
escarpment it was born at. This one was born at the continent's escarpment, which the
kit cannot carry. Don't put a `world-mountain` at the source: it is not the original
map's form, and it will not seat that close to the banks. Leave the lawn as it is: a
`world-forest` canopy does not fit on this narrow island either. Afterwards refresh the big
map with `ff9mapkit world-minimap` (in the Workspace: **Maps ▸ World** → **Edit the map** →
**Redraw world map**). To look before the game does, deploy into an
absolute scratch folder (`--mod-folder C:/path/to/scratch`) and render it with
`world-render --mod-root` (below).

A river can also be one row of a `world-fuse` recipe. It runs the same pipeline as the
command, so it writes the same bytes:

```toml
[[river]]
donor = "cluster-c"   # the default
at = [512, 128]       # "auto" only with --dry-run: copy the placement it prints into at
apron = true          # the default; area = N as --area
```

The row belongs to the first tier, with `[[island]]`, so a later `[[mountain]]`,
`[[forest]]` or `[[hill]]` row reads the island it minted. The relief verbs read and
write across the world's x seam (between columns 23 and 0), where the 512,128 island
sits, so the default `reach` works there. A dry run deploys nothing, so a relief row aimed at
the river island fails there and says why. A river row never builds over another
deploy, `--allow-overwrite` or not. To re-run a recipe, take its river out first with
`world-river --remove --at DX,DZ`: the ledger records that the rows came from
`world-river`'s pipeline, so the removal owns them although `world-fuse` wrote them.

## An island of your own shape

`world-island` rolls a seeded shape of a radius. To choose the shape yourself, draw it: give the corners of the
island you want, in order round its coast, in world coordinates.

```bash
py -m ff9mapkit world-island --mod-folder FF9CustomMap-world --sketch "672,-658 702,-638 712,-608 702,-578 672,-558 684,-582 690,-608 684,-634" --seed 7 --dry-run
```

That is a crescent. The corners are only the massing: the coast between them is rounded, then given the same
undulation and ripple the rolled islands have, and `--seed` picks the wobble. Three to 48 corners; `--sketch @file.txt`
reads them from a file. Everything else is the ordinary island: the same cliff wall, the same grass, every gate. A
sketch is refused, with the reason, when its coast crosses itself, when a neck is too thin to hold ground, or when it
is too straight or too crumpled to read as a stock coastline. `--radius` and `--lobes` do not apply to a sketch.

A drawn island can be up to 900u across. Big ones take a while to mint: a check takes about 7 seconds at 400u, 10 at
600u and 20 at 900u, and an Accept about one and a half times that. Keep the coast off block (3, 9): the engine loads the
Water Shrine's block in an order of its own, so the mint refuses it, on a blank world too.

In the Workspace, the World tab's **Edit the map → Add an island** card has the same choice: set its shape to
**Draw the coast** and click the corners on the map. From the third click the ghost is the coast the island will
have; drag it to move the whole sketch, and **Undo corner** takes the last click back. The card says how long its
check and its Accept will take for the coast you drew.

A rolled shape can be refused too, most often because a deep corner stands the cliff wall near vertical. The card
says so as soon as you place it, and **New shape** only rolls shapes that pass.

## An enterable place: a town, a tower, a cave mouth

`world-landmark` places an entrance from three plain facts: where it stands, the field it enters, and its name.

```bash
py -m ff9mapkit world-landmark --mod-folder FF9CustomMap-world --at 976,-976 --enters 6500 --name "Waystation" --dry-run
```

The dry run prints the whole plan in words. Pick an open, walkable spot: where much of the cell is river or cliff
the plan ends in `!! POOR SPOT` with the blocked share, because the party can be trapped there. `976,-976` plans
clean; `400,-464` reads 39% blocked. Run it again without `--dry-run` to place it, then relaunch the game:
world scripts and names are read at launch.

- **A custom field** (one you deployed) gets the game's own approach nameplate, "Waystation" and "Enter with [X]",
  on the next free nameplate case. The name reads "?" until the first visit, as a stock town's does. Leave `--name`
  out and the place waits for Confirm under a "!" instead.
- **A stock place** (`--enters 300` is the Ice Cavern; `world-locate` lists them) rides the game's own entrance,
  with its own name.
- **A field no loaded mod folder registers is refused.** A warp to it would be a black screen; deploy the field
  first.
- **`--building tower.obj`** stands a model there: seated on the ground, its footprint blocked so the party stops at
  its wall. Where the block already has an object of its own, the model is kept out of the walkmesh for you.

`--at` picks the 32-unit cell that holds the point. The trigger tiles are a cluster round the point, kept inside that
cell, so a point near a cell's edge gets a smaller cluster pulled a little inward; the plan says so. One mod folder
owns the world's scripts: if another folder the game loads already ships them, the verb names that folder and
refuses, because a second copy would hide the first.

```bash
py -m ff9mapkit world-landmark --mod-folder FF9CustomMap-world --list
```

lists the landmarks a folder holds, and

```bash
py -m ff9mapkit world-landmark --mod-folder FF9CustomMap-world --remove --name "Waystation" --dry-run
```

says what taking one back out would undo (drop `--dry-run` to do it; `--at WX,WZ` names it by a point in its cell
instead). Removal takes the trigger out of every world script, clears the event bits from its tiles and frees its
name, so the nameplate case can be given to the next place. A script or name table left exactly as the game ships
it is deleted from the folder. If the block also carries a building, add `--keep-building`: the entrance goes and the
building stays as scenery, because what the ground under it looked like before is not on record.

In the Workspace this is **Edit the map → Add a landmark**. Click the ground, pick the field it enters (the list
holds the custom fields your mod folders register), type a name, and pick a building if you have one. The card shows
the plan; **Place it** asks first, because a landmark is written into the folder itself and not into a draft (a draft
carries the map's shape, not the world's scripts). Click a cell that already holds a landmark and the card offers
**Remove it**.

`world-entrance` remains for the cases this verb does not cover, with every option exposed.

## Random battles on land you made

Land minted on open sea is the safe road: no random battles. `world-fights` gives a landmass its own, from a point on
it. It needs the Dream World IX engine (patch s176).

```bash
py -m ff9mapkit world-fights --mod-folder FF9CustomMap-world --at 106,-106 --catalog
py -m ff9mapkit world-fights --mod-folder FF9CustomMap-world --at 106,-106 --like 0 --rate often --dry-run
py -m ff9mapkit world-fights --mod-folder FF9CustomMap-world --at 106,-106 --scenes 306,360
```

The land is every 32-unit cell of the folder's own ground joined to the point (`--list` shows a folder's sets). Name
the fights one of two ways:

- **`--like AREA`** copies the game's own fights of the region with that area (the ~ menu's `area` there) on your
  land's kind of ground. `--catalog --at` lists the regions that have fights on it, with their monsters. A region's
  Friendly Monster is left out: it belongs to its sidequest.
- **`--scenes A,B,..`** names one to four battle scenes yourself, stock or a battle a loaded folder registers.

`--rate` says how often: `rarely` (half as often), `normal` (as often as the game's plains; the default), `often`
(half again), `very-often` (twice), or a ratio 0-255. The fights are one line of the folder's
`StreamingAssets/Data/World/Encounters.txt`, which the game reads at every world load: re-enter the world map, no
relaunch. `--remove --at WX,WZ` takes a set out and the land is the safe road again. `--disc 9` sets fights on a
blank world's land.

In the Workspace this is **Edit the map → Set the fights**. Click your land; the card draws its cells, lists the
regions with fights on its ground and the battles you can pick on their own, and how often. **Set the fights** asks
first, because the line is written into the folder itself, not a draft. Click land that has fights and the card says
them back and offers **Take them out**.

## A blank world of your own

A blank world is a third overworld that starts as open sea, for land you make yourself. It runs only on the custom
engine bundle. In the Workspace, open **Maps ▸ World**, open the folder box and pick **Start a blank world in
<folder>…**; it asks first, then registers the world. From the command line:

```bash
py -m ff9mapkit world-blank --mod-folder FF9CustomMap-world --dry-run
```

Drop `--dry-run` to write it. That registers world **9013** in the folder: a `WorldScene 9013 WORLD13` line in its
`DictionaryPatch.txt`, and the world's script, a copy of the game's own WORLD11 dispatcher, in every language.
`--id` picks another id in 9013-9099 (world ids are global across mod folders, so one another folder registers is
refused) and `--name` its script's name. Relaunch the game once so it reads the new line. `--status` says what a
folder holds, and `--remove` takes the registration and the script copies back; the world's land stays.

Its land lives apart from the game's own world, under the folder's `FF9_Data/WorldMap/Disc9`; every world verb
writes there with `--target-disc 9` (below). A field enters it with `[[gateway]] to = "worldmap", world = 9013,
arrive = [x, z]`: with no arrival point the party lands at WORLD11's default spot, which here is open sea.

### The way out of a blank world

On a blank world (`world-blank`, world 9013) a landmark is its way out: the party stands on it, a "!" appears, and
Confirm enters a field of your own.

```bash
py -m ff9mapkit world-landmark --mod-folder FF9CustomMap-world --disc 9 --at 792,-680 --enters 30951
```

`--disc 9` means the blank world this folder registers. The trigger goes into that world's own script only (its
copy of WORLD11, in every language), and the tiles into its own ground; the game's own world is not touched and
nothing is mirrored to disc 4. It stands on land you made there, after it is promoted: open sea is refused. It
enters a field you deployed (a stock place belongs to the game's own world), with no nameplate and no building yet.
`--remove --disc 9 --at WX,WZ` gives the blank world's script back exactly as it was. With a door into the world
(`[[gateway]] to = "worldmap", world = 9013, arrive = [x, z]` in the same field) the two make a round trip. No
relaunch: the World tab's **Show in game** (or entering the world again) re-reads the blank world's script and ground.

In the Workspace, pick **<folder> · blank world 9013** and use **Edit the map → Add a landmark**; the name and
building row is hidden there.

### Relief and carried coasts on a blank world

The relief verbs work on an island you made in a blank world, and a real coast can be carried onto its open sea.
Add `--target-disc 9` to each; the carry also takes `--all-sea-target`, because every cell of a blank world is open
ocean and the game's own land under it does not count:

```bash
py -m ff9mapkit world-mountain   --mod-folder FF9CustomMap-world --center 776,-696 --donor 0,0  --target-disc 9
py -m ff9mapkit world-forest     --mod-folder FF9CustomMap-world --center 788,-672 --donor 15,15 --target-disc 9
py -m ff9mapkit world-hill       --mod-folder FF9CustomMap-world --center 784,-672 --target-disc 9
py -m ff9mapkit world-transplant --mod-folder FF9CustomMap-world --cell 16,10 --donor 7,17 --target-disc 9 --all-sea-target
```

The donor canopy, massif and coast are still read from the game's own world; the island they go on, and every
write, are the blank world's. A minted island carries meadow stamps, and the relief needs clear plain grass, so
pick a spot the card's ghost passes. In the Workspace these are **Add mountain**, **Add forest**, **Add a hill** and
**Carry a coast** on the blank world's 3D view. **Shape a coast** works there on the islands you made (a blank world
has no coast of the game's own to morph): click an island's coast, set how much of it (Width) and how far out or in
(Move), and Accept writes the island's step again with that stretch shaped (`world-island ... --coast-edit
X,Z:WIDTH:DEPTH --target-disc 9 --all-sea-target`), putting the steps after it back on top. The same card does this
on the game's own world, for the islands your draft made there.

### Prefabs on a blank world

A catalog prefab places on a blank world's open sea with `--target-disc 9`, turned or not:

```bash
py -m ff9mapkit world-prefab meadow-grove-isle --cell 12,10 --mod-folder FF9CustomMap-world --target-disc 9
py -m ff9mapkit world-prefab crystal-reef --cell 17,9 --turn 90 --mod-folder FF9CustomMap-world --target-disc 9
```

It is the catalog's land, held to the same fingerprint: a blank world has no stock land near any site, so every site
is a clean one. The clear window reads the blank world only (its folder and the other folders' Disc9), and nothing
is copied to disc 4. In the Workspace this is **Add a prefab** on the blank world, and **Save the draft as a
prefab** saves from a blank world's draft. A recipe saved on a blank world replays its prefab and Carry a coast
steps into the blank world.

## Interior relief on a deployed island

In the Workspace, open **Maps ▸ World** → **Edit the map** and pick **Add mountain**, **Add forest** or **Add a
hill**: click the island, drag the ghost to a spot it passes, and Accept. From the command line, give a point on the
island and let the verb scan round it for a lawful spot:

```bash
py -m ff9mapkit world-mountain --mod-folder FF9CustomMap-world --near WX,WZ --dry-run
```

`--center WX,WZ` places it exactly instead, with no scan. `world-forest` / `world-hill` take the same `--near` /
`--center`. Leave `--target-disc` out here: `--target-disc 9` is for a blank world (above). All three carve the DEPLOYED
island (they read the override tree), gate on the placement census, and refuse
rather than deploy a stranding. An island across the world's seam (between columns
23 and 0) reads whole, so a carve can stand on the seam. The printed centre is
always inside the world (x 0..1535), ready to teleport to or copy into a recipe.

## A whole landmass in one command (prefabs)

```bash
py -m ff9mapkit world-prefab --list
py -m ff9mapkit world-prefab desert-peak-isle --cell 21,1 --mod-folder FF9CustomMap-world --dry-run
```

A prefab is an island plus the relief carried onto it (a mountain, a forest, a hill), frozen as one unit in
`world/data/prefabs.toml`. `--cell` is the block it is anchored on. The land is the same wherever it goes: the
island moves by whole blocks with the prefab frame on (`world-island --prefab-frame`). The verb builds the prefab in a
staging folder first and refuses unless that land matches the catalog's fingerprint. It also refuses when the target
folder already holds land the prefab would cover or its carries would read, or when another installed folder has
land in its footprint. Only then does it compose the prefab into your folder, through each verb's own gates.
`--recipe-out placed.toml` writes the placed rows as a `world-fuse` recipe. A `candidate` prefab has not been walked
in game yet: walk its rim and every carry before you trust it. In the Workspace, the World tab's **Edit the map → Add a prefab**
card does the same into a draft: click open ocean, read its verdict, Accept.

```bash
py -m ff9mapkit world-prefab desert-peak-isle --cell 21,1 --turn 90 --mod-folder FF9CustomMap-world --dry-run
```

`--turn 90|180|270` places the same walked land turned by a quarter turn. The prefab is built at its catalog site,
held to its fingerprint, and turned block by block; the written land must be the catalog's land turned. `--list`
shows which turns each prefab allows. A prefab whose land rides a stock object, as `beach-chain` does, stays at
turn 0. A turn not yet walked in game says so when you place it: walk its rim once.

To make a prefab of your own from a landmass you built, save it from the World tab (**Edit the map → Save the draft as
a prefab…**) or from a draft or recipe:

```bash
py -m ff9mapkit world-prefab my-desert-isle --save --from path/to/recipe.toml --steps 2,3
```

`--steps` picks the rows (one island or carried coast first, then the forest, mountain and hill on it). The prefab is
built outside the install, fingerprinted at a clean site, proved the same land at a second, and its turns measured; it
goes into your own catalog (`prefabs.toml` in the kit's settings folder), read after the kit's.

## Reshape stock ground (hills, craters, ridges)

```bash
py -m ff9mapkit world-terrain --mod-folder FF9CustomMap-world --at 396 -478 --radius 14 --raise 6
```

A disc that holds none of the block's coarse vertices moves nothing and says
`nothing moved -- check --at/--radius`; widen `--radius` (10 is too small here).

RESHAPE, never OVERLAY — displacing existing verts keeps a single walkable
surface. A point can be written `396 -478` or `396,-478` on every world verb that
takes one, and `--at` names a world point on all of them (`world-island`,
`world-hill`, `world-forest`, `world-mountain`, `world-terrain`, `world-sink`).

`--raise H` and `--lower H` move the centre by H and fade to nothing at the rim;
`--flatten --height Y` levels the ground toward Y. The verb holds every vertex the
land shares with water, a beach, a river or a building, so the land bends to its
seams. It refuses an edit that would leave a wall the party cannot climb back up
(`--allow-steep` for terrain meant to be impassable), and it moves only the
ground's own corners: where stock ground is coarse, a small disc holds none and
the verb says nothing moved. `--dry-run` reports what would move.

In the Workspace this is **Edit the map → Reshape the ground**: click the land,
pick Raise, Lower or Level, set the radius and the amount. Level starts at the
height of the ground you clicked. The check says how many corners move and how
many are held at seams, a refusal marks the spot, and Accept writes the edit into
the draft as one recipe step you can undo or reopen. It works on any land, stock
continents included. On a synthetic world add `--target-disc 9` (keep `--disc` at its
default: the read moves to the deployed override only when the discs differ).

## See what you deployed without launching the game

```bash
py -m ff9mapkit world-render --around 396,-478 --disc 1 --stock
```

`--disc 1` reads the game's own world: without it the verb reads disc 9, a blank world. `--stock` fills in the
stock land and sea round your overrides; leave it out to see only the files you deployed. The stills go to
`out/world_render` under the current folder (`--out DIR` to choose). Engine-faithful offline stills (UNLIT, NEAREST, alpha-0=white) from derived
cameras: one top-down, four ~60° close views, four low waterline grazes, one
overview. A clean render is a regression harness, not an oracle — the blind-spot
ledger prints with every run.

To render a build that never went into the game, point `--mod-root` at its
folder (laid out like a mod folder, `FF9_Data/WorldMap/...`), and add `--stock`
to fill in the real map around it:

```bash
py -m ff9mapkit world-render --mod-root path/to/build --around 1586,-955 --disc 1 --stock
```

A site across the world's seam (the edge between columns 23 and 0) renders whole:
give `--around` a point past x 1536 and the columns beyond wrap to the right files.
