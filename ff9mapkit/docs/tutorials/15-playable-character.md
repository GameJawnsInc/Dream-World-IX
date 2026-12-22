# 15 — A new playable character (`[[playable]]`)

```toml
[tutorial]
track = "D"
goal = "Recruit a new party member with their own name, stats and command menu, with no engine changes."
requires = ["game", "gui"]

[[tutorial.ui]]
label = "Borrow from"
widget = "form:playable.borrow"

[[tutorial.ui]]
label = "Recruit at field load"
widget = "form:playable.recruit"

[[tutorial.ui]]
label = "Character id"
widget = "form:playable.id"

[[tutorial.ui]]
label = "Custom battle model"
widget = "form:playable.custom_battle_model"

[[tutorial.ui]]
label = "Custom battle animset"
widget = "form:playable.custom_battle_anims"

[[tutorial.ui]]
label = "Animset edits (.glb)"
widget = "form:playable.anim_edits"

[[tutorial.ui]]
label = "Portrait PNG"
widget = "form:playable.portrait"

[[tutorial.ui]]
label = "Point New Game here"
widget = "build_deploy.set_ng"
```

This adds a new party member beside FF9's own 12 characters. It has its own name, stats and place in
the save file. It can also have its own battle model, animations, portrait and command menu. All of it
is data, so **stock Memoria is enough**. The one exception is a battle *formula* of your own
(`script`), which needs a compiled add-on ([SCRIPTS_DLL.md](../SCRIPTS_DLL.md)).

**Starting from:** any field project of your own, open in the Workspace: the core track's room
([S1](s1-fork-and-deploy.md)), a fork, or a new field ([03](03-original-art-field.md)).

A finished example, `iviv.field.toml`, has everything on this page in one file. Read it alongside, and
build your character in your own project. It is in the source repository under
[`ff9mapkit/examples/thirteenth-character/`](../../examples/thirteenth-character/iviv.field.toml); the
installed kit does not include it, so use a source checkout or
[read it on GitHub](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/examples/thirteenth-character/iviv.field.toml).

## 1. Define and recruit

In the left-hand tree, select the field's **Playables** group and click **Add Playable**. The new
entry already works: it is named `Newhero`, copied from Vivi and set to join.

- **Name** — the menu and battle name (no `;` or `#`). Call it `Iviv`.
- **Borrow from** — required. The character starts with this one's stats, equipment and battle
  model. Vivi gives a mage, Steiner a knight.
- **Recruit at field load** — ticked, the character joins the party when the field loads. Unticked,
  the character exists but never joins.
- **Character id** — leave it blank for your first custom character; blank always means `12`. Give a
  second one `13`, a third `14`, and so on. If players may also run another mod that adds characters,
  pick ids that mod doesn't use.

**Ctrl-S** saves, and **Check** on the toolbar checks the block.

Stats have no form field yet, so add them to the file by hand. Press **Ctrl-S**, then open the file
with **Open .toml** on **Fields ▸ Cutscene**, or open the `.field.toml` from your project folder in
Notepad. Edit the same `[[playable]]` block and save:

```toml
[[playable]]
name = "Iviv"            # the menu/battle name (no ';' or '#')
borrow = "vivi"          # copy this character's stats, equipment and battle model
recruit = true           # join the party when this field loads
stats = { magic = 40 }   # optional: change the copied stats
```

The Workspace reloads the file the next time it saves, checks or deploys. It asks first if it holds
unsaved edits of its own. Keys the form doesn't show are kept when it saves.

Every key: [`[[playable]]` in the
reference](../FORMAT.md#playable--a-brand-new-custom-playable-character).

## 2. Deploy, relaunch, New Game

The game reads a character's data at **launch** and sets up its party at **New Game**. Reloading the
field does neither, so follow this order:

1. **Deploy.** Open **Play ▸ Build & Deploy** and choose **Install to game**. It builds the field at
   its own id into your game's mod folder (normally `<game>\FF9CustomMap`). It replaces any field
   already there at that id, without checking whose it is. It backs the folder up first, so
   **Revert** can undo it. Then press **Deploy** (**F9**), the button at the right end of the row
   above the tabs. **Test slot** or **Deploy at its own id** work too.
2. **Point New Game at the field.** Open the tab's **Advanced** drawer (it starts closed in Guided
   mode). In its **New Game entry** section, check that **Field id:** holds the id you deployed to:
   the field's own id, or the slot's for a **Test slot** deploy. Click **Point New Game here**.
   (With the Dream World IX engine bundle you can skip this, and use **~** → **Go** → **Warp to
   field** after step 4.)
3. **Relaunch FF9.**
4. **New Game.** It starts in your field, and the character joins.

**Revert New Game** on the same tab puts the normal opening back.

**What you should see:** Iviv in the party menu as soon as the field has loaded.

## 3. Verify: the three proofs

1. **Appears** — open the party menu. The character has its own entry, with its own name and your
   changed stats. Equip, Status and Ability all open on it.
2. **Fights** — if the room has encounters ([S6](s6-encounters.md) adds them), the character stands in
   the battle line and uses its own commands.
3. **Saves** — save at a save point, then load that save from the title. The character is still in the
   party (or on the bench, if you left it there), with its level, EXP, HP/MP, gear and AP.

The example has encounters and a save point in one room, so you can check all three there. Download the
[`thirteenth-character` folder](https://github.com/GameJawnsInc/Dream-World-IX/tree/master/ff9mapkit/examples/thirteenth-character)
into a folder of your own, open `iviv.field.toml` with **Field ▸ Open Field…**, and deploy it as in
§2. One of its spells has a formula of its own, so building it needs a C# compiler
([SCRIPTS_DLL.md](../SCRIPTS_DLL.md)).

## 4. Standing caveats

- **Open the rename screen only through a choice row.** Use a `[[choice]]` option with
  `rename = <id>`. Opening the screen with a custom id any other way renames one of FF9's own
  characters. The form has no rename field yet, so add `rename` by hand, as in §1.
- **Fields draw only the party leader.** The new character shows in the menu and in battle, and does
  not walk behind you in the field. That is how FF9 works.
- **Saves keep a custom character only while its mod is installed.** If you load a save without the
  mod, the character is dropped, and the next save loses it for good.
- **On stock Memoria, the story can drop a custom character who isn't in the active party.** The real
  game's fields rebuild the list of members, and their lists never include an id of 12 or more. Fields
  the kit builds don't do this. The Dream World IX engine bundle fixes it. Details:
  [the reference](../FORMAT.md#playable--a-brand-new-custom-playable-character).

## 5. Going further: each one optional

- **Its own battle look** — tick **Custom battle model** to give the character its own copy of the
  borrowed battle model. Reshape or recolour it in Blender as in [tutorial 10](10-custom-model.md); the
  original character doesn't change.
- **Its own battle animations** — tick **Custom battle animset** as well, and the 34 battle motions
  become the character's own.
  1. In **Assets ▸ Models**, find the section **Custom playable's battle animset** and pick your
     `field.toml`.
  2. Click **Export donor .glb…** and edit it in Blender. Each battle motion is one Blender Action.
  3. Click **Route edited .glb…** and relaunch to see the edit.
  4. Set **Animset edits (.glb)** to the edited file. Without it, the next deploy puts the original
     motions back.
- **A menu portrait** — **Portrait PNG** takes a 132×190 PNG for the party menu.
- **Its own command menu** — a `[playable.abilities]` table picks the character's commands. Use the
  game's own by name, or make a new command with its own list of spells. Spells can be copies of the
  game's, with your own power, element, MP cost and statuses. The example's "Spark" command mixes
  Blizzard and Cure with two custom spells. This table has no form yet, so write it by hand, copying
  from the example.

The example shows all of these, with comments. The keys are in
[the reference](../FORMAT.md#playable--a-brand-new-custom-playable-character).

## From the command line

The character is built with its field, so it has no command of its own. Check the field, deploy it with
an undo script, and point New Game at it:

```powershell
ff9mapkit lint myroom\MYROOM.field.toml
ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply
ff9mapkit newgame 30001
```

To export the battle animations:

```powershell
ff9mapkit playable-anims myroom\MYROOM.field.toml --export anims.glb
```

`playable-anims` is what the Models tab's two buttons run; `--edit <glb> --deploy <mod folder>` sends
the edit back. It needs a character with **Custom battle model** and **Custom battle animset** ticked
(§5), or `custom_battle_model = true` and `custom_battle_anims = true` in the block. Without them it
says there is nothing to export.

The example deploys the same way as your field, from the root of a source checkout:

```powershell
ff9mapkit deploy ff9mapkit\examples\thirteenth-character\iviv.field.toml --id 30001 --apply
```

## Next

- The example's [README](../../examples/thirteenth-character/README.txt): how to check it in the game,
  and the Blender animation steps in full.
- [Tutorial 10 — Edit a character model](10-custom-model.md): editing the mesh and textures of the
  custom battle model.
- Battle formulas and tuning: [BATTLE_DESIGN.md](../BATTLE_DESIGN.md) ·
  [SCRIPTS_DLL.md](../SCRIPTS_DLL.md).
