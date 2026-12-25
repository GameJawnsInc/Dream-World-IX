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

A **campaign** is a set of connected fields you deploy together. This step puts your rooms into one,
starts New Game in it, and packs it as a zip for players who don't have the toolkit.

**Starting from:** your connected, deployed rooms: the S3 pair and S6's battle room, each with its own
id and name. To start fresh, you need at least two connected rooms. Fork two suggested rooms, each
with its own id and name ([S1](s1-fork-and-deploy.md)), and add a gateway each way
([S3](s3-gateways.md)).

## 1. Create the campaign

Choose **Campaign ▸ New Campaign…** in the toolbar and fill in the form:

- **Name** — what to call the campaign.
- **Folder** — where to keep it.
- **Mod folder** — leave it empty. The campaign then goes into `FF9CustomMap`, where your rooms are
  already deployed. Deploying a campaign replaces that whole folder, so **anything else you deployed
  there is removed**. If another campaign is already in it, this one gets a folder of its own, and the
  form says so.
- **First field id** — the number a new blank room would get. Leave it empty too: the Workspace picks
  numbers nothing else uses, and the rooms you add keep their own ids.

Then bring in the rooms:

1. Right-click the campaign at the top of the left-hand tree and choose **Add existing field…**
   (or press **Ctrl-K** and pick *Add existing field to campaign…*).
2. Pick the first room's `.field.toml`. The first room you add is the campaign's entry.
3. Do the same for the other rooms.

Each room is copied into the campaign folder and keeps its own **Field ID**, so S3's gateways still
work. From now on, edit the copies the campaign opens. A room is refused if another room in the
campaign has the same id or name. It is also refused if it shares its folder with another project, so
give it a folder of its own first.

If a room starts a battle that you made yourself, bring that in too: right-click the campaign ▸ **Add existing
battle…** and pick its `battle.toml`. Then it is in the deploy and in the zip
([more on this](../CAMPAIGN_IMPORT.md#34-battles-of-its-own)). S6's battles are the game's own and need nothing.

**Maps ▸ Map** shows each room as a card, with the entry marked and your gateways drawn between them.
Press **Check campaign** on **Play ▸ Build & Deploy** to check all the rooms at once. A gateway to a
custom id that no room in the campaign has is an error, because walking through it would load a black
screen.

Right-click a room, there or in the tree, to rename it, move it in the list, make it the first room or remove it. The other
rooms keep their story flags, so older saves stay right. A removed room can be put back: right-click the campaign.

## 2. Point New Game at it

On **Play ▸ Build & Deploy**, with the campaign open:

1. Keep **Deploy to game (reversible)** selected.
2. Tick **Wire New Game entry (experimental)**.
3. Press **Build / Deploy campaign**.
4. Relaunch the game, so it registers the campaign's fields.

**What you should see:** after the opening movie, **New Game** starts in your first room.

The box starts unticked each session, and every campaign deploy replaces the whole mod folder,
including the New Game entry. If you deploy again without the box ticked, the Workspace asks first.
Choose **Deploy & re-wire** to put the entry back. **Revert campaign** undoes the deploy.

## 3. Package a zip

1. Select **Build only — compile every member to the campaign's dist/**.
2. Keep **Wire New Game entry (experimental)** ticked. The build then puts the New Game entry into
   `dist/` as an ordinary mod file, which works on stock Memoria. Without it, players would need the
   Dream World IX engine's **~ → Warp to field** to reach your rooms.
3. Press **Build / Deploy campaign**, then **Package (zip)…**.
4. In the dialog, **Mod folder:** is the built `dist/` folder. Set **Folder name in the zip:** to a
   name of your own. Don't use `FF9CustomMap`: a player may already have that folder for other mods,
   and the zip would overwrite files in it.
5. Leave **Make two zips: for players with and without Moguri Mod** ticked. Your forked rooms store their
   background one way for games with Moguri Mod and another for games without, and look scrambled in the
   wrong one. If the box is greyed out, no room in the mod needs it and one zip suits everyone.
6. Press **Pack…** and choose where to save the zip. With the box ticked you get two, ending in
   `-with-moguri.zip` and `-without-moguri.zip`. Share both, and say which is which.

The player picks the one for their game, unzips it into their FF9 install and adds its folder name to `FolderNames` **and**
`Priorities` in `Memoria.ini`, in the same order. If they edit only `FolderNames`, the launcher undoes
it ([Troubleshooting](../TROUBLESHOOTING.md#a-memoriaini-foldernames-edit-keeps-reverting)). New Game
then starts in your first room. They don't need the toolkit.

Before you share the zip:

- **Only one mod can own New Game.** If another mod also replaces the game's opening script, the
  folder listed first in `FolderNames` wins.
- **A player who adds or removes Moguri Mod later needs the other zip.** Its files replace the first
  one's, and their save still works.
- **The zip holds game files.** A forked room ships the game's own art and script for that room, and
  the New Game entry is the game's opening script with a new destination. That is Square Enix data.
  Whether you share it is your call. [PROVENANCE.md](../PROVENANCE.md) explains what the kit itself
  never ships.
- **Verbatim forks need the Dream World IX engine** to look and behave fully like the original
  (letterboxing, some after-battle fixes). Point your players at [ENGINE.md](../ENGINE.md).

Your mod is complete now: connected rooms, an NPC, a chest that remembers being opened, a cutscene, music,
battles and a New Game entry. Two common features it doesn't use are save points
([SAVEPOINT.md](../SAVEPOINT.md)) and dialogue choices ([tutorial 08](08-dialogue-cutscene.md)).

## Next

- [S8 — Give your stories a hub](s8-give-your-stories-a-hub.md): start New Game in a room that your stories
  start from and lead back to.
