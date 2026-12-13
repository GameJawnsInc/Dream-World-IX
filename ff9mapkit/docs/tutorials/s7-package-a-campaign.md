# S7 — Package a campaign

```toml
[tutorial]
track = "S"
step = 7
builds_on = ["s6-encounters"]
goal = "Bundle the rooms into a campaign, point New Game at it, and package a zip installable without the toolkit."
requires = ["game", "gui", "assets"]

[[tutorial.ui]]
label = "Wire New Game entry (experimental)"
widget = "build_deploy.wire_newgame"

[[tutorial.ui]]
label = "Build only — compile every member to the campaign's dist/"
widget = "build_deploy.rb_camp_build"

[[tutorial.ui]]
label = "Package (zip)…"
widget = "build_deploy.pack_btn"
```

This step bundles the rooms into a campaign: deployable as a unit, entered from New Game, and
packageable as a zip for players who don't have the toolkit.

**Starting from:** your connected, deployed rooms — the S3 pair and S6's battle room, each with
its own id and name. This step genuinely needs connected rooms, not a stand-in. To recreate it
cold: fork two suggested rooms ([S1](s1-fork-and-deploy.md) twice, each deployed under its own id
and name) and wire a gateway pair between them ([S3](s3-gateways.md)).

## 1. Create the campaign

**Toolbar → Campaign → New Campaign…**: a **Name**, a **Folder** for the campaign, a **Mod folder**
and a **First field id** (any free value will do: rooms you add keep their own ids, and this is
only where a brand-new blank room would be numbered). Leave **Mod folder** on `FF9CustomMap`, where your two rooms are already
deployed: a campaign deploy replaces that whole folder with the campaign, so anything else you
deployed there is removed (the zip in step 3 gets its own name).

Then bring the two rooms in: right-click the campaign at the top of the left-hand tree and choose
**Add existing field…** (or **Ctrl-K** → *Add existing field to campaign…*), and pick the first
room's `.field.toml`. Do the same for the other rooms. Each room is copied into the campaign folder
and keeps its own **Field ID**, so S3's gateways still lead where they did; from now on, edit the
copies the campaign opens. The first room you add is the campaign's entry. A room whose id another
member already has is refused, as is a room that shares its folder with another project (give it a
folder of its own first).

The **Map** tab shows the result: each member as a card, the entry marked, and the gateways
between your rooms drawn as connections (Add existing field reads them from each room). **Check campaign** on **Play ▸ Build & Deploy** checks the whole campaign; a door to an id no member has is an error,
because walking through it would load a black screen.

## 2. Point New Game at it

On **Play ▸ Build & Deploy**, with the `campaign.toml` open, keep **Deploy to game (reversible)**,
tick **Wire New Game entry (experimental)**, and press **Build / Deploy campaign**. The deploy
points New Game at the entry room (the first one you added). A campaign deploy replaces the whole
folder, New Game entry included, so on a later deploy without the box ticked (it starts unticked
each session) the Workspace asks first: **Deploy & re-wire** puts the entry back. **Revert
campaign** undoes the deploy.

Relaunch the game: the deploy registers the campaign's fields, and New Game is read at startup.

**What you should see:** from the title screen, **New Game** starts in your first room — no warp
menu, no debug key.

## 3. Package a zip

Select **Build only — compile every member to the campaign's dist/**, keep **Wire New Game entry
(experimental)** ticked, press **Build / Deploy campaign**, then **Package (zip)…**. With the box
ticked, the build puts the New Game entry into `dist/` too: an ordinary mod file (a copy of the
game's opening script that ends in your first room), which stock Memoria reads. Untick it and the
zip has no entry; a player would then need the Dream World IX engine's **~ → Go → Warp to field**
to reach your rooms. In the dialog, **Mod folder:** is the built `dist/` folder;
set **Folder name in the zip:** to a name of your own (not `FF9CustomMap`, which players already
use for other mods). The result is a plain mod folder in a zip: a player unzips it into their FF9
install, adds its name to `Memoria.ini`'s `FolderNames` **and** `Priorities` (same order — a
`FolderNames`-only edit is silently reverted by the launcher; see
[Troubleshooting](../TROUBLESHOOTING.md#a-memoriaini-foldernames-edit-keeps-reverting)), and
New Game starts in your first room — no toolkit on their machine.

Two things to know before you share it:

- **One New Game entry wins.** Another mod that also replaces the opening script competes with
  yours; whichever folder comes first in `FolderNames` decides where New Game goes.
- **It holds game files.** A forked room ships the game's own art and script for that room, and the
  New Game entry is the game's opening script with one destination changed, so the zip holds
  Square Enix data. [PROVENANCE.md](../PROVENANCE.md) explains what the kit itself never ships;
  whether you share such a zip is your call.

Your verbatim forks also need the Dream World IX engine bundle for full in-game fidelity
(letterbox, some after-battle fixes) — point your friend at [ENGINE.md](../ENGINE.md).

**The core track ends here.** The finished mod has connected rooms, an NPC, persistent story
state, an entry scene, a soundtrack, battles, a New Game entry, and a distributable zip — one pass
through most of the toolkit's core mechanisms. Two recognizable ones are still untouched: a
`[[savepoint]]` (see [SAVEPOINT.md](../SAVEPOINT.md)) and branching `[[choice]]` dialogue (see
[tutorial 08](08-dialogue-cutscene.md)). The rest of the documentation assumes this much.

## Where to next

- **Going deeper** — pick a track: [worlds — a custom continent, tutorial 16](16-custom-continent.md),
  click-authoring from a picture ([tutorial 03](03-original-art-field.md)'s painted-BG path), NPC
  behavior and minigames ([BEHAVIOR.md](../BEHAVIOR.md), no numbered tutorial yet),
  [models and characters](10-custom-model.md) (including
  [a new playable character, tutorial 15](15-playable-character.md)),
  [battle design](09-battle-background.md), or forking FF9
  itself ([tutorial 07](07-gui-journey.md) territory).
- **The CLI track** — everything the core track did, terminal-native: start at
  [C1 — The CLI: fork, edit, deploy](c1-cli-fork-edit-deploy.md).
- **The reference** — [`field.toml`](../FORMAT.md), block by block.
