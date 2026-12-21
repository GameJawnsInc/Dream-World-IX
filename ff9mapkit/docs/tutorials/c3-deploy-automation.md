# C3 — Deploy automation: slots, reverts, relaunch rules

```toml
[tutorial]
track = "C"
step = 3
builds_on = ["c1-cli-fork-edit-deploy"]
goal = "Iterate without relaunching: test slots, reverts, mod-folder resolution, and when a relaunch is still required."
requires = ["game", "engine-bundle"]
```

The fast iteration loop. After the first registration, a field change is testable in seconds with
no game relaunch.

**Starting from:** C1's fork (`myroom\MYROOM.field.toml`) — any field project works.
**Prerequisites:** the Dream World IX engine bundle for the in-game debug menu (~)
([ENGINE.md](../ENGINE.md)); without it, use the standalone path at the bottom. In the Workspace
this loop is **Play ▸ Build & Deploy** → **Test slot** or **Deploy at its own id**, then **F9**.

## The loop

1. **Edit** a `field.toml` (by hand, `ff9mapkit edit`, the Workspace, or a Blender export).

2. **Deploy into a slot:**

   ```powershell
   ff9mapkit deploy myroom\MYROOM.field.toml --id 4003 --apply    # the shared test slot
   ff9mapkit deploy myroom\MYROOM.field.toml --id 30001 --apply   # a slot of its own
   ```

   Without `--apply` it prints the plan and writes nothing.

   Pick any id outside **9000-9012** (reserved for the engine's world-map dispatchers -- a field id
   there black-screens) and at or below **32767** (`fldMapNo` is Int16); the 30000-32767 scratch band
   is safest for throwaway slots.

   `deploy --id` sandboxes any `field.toml` into that slot: it overrides the build to the target id
   and a test name (`TESTROOM` at 4003, else `TEST<id>`; `--name` picks another) in memory, so the
   source file is untouched. It reverts that slot's previous deploy, merges only this field into the
   mod folder (every other field there stays registered), backs up the live
   `DictionaryPatch.txt`/`.mes`, and writes a per-id `revert_deploy_<id>.py`. Mod-folder
   resolution: `--mod-folder` → `$FF9_MOD_FOLDER` → `.ff9deploy.toml` → `FF9CustomMap`.

   A repo checkout also has `py tools\deploy_field.py <field.toml> --id N`: the same deploy,
   applied straight away. Pass `--id` there too; without it the script uses the shared slot 4003
   (or the id a gitignored `.ff9deploy.toml` pins).

3. **Reload in-game with the debug menu.** Press the **`~` tilde/backquote key** (F6 in engine
   bundles before 2026-07-20 — it moved because stock Memoria binds F6 to a cheat hotkey) to open a
   draggable popup with three tabs — **Go / Cheats / Flags** — whose contents adapt to where you
   are (field, battle or world map):

   - **Go** — *Reload field* (re-reads the current field's `.eb`/`.mes`/scene/walkmesh/art from
     disk) and *Warp to field* (any registered id, with a search filter and optional
     arrival-entrance / ScenarioCounter overrides). These two drive the loop.
   - **Cheats** — boosters, heal, give items, and a **Time scale** section (0.25–4×).
   - **Flags** — get/set/clear/snapshot `gEventGlobal` story flags. The reliable proof that an
     event fired even when dialogue text is shadowed by another mod folder.
   - On the world map, **Go** shows **Teleport on the map** and **Reload overworld on a state**
     instead of the field tools.

   After an edit: redeploy → **~ → Go → Reload field**.

## When a relaunch is still required

- the **first deploy of a new field id**, or the first one **in place** of a real field (registers its
  `DictionaryPatch` line);
- a **`BattlePatch.txt`** change (battle tuning, per-encounter BGM);
- **start-state CSVs** (`InitialItems`, `DefaultEquipment`, `BaseStats`, `Leveling`) or
  **`TextPatch.txt`** item names — read at startup / New Game;
- an **engine DLL** change.

## Reverting

Each deploy prints the path of its `revert_deploy_<id>.py`; running it undoes that id's deploy
and drops only that id's lines. It acts on the game folder that deploy wrote to, whatever
`$FF9_GAME_PATH` says later. On a repo checkout the scripts are in `tools\scroll_out\`
(`revert_deploy.py` there undoes the latest deploy); on an installed copy they are in the per-user
cache. In the Workspace, the **Deployed here** box on **Play ▸ Build & Deploy** lists them, and
**Revert selected…** runs one.

```powershell
py tools\scroll_out\revert_deploy_4003.py    # on a checkout: undo the 4003 deploy
```

Worth walking once deliberately, so the safety net is trusted before it is needed: deploy a
field into a slot, change something visible (move C1's NPC), deploy again, and
**~ → Go → Reload field** — the change is in-game. Now run the slot's `revert_deploy_<id>.py`
and reload again. **What you should see:** the previous deploy back in-game, exactly as it was —
the revert restored the slot's prior files, not merely deleted the new ones.

## Campaigns and journeys

`ff9mapkit deploy-campaign <campaign.toml>` and `ff9mapkit deploy-journey <journeys.toml>` install
multi-field projects; both are dry-run by default (`--apply` to write) and need a relaunch after
applying. `deploy-campaign` also wires New Game to the entry field; `deploy-journey` touches New
Game only with `--newgame hub|entry`. `ff9mapkit newgame <id>` points New Game at a field on its
own (it writes immediately; `--dry-run` to preview). A repo checkout has the same deploys as
`tools\deploy_campaign.py` and `tools\deploy_journey.py`.

## Standalone path (no test slot, no debug menu)

`ff9mapkit build … --mod-name MyMod` → copy the mod folder into the game install → register it in
`Memoria.ini [Mod] FolderNames` **and** `Priorities` (same order; the launcher rewrites
`FolderNames` from `Priorities` at every Play click) → launch. Engine-independent, but every
change costs a relaunch — the loop above exists because this is slow.
