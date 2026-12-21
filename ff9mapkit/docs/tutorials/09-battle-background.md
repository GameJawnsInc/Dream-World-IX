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
that forks the gameplay too. The **Formation** node then tunes it, and each enemy you add there
gets a node of its own. See [BATTLE_DESIGN.md](../BATTLE_DESIGN.md).

A forked scene still ships its map in the donor's slot, so it still replaces that map everywhere.
To keep the real map as it is, give yours a new number: on the **Map** node, set **Background
slot** to an unused number from `BBG_B178` up (say `BBG_B200`), rename the `.fbx` in the project
folder to match (`BBG_B200.fbx`) and set **Geometry (.fbx)** to it. Blender's **Export Battle**
writes the file under the slot's name, so the two names have to agree.

Every scene fork from the dialog gets scene id `5000` (the **Map** node's **Mint scene id**, under
**Advanced options** in Guided mode). Give a second forked scene another id there before you
deploy it.

## 2. Edit

- **Textures:** repaint the `image#.png` files in the project folder, in place.
- **Geometry:** edit the FBX in Blender. In the add-on's **FF9 Map Kit** sidebar tab, the
  **Battle Map (3D)** box's **Import Battle** and **Export Battle** buttons round-trip it
  engine-faithfully. The mesh objects must keep their `Group_0/2/4/8` names (the additive, ground,
  minus and sky render groups).

If you change anything in the tab's forms, click **Save**, then **Check**: problems are listed in
the **Problems** panel.

## 3. Build and deploy

Opening or forking a `battle.toml` aims **Play ▸ Build & Deploy** at it. There, the **Advanced**
drawer opens on **Deploy battle map**. Its first line names the mod folder the map goes into: your
game's `FF9CustomMap`, or the folder the `FF9_MOD_FOLDER` environment variable names (that folder
must be listed in `Memoria.ini`).

1. If the project has a battle scene of its own (the Map node shows a **Mint scene id**), you can
   type a deployed field's id into **Trigger field (optional):** to point that field's random
   encounter at the new scene. The field must be deployed in the same mod folder and already have
   random battles (an **Encounter** with one scene in all four slots); otherwise the deploy stops
   before it changes anything.
   A plain map override ignores the box.
2. Click **Build / Deploy battle** and confirm. Files the deploy replaces are backed up first, and
   **Revert battle** puts the folder back as it was, the new scene's registration included.

You can also fight a forked scene without the trigger field: open a deployed field's **Encounter**
section in the Editor, set **Battle scene** to the new scene's id, and redeploy the field.
The new scene's id is on the Battle tab's **Map** node, in **Mint scene id** (under **Advanced
options** in Guided mode).

An FBX or texture override needs **no relaunch**: re-enter the battle. A `BattlePatch.txt` change
(`repoint_scene`, a forked scene, scene tuning) needs one relaunch.

## 4. Verify in-game

Trigger the battle: walk the encounter field, or start any fight that uses the donor slot.

**What you should see:** the edited geometry and textures render in combat, and the camera sweeps
through the modified scene.

## From the command line

For experts. The installer puts `ff9mapkit` on your PATH, so these run in any terminal; every verb
is in the [CLI reference](../CLI.md). The Battle tab's fork runs `battle-import` underneath, and
**Deploy battle map** runs `battle-deploy`; `battle-build` compiles into a plain folder without
deploying. `--ship-as BBG_B###` names the fork after a new map number (178 or higher) instead of
the donor's, so it ships as a wholly original map rather than an override. The fork dialog has no
such option; the Map node's **Background slot** is the same `bbg` key, so on a forked scene you
can type a new number there afterwards (leave **Geometry (.fbx)** naming the file in the folder).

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

The reversible deploy the Build tab runs:

```powershell
ff9mapkit battle-deploy my_fight\battle.toml --trigger-field 4003   # the trigger needs a forked scene
```

`--trigger-field` takes the id of a deployed **field** (not the new scene's id) and repoints its
encounter at the forked scene for testing;
`--mod-folder` picks the folder. It prints the path of a revert script that undoes the deploy. From
a source checkout, `py tools\deploy_battle.py` does the same into the checkout's pinned folder.
