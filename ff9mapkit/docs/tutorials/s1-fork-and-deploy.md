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
**Settings** button (sliders icon, top right) ▸ **Setup & health…** ▸ **Install engine patches…** ([ENGINE.md](../ENGINE.md#installing-the-custom-engine)).
Without them, use **In-place** (step 3) and enter the donor room the normal way; the other routes
need the debug menu to reach.

## 1. Check setup on Home

The **Home** tab is the setup checklist. The first two rows — game install found, base templates
extracted — must show done; fix them from the Setup & Health dialog if not (the toolkit ships no
Square Enix data; templates are derived from your own install, once).

![The Workspace Home screen with the setup checklist and quick-start cards](../../../docsite/assets/shots/home-ready_mist.png)

## 2. Fork a room

A *fork* copies one real FF9 screen — art, walkable floor, camera — into an editable project.

![The Fields ▸ Import tab — ① the donor field, ② Preview fidelity, ③ the fork mode, ④ Import field](../../../docsite/assets/shots/import-fork_mist.png)

(The numbered markers are drawn on the pictures on the docs site; each step also names its control.)

1. Open the **Fields ▸ Import** tab.
2. Click **Suggest a test room…** and take a suggestion — they are small rooms that fork
   cleanly (a few have two cameras). Some still run story logic of their own (set story flags, hand out items):
   **Preview fidelity** says so on its *Story writes* and *Items* lines. Donor names and ids both
   work in the field box (①).
3. **Preview fidelity** (②) shows what the fork will and won't reproduce, before anything is
   written.
4. Leave **Fork mode** on Verbatim (③) — the truest copy — and pick an output folder under
   **Write to:**.
5. Type an id of your own in **Field id:** — say `4200` — so you know it later. (Left on *auto*,
   the Workspace picks the next id no mod folder in your install uses, from 4100.) Every deployed
   field needs its own id: the engine's registry is global across mod folders. Then click
   **Import field** (④); the Output console names the id the fork got.

The forked project opens in the left-hand tree.

## 3. Deploy

![The Build & Deploy tab with a verbatim fork open — ① In-place on the real field, ② Test slot, ③ Deploy at its own id, ④ Install to game, ⑤ Build only](../../../docsite/assets/shots/build-deploy_mist.png)

Open **Play ▸ Build & Deploy** and pick where the fork goes:

- **In-place on the real field** (①) — your fork replaces the donor room in-game, reachable the
  normal way. Pre-selected for a verbatim fork.
- **Test slot** (②) — the shared test id 4003. Your field's own id is overridden, and the slot
  holds one room at a time.
- **Deploy at its own id** (③) — the fork at the id it declares, without the test name.
- **Install to game** (④) — the fork is built into your game's mod folder (`FF9CustomMap`) under
  its own id. The whole folder is backed up first, so **Revert** undoes it.
- **Build only** (⑤) — compiles to a folder and leaves the game alone (for sharing; see
  [S7](s7-package-a-campaign.md)).

In-place, Test slot and own id merge just this field into the mod folder, and **Revert** undoes just
that deploy. All five work on an installed copy of Dream World IX and from a source checkout.
**For this track, pick Deploy at its own id** (or Install to game): [S3](s3-gateways.md) connects
two rooms by their ids, so each needs to live at its own.

Press **Build / Deploy** (or **Deploy** at the right end of the bar above the tabs, **F9**). The Output console shows the build. The first deploy of a field, at a new
id or in place, needs one game relaunch (it registers the field). Ordinary edits after that need only
**~ → Reload field**; the later steps say when something else needs a relaunch.

## 4. Verify in-game

In the game, press **~** (tilde) to open the debug menu → **Warp to field** → your field's id (the
Build tab's destination line shows it; after an in-place deploy you can also just enter the room normally).

**What you should see:** the forked room renders under your id, and the party walks the same
floor the original did. If the screen is black, the id was never registered — relaunch once, and
see [Troubleshooting](../TROUBLESHOOTING.md) for the rest.

## Next

- [S2 — Add an NPC and dialogue](s2-add-an-npc.md): put a character in the room and learn the
  edit → deploy → reload loop.
- What a fork actually carries, and how to steer one (the story beat, its own lines, its doors):
  [18 — Remix a real field](18-remix-a-real-field.md); the full gap map: [fork fidelity](../FORK_FIDELITY.md).
