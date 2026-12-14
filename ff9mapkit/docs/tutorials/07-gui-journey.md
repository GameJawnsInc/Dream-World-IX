# 07 — Fork FF9 in the Workspace

```toml
[tutorial]
goal = "Fork a multi-arc slice of the game in the Workspace, edit a line, deploy."
requires = ["game", "gui", "assets"]
```

Fork a multi-arc slice of *Final Fantasy IX* into a journey, change one line of its real dialogue,
deploy it, and play it back — the full **fork → edit → deploy → play** loop at game scale,
entirely in the Workspace GUI.

**Starting from:** Dream World IX installed and set up ([SETUP.md](../../../SETUP.md)), with the
engine patches installed for fork fidelity — the installer's default, or **Settings** ▸
**Setup & health…** ▸ **Install engine patches…** ([ENGINE.md](../ENGINE.md)). Open
**Dream World IX (Workspace)** from the Start menu (or run `ff9mapkit-workspace` in a terminal; from
a source checkout, `py apps\ff9_workspace.pyw` with the `gui` and `assets` extras installed).

Start with a small slice — one or two arcs; regions can be added at any time.

## 1. Create the journey

1. Toolbar → **Journey** → **New Journey**.
2. **Type:** *Multi-campaign arc*.
3. Fill **Hub name**, **First journey id**, and **First journey name** (any identifiers), and pick
   an empty working **folder**.
4. Click **Pick FF9 regions…** and tick a starting slice. The opening, from the theater ship to
   Evil Forest, is five rows: *Prima Vista* [tshp], *A. Castle*, *Alexandria*, *Prima Vista*
   [bshp] and *Evil Forest*. Each region you tick becomes its own forked campaign; **Add
   selected** adds them.
5. **OK** writes a `journeys.toml` into the folder and opens it in the **Editor** tab.

![The FF9 region catalog — every forkable zone by story-state visit, with seed ids and field counts. Shown here as the Import tab opens it; the New Journey picker lists the same regions](../../../docsite/assets/shots/fork-regions_mist.png)

## 2. Fork the game data

If base templates are not yet extracted, the Import tab's **Regenerate base templates** button
does it (the toolkit ships no Square Enix data; everything is derived from the local install).

1. Click **Fork all missing**. Each selected region is forked from the game's own files — expect
   a few minutes for the opening's five regions. To restart with a different selection, delete the
   journey directory and recreate it.
2. The working folder now holds one directory per zone, one per field inside it. Per field:
   `<NAME>.field.toml` (the project file, e.g. `PRIM_TH_CGR.field.toml`), `atlas.png` (the background texture atlas), `sps/` (particle
   effects), plus the script/text sidecars.
3. Click **Fill entry from forks** to wire the journey entry to the forked opening field.

## 3. Edit a line of real dialogue

1. In the tree, double-click (or select and press Enter) **prima_vista** to open it, then its
   opening field (**PRIM_TH_CGR**).
2. Open its **Script (verbatim .eb)** node.
3. Open **entry 17: player GEO_MAIN_F0_ZDN** → **Player idle loop · tag 1**.
4. Find the line `"Sure is dark..."`, click the **Edit…** button on its row, and change the text.
5. **Ctrl-S** (or the editor's **Save** button). The edit is saved as a `[[logic_edit]]` entry in
   that field's `.field.toml` and applied when the field builds; the forked script itself is not
   rewritten.

## 4. Check the logic

1. Go back to the journey: double-click (or Enter) the journey's row at the top of the tree. A
   single click is not enough — while you were inside *prima_vista*, Build & Deploy pointed at
   that campaign, and returning to the journey points it back at `journeys.toml`. Then open the
   **Build & Deploy** tab and check its buttons read **Check journey** and **Build / Deploy
   journey**.
2. With the deploy mode on **Preview deploy playbook (dry-run)**, click **Check journey**.
3. Warnings list fields the fork slice references but does not carry (e.g. field 652, Qu's Marsh,
   used by a post-Evil-Forest ATE). These are playable-up-to gaps, not blockers: the journey runs
   until the missing beat, then hands back to the base game. Fix them now (step 5) or later.

## 5. Patch coverage gaps (optional)

1. In the journey's page in the Editor, click **Add region to arc…**.
2. Check the regions containing the reported field ids (regions are listed by seed id — e.g.
   *Marsh (seed 650)* covers 652), then **Add selected**.
3. **Fork all missing** again to fetch the new regions. Repeat as coverage warnings surface.

## 6. Deploy

1. In **Deploy journey**, switch the mode to **Deploy journey to game (one-shot: campaigns →
   links → hub, reversible)**.
2. Under **New Game landing**, select **Wire New Game → straight into the opening (no menu; keeps
   the real FMV)**.
3. Optional: check **Single mod folder** to merge the whole journey into one `FolderNames` entry
   (a re-deploy then re-merges the whole journey). Unchecked, each region gets its own folder.
4. Click **Build / Deploy journey**. The Problems panel should end with the deploy summary.
5. Register the printed mod folder name(s) in `Memoria.ini [Mod] FolderNames` **and** `Priorities`
   (same order — the launcher rewrites `FolderNames` from `Priorities` at every Play click), or use
   the Memoria launcher itself. Folder order does not affect dialogue — each forked region owns its
   text blocks.

Compatibility note: the toolkit is tested alongside Moguri Mod (+ Moguri Video); keep backups of
any other mod folders before stacking.

## 7. Verify

Launch the game → **New Game**. The opening FMV plays, and the first spoken line is the edited
text. From here the forked slice plays like the original game — every further edit is a re-deploy
away.
