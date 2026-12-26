# Dream World IX — Setup

Dream World IX is built around the **Workspace**, a desktop app that folds every authoring tool
into one window: fork a real FF9 screen, add characters and dialogue, wire doors and story flags,
build battles and models, and send the result into your game with one key. This page takes you
from nothing to the Workspace's Home screen, ready for the first tutorial.

Prefer the terminal? Everything here also exists as the `ff9mapkit` command line — see the
[command-line reference](ff9mapkit/docs/CLI.md). It is optional.

---

## 1. What you need

| Need | Detail |
|---|---|
| **Windows** | The installer, the Workspace and the in-game tools are Windows-first. |
| **A legally-owned FF9 (Steam or GOG)** | The kit reads base assets *from your install*; it ships zero game bytes. Steam and GOG are the same moddable Unity port (both auto-detected). The Microsoft Store / Game Pass version is **not** moddable. |
| **[Memoria](https://github.com/Albeoris/Memoria)** installed into that FF9 | The mod engine everything runs on — install it first, with Memoria's own installer. |
| **An internet connection on first install** | The installer downloads Python and the toolkit for you. |

**Back up the clean game folder before anything else.** Copy the entire `FINAL FANTASY IX`
install somewhere safe — it is the only true reset if something goes wrong.

## 2. Install

1. Download **`DreamWorldIX-Setup.exe`** from the
   [Releases page](https://github.com/GameJawnsInc/Dream-World-IX/releases) and run it. (Windows
   may show an "unknown publisher" warning for a new release — choose *More info → Run anyway*.)
2. Leave **"Install the Memoria engine patches"** ticked. Forked real fields, the in-game `~`
   debug menu, overworld editing and co-op all need them; the installer backs up the game's
   original files first. (What the patches are and how to undo them: [ENGINE.md](ff9mapkit/docs/ENGINE.md).)
3. On the last page, leave **"Open Dream World IX (Workspace)"** ticked and finish.

The installer finds your FF9 install and extracts the base assets the kit builds from. Afterwards
the Workspace is in the Start menu as **Dream World IX (Workspace)**.

> Developers can also install from PyPI or a source checkout — see
> [Install for command-line use](ff9mapkit/docs/CLI.md#install-for-command-line-use).

## 3. First launch: the Home checklist

![The Workspace Home screen with the setup checklist and quick-start cards](docsite/assets/shots/home-ready_mist.png)

The Workspace opens on **Home**. Its **Get started** checklist ticks itself off as you go:

1. **Point the kit at your FF9 install** — done already if the installer found the game. If not,
   press **Locate game…**: it opens **Setup & health**, where **Locate game…** again picks your
   `FINAL FANTASY IX` folder.
2. **Extract the base templates** — a one-time copy of a minute or two, derived from *your* install
   (the kit never ships Square Enix data). **Run setup…** opens **Setup & health**; press **Run setup**
   there.
3. **Fork your first field from the game** — the first tutorial, [S1](ff9mapkit/docs/tutorials/s1-fork-and-deploy.md).
4. **Deploy your fork and play it.**

Everything the kit needs is also on one page: the **Settings** button (the sliders icon, top right) ▸
**Setup & health…** shows
the game install, the templates, and the engine, with red rows to fix first. Its buttons:
**Locate game…**, **Run setup**, **Install engine patches…** (if you skipped them in the installer —
point it at the `dwix-custom-memoria-*.zip` from the Releases page), and **Re-check**.

## 4. A tour of the Workspace

The rail along the top groups the tabs by subject:

| Group | Tabs | What you do there |
|---|---|---|
| **Home** | Home | The Get started checklist, recent projects, quick-start cards. |
| **Fields** | Editor · Behavior · Cutscene · Import · Trace | Fork a real field (**Import**), or make one from a photo (**Trace**). Edit everything in it with forms — NPCs, dialogue with a live FF9-window preview, doors, chests, story flags, encounters, music, cutscenes, NPC behavior. |
| **Maps** | Map · Screenplay · Floorplan · World | A campaign's fields as a connected map; its story script, scene by scene; lay rooms out on a plan and compose them into a wired dungeon; the overworld. |
| **Battles** | Battle · Summons | Fork and tune battles (enemies, formations, AI); look inside stock summons and recolour them. |
| **Assets** | Models · Sounds | Browse every FF9 model and sound; export, edit, re-import, and mint new ones. |
| **Play** | Build & Deploy · Story State · Item & Equip · Co-op | Send your work into the game, edit a save's story flags and items, play with a friend. |

Around the tabs: a project tree on the left (hub ▸ story ▸ campaign ▸ field ▸ object; right-click a story
or a field to rename, move or remove it), an Inspector on the right with the field's art, and an
**Output** / **Problems** console at the bottom that lints as you type. **Ctrl-K** searches every
command; **Info Hub** is a picture library of models, props and creatures with ready-to-use snippets;
**F9** saves and deploys in one press.

### The fork modes, in Import's words

**Fields ▸ Import** asks one question first. *Logic:* **Verbatim** (the room's real script and
dialogue — it plays exactly like the original; recommended) or **Re-authorable** (you rebuild the
logic yourself). A verbatim fork always keeps the real art as it is. Only **Re-authorable** asks the
second question, *Art:* **Native** (seamless and faithful; recommended), **BG-borrow** (reuse the
real art, fast) or **Editable scene** (repaintable layers). **Preview fidelity** tells you what a
fork will and won't carry before anything is written.

### What the kit does, and what stays yours

| The kit does (math + bytes) | You do |
|---|---|
| Camera, walkable floor, the event script, NPCs, dialogue, doors, encounters, cutscenes, flags | **Paint background art** for an original room (the kit draws you a paint guide) |
| Offline checks: everything it can validate without the game | **Judge the result in-game** and playtest |

## 5. The loop: edit, deploy, look

Every tutorial runs on the same cycle: **edit → Deploy (F9) → in game, `~` → Go → Reload field → look.**
The **Deploy** button sits at the right end of the bar above the tabs.

**Play ▸ Build & Deploy** offers these destinations:

- **In-place on field N** (N is the real room's id) — shown when the open field is a **verbatim** fork of a real room
  (the Import tab's recommended mode). It deploys your fork on that room's own id, so the game
  loads it in place of the real one.
- **Test slot** — deploys the field into a fixed test id (4003, shown on the button) under a test
  name, so a throwaway copy never touches the field's own id. Don't give a field of your own that
  id: the next Test slot deploy replaces it. Reach it with `~` → **Warp to field**.
- **Deploy at its own id** — deploys the field at the id it declares.
- **Install to game** — builds the field into your game's mod folder (`FF9CustomMap`) at its own
  id; the other fields there stay registered. The whole folder is backed up first, so **Revert**
  undoes it; that backup is a full copy of the folder, which can run to hundreds of MB.
- **Build only** — compiles to a folder without touching the game (for packaging, below).

The first three are quick and reversible. Each one merges only this field into the mod folder, so
every other field there stays registered, and **Revert** undoes just that deploy (the id's earlier
deploy is undone automatically when you deploy it again). An installed copy starts on Install to
game; pick another destination once and the Build tab remembers it. All of them work the same from
an installed copy and from a source checkout.

In the game, the `~` (tilde) key opens the debug menu that ships with the engine patches:
**Reload field** re-reads the current field from disk, **Warp to field** jumps to any id. On stock
Memoria (no engine patches) there is no `~` menu — reach your field through a door from a field you
can walk to, or point **New Game** at it.

**Relaunch the game** only when Reload can't pick a change up: the first deploy of a new field, a
battle-tuning change, start-of-game data (starting items, item names), or an engine update. The
status bar's `game: in sync` / `game: N ahead` chip compares your project with your last deploy. It
can't see the running game, so reload after each deploy.

## 6. Sharing a mod

On **Play ▸ Build & Deploy**, choose **Build only** and give it a folder named after your mod (say
`MyFirstMod`; that name is the mod's name), press **Build / Deploy**, then **Package (zip)…**. Package
fills in that folder and name. Don't name it `FF9CustomMap`: a zip that unpacks as a player's own
`FF9CustomMap` replaces that folder's registrations, and their other fields black-screen.
A player unzips it into
their FF9 install, adds its folder name to `Memoria.ini`'s `[Mod] FolderNames` **and**
`Priorities` (same order — the Memoria Launcher rewrites `FolderNames` from `Priorities` each time
it starts, so a `FolderNames`-only edit silently reverts), and plays. They don't need the toolkit;
a mod with forked fields needs the engine patches for full fidelity
([ENGINE.md](ff9mapkit/docs/ENGINE.md)). [S7 — Package a campaign](ff9mapkit/docs/tutorials/s7-package-a-campaign.md)
walks through it, including pointing New Game at your first room.

**Field ids must be unique** across every mod a player has installed — two fields on one id load a
black screen. Custom ids start at 4000; give each field its own **Field ID** in the Editor. The
full id, flag and text namespaces: [GLOBAL_RESOURCES.md](ff9mapkit/docs/GLOBAL_RESOURCES.md).

## 7. Updating & uninstalling

- **Update** — the **Settings** button ▸ **Check for updates…**, then **Upgrade & restart**. Re-running a newer
  `DreamWorldIX-Setup.exe` also upgrades in place (no uninstall first) and is needed when a release
  ships new engine patches.
- **Uninstall** — *Settings → Apps* → **"Dream World IX"**.

Uninstall intentionally leaves in place: `uv` and the Python it manages (they may be shared), your
Workspace settings and extracted assets in `%LOCALAPPDATA%\ff9mapkit`, the saved game path in
`%USERPROFILE%\.ff9mapkit.toml`, your projects, and any engine patches
applied to the **game** (restore the original files from `<FF9>\dwix-engine-backups\<timestamp>\`,
or re-run the Memoria patcher).

---

## 8. Where to go next

- **[The tutorials](ff9mapkit/docs/tutorials/README.md)** — start with the core track,
  [S1 — Fork and deploy a field](ff9mapkit/docs/tutorials/s1-fork-and-deploy.md), and build one mod
  through seven steps.
- **[FEATURES.md](ff9mapkit/docs/FEATURES.md)** — everything the kit can do.
- **[Troubleshooting](ff9mapkit/docs/TROUBLESHOOTING.md)** · **[Known issues](ff9mapkit/docs/KNOWN_ISSUES.md)**
- **[The Blender add-on](ff9mapkit/blender/README.md)** — pose cameras and shape walkable floors in 3D.
- **[`field.toml` reference](ff9mapkit/docs/FORMAT.md)** — the project file the Workspace's forms write, key by key.
- **[Command-line reference](ff9mapkit/docs/CLI.md)** — for scripting and expert use.
