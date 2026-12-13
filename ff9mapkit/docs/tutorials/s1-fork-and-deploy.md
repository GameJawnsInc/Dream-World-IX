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

By the end of this step, FINAL FANTASY IX loads a field that belongs to your mod, under your own
id, and your party walks it. Every later tutorial in the core track builds on the room made here.

The whole track works inside the **Workspace** — the desktop GUI. One thing to know up front: the
Workspace is a front-end over the same engine as the `ff9mapkit` command line — every action it
runs streams into the Output console at the bottom, and the
[CLI track](c1-cli-fork-edit-deploy.md) picks that thread up later.

**Starting from:** Dream World IX installed and set up ([Setup](../../../SETUP.md) §2–§3). Open
**Dream World IX (Workspace)** from the Start menu (from a source checkout: `py apps\ff9_workspace.pyw`;
if it won't open, see [Troubleshooting](../TROUBLESHOOTING.md#the-workspace-wont-open)). The in-game
debug menu (`~`) used in step 4 comes with the engine patches — the installer's default, or
gear menu ▸ **Setup & health…** ▸ **Install engine patches…** ([ENGINE.md](../ENGINE.md#installing-the-custom-engine)).
Without them, enter the room the normal way instead of warping.

## 1. Check setup on Home

The **Home** tab is the setup checklist. The first two rows — game install found, base templates
extracted — must show done; fix them from the Setup & Health dialog if not (the toolkit ships no
Square Enix data; templates are derived from your own install, once).

![The Workspace Home screen with the setup checklist and quick-start cards](../../../docsite/assets/shots/home-ready_light.png)

## 2. Fork a room

A *fork* copies one real FF9 screen — art, walkable floor, camera — into an editable project.

![The Fields ▸ Import tab — ① the donor field, ② Preview fidelity, ③ the fork mode, ④ Import field](../../../docsite/assets/shots/import-fork_light.png)

1. Open the **Fields ▸ Import** tab.
2. Click **Suggest a test room…** and take a suggestion — they are vetted starters (small, no
   story machinery in the way). Donor names and ids both work in the field box (①).
3. **Preview fidelity** (②) shows what the fork will and won't reproduce, before anything is
   written.
4. Leave **Fork mode** on Verbatim (③) — the truest copy — pick an output folder under
   **Write to:**, and click **Import field** (④).

The forked project opens in the left-hand tree.

## 3. Deploy

![The Build & Deploy tab with a verbatim fork open — ① In-place on the real field, ② Test slot, ③ Install to game, ④ Build only](../../../docsite/assets/shots/build-deploy_light.png)

Open **Play ▸ Build & Deploy** and pick where the fork goes:

- **Install to game** (③) — the fork is built into your game's mod folder (`FF9CustomMap`) under
  its own id. The folder is backed up first, so **Revert** undoes it. On an installed copy of Dream World IX this is the route, and it is pre-selected.
- **In-place on the real field** (①) — your fork replaces the donor room in-game, reachable the
  normal way. Reversible; pre-selected for a verbatim fork when available.
- **Test slot** (②) — a throwaway scratch id.

In-place and Test slot are developer routes that need a source checkout of Dream World IX: on an
installed copy, In-place does not appear and Test slot shows as *(dev repo only)*. The rest of the
track works with whichever route you use here.

Press **Build / Deploy** (or **Deploy** at the right end of the bar above the tabs, **F9**). The Output console shows the build. The first deploy of a new field
needs one game relaunch (it registers the field) — after that, never again.

## 4. Verify in-game

In the game, press **~** (tilde) to open the debug menu → **Warp to field** → your field's id (the
Build tab's destination line shows it; an in-place deploy needs no warp — enter the room normally).

**What you should see:** the forked room renders under your id, and the party walks the same
floor the original did. If the screen is black, the id was never registered — relaunch once, and
see [Troubleshooting](../TROUBLESHOOTING.md) for the rest.

## Next

- [S2 — Add an NPC and dialogue](s2-add-an-npc.md): put a character in the room and learn the
  edit → deploy → reload loop.
- What a fork actually carries: [fork fidelity](../FORK_FIDELITY.md).
