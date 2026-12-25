# 01 — First fork: a real field with your own NPC

```toml
[tutorial]
goal = "Fork a real field, add an NPC, and play it from a mod folder of its own."
requires = ["game", "assets"]
```

> **This is the command-line route.** To do the same in the Workspace, use
> [S1](s1-fork-and-deploy.md) and [S2](s2-add-an-npc.md). [C1](c1-cli-fork-edit-deploy.md) is the
> shorter terminal version, which deploys into a shared mod folder. This page builds a mod folder of
> its own and registers it by hand.

A **fork** is a copy of one of FF9's ~674 real fields under a new field id. It comes with the real
field's art, walkable floor, camera, exits, encounters and music, so you don't need to paint or use
Blender. On this page you fork a field, add an NPC with new dialogue, and play it.

**Prerequisites:** the kit set up for command-line use ([CLI.md](../CLI.md#setup-by-hand)) with the
`assets` extra (UnityPy). Run `ff9mapkit doctor`. It must report the game install found and
`templates : extracted`.

If `ff9mapkit` is not found right after installing, open a new terminal. `py -m ff9mapkit <cmd>` works
only in a source checkout or a `pip install`.

## 1. Pick a donor field

```powershell
ff9mapkit list-fields glgv          # filter by zone code: iccv, grgr, alxt, trno, vgdl, ...
```

The donor is the real field you copy. A zone code is part of the name of the field's background
folder. `ff9mapkit find-field` matches a field id, or part of a field's file or script name
(`ff9mapkit find-field treno`, `grgr`). Place names (`"ice cavern"`) work only from a source checkout.
The installed kit does not include the name table. In the Workspace, **Fields ▸ Import** ▸ **Cards…**
shows every real field's background art, so you can pick a room by sight.

To see what a fork of the field will and won't reproduce:

```powershell
ff9mapkit fork-report glgv_map792_gv_rm1_0
```

The report says whether the cast stays the same or changes with the story, lists what depends on the
story, and suggests a story point to start from when the field needs one. See
[FORK_REPORT.md](../FORK_REPORT.md).

## 2. Fork it

```powershell
ff9mapkit import glgv_map792_gv_rm1_0 --out myroom --name MYROOM --verbatim --id 4310
```

This writes `myroom\MYROOM.field.toml` and the art, camera and floor files it uses.

The command prints the bounds of the walkmesh, which is the walkable floor. The floor is usually a
smaller shape inside those bounds, so a point inside them can still be off the floor. The Workspace's
Editor draws the floor on the art.

- `--verbatim` copies the donor's real script and dialogue, so its doors, story conditions and NPCs
  work as in the original. Without it you get the real art and floor with a new script made by the kit.
  That is simpler to edit but keeps less of the original.
  [FORK_FIDELITY.md](../FORK_FIDELITY.md) compares the modes.
- `--id 4310` sets the field's id. Without it the import picks the next free id from 4100 and prints it
  (`field id: N`). Any id from 4000 to 32767 works, except 9000–9012, which the world map uses, and 16000,
  which is the game's ending. For a mod you will share, stay between 4000 and 9899. No other installed mod may use the same id. See [GLOBAL_RESOURCES.md](../GLOBAL_RESOURCES.md).

## 3. Add an NPC

Open `myroom\MYROOM.field.toml` and add an `[[npc]]` block, with `pos` on the walkable
floor (the position below is on this donor's floor):

```toml
[[npc]]
name = "Guide"
preset = "vivi"              # place a cast model by name; `ff9mapkit archetypes` lists them
pos = [600, -450]            # world (x, z) on the walkable floor, clear of the spawn
dialogue = "This line is not in the original game."
```

On a verbatim fork the donor's script keeps running, and your `[[npc]]` is added on top.
To edit it in the Workspace instead, open it there with **Field ▸ Open Field…**.

## 4. Lint, build, install

```powershell
ff9mapkit lint myroom\MYROOM.field.toml
ff9mapkit build myroom\MYROOM.field.toml --out dist\MyFirstField --mod-name MyFirstField
```

`lint` runs every check that doesn't need the game: content off the floor or too close to a wall,
flags nothing sets, bad layer art. `build` writes the whole mod into `--out`. Install it:

1. Copy `dist\MyFirstField\` into the FF9 install folder, next to `FF9_Launcher.exe`.
2. Close the game and the launcher. In `Memoria.ini`, under `[Mod]`, add `"MyFirstField"` to both
   `FolderNames` and `Priorities`, at the same position in each.

Edit both lists. The Memoria Launcher rewrites `FolderNames` from `Priorities` each time it starts, so a
change to `FolderNames` alone is lost. The launcher also finds the new folder by itself, but puts it at the
end of the list; the edit lets you choose its position.

## 5. Reach it in-game

There are two ways in:

- **Start New Game in your field.** This works without the Dream World IX engine bundle, but a forked
  field needs the bundle to behave fully like the original ([ENGINE.md](../ENGINE.md)).

  ```powershell
  ff9mapkit newgame 4310 --mod-folder MyFirstField
  ```

  Launch the game and choose New Game. The opening movie plays, then you are in field 4310. The
  command prints the path of a `revert_newgame_from_stock.py` script. Run it to get the normal New Game
  back. To point New Game at another field instead, use `newgame <other-id>`.

- **Warp with the debug menu (~).** This needs the engine bundle. To install it, run
  `ff9mapkit setup --install-engine <zip>`. Launch the game once so the new id registers, load a save or
  start a game, then use **~ → Go → Warp to field → 4310**.

Check that the field draws, the NPC is there, and talking to it shows your line.

## Next

- Test changes without relaunching: [C3 — Deploy automation](c3-deploy-automation.md)
- Add choices and cutscenes: [08 — Dialogue choices & a cutscene](08-dialogue-cutscene.md)
- Everything a `field.toml` can declare: [FORMAT.md](../FORMAT.md)
