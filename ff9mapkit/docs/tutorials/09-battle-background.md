# 09 — Custom battle background

```toml
[tutorial]
track = "D"
goal = "Fork a 3D battle map, retexture or reshape it, fight in it."
requires = ["game", "gui", "assets"]

[[tutorial.ui]]
label = "Fork a battle…"
widget = "battle.fork_btn"

[[tutorial.ui]]
label = "Open battle.toml…"
widget = "battle.open_btn"

[[tutorial.ui]]
label = "Save"
widget = "battle.save_btn"

[[tutorial.ui]]
label = "Check"
widget = "battle.check_btn"

[[tutorial.ui]]
label = "Battle scene"
widget = "form:encounter.scene"
```

Fork one of FF9's 3D battle maps ("BBG"), retexture or reshape it, and fight in it. A battle map
is a real textured 3D mesh, not a field's painted plane, and it ships as a loose FBX that Memoria
loads from the mod folder: **stock engine, no DLL**.

**Starting from:** Dream World IX set up ([SETUP.md](../../../SETUP.md)); the kit reads the maps
from your own install. Blender is needed only to edit geometry. Open
**Dream World IX (Workspace)** from the Start menu. Fight tuning, cameras and minted scenes:
[BATTLE_DESIGN.md](../BATTLE_DESIGN.md).

## 1. Fork a donor map

1. Open **Battles ▸ Battle** and click **Fork a battle…**.
2. In **Background (BBG)**, type a map name such as `BBG_B013`, or click **Browse…** for the list
   from your install, or **Cards…** to pick by picture, grouped by where each battle is fought.
   **Preview** shows the map before anything is written.
3. Leave **Fork scene** empty for now (see the note below), set **Write to**, and click **OK**.

The fork runs in the Output console and the new `battle.toml` opens in the tab (later, reopen it
with **Open battle.toml…**). The project folder
holds the geometry (`.fbx`), its textures (`image#.png`) and the `battle.toml`. The **Map** node
shows its `[battlemap]` table:

- **Background slot** (`bbg`) — the slot this map ships as. Keeping the donor's slot **overrides
  that real map**.
- **Geometry (.fbx)** (`fbx`) — the FBX file in the folder.
- **Repoint scene id** (`repoint_scene`, optional) — points an existing battle scene's background
  at this map.

Because the slot is the donor's, the edited map replaces that background for **every** battle
that uses it. To make an independently triggerable battle instead (its own enemies, stats,
rewards, camera), fill **Fork scene** in the fork dialog with a donor scene such as `EF_R007`:
that forks the gameplay too, and the **Formation** and enemy nodes then tune it. See
[BATTLE_DESIGN.md](../BATTLE_DESIGN.md).

## 2. Edit

- **Textures:** repaint the `image#.png` files in the project folder, in place.
- **Geometry:** edit the FBX in Blender. In the add-on's **FF9 Map Kit** sidebar tab, the
  **Battle Map (3D)** box's **Import Battle** and **Export Battle** buttons round-trip it
  engine-faithfully. The mesh objects must keep their `Group_0/2/4/8` names (the additive, ground,
  minus and sky render groups).

If you change anything in the tab's forms, click **Save**, then **Check**: problems are listed in
the **Problems** panel.

## 3. Build and deploy

What you can do here depends on how you installed Dream World IX.

**From a source checkout** (or with the `FF9_REPO` environment variable pointing at one): opening
or forking a `battle.toml` aims **Play ▸ Build & Deploy** at it. There, the **Advanced** drawer
holds **Deploy battle map**:

1. For a forked scene (not a plain map override), optionally type a deployed field's id into
   **Trigger field (optional):** to point that field's random encounter at the new scene.
2. Click **Build / Deploy battle** and confirm. The deploy is reversible with **Revert battle**.

**On an installed copy** (no source checkout), the **Deploy battle map** section is marked *(dev
repo only)*: it runs a deploy script from the repo's `tools/` folder, which the installed kit does
not ship, so the Workspace cannot deploy a battle map there yet. Build it from the command line instead (see
[From the command line](#from-the-command-line) below) into a folder inside your FF9 folder,
and add that folder to `Memoria.ini` `[Mod] FolderNames` and `Priorities` (same order). To
fight a forked scene there, open a deployed field's **Encounter** section in the Editor, set
**Battle scene** to the new scene's id, and redeploy the field. The new scene's id is on the
Battle tab's **Map** node, in **Mint scene id** (under **Advanced options** in Guided mode).

An FBX or texture override needs **no relaunch**: re-enter the battle. A `BattlePatch.txt` change
(`repoint_scene`, a forked scene, scene tuning) needs one relaunch.

## 4. Verify in-game

Trigger the battle: walk the encounter field, or start any fight that uses the donor slot.

**What you should see:** the edited geometry and textures render in combat, and the camera sweeps
through the modified scene.

## From the command line

For experts and installed copies. The installer puts `ff9mapkit` on your PATH, so these run in
any terminal; every verb is in the [CLI reference](../CLI.md). The Battle tab's fork runs
`battle-import` underneath; `battle-build` writes the mod folder. `--ship-as BBG_B###` names the
fork after a new map number (178 or higher) instead of the donor's, so it ships as a wholly
original map rather than an override. The fork dialog has no such option; the Map node's
**Background slot** is the same `bbg` key, so on a forked scene you can type a new number there
afterwards (leave **Geometry (.fbx)** naming the file in the folder).

```powershell
ff9mapkit battle-list                            # browse the real BBGs (--scenes for scene donors)
ff9mapkit battle-import BBG_B013 --out my_map    # fork -> battle.toml + BBG_B013.fbx + image#.png
ff9mapkit battle-import BBG_B013 --fork-scene EF_R007 --out my_fight   # also fork the gameplay
ff9mapkit battle-build my_map\battle.toml --out "<FF9>\MyBattle" --mod-name MyBattle
```

`<FF9>` is your game folder; `MyBattle` is the folder you then add to `Memoria.ini`.

The `battle.toml` the fork writes:

```toml
[battlemap]
bbg = "BBG_B013"        # the slot this map ships as; keeping the donor slot OVERRIDES that real map
fbx = "BBG_B013.fbx"
# repoint_scene = 67    # optional: point an EXISTING battle scene's background at this bbg
```

From a repo checkout, the reversible deploy the Build tab runs is a repo tool, not part of the
installed package:

```powershell
py tools\deploy_battle.py my_map\battle.toml --trigger-field 4003
```

`--trigger-field` repoints a deployed field's encounter at a forked scene for testing.
