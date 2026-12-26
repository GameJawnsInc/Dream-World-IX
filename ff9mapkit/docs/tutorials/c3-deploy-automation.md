# C3 — Deploy automation: slots, reverts, relaunch rules

```toml
[tutorial]
track = "C"
step = 3
builds_on = ["c1-cli-fork-edit-deploy"]
goal = "Test changes without relaunching the game: test slots, undoing a deploy, mod folders, and when you still have to relaunch."
requires = ["game", "engine-bundle"]
```

Once a field id is registered, you can test a change to that field in seconds without relaunching the
game.

**Starting from:** C1's fork (`myroom\MYROOM.field.toml`). Any field project works.

**Prerequisites:** the Dream World IX engine bundle, which adds the in-game debug menu (~). See
[ENGINE.md](../ENGINE.md). Without it, use the standalone path at the bottom of this page.

In the Workspace, choose **Test slot** or **Deploy at its own id** on **Play ▸ Build & Deploy**, then
press **F9**.

## The loop

1. **Edit** a `field.toml` (by hand, `ff9mapkit edit`, the Workspace, or a Blender export).

2. **Deploy into a slot:**

   ```powershell
   ff9mapkit deploy myroom\MYROOM.field.toml --id 4003 --apply    # the shared test slot
   ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply   # a slot of its own
   ```

   Without `--apply` it prints the plan and writes nothing.

   For throwaway slots, use an id from 30000 to 32767. An id above 32767 can't be reached. Never use
   9000-9012: the game keeps those for the world map, and a field there shows a black screen. 16000 is
   the game's ending, so no field can have that id either.

   With `--id`, the deploy:

   - builds the field with that id and a test name: `TESTROOM` at 4003, `TEST<id>` elsewhere, or the
     one you give with `--name`. Your `field.toml` is not changed.
   - undoes the slot's previous deploy.
   - adds only this field to the mod folder. Other fields there stay registered.
   - switches the mod folder on in the game's mod list, if it is off or not in it yet
     ([the mod list](../CLI.md#the-mod-list)).
   - backs up the files it changes and writes `revert_deploy_<id>.py`, which undoes this deploy.

   The mod folder is the first of these that is set: `--mod-folder`, `$FF9_MOD_FOLDER`, a
   `.ff9deploy.toml` file. Otherwise it is the folder that the game already shows this room from, if it
   has it under this id and name, and `FF9CustomMap` for any other.

   A repo checkout also has `py tools\deploy_field.py <field.toml> --id N`. It is the same deploy,
   applied straight away. Pass `--id` there too. Without it the script uses the shared slot 4003, or
   the id set in `.ff9deploy.toml`.

3. **Reload in-game with the debug menu.** Press the **`~`** (tilde/backquote) key to open it. Engine
   bundles older than 2026-07-20 use F6. The menu has three tabs, and what they show depends on whether
   you are in a field, a battle or the world map:

   - **Go**: **Reload field** reads the current field's script, text, floor and art from disk again.
     **Warp to field** takes you to any registered id. You can also set the arrival entrance and the
     scenario (the story's progress number).
   - **Cheats**: boosters, healing, items, and a **Time scale** section (0.25× to 4×).
   - **Flags**: read, set, clear and snapshot story flags. Use it to check that an event really fired.
   - On the world map, **Go** shows **Teleport on the map** and **Reload overworld on a state**
     instead of the field reload.

   After an edit, deploy again, then use **~ → Go → Reload field**.

## When a relaunch is still required

**Reload field** does not pick these up, so relaunch after:

- the first deploy into a mod folder that the game did not load yet. The deploy says so.
- the first deploy of a new field id, or the first time a fork replaces its real room in place
- a change to `BattlePatch.txt` (battle tuning, battle music per encounter)
- a change to items, equipment, shops or character stats, or to item names in `TextPatch.txt`
- a change to the starting items or equipment. This also needs a New Game, because an existing save keeps
  what it has.
- a change to the engine itself

## Reverting

Each deploy prints the path of its `revert_deploy_<id>.py`. Run that script to undo the deploy. Other
ids are not affected. The script acts on the game folder that deploy wrote to, whatever
`$FF9_GAME_PATH` says later.

On a repo checkout the scripts are in `tools\scroll_out\`, where `revert_deploy.py` undoes the latest
deploy. On an installed copy they are in your user cache. In the Workspace, the **Deployed here** box on
**Play ▸ Build & Deploy** lists your deploys, and **Revert selected…** undoes one.

```powershell
py tools\scroll_out\revert_deploy_4003.py    # on a checkout: undo the 4003 deploy
```

Try it once before you need it:

1. Deploy a field into a slot.
2. Change something you can see (move C1's NPC), deploy again, and use **~ → Go → Reload field**. The
   change is in-game.
3. Warp to another field, then run the slot's `revert_deploy_<id>.py`.

**What you should see:** the script prints that your field was removed. The slot is as it was before
your first deploy, because the second deploy had already undone the first. A revert does not bring
back an earlier version of your field. For that, undo the edit in `field.toml` and deploy again.

## Campaigns and hubs

A campaign is a set of connected fields. A hub is a room in which the player
picks a story, and a story is one or more campaigns.
`ff9mapkit deploy-campaign <campaign.toml>` and `ff9mapkit deploy-journey <journeys.toml>` install
them. Both only print the plan until you add `--apply`, and both need a relaunch afterwards. Each
campaign deploy replaces everything in the campaign's mod folder. Both switch their mod folders on in the
game's mod list too; a hub's always goes to the top.

`deploy-campaign` also makes New Game start in the campaign's entry field (`--no-warp` skips that).
`deploy-journey` changes New Game only with `--newgame hub` or `--newgame entry`.

`ff9mapkit newgame <id>` points New Game at any deployed field. It writes immediately, so add
`--dry-run` to preview. It changes the entry the game reads now, in whichever of your mod folders that is
(a hub's, for example). It refuses an id that no mod folder has, because New Game would open on a black
screen.

A repo checkout has the same deploys as `tools\deploy_campaign.py` and `tools\deploy_journey.py`.

## Standalone path (no test slot, no debug menu)

This route works without the engine bundle, but you relaunch the game after every change.

1. Build the mod with `ff9mapkit build … --mod-name MyMod`.
2. Copy the mod folder into the game install.
3. Add its name to both `FolderNames` and `Priorities` under `[Mod]` in `Memoria.ini`, in the same
   order. The launcher rewrites `FolderNames` from `Priorities` each time it starts.
4. Launch the game.

[Tutorial 01 §4–5](01-first-fork.md#4-lint-build-install) walks through it.
