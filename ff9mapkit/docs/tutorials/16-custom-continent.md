# 16 — A custom continent on the overworld

```toml
[tutorial]
track = "D"
goal = "Deploy a proven four-island archipelago onto the world map, add a fifth island in the World tab, walk it, and iterate with the reload loop."
requires = ["game", "gui", "assets", "engine-bundle"]
```

This puts new land on FF9's overworld: a four-island archipelago of **verbatim real-FF9
landmasses** fused into an open ocean pocket, plus a fully synthetic fifth island. The base is
the shipped, in-game-proven example
[`examples/continent-v1`](../../examples/continent-v1/continent_v1.toml). This walkthrough deploys
it, adds the fifth island in the Workspace's **World** tab, verifies it in-game, and then shows the
tools that iterate on it. The mechanism: per-block loose mesh overrides in a mod folder. Dream World
IX never ships Square Enix bytes; every placement is carried from your own install at deploy time.

**Starting from:** Dream World IX set up ([SETUP.md](../../../SETUP.md)), and the **Dream World
IX engine bundle** ([ENGINE.md](../ENGINE.md)): the overworld override patch lives there, and
stock Memoria ignores the deployed files. The carries read your own install. Open
**Dream World IX (Workspace)** from the Start menu.

The example's layout file, `continent_v1.toml`, is in the source repository under
`ff9mapkit/examples/continent-v1/`; the installed kit does not include it. Use a source checkout,
or download
[`continent_v1.toml`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/examples/continent-v1/continent_v1.toml)
from GitHub.

## 0. One safety rule before anything

Overworld geometry is the one place in the kit where a bad deploy can **brick a save silently**
(a black screen with no log), and the brick is baked into the save file, so deleting the bad
geometry does not fix an already-parked save. The shipped layout deploys into empty ocean far
from anywhere the game puts you, so this walkthrough is safe. Adopt the working practice now,
before experimenting:

- **Keep a safe save in a field or town**, not on the world map near anything you edit.
- **Never save while parked on land you just changed.** Teleport in, look, teleport out.
- If a save does brick: load the field save, or New Game.

The deeper guardrails are the coast laws,
[`coast-laws.md`](../../../.claude/skills/authoring-ff9-overworld/references/coast-laws.md) in the
repository (not in the installed kit; read it on GitHub), and the notes at the top of
[OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md): required reading before editing coasts, optional
for deploying this example as-is.

## 1. Deploy the archipelago (once)

1. Open **Maps ▸ World** and click **Scan install**. With no world-map files deployed yet, the
   page says **No worldmap overrides deployed yet**.
2. Click **Deploy a world layout…** and pick `continent_v1.toml`.
3. The tab first runs a check that writes nothing: every placement gate, seam weld and water-carry
   check. If it fails, a dialog shows the verdicts and nothing is written. If it passes, a dialog
   shows the last lines of the report and asks **Deploy the world layout?** Click **Yes**.
4. The layout is written into `FF9CustomMap-world` and mirrored to disc 4, and the tab scans the
   folder and shows the four islands. Its summary counts **3 landmasses**: A and B are fused into
   one.

Once a world is showing, **Deploy a world layout…** is gone (it lives on the empty tab). To
deploy an edited layout again, click **3D view** and use the recipe bar's **Open…**: it deploys
the layout into the shown folder the same way, and first asks **Deploy over the existing
overrides?**, since its cells already hold files. There is no one-click undo for a fused layout;
step 7 says how to remove it.

The overworld gets its **own mod folder** (`FF9CustomMap-world`, stacked alongside your field
mods) for one standing reason: campaign deploys wholesale-replace their target folder, and a
dedicated stacked entry means no campaign deploy can ever wipe the continent.

## 2. Add the fifth island in the World tab

1. In **Maps ▸ World**, `FF9CustomMap-world` is in the folder box at the top (pick it if another
   folder shows): the atlas paints islands A–D onto the overworld's 24×20 block grid. **Rescan**
   re-reads the folder; a scan only reads.
2. Click **3D view**, then **Edit the map ▸ Add an island**.
3. On the **Island** card, leave **Rolled shape** selected and set **Radius** to `46`, **Lobes** to
   `3` and **Shape** to `55` (the same seed always draws the same coastline; **New shape** rolls
   another).
4. Click the open ocean east of island C, around x 344, z −1152 (the strip under the view names
   the point you clicked). Drag the island's ghost to move it. The card's verdict says whether
   every gate passes.
5. Click **Accept into draft**. The draft is a working copy the game does not load. The tab's
   **Recipe** bar now lists the step: **Undo** and **Redo** walk it, and **Save…** writes the
   draft's steps as a recipe file.
6. Click **Promote** and confirm. Promote writes the draft into `FF9CustomMap-world`, backs up
   each file first and mirrors the change to disc 4. **Revert promote** puts the folder back
   exactly as it was.

## 3. Redraw the in-game world map

The big in-game world map is a picture of its own. In the 3D view, open **Edit the map** and click
**Redraw world map** (the menu's last item): it draws `FF9CustomMap-world`'s land onto that
picture. Run it again whenever you add or remove land. The new picture shows after a relaunch,
and only while `FF9CustomMap-world` sits above `MoguriMain` in `Memoria.ini` (MoguriMain ships a
map picture of its own).

## 4. See it in-game

**Relaunch once**: the new mod folder is picked up at launch. The Memoria launcher adds a new
folder at the end of the list, below `MoguriMain`. With the game and the launcher closed, open
`Memoria.ini` and move `FF9CustomMap-world` above `MoguriMain` in both `[Mod] FolderNames` and
`Priorities`, in the same order (**Redraw world map** prints the same instruction). Otherwise
MoguriMain's world map picture wins, and if the land never appears, the folder is missing from
those lists.

Load a save with world-map access (or any save plus the debug menu) and press
**~ → Go**, then use its **Teleport on the map** section (the **Go** tab shows it while you are
on the world map). First-look world coordinates, from the example's README:
island A `(64,-872)` · B `(40,-1040)` · C `(224,-1184)` · D `(352,-1248)` · E `(344,-1152)`.
Type the two numbers into the section's separate **X** and **Z** boxes. D is all cliff: arrive by
airship. In the World tab, selecting a block and clicking **Copy centre coords** copies its centre
as `x z`, the two numbers for those boxes.

**What you should see:** each island renders and walks. A is cliffed highland; B is shore and
shallows, fused seam-free against A across their strait; C is a sandy beach island landable on
foot; D is an all-cliff peak reachable only by airship or flying chocobo (FF9's own hidden-isle
design language, carried verbatim); E is the synthetic grassland island, its whole cliff rim
walkable. Opening the world map shows the archipelago drawn in the SW ocean.

## 5. The reload loop

After the first relaunch, geometry edits need no relaunch at all. Promote the change, then in the
game press **~ → Go** and use its **Reload overworld on a state** section, entering the world
state you are on (another state jumps the story), or exit to any field and return: the world
scene rebuilds from the loose files on disk. A relaunch is only for a new mod-folder registration,
a DictionaryPatch/BattlePatch line, or an engine rebuild. Disc 4 has its own asset tree, and the
kit mirrors every override there automatically, so custom land does not vanish late-game.

From a source checkout with the game running, the card's **Show in game** button does the reload
for you and moves the party to the edit (the game must be on the world map, on foot), and
**Teleport game here** moves the party to a point you picked. Both need the repo's test-harness
tools, so an installed copy does not show them.

## 6. Iterate: the tools that work on deployed land

Each tool in **Edit the map** runs its world verb's own gates first, shows the verdict on its card,
and **refuses rather than deploys a stranding**. Each Accept is one step of the draft; Promote
sends the draft to the game.

- **Interior relief:** **Add mountain** carries a real rock massif onto a deployed island (drag,
  turn, spread and heighten it); **Add forest** places a real canopy; **Add a hill** raises a grass
  hill. Island E is the natural canvas.
- **Reshape the ground:** raise, lower or level the ground under a disc (**Raise**, **Lower**,
  **Level**), on any land, stock continents included, by displacing the real verts. The standing
  law here: **reshape, never overlay.** Displacing existing verts keeps one walkable surface; a new
  mesh laid over intact ground is never walkable, decoration only.
- **A second ground:** the one-command desert retile on a carried block has no Workspace control
  yet (**Carry a coast** carries a coastal block, but does not retile it). Use `world-transplant
  --ground desert` (below).
- **Look without launching:** the World tab's 3D view draws the deployed land, and your draft
  with it (**With the draft**). For engine-faithful offline stills of the deployed bytes, use
  `world-render` (below).

Every card also has **Copy command**, which copies the exact command its Accept runs.

## 7. Removing it

- **Edits made in the World tab:** **Revert promote** puts the live folder back as it was before
  the last promote (it leaves `.bak-<time>` copies of the files it restored beside them, which you
  can delete); **Discard draft** deletes the draft.
- **The fused archipelago from step 1:** the deploy is loose files only. Delete the deployed
  `Block[*]` files (this layout's rows 12–19, which also holds island E and anything you promoted
  there) and the `.ff9world.jsonl` record beside them, under both `<mod folder>\FF9_Data\WorldMap\Disc1\`
  and its disc-4 mirror, `<mod folder>\FF9_Data\WorldMap\Disc4\` (`world-fuse` writes both unless
  run with `--skip-mirror`), and reload. In the World tab, **Open block folder** shows a selected block's files in Explorer. The
  real map underneath was never touched.

Two scope notes: the layout ships **no overworld entrance**. The continent is a standalone
explorable pocket reached by boat or airship; **Edit the map ▸ Add a landmark** (or
`world-entrance` on the command line) wires a door to a field once you pick a destination. And
editing **coasts, beaches, or cliffs**, as opposed to deploying and iterating inland as above, is
governed by a body of in-game-proven laws; read the guardrails in
[OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md) before starting there.

## From the command line

For experts. The World tab runs these verbs underneath: **Deploy a world layout…** is
`world-fuse` (a `--dry-run`, then the deploy), **Redraw world map** is `world-minimap`, and each
card's **Copy command** shows the exact line its Accept runs.

```powershell
ff9mapkit world-fuse continent_v1.toml --mod-folder FF9CustomMap-world --dry-run
ff9mapkit world-fuse continent_v1.toml --mod-folder FF9CustomMap-world
ff9mapkit world-minimap --mod-folder FF9CustomMap-world
```

Island E, step 2's island, as one command:

```powershell
ff9mapkit world-island --mod-folder FF9CustomMap-world --center 344,-1152 --radius 46 --lobes 3 --seed 55
```

These write straight into the live folder, with no draft and no Revert promote. The same
iteration tools:

```powershell
ff9mapkit world-mountain --mod-folder FF9CustomMap-world --near 320,-1140
ff9mapkit world-terrain --mod-folder FF9CustomMap-world --at 344,-1152 --radius 10 --raise 6
ff9mapkit world-render --disc 1 --mod-folder FF9CustomMap-world --around 344,-1152
```

(`world-forest` and `world-hill` follow `world-mountain`'s shape.) The desert retile carries the
proven `(7,17)` beach block onto an open-ocean cell you choose and retiles it:

```powershell
ff9mapkit world-transplant --mod-folder FF9CustomMap-world --cell <BX,BY> --donor 7,17 --ground desert
```

The atlas's **Copy world-island command** button copies a ready-to-run `world-island` line for a
clean open-ocean block you select.

## Next

- The example's [README](../../examples/continent-v1/README.md): what each island is, donor by
  donor, and the shore-mint tweaks in the layout file.
- [OVERWORLD_RECIPES.md](../OVERWORLD_RECIPES.md): the proven command sequences this page
  walks, plus their guardrails.
- [OVERWORLD_ENGINE.md](../OVERWORLD_ENGINE.md): the engine model underneath: dispatchers,
  vehicles, encounters, entrances.
