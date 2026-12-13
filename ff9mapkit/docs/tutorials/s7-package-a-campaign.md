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

**Starting from:** the two connected, deployed rooms — this step genuinely needs the pair, not
a stand-in. To recreate it cold: fork two vetted rooms ([S1](s1-fork-and-deploy.md) twice, each
deployed under its own id) and wire a gateway pair between them ([S3](s3-gateways.md)).

## 1. Create the campaign

**Toolbar → Campaign → New Campaign…**: a **Name**, a **Folder** for the campaign, a **Mod folder**
and a **First field id**. Leave **Mod folder** on `FF9CustomMap`, where your two rooms are already
deployed: a campaign deploy replaces that whole folder with the campaign, so anything else you
deployed there is removed (the zip in step 3 gets its own name).

The Workspace can't yet add rooms you already made to a campaign (the campaign's **Add field…**
makes a new blank room), so this part is done by hand:

1. Copy each room's project folder (the folder holding its `field.toml`) into the campaign folder.
2. Open the campaign's `campaign.toml` in a text editor. Set `entry_field` to the first room's
   name, and add one `[[field]]` row per room with its name, its **Field ID** and the path to its
   `field.toml`, relative to the campaign folder:

   ```toml
   entry_field     = "ROOM1"

   [[field]]
   name = "ROOM1"
   id = 30001
   toml = "ROOM1/ROOM1.field.toml"

   [[field]]
   name = "ROOM2"
   id = 30002
   toml = "ROOM2/ROOM2.field.toml"
   ```

   Keep each room's own Field ID: S3's gateways point at those ids.
3. **Campaign → Open Campaign…** and pick the `campaign.toml`.

The **Map** tab shows the result: each member as a card, the entry marked, the S3 gateways drawn
as connections. **Check campaign** on **Play ▸ Build & Deploy** checks the whole campaign; a door to an id no member has is an error,
because walking through it would load a black screen.

## 2. Point New Game at it

On **Play ▸ Build & Deploy**, with the `campaign.toml` open, keep **Deploy to game (reversible)**,
tick **Wire New Game entry (experimental)**, and press **Build / Deploy campaign**. The deploy
points New Game at the room named in `entry_field`, and re-points it on every later campaign
deploy while the box stays ticked. **Revert campaign** undoes the deploy.

Relaunch the game: the deploy registers the campaign's fields, and New Game is read at startup.

**What you should see:** from the title screen, **New Game** starts in your first room — no warp
menu, no debug key.

## 3. Package a zip

Select **Build only — compile every member to the campaign's dist/**, press **Build / Deploy
campaign**, then **Package (zip)…**. In the dialog, **Mod folder:** is the built `dist/` folder;
set **Folder name in the zip:** to a name of your own (not `FF9CustomMap`, which players already
use for other mods). The result is a plain mod folder in a zip: a player unzips it into their FF9
install, adds its name to `Memoria.ini`'s `FolderNames` **and** `Priorities` (same order — a
`FolderNames`-only edit is silently reverted by the launcher; see
[Troubleshooting](../TROUBLESHOOTING.md#a-memoriaini-foldernames-edit-keeps-reverting)), and
plays — no toolkit on their machine.
If either room is a verbatim fork, its full in-game fidelity (letterbox, some after-battle fixes)
needs the Dream World IX engine bundle too — point your friend at [ENGINE.md](../ENGINE.md).

**The core track ends here.** The finished mod has two connected rooms, an NPC, persistent story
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
