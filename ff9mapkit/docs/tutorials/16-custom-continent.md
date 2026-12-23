# 16 — A custom continent on the overworld

```toml
[tutorial]
track = "D"
goal = "Deploy a ready-made four-island archipelago onto the world map, add a fifth island in the World tab, walk it, and change it with the reload loop."
requires = ["game", "gui", "assets", "engine-bundle"]
```

This puts new land on FF9's overworld. You deploy four islands from the example
[`examples/continent-v1`](../../examples/continent-v1/continent_v1.toml), which are pieces of the
real world map set down in open ocean. Then you add a fifth island of your own in the Workspace's
**World** tab, walk it in the game, and try the tools that change it.

The new land is loose files in a mod folder, built from your own install when you deploy.

**Starting from:** Dream World IX set up ([SETUP.md](../../../SETUP.md)) with the **Dream World
IX engine bundle** ([ENGINE.md](../ENGINE.md)). Stock Memoria ignores the deployed files. Open
**Dream World IX (Workspace)** from the Start menu.

The example's layout file, `continent_v1.toml`, is in the source repository under
`ff9mapkit/examples/continent-v1/`; the installed kit does not include it. Use a source checkout,
or download
[`continent_v1.toml`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/examples/continent-v1/continent_v1.toml)
from GitHub.

## 0. One safety rule before anything

A bad overworld deploy can **brick a save**: it loads to a black screen, with nothing in the log.
Deleting the bad land does not fix a save made on it. The example goes into empty ocean, far from
anywhere the game puts you, so this walkthrough is safe. Before you try land of your own:

- **Keep a safe save in a field or town**, away from anything you edit on the world map.
- **Never save while standing on land you just changed.** Teleport in, look, teleport out.
- If a save does brick, load the field save or start a New Game.

Before you edit coasts, read the notes at the top of
[OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md) and the coast laws,
[`coast-laws.md`](../../../.claude/skills/authoring-ff9-overworld/references/coast-laws.md) (in the
repository; the installed kit does not include it). You don't need them to deploy this example as it
is.

## 1. Deploy the archipelago (once)

1. Open **Maps ▸ World** and click **Scan install**. With no world-map files deployed yet, the
   page says **No worldmap overrides deployed yet**.
2. Click **Deploy a world layout…** and pick `continent_v1.toml`.
3. The tab first runs a check that writes nothing. If it fails, a dialog shows why and nothing is
   written. If it passes, a dialog shows the last lines of the report and asks **Deploy the world
   layout?** Click **Yes**.
4. The layout is written into `FF9CustomMap-world`, with a copy for disc 4. The tab then scans the
   folder and shows the four islands. Its summary counts **3 landmasses**, because A and B are in
   touching blocks and count as one. A strait separates them.

Once a world is showing, **Deploy a world layout…** is gone. To deploy an edited layout again,
click **3D view** and use the recipe bar's **Open…**. It deploys into the shown folder the same way,
and first asks **Deploy over the existing overrides?** There is no one-click undo for a layout;
step 7 says how to remove it.

The overworld gets a mod folder of its own, `FF9CustomMap-world`, because deploying a campaign
replaces everything in the folder it goes to.

## 2. Add the fifth island in the World tab

1. In **Maps ▸ World**, check that the folder box at the top shows `FF9CustomMap-world`. The atlas
   draws islands A–D on the overworld's 24×20 block grid. **Rescan** reads the folder again.
2. Click **3D view** and set the first box above the view to **Only this folder**. The game does not
   load the new folder until step 4, so the default view, **As the game loads it**, leaves your
   islands out. Then click **Edit the map ▸ Add an island**.
3. On the **Island** card, leave **Rolled shape** selected and set **Radius** to `46`, **Lobes** to
   `3` and **Shape** to `55`. The same number always draws the same coastline; **New shape** rolls
   another.
4. Click the open ocean east of island C, around x 344, z −1152 (the strip under the view names
   the point you clicked). Drag the island's ghost to move it. The card says whether every check
   passes.
5. Click **Accept into draft**. The draft is a working copy the game does not load. The tab's
   **Recipe** bar now lists the step: **Undo** and **Redo** step through it, and **Save…** writes the
   draft's steps as a recipe file.
6. Click **Promote** and confirm. Promote writes the draft into `FF9CustomMap-world`, backs up
   each file first and copies the change to disc 4. **Revert promote** puts the folder back as it
   was.

## 3. Redraw the in-game world map

The big in-game world map is a separate picture. In the 3D view, open **Edit the map** and click
**Redraw world map** (the menu's last item) to draw your land onto it. Do it again whenever you add
or remove land.

The new picture shows after a relaunch, and only while `FF9CustomMap-world` sits above `MoguriMain`
in `Memoria.ini`, because MoguriMain has a map picture of its own. Step 4 sets that order.

Early in the story the big map shows only the Mist Continent, so your islands can't appear on it yet.
They show once the game switches to the full world map (scenario 5990 and later).

## 4. See it in-game

**Relaunch once**, because the game finds a new mod folder only at launch. The Memoria launcher adds
the folder at the end of its list, below `MoguriMain`. With the game and the launcher closed, open
`Memoria.ini` and move `FF9CustomMap-world` above `MoguriMain` in both `[Mod] FolderNames` and
`Priorities`, in the same order. If the land never appears, the folder is missing from those lines.

Load a save that can reach the world map and go there. Press **~ → Go** and find **Teleport on the
map** (it shows only while you are on the world map). Type the two numbers into its **X** and **Z**
boxes:

| island | X, Z | what it is |
|---|---|---|
| A | `64, -872` | cliffed highland |
| B | `40, -1040` | shore and shallows, across a strait from A |
| C | `224, -1184` | a sandy beach you can land on |
| D | `357, -1253` | a grassy peak with cliffs all round; only an airship or a flying chocobo reaches it |
| E | `344, -1152` | your island: grassland, walkable up to its cliff edge |

For any other spot, select a block in the World tab and click **Copy centre coords**. It copies the
two numbers for those boxes.

**What you should see:** each island draws and walks, and the sea between A and B shows no seam.
Once the story has opened the full world map, that map shows the archipelago in the southwest ocean.

## 5. The reload loop

After the first relaunch, changes to the land need no relaunch. Promote the change, then press
**~ → Go** in the game and use **Reload overworld on a state**. Enter the world state you are on;
another one jumps the story. The menu's **Vehicle** section shows it, as *world state 9009* for example.
The party stays where it was. After this reload the small map is gone and the world map does not open.
Go into any field and back out to get them back. That also reloads the land, so you can do only that.

You need another relaunch only for a redrawn world map (step 3), a new mod folder, a changed
`DictionaryPatch.txt` or `BattlePatch.txt`, or a new engine build. The kit
copies every change to disc 4's own files, so your land is still there late in the game.

From a source checkout with the game running, two buttons do this for you. **Show in game** on a
card reloads the world and moves the party to the edit (you must be on the world map, on foot).
**Teleport game here** moves the party to a point you picked. An installed copy does not show them.

## 6. Iterate: the tools that work on deployed land

Each tool in **Edit the map** checks your change first and shows the result on its card. It refuses
a change that would leave the player stuck. Each Accept adds a step to the draft, and Promote sends
the draft to the game.

- **Mountains, forests, hills:** **Add mountain** puts a real FF9 mountain on your island, and you can
  drag, turn, widen and heighten it. **Add forest** places a real forest. **Add a hill** raises a grass
  hill. Not every spot has room, and the card says why. On island E, try a mountain at 312, −1130
  with **Angle** 270, then either the **forest-grove** forest at 344, −1182 or a hill at 348, −1184.
- **Reshape the ground:** **Raise**, **Lower** or **Level** the ground under a disc, on any land, stock
  continents included. Change the height of land this way. A new piece of ground laid over old ground
  can't be walked on.
- **A desert:** the Workspace has no control for turning a carried block into desert (**Carry a
  coast** carries a coastal block as it is). Use `world-transplant --ground desert` (below).
- **Look without launching:** the 3D view draws the deployed land, and your draft with it (**With the
  draft**). For a still picture drawn the way the game draws it, use `world-render` (below).

Every card also has **Copy command**, which copies the command its Accept runs.

## 7. Removing it

- **Edits made in the World tab:** **Revert promote** puts the live folder back as it was before
  the last promote. It leaves `.bak-<time>` copies beside the files it restored, which you can delete.
  **Discard draft** deletes the draft. If the draft was promoted, revert first: the undo is kept in the
  draft and is deleted with it.
- **The archipelago from step 1:** delete the files, then reload the world. First teleport off the
  islands, or go into a field. Otherwise the reload leaves you standing in open sea; do not save there.

  If the folder holds no other land, delete the whole `<mod folder>\FF9_Data\WorldMap` folder and go
  on to item 3. The World tab then offers **Deploy a world layout…** again. Otherwise start with items
  1 and 2.

  1. Under `<mod folder>\FF9_Data\WorldMap\Disc1\0_1\`, delete the folders `r12` to `r19`. They hold
     this layout and island E. If you have other land in those rows, delete only the files of
     columns 0 to 6 (`Block[0]…` to `Block[6]…`).
  2. Delete the same folders under `<mod folder>\FF9_Data\WorldMap\Disc4\0_1\`.
  3. Delete the kit's record, `.ff9world.jsonl`, at the top of the mod folder.
  4. Take the islands off the in-game world map. If the folder still holds other land, click **Redraw
     world map**. If not, delete the `world_map_full_….png` files under
     `<mod folder>\FF9_Data\EmbeddedAsset\ui\sprites\`. Relaunch to see it.

  In the World tab, **Open block folder** shows a selected block's files in Explorer. The real map
  underneath was never changed.

This layout has **no way in from a field**. You reach the islands by boat or airship. **Edit the map ▸
Add a landmark** (or `world-entrance` on the command line) adds an entrance to a field of yours.

Changing **coasts, beaches or cliffs** has rules of its own. Read
[OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md) before you start.

## From the command line

The World tab runs these commands for you. **Deploy a world layout…** is `world-fuse` (a `--dry-run`,
then the deploy), and **Redraw world map** is `world-minimap`.

```powershell
ff9mapkit world-fuse continent_v1.toml --mod-folder FF9CustomMap-world --dry-run
ff9mapkit world-fuse continent_v1.toml --mod-folder FF9CustomMap-world
ff9mapkit world-minimap --mod-folder FF9CustomMap-world
```

Island E as one command:

```powershell
ff9mapkit world-island --mod-folder FF9CustomMap-world --center 344,-1152 --radius 46 --lobes 3 --seed 55
```

These write straight into the live folder, with no draft and no Revert promote. So do the tools of
step 6:

```powershell
ff9mapkit world-mountain --mod-folder FF9CustomMap-world --near 320,-1140
ff9mapkit world-terrain --mod-folder FF9CustomMap-world --at 344,-1152 --radius 10 --raise 6
ff9mapkit world-render --disc 1 --mod-folder FF9CustomMap-world --around 344,-1152
```

`world-forest` and `world-hill` work like `world-mountain`. `world-render` only draws a picture.

This one copies a beach block from the real map onto an open-ocean block you choose, and turns it
into desert:

```powershell
ff9mapkit world-transplant --mod-folder FF9CustomMap-world --cell <BX,BY> --donor 7,17 --ground desert
```

To find an open-ocean block, select one on the World tab's atlas. A clean one offers **Add an island
here**, which opens the island card on it.

## Next

- The example's [README](../../examples/continent-v1/README.md): what each island is made from, and
  how to change its shores in the layout file.
- [OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md): more command sequences like these, and their
  warnings.
- [OVERWORLD_ENGINE.md](../OVERWORLD_ENGINE.md): how the overworld works underneath: world states,
  vehicles, encounters, entrances.
