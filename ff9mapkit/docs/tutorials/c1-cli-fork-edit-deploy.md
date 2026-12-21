# C1 — The CLI: fork, edit, deploy

```toml
[tutorial]
track = "C"
step = 1
goal = "Fork a room, add an NPC, deploy it and reload it in-game, all from the terminal."
requires = ["game", "assets", "engine-bundle"]
```

This page does steps S1 and S2 of the core track in the terminal. If `ff9mapkit` is not found,
open a new terminal. In a source checkout or a `pip install`, `py -m ff9mapkit <cmd>` also works.

Track C does not repeat the core track feature by feature. [C2 §3](c2-field-toml-by-hand.md) shows
gateways, flags, cutscenes and encounters as text, and [`FORMAT.md`](../FORMAT.md) documents every
key. To build each feature step by step, use the core track's
[S3](s3-gateways.md)–[S6](s6-encounters.md). The forms there write the same TOML you write here.

**Starting from:** a toolkit set up for command-line use ([CLI.md](../CLI.md#setup-by-hand), with the `assets` extra).
Verify:

```powershell
ff9mapkit doctor
```

It must report the game install found and `templates : extracted`. Step 5 also uses the in-game debug
menu (`~`), which comes with the [engine bundle](../ENGINE.md).

## 1. Pick a donor field

The donor is the real FF9 field you copy.

```powershell
ff9mapkit list-fields glgv          # filter by zone code: iccv, grgr, alxt, trno, vgdl, ...
```

A zone code is part of the name of the field's background folder. `ff9mapkit find-field` matches a
field id, or part of a field's file or script name (`ff9mapkit find-field treno`, `grgr`). Place
names (`"ice cavern"`) work only from a source checkout. The installed kit does not include the name
table. To choose by picture, use **Fields ▸ Import** ▸ **Cards…** in the Workspace.

To see what a fork of the field will and won't reproduce:

```powershell
ff9mapkit fork-report glgv_map792_gv_rm1_0
```

If the field has NPCs, add `--explain` to read what each one does when you talk to it.

## 2. Fork it

```powershell
ff9mapkit import glgv_map792_gv_rm1_0 --out myroom --name MYROOM --verbatim
```

This writes `myroom\MYROOM.field.toml` and the art, camera and floor files it uses. `--verbatim`
also copies the donor's real event script and text, so the room behaves most like the original.

The command prints the bounds of the walkmesh, which is the walkable floor. The floor is usually a
smaller shape inside those bounds, so a point inside them can still be off the floor. The position in
step 3 is on this donor's floor.

## 3. Add the NPC — in the file

Open `myroom\MYROOM.field.toml` and add this block. It is what the NPC form in S2 writes:

```toml
[[npc]]
name = "Guide"
preset = "vivi"              # a cast model by name; `ff9mapkit archetypes` lists them
pos = [600, -450]            # world (x, z) on the walkable floor, clear of the spawn
dialogue = "This line is not in the original game."
```

On a verbatim fork the donor's script keeps running, and your `[[npc]]` is added on top.
`ff9mapkit edit myroom\MYROOM.field.toml` opens the same file in a form editor.

## 4. Lint

```powershell
ff9mapkit lint myroom\MYROOM.field.toml
```

`lint` runs every check that doesn't need the game: content off the floor or too close to a wall,
flags nothing sets, misspelled keys, bad layer art. It can't tell you how the room looks, so check
that in-game.

## 5. Deploy and reload

Deploy to a test slot, a field id you use for trying things out:

```powershell
ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply
```

`--id` is the slot. Without `--apply` the command only prints the plan. With it, the deploy first
undoes the slot's previous deploy, then writes `revert_deploy_30001.py` so you can undo this one.

From a repo checkout, `py tools\deploy_field.py myroom\MYROOM.field.toml --id 30001` is the same
deploy, applied straight away. Pass `--id` there too, or it uses the shared default slot.

The first deploy of a new id needs one game relaunch, which registers the id. Reach the field with
**~ → Go → Warp to field → 30001**. After that, repeat the loop from S2:

**edit → deploy → ~ → Go → Reload field → look.**

Check in-game that the field draws, the NPC is there, and talking to it shows your line. To undo:

```powershell
py tools\scroll_out\revert_deploy_30001.py
```

That is the path on a repo checkout. On an installed copy the script is in your user cache, and the
deploy prints its path. In the Workspace, the **Deployed here** box on **Play ▸ Build & Deploy**
lists your deploys, and **Revert selected…** undoes one.

To install a field into a mod folder of its own, drop `--id`
(`ff9mapkit deploy myroom\MYROOM.field.toml --apply`). To build and register the folder by hand, see
[tutorial 01 §4–5](01-first-fork.md), which also covers starting New Game in your field.

## The bridge back to the GUI

Anything you build here opens in the Workspace: **Field ▸ Open Field…**, then pick the `field.toml`.
When the Workspace runs a command, it shows it in the Output console.
[C4](c4-gui-cli-bridge.md) lists the command for each Workspace action.

## Next

- Read and edit the project file: [C2 — `field.toml` by hand](c2-field-toml-by-hand.md).
- Slots, reverts, mod folders and when to relaunch:
  [C3 — Deploy automation](c3-deploy-automation.md).
- A first fork installed in a mod folder of its own: [01 — First fork](01-first-fork.md).
