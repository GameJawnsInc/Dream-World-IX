# 04 — Fork a region into a campaign

```toml
[tutorial]
goal = "Fork a connected region of FF9 into one mod with import-chain."
requires = ["game", "assets"]
```

> **This is the command-line route.** In the Workspace, **Fields ▸ Import ▸ Browse FF9 regions…**
> forks a region into a campaign, and [07 — Fork FF9 in the Workspace](07-gui-journey.md) goes from
> fork to New Game. Use this page if you want to script it.

A **campaign** is a set of connected fields built and installed as one mod. `import-chain` starts at one
field, follows its doors, and forks every field it reaches, with their exits, encounters and music. It
writes one `campaign.toml` that lists them.

This example forks the Ice Cavern, fields 300 to 311. Field 312 is in the next zone, so it is reported
as an exit.

**Prerequisites:** the kit set up with UnityPy ([SETUP.md](../../../SETUP.md)).

## 1. Dry-run the walk

```powershell
ff9mapkit import-chain 300 --zones iccv --max-fields 20 --dry-run
```

This writes nothing. It prints each field with the fields its doors lead to, its encounters and its
music, and marks doors that depend on the story. Below that it lists doors that leave the zone, warps
made by the scripts, and exits to the world map.

To choose what gets forked:

- `--zones <codes>` stays inside the zones you name.
- `--whole-zone` takes every field in the starting field's zone, including rooms no door leads to.
- `--ids <ranges>` (e.g. `--ids 100-117`) takes exactly those fields. When the story returns to a place,
  FF9 uses a separate set of ids for it, so this lets you fork a single visit. The Workspace's
  **Browse FF9 regions…** list is split the same way.

Add `--verbatim` to copy each field's real script and text (see [tutorial 01](01-first-fork.md)). It
goes on the fork command in the next step.

## 2. Fork

```powershell
ff9mapkit import-chain 300 --zones iccv --id-base 4100 --campaign-name ICE_CAVERN --mod-folder FF9CustomMap-ice --out campaign\ice
```

The forked fields get ids 4100 to 4111. If you already use any of those, give `--id-base` another number.
The ids a fork gets by itself also start at 4100. Each one is a normal field project in its own folder
(`campaign\ice\IC_*\`). `campaign\ice\campaign.toml` lists the fields, the doors between them, the
exits that leave the region, and the mod folder to install into. Doors inside the region already point
at the new ids.

A new fork comes with lint warnings, about a dozen on the Ice Cavern. Read them with `lint-campaign`
(§4) before you deploy. Common ones:

- Two exits in the same spot. In the real game the story decides which one is taken. In the fork the
  door leads to one of them, and `later` on its `[[gateway]]` turns it to the other once a story flag is
  set ([FORMAT](../FORMAT.md#a-door-that-leads-elsewhere-later-later)).
- A door whose entrance number has no arrival spot in the next room. The player appears at that room's
  default spawn instead.
- A door to a field you didn't fork. With `--verbatim` it takes the player into the real game. Without it
  the door is left out (§3).
- A warp in a cutscene to a field you didn't fork. If it runs, the player ends up in the real game, and a
  scene they can't skip can get stuck there.

## 3. Edit members

Edit each field's `field.toml` as in tutorials [01](01-first-fork.md) and
[03](03-original-art-field.md): add NPCs, chests or a `[[savepoint]]`.

In a fork made without `--verbatim`, doors that led outside the region are `SEAM` comments in the field
files. To use one, write a `[[gateway]]` there with a target of your own.

Story flags shared by the whole campaign go in `campaign.toml` (see
[FORMAT.md](../FORMAT.md#story-flags--branching)).

## 4. Build and validate

```powershell
ff9mapkit lint-campaign campaign\ice\campaign.toml
ff9mapkit build-all campaign\ice\campaign.toml --out dist\ice
```

`lint-campaign` checks each field as the build does, that every door leads to a real field, and that the
fields' ids are valid and all different. `build-all` builds every field into one mod folder. Use it to
check the build or to make a folder to share. The deploy below does its own build.

## 5. Deploy and wire New Game

```powershell
ff9mapkit deploy-campaign campaign\ice\campaign.toml
ff9mapkit deploy-campaign campaign\ice\campaign.toml --apply
```

The first command only prints the plan. With `--apply`, the deploy backs up the mod folder, replaces
everything in it with the campaign, makes New Game start in the entry field, and writes a revert script.

The entry is the field you started from, here `IC_ENT`. To start somewhere else, add `--entry` with
another field's name. Names come from the field's background folder
(`fbg_n05_iccv_map085_ic_ent_0` → `IC_ENT`).

The deploy also puts `FF9CustomMap-ice` at the top of the game's mod list. When another folder changes New
Game too, the one that stands higher wins: the Memoria launcher shows the order under **MODS ▸ Installed
Mods**. If the folder is in the list already, the deploy leaves it where it is.

If the campaign sets the party's starting state, the game reads that part from the folder at the top of the
list. When another one stands there, the deploy puts it into that one. The dry run names the folder, and the
revert restores it.

Then relaunch the game, so that it reads the list and registers the new ids. New Game now starts in the
entry field. With the engine bundle, **~ → Go → Warp to field** takes you to any of the forked fields.

## Next

- Put it into a hub, the room that stories start from and lead back to: [05 — Assemble a journey](05-journey.md)
- What a fork does and doesn't reproduce: [FORK_FIDELITY.md](../FORK_FIDELITY.md)
