# 07 — Fork FF9 in the Workspace

```toml
[tutorial]
goal = "Fork several regions of the game in the Workspace, change a line of dialogue, and play the result."
requires = ["game", "gui", "assets"]
```

On this page you copy the opening of *Final Fantasy IX* into a mod, change one line of its dialogue,
install it and play it, all in the Workspace. A copied region is called a **campaign**. Campaigns
played one after another make a **journey**. To let the player choose between stories of your own, see
[S8 — Give your stories a hub](s8-give-your-stories-a-hub.md) instead.

**Starting from:** Dream World IX installed and set up ([SETUP.md](../../../SETUP.md)), with its engine
patches. Copied fields need the patches to behave like the originals. The installer adds them by default.
If you skipped them, use **Settings** ▸ **Setup & health…** ▸ **Install engine patches…**
([ENGINE.md](../ENGINE.md)).

Open **Dream World IX (Workspace)** from the Start menu, or run `ff9mapkit-workspace` in a terminal.
From a source checkout, run `py apps\ff9_workspace.pyw` with the `gui` and `assets` extras installed.

## 1. Create the journey

1. On the toolbar, open **Journey** and choose **New Journey…**.
2. Under **Type**, pick **Multi-campaign arc**.
3. Type a **Hub name** and a **First journey name**. **First journey id** can hold only letters, digits
   and underscores. Set **Folder** to an empty folder.
4. Click **Pick FF9 regions…** and tick the regions to copy. The opening, from the theater ship to
   Evil Forest, is five rows: *Prima Vista [tshp]*, *A. Castle*, *Alexandria*, *Prima Vista [bshp]* and
   *Evil Forest*. Click **Add selected**. Each region becomes its own campaign. You can start with one or
   two and add more later.
5. Click **OK**. The Workspace writes a `journeys.toml` into the folder and opens it in the **Editor**
   tab.

![The list of FF9 regions, one row per visit in the story, with each region's starting field id and number of fields. This is the list as the Import tab opens it. The New Journey list has the same regions](../../../docsite/assets/shots/fork-regions_mist.png)

## 2. Fork the game data

The toolkit contains no game data. It copies what it needs from your own install. If setup hasn't
extracted the base templates yet, click **Regenerate base templates** on the Import tab first.

1. On the journey's page in the Editor tab, click **Fork all missing**. The Workspace copies each region
   from your game files. The opening's five regions take a few minutes. To start over with other regions,
   delete the journey's folder and create it again.
2. The folder now holds one folder per region, with one folder per field inside it. Each field has
   `<NAME>.field.toml` (the project file, e.g. `PRIM_TH_CGR.field.toml`), `atlas.png` (the background
   art), and its script and text files. Fields with particle effects also have an `sps` folder.
3. Click **Fill entry from forks**. This sets the journey to start in the opening field.

## 3. Edit a line of real dialogue

1. In the tree, double-click (or select and press Enter) **prima_vista** to open it, then its
   opening field (**PRIM_TH_CGR**).
2. Open **Script (verbatim .eb)** under it.
3. Open **entry 17: player GEO_MAIN_F0_ZDN** → **Player idle loop · tag 1**.
4. Find the line `"Sure is dark..."`, click the **Edit…** button on its row, and change the text.
5. Press **Ctrl-S** or click **Save**. The change is saved in the field's `.field.toml` as a
   `[[logic_edit]]` block and applied when the field is built. The copied script file is not changed.

## 4. Check the logic

1. Go back to the journey: double-click its row at the top of the tree, or select it and press Enter. A
   single click doesn't open it.
2. Open the **Build & Deploy** tab. Its buttons should read **Check journey** and **Build / Deploy
   journey**. If they don't, the tab still points at *prima_vista*, so open the journey's row again.
3. Click **Check journey**. The results appear in the Problems panel.

With the five opening regions, expect one warning: *evil_forest* has forced warps to fields 652, 1201
and 1205, which you didn't copy. A forced warp takes the player out of your journey and into the real
game, and a cutscene the player can't skip can get stuck there. You can deploy and play up to that point.
To copy the missing fields too, do step 5.

## 5. Patch coverage gaps (optional)

1. On the journey's page in the Editor tab, click **Add region to arc…**.
2. Tick the regions that contain the reported fields, then click **Add selected**. Each row shows the id
   its region starts from: *Marsh (seed 650)* contains 652, and *A. Castle (ids 1200+)* contains 1201 and
   1205.
3. Click **Fork all missing** again to copy the new regions, then check the journey again. New regions can
   bring new warnings.

## 6. Deploy

1. On **Build & Deploy**, under **Deploy journey**, pick **Deploy journey to game (one-shot: campaigns →
   links → hub, reversible)**.
2. Under **New Game landing**, select **Wire New Game → straight into the opening (no menu; keeps
   the real FMV)**.
3. Optional: tick **Single mod folder** to put the whole journey in one mod folder. You then have to
   deploy the whole journey again after each change. Unticked, each region gets its own folder.
4. Click **Build / Deploy journey** and confirm. When it finishes, the Problems panel says whether it
   worked, and the end of the Output console lists the mod folders to turn on.
5. Put those folders at the top of the game's mod list, in the order listed. In the Memoria launcher that is
   **MODS ▸ Installed Mods**. Or copy the `FolderNames` and `Priorities` lines from the console into `Memoria.ini`, with
   the game and the launcher closed. It takes both: the launcher rewrites `FolderNames` from `Priorities` each time you
   click Play.
6. Relaunch the game if it is running. New field ids register only at startup.

The toolkit is tested alongside Moguri Mod and Moguri Video. If you use other mods, back up their folders
first.

## 7. Verify

Launch the game and choose **New Game**. The opening movie plays, and the first spoken line is the one
you changed. After any further edit, deploy again.
