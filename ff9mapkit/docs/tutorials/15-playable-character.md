# 15 — A new playable character (`[[playable]]`)

```toml
[tutorial]
track = "D"
goal = "Recruit a genuinely new party member — its own name, stats, and command menu — with zero engine changes."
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

This adds a **new engine `CharacterId`**: a 13th party member alongside all 12 canon characters,
not a reskin of an existing slot. It has its own name, its own stats, its own save presence, and
(optionally) its own battle model, animations, portrait, and command menu. The whole thing is
data: CSV rows, a name directive, and one recruit op in the field script. **No DLL, stock
Memoria.** The only exception is a custom battle *formula* (`script`), which uses the
Scripts-DLL channel.

**Starting from:** any field project of your own, open in the Workspace: the core track's room
([S1](s1-fork-and-deploy.md)), a fork, or a new field ([03](03-original-art-field.md)). The proof
field [`examples/thirteenth-character/`](../../examples/thirteenth-character/iviv.field.toml) is
the worked reference for everything below; read it alongside this page, and author in your own
project rather than editing the example in place. It is in the source repository under
`ff9mapkit/examples/thirteenth-character/`; the installed kit does not include it. Use a source
checkout, or read
[`iviv.field.toml`](https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/examples/thirteenth-character/iviv.field.toml)
on GitHub.

## 1. Define and recruit

In the left-hand tree, select the field's **Playables** group and click **Add Playable**. The new
entry is already a working character, named `Newhero`, cloned from Vivi and set to join:

- **Name** — the menu and battle name (no `;` or `#`). Call it `Iviv`.
- **Borrow from** — required. The character starts as a clone of a canon character's stats, equip
  set and battle rig: Vivi gives a mage, Steiner a knight. Everything diverges from there.
- **Recruit at field load** — checked, the build puts a real party-add at the start of the field's
  script, so the character joins the moment the field loads. Unchecked, the character exists but
  never joins.
- **Character id** — leave it blank for your first custom character: blank always means `12`.
  Give a second Playable `13`, a third `14`, and so on. From the id, the kit allocates every band
  (stats rows, presets, commands) so custom characters never collide.

**Ctrl-S** saves, and **Check** on the toolbar validates the block.

Stat overrides have no form field yet. Add them by hand to the same `[[playable]]` block: press
**Ctrl-S**, then open the file with **Open .toml** on **Fields ▸ Cutscene** (it opens the field's
file in your default text editor), or open the `.field.toml` from your project folder in Notepad.
Save it there; the Workspace reloads the file the next time it saves, checks or deploys, and asks
first if it holds unsaved edits of its own. The form keeps keys it doesn't show when it saves:

```toml
[[playable]]
name = "Iviv"            # the menu/battle name (no ';' or '#')
borrow = "vivi"          # clone a canon character's stats + rig as the starting point
recruit = true           # join the party when this field loads
stats = { magic = 40 }   # optional overrides on the cloned stats
```

Every key: [`[[playable]]` in the
reference](../FORMAT.md#playable--a-brand-new-custom-playable-character).

## 2. Deploy, relaunch, New Game

The character's CSV rows and name lines travel with the field's build. They load at **game startup
and New-Game init**, not on a field reload, so the order matters:

1. **Deploy.** Open **Play ▸ Build & Deploy** and choose **Install to game**: it builds the field
   at its own id into your game's mod folder (normally `<game>\FF9CustomMap`), replacing whatever
   that folder already had at that id, and backs the folder up first so **Revert** can undo it. It
   does not check whether another field already uses the id. Then press **Deploy** (**F9**), the
   button at the right end of the row above the tabs. **Test slot** or **Deploy at its own id**
   work too.
2. **Point New Game at the field.** Open the tab's **Advanced** drawer (it starts closed in Guided
   mode) and, in its **New Game entry** section, check that **Field id:** holds the id you
   deployed to (the field's own id, or the slot's for a **Test slot** deploy) and click
   **Point New Game here**. (With the Dream World IX engine bundle
   you can skip this and use **~** → **Go** → **Warp to field** after step 4 instead.)
3. **Relaunch FF9.** The debug menu's **Reload field** re-reads only the field's own files and will
   not pick up the character rows.
4. **New Game.** The engine builds its roster from the loaded rows, so the new id must be present
   when the party is set up. New Game lands in your field, and its script recruits the character.

**Revert New Game** on the same tab puts the normal opening back.

**What you should see:** Iviv in the party menu as soon as the field has loaded.

## 3. Verify: the three proofs

"A real party member" breaks down into three checks you can see:

1. **Appears** — open the party menu: the character is its own entry, with its own name and the
   overridden stats. Equip, Status, and Ability all open on it.
2. **Fights** — if the room has encounters ([S6](s6-encounters.md) arms them in one form), the
   character takes its place in the battle line and acts with its own commands.
3. **Saves** — save at a save point, then reload that save from the title: the character is still
   in the party, with level, EXP, HP/MP, gear, AP and bench place intact. Persistence rides
   Memoria's extra save block.

The proof field wires all three into one room (encounters and a save point). To run it as an
end-to-end check, download the
[`thirteenth-character` example](https://github.com/GameJawnsInc/Dream-World-IX/tree/master/ff9mapkit/examples/thirteenth-character)
from GitHub into a folder of your own (the installed kit does not include the examples), open
`iviv.field.toml` with **Field ▸ Open Field…**, and deploy it as in §2.

## 4. Standing caveats

- **Open the rename screen only through a choice row.** A `[[choice]]` option with
  `rename = <id>` opens it the safe way; a raw custom id sent to the screen renames someone else (a
  canon character). The choice option form has no rename field yet, so add `rename` by hand
  (**Open .toml**, as in §1).
  Until renamed, the name comes from the deploy.
- **Fields draw only the party leader.** The new character shows in the menu and in battle, not as a
  walking follower in the field. Expected engine behavior, not a bug.
- **Saves keep a custom character only while its mod is installed.** Loading a save with the mod
  missing drops the character, and the next save loses it for good.
- **On stock Memoria, story party changes drop a custom character from the bench.** Real FF9 fields
  rebuild the roster with masks that never include an id of 12 or more; fields the kit builds never
  do this. The custom engine fixes it. Detail:
  [the reference](../FORMAT.md#playable--a-brand-new-custom-playable-character).

## 5. Going further: each one optional

- **Its own battle look** — check **Custom battle model** to mint an independent, editable copy of
  the borrowed battle model bound to the new character, so reshaping or recoloring it in Blender
  ([tutorial 10](10-custom-model.md)'s loop) never touches the donor. Check **Custom battle
  animset** too and the 34 battle motions become the character's own editable clips. Edit them in
  **Assets ▸ Models**, section **Custom playable's battle animset**: pick the `field.toml`, click
  **Export donor .glb…** (one Blender Action per battle motion), edit in Blender, then
  **Route edited .glb…**. Relaunch to see the edit. To keep it across re-deploys, set
  **Animset edits (.glb)** to the edited file.
- **A menu portrait** — **Portrait PNG** takes a 132×190 PNG and puts a custom avatar in the party
  menu, via a loose atlas override.
- **Its own command menu** — a `[playable.abilities]` table gives the character its own preset:
  stock commands by name, or a minted one-of-a-kind command with a curated spell pool, including
  custom abilities cloned from stock donors and retuned (power, element, MP, inflicted statuses).
  The proof field's "Spark" command mixes Black and White Magic, which no canon character does,
  plus two custom spells. This table has no form yet: write it by hand (**Open .toml**, as in
  §1), copying from the proof field.

All of these are worked, commented, and in-game proven in the example's
[`iviv.field.toml`](../../examples/thirteenth-character/iviv.field.toml); the key tables live in
[the reference](../FORMAT.md#playable--a-brand-new-custom-playable-character).

## From the command line

The `[[playable]]` block compiles with the field; there is no separate verb. Check it, and export or
route the battle animset, with:

```powershell
ff9mapkit lint myroom\MYROOM.field.toml
ff9mapkit playable-anims myroom\MYROOM.field.toml --export anims.glb
ff9mapkit newgame 30001
```

`playable-anims` needs a character with its own battle animset: **Custom battle model** and
**Custom battle animset** checked (§5), or `custom_battle_model = true` and
`custom_battle_anims = true` in the block. Without them it says there is nothing to export.

`playable-anims` is what the Models tab's two buttons run (`--edit <glb> --deploy <mod folder>`
routes the edit). `newgame` is **Point New Game here**. The reversible per-id deploy the Build
tab runs is `ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply`. The proof field is in
the source repository (the installed kit does not include the examples) and deploys the same way
from a checkout's root:

```powershell
ff9mapkit deploy ff9mapkit\examples\thirteenth-character\iviv.field.toml --id 30001 --apply
```

## Next

- The example's [README](../../examples/thirteenth-character/README.txt): the full proof recipe,
  including the Blender animation-edit loop.
- [Tutorial 10 — Edit a character model](10-custom-model.md): the mesh/texture round-trip the
  custom battle model plugs into.
- Battle-side depth (formulas, tuning): [BATTLE_DESIGN.md](../BATTLE_DESIGN.md) ·
  [SCRIPTS_DLL.md](../SCRIPTS_DLL.md).
