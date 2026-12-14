# Starting-state capstone

A **New Game that boots directly into a custom field** with its starting **beat, party, bag, and gear**
all seeded from one entry `field.toml`. This is the narrative-state north star made concrete: not "fork a
field and walk around at scenario-zero," but "start a fresh game and land in the right beat, as the right
party, holding the right things."

## The four channels (one field, one mod folder)

| Block | Lands in | Read by the engine at | Owner |
|---|---|---|---|
| `[startup]` | the field `.eb` (prepended to `Main_Init`) | field load — ScenarioCounter + a `gEventGlobal` bit | story_flags |
| `[party]` | the field `.eb` (prepended to `Main_Init`) | field load — `B_PARTYADD` adds to the menu/battle roster | story_flags |
| `[start_inventory]` | `StreamingAssets/Data/Items/InitialItems.csv` | **New Game** (`ff9item.FF9Item_Init`) | items_equipment |
| `[[equipment]]` | `StreamingAssets/Data/Characters/DefaultEquipment.csv` | **New Game** (`ff9play.FF9Play_Init`) | items_equipment |

`build`/`deploy` compose all four automatically — the two `.eb` levers at script synthesis, the two
CSVs at the mod-write stage — from this single entry field. The CSVs are **read only at a true New Game**,
so the proof is a New Game, not a debug-menu warp (which skips them).

## Why `[party]` adds Steiner + Freya but *not* Zidane

At New Game `FF9Play_Init` seeds **Zidane into party slot 0** (slots 1–3 = `NONE`) and builds every PLAYER
struct with its `DefaultEquipment` row. So `[party]` adds the **others** on top (re-adding Zidane would
duplicate the slot), and a member added by `[party]` **joins wearing its `[[equipment]]` gear** — Steiner
walks in with Excalibur + Genji because his PLAYER struct was built with that delta at new-game init.

## Run it

**In the Workspace:** **Field ▸ Open Field…** and pick `capstone.field.toml`. A bundled example opens
read-only, so copy it to a folder of your own first (the banner says so; the Cutscene tab's **Copy to a
folder of mine…** button makes the copy and opens it). Then **Play ▸ Build & Deploy**: deploy it to the
test slot 4003 in `FF9CustomMap` (**Deploy**, F9), and in the **New Game entry** section type `4003` and press
**Point New Game here**.

**From the command line** (from the kit root, `ff9mapkit/`):

```sh
ff9mapkit lint examples/capstone/capstone.field.toml

# Deploy to field 4003 in the highest-priority mod folder (the deployed field must live there, and
# InitialItems.csv is highest-priority-wins, so it must not be shadowed by a higher folder).
# Without --apply it is a dry run that prints the plan:
ff9mapkit deploy examples/capstone/capstone.field.toml --id 4003 --mod-folder FF9CustomMap --apply
# The deploy prints its undo script, revert_deploy_4003.py: run it with `py <that path>` to restore the
# start-state CSVs and drop field 4003.

# Point New Game at 4003: this writes the field-70 New Game override (from the stock file) so the opening
# ends with Field(4003). The override is SINGLE-OWNER -- whatever you pointed New Game at before
# (a World Hub, a campaign) is replaced. Add --dry-run to preview:
ff9mapkit newgame 4003

# Optional, repo checkout only: strip the ~2 s opening cinematic from that override so New Game flows
# straight into the warp (idempotent -- reports "already clean" if done):
py ../tools/skip_opening_fmv.py

# Relaunch, then New Game.
```

**What to see:** the title screen → the opening (no FMV if you stripped it) → field 4003. Party menu = **Zidane / Steiner / Freya**,
Steiner wearing **Excalibur + Genji Helmet + Genji Armor**; the bag holds the custom items (incl. an
Excalibur — unmistakably not a real new-game bag); **~ → Flags** shows ScenarioCounter `2600` and bit
`8712` set. One New Game proves all four channels.

The entry mechanism is engine-independent (a stock-Memoria mod field-70 override; the only custom DLL is the
debug menu (~)) — see `newgame` in [`docs/CLI.md`](../../docs/CLI.md) and the New Game step of
[tutorial 04](../../docs/tutorials/04-campaign.md#5-deploy-and-wire-new-game). **Precondition:** this test
assumes New Game points at 4003 (`ff9mapkit newgame 4003`, the "Run it" step above). That override is
single-owner — a later World-Hub or campaign deploy may point New Game elsewhere, so re-run it if New Game
doesn't land in 4003. The placeholder art is the kit's own (copied from `examples/SHOWCASE`); repaint
`art/*.png` to taste.
