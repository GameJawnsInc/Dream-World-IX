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

Fork (copy) one of FF9's battle backgrounds, retexture or reshape it, and fight in it. A battle
background, or "BBG", is a textured 3D mesh, unlike a field's painted picture. The game loads your copy
from the mod folder as an FBX file, and **stock Memoria** is enough.

**Starting from:** Dream World IX set up ([SETUP.md](../../../SETUP.md)). The kit reads the maps from
your own install. You need Blender only to edit geometry. Open **Dream World IX (Workspace)** from the
Start menu. Enemy tuning, cameras and new battle scenes are in [BATTLE_DESIGN.md](../BATTLE_DESIGN.md).

## 1. Fork a donor map

1. Open **Battles ▸ Battle** and click **Fork a battle…**.
2. In **Background (BBG)**, type a map name such as `BBG_B013`, or click **Browse…** for the list from
   your install. **Cards…** shows them as pictures, grouped by where each battle is fought.
   **Preview** shows the map before anything is written.
3. Leave **Fork scene** empty for now, set **Write to**, and click **OK**.

The fork runs in the Output console and the new `battle.toml` opens in the tab. To reopen it later, use
**Open battle.toml…**. The project folder holds the geometry (`.fbx`), its textures (`image#.png`) and
the `battle.toml`. The **Map** node shows its settings:

- **Background slot** (`bbg`): the background this map replaces. It starts as the one you copied, so
  your map **replaces that background in every battle that uses it**.
- **Geometry (.fbx)** (`fbx`): the FBX file in the folder.
- **Repoint scene id** (`repoint_scene`, optional): an existing battle that should use this map as its
  background.

### Make a battle of your own

A battle scene holds the enemies, their stats and rewards, and the camera.

**If one of your campaigns starts the battle, begin there.** Right-click the campaign at the top of the tree and
choose **Add battle…**. Type the scene to copy, such as `EF_R007`, and click **OK**. The new battle opens in this tab.
It has a number and a map of its own, so you need none of the steps below. An **Encounter** in one of the campaign's rooms
finds it by its name, and it is installed and packed with the rooms.

To make a new battle that belongs to no campaign, fill **Fork scene** in the fork dialog with a scene to copy, such as `EF_R007`.
The **Formation** node then edits the fight, and each enemy you add gets a node of its own.

The new battle still ships its map in the slot you copied, so it still replaces that background
everywhere. To keep the original as it is, give your map a new number:

1. On the **Map** node, set **Background slot** to an unused number from `BBG_B178` up, say
   `BBG_B200`.
2. Rename the `.fbx` in the project folder to match (`BBG_B200.fbx`). Blender's **Export Battle** names
   its file after the slot, so the two have to agree.
3. Set **Geometry (.fbx)** to the new file name.

Nothing moves by itself in a map with a new number. Water or a sky that moves in the game's map stands still in yours.

Every scene forked from the dialog gets the id `5000`. Before you deploy a second one, give it another
id in **Mint scene id** on the **Map** node (under **Advanced options** in Guided mode).

## 2. Edit

- **Textures:** repaint the `image#.png` files in the project folder, under the same names.
- **Geometry:** edit the FBX in Blender. In the add-on's **FF9 Map Kit** sidebar tab, use
  **Import Battle** and **Export Battle** in the **Battle Map (3D)** box. Keep the mesh objects' names
  (`Group_0`, `Group_2`, `Group_4`, `Group_8`): the game picks how to draw each one from its name.

If you change anything in the tab's forms, click **Save**, then **Check**. Problems are listed in the
**Problems** panel.

## 3. Build and deploy

Opening or forking a `battle.toml` also selects it on **Play ▸ Build & Deploy**. There, the
**Advanced** drawer opens on **Deploy battle map**. Its first line names the mod folder the battle goes
into: the one that your game has it in already, else the one with the rooms of its campaign, else
`FF9CustomMap`. The `FF9_MOD_FOLDER` environment variable names another. The deploy switches the folder on
in the game's mod list.

1. If the project has a battle scene of its own (the Map node shows a **Mint scene id**), you can type
   a field's id into **Trigger field (optional):**. That field's random encounters then start your
   battle. A plain map replacement ignores the box. Check two things about the field first:
   - It has random battles, with one scene in all four slots (an **Encounter** made in the Editor is
     like this). If not, the deploy stops with an error before it changes anything.
   - It is deployed in the same mod folder. If not, the box is skipped with a warning in the Output
     console.
2. Click **Build / Deploy battle** and confirm. Files the deploy replaces are backed up first.
   **Revert battle** puts the folder back as it was, the new scene's registration included.

You can also start the battle from a field of your own. Open the field's **Encounter** section in the
Editor, set **Battle scene** to the **Mint scene id**, and redeploy the field.

A changed map or texture needs **no relaunch**: just start the battle again. A new scene, a
**Repoint scene id** or a change to the fight's settings needs one relaunch.

## 4. Verify in-game

Walk around the field with the encounter, or start any fight that uses the slot you replaced.

**What you should see:** your geometry and textures in the fight, with the camera moving through them.

## From the command line

The Battle tab's fork runs `battle-import`, and **Deploy battle map** runs `battle-deploy`.
`battle-build` compiles into a plain folder without deploying. Every command is in the
[CLI reference](../CLI.md).

```powershell
ff9mapkit battle-list                            # list the game's backgrounds (--scenes lists scenes)
ff9mapkit battle-import BBG_B013 --out my_map    # fork -> battle.toml + BBG_B013.fbx + image#.png
ff9mapkit battle-import BBG_B013 --fork-scene EF_R007 --out my_fight   # also fork the battle scene
ff9mapkit battle-build my_map\battle.toml --out "<FF9>\MyBattle" --mod-name MyBattle
```

`<FF9>` is your game folder. `MyBattle` is the folder you then add to `Memoria.ini`. To give the map a
new number from the start, add `--ship-as BBG_B200` to `battle-import` (178 or higher).

The `battle.toml` the fork writes:

```toml
[battlemap]
bbg = "BBG_B013"        # the background this map replaces
fbx = "BBG_B013.fbx"
# repoint_scene = 67    # optional: make an existing battle scene use this background
```

To deploy with an undo, as the Build & Deploy tab does:

```powershell
ff9mapkit battle-deploy my_fight\battle.toml --trigger-field 4003   # the trigger needs a forked scene
```

`--trigger-field` is the **Trigger field** box, and `--mod-folder` picks another folder than the tab would. The command prints
the path of a script that undoes the deploy. From a source checkout, `py tools\deploy_battle.py` does
the same into the checkout's own test folder.
