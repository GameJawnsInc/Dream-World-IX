# S1 — Fork and deploy a field

```toml
[tutorial]
track = "S"
step = 1
goal = "Fork a real FF9 room, deploy it under your own id, and walk it in the game."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Suggest a test room…"
widget = "import_field.rooms_btn"

[[tutorial.ui]]
label = "Preview fidelity"
widget = "import_field.preview_btn"

[[tutorial.ui]]
label = "Import field"
widget = "import_field.import_btn"
```

By the end of this step, FINAL FANTASY IX loads a room that belongs to your mod, under your own
id, and your party walks around in it. The rest of the core track builds on this room.

The whole track uses the **Workspace**, the desktop app. The Workspace runs the same `ff9mapkit`
commands you could type in a terminal, and shows their output in the Output console at the bottom.
The [CLI track](c1-cli-fork-edit-deploy.md) covers the terminal route.

**Starting from:** Dream World IX installed and set up ([Setup](../../../SETUP.md) §2–§3). Open
**Dream World IX (Workspace)** from the Start menu. From a source checkout, run
`py apps\ff9_workspace.pyw`. If it won't open, see
[Troubleshooting](../TROUBLESHOOTING.md#the-workspace-wont-open).

Step 4 uses the in-game debug menu (`~`), which comes with the engine patches. The installer adds
them by default. If you skipped them, use the **Settings** button (sliders icon, top right) ▸
**Setup & health…** ▸ **Install engine patches…** ([ENGINE.md](../ENGINE.md#installing-the-custom-engine)).
Without the patches, choose **In-place** in step 3 and enter the donor room the normal way. The
other destinations need the debug menu, or a New Game pointed at the room
([tutorial 03 §2](03-original-art-field.md#2-deploy-the-placeholder-first) shows how).

## 1. Check setup on Home

The **Home** tab has the setup checklist. Its first two rows, **Point the kit at your FF9 install**
and **Extract the base templates**, must say *done*. If one doesn't, press the button on its row:
it opens the Setup & Health dialog. The toolkit ships no Square Enix data, so it copies the
templates from your own install, once.

![The Workspace Home screen with the setup checklist](../../../docsite/assets/shots/home-ready_mist.png)

## 2. Fork a room

A *fork* copies one real FF9 screen (its art, walkable floor, camera and script) into a project you
can edit. The room you copy is called the *donor*.

![The Fields ▸ Import tab — ① the donor field, ② Preview fidelity, ③ the fork mode, ④ Import field](../../../docsite/assets/shots/import-fork_mist.png)

1. Open the **Fields ▸ Import** tab.
2. Click **Suggest a test room…** and pick one from the list. The first search takes about 45
   seconds. The suggestions are rooms with a close camera and one playable character, which fork
   cleanly. Many of them scroll, and a few have two cameras. If you already know the room you want,
   type its number or part of its file name in the field box (①) instead.
3. Click **Preview fidelity** (②) to see what the fork will and won't reproduce, before anything is
   written. Some rooms still run story logic of their own, such as setting story flags or handing
   out items. The *Story writes* and *Items* lines in the report say so.
4. Leave **Fork mode** on Verbatim (③), the closest copy. Under **Write to:**, keep the suggested
   folder or pick your own.
5. Type an id of your own in **Field id:**, say `4200`, so you know it later. Every deployed field
   needs its own id, across all your mod folders. If you leave the box on *auto*, the Workspace picks
   the next id no mod folder in your install uses, from 4100.
6. Click **Import field** (④). The Output console names the id the fork got.

The forked project opens in the left-hand tree.

## 3. Deploy

![The Build & Deploy tab with a verbatim fork open — ① In-place on the real field, ② Test slot, ③ Deploy at its own id, ④ Install to game, ⑤ Build only](../../../docsite/assets/shots/build-deploy_mist.png)

Open **Play ▸ Build & Deploy** and pick where the fork goes:

- **In-place** (①): your fork replaces the donor room in the game, and you reach it the normal way.
  This is pre-selected for a verbatim fork.
- **Test slot** (②): the shared test id, 4003. It overrides your field's own id, and it holds one
  room at a time.
- **Deploy at its own id** (③): the fork goes in at the id you gave it.
- **Install to game** (④): the fork is built into your game's mod folder (`FF9CustomMap`) at its own
  id. Other fields there stay as they are. The whole folder is backed up first, so **Revert install**
  undoes it.
- **Build only** (⑤): compiles to a folder and leaves the game alone. Use it for sharing; see
  [S7](s7-package-a-campaign.md).

The first three merge only this field into the mod folder. The **Revert** button beside
**Build / Deploy** undoes only that deploy, and its label names it, such as **Revert own-id deploy**.
All five work on an installed copy of Dream World IX and from a source checkout.

For this track, pick **Deploy at its own id**. [S3](s3-gateways.md) connects two rooms by their ids,
so each room must be deployed at its own.

Press **Build / Deploy**. The **Deploy** button at the right end of the bar above the tabs (**F9**)
does the same. The Output console shows the build.

The first deploy of a field needs one game relaunch, in-place included, because the game registers
fields only when it starts. The very first time, start the game from the Memoria launcher: it switches on a new mod folder
by itself. After that, ordinary edits need only **~ → Reload field**. Later steps say when something
else needs a relaunch.

## 4. Verify in-game

In the game, press **~** (tilde) to open the debug menu, choose **Warp to field**, and enter your
field's id. The Build & Deploy tab shows the id on its destination line. An in-place deploy needs no
warp: enter the room normally.

**What you should see:** the forked room appears under your id, and the party walks the same floor
as in the original. If the screen is black, the id was probably not registered. Relaunch once, and
check that `FF9CustomMap` is ticked in the Memoria launcher's mod list. For anything else, see
[Troubleshooting](../TROUBLESHOOTING.md).

## Next

- [S2 — Add an NPC and dialogue](s2-add-an-npc.md): put a character in the room, then edit, deploy
  and reload.
- [18 — Remix a real field](18-remix-a-real-field.md): what a fork keeps, and how to change its story
  beat, its own lines and its doors.
- [Fork fidelity](../FORK_FIDELITY.md): everything a fork does not reproduce yet.
