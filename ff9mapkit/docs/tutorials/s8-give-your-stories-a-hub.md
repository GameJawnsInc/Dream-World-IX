# S8 — Give your stories a hub

```toml
[tutorial]
track = "S"
step = 8
builds_on = ["s7-package-a-campaign"]
goal = "Make a hub: the room your stories start from and lead back to."
requires = ["game", "gui", "assets", "engine-bundle"]

[[tutorial.ui]]
label = "Hub — your stories start here, and the player can come back"
widget = "dlg:new-journey"

[[tutorial.ui]]
label = "Hub name"
widget = "dlg:new-journey"

[[tutorial.ui]]
label = "Hub field id"
widget = "dlg:new-journey"

[[tutorial.ui]]
label = "Hub art (borrow a real field)"
widget = "dlg:new-journey"

[[tutorial.ui]]
label = "Stories"
widget = "dlg:new-journey"

[[tutorial.ui]]
label = "To field id"
widget = "form:gateway.to"

[[tutorial.ui]]
label = "Then warp to field"
widget = "form:cutscene.then_warp"

[[tutorial.ui]]
label = "Deploy hub to game (one-shot: every story and the hub, reversible)"
widget = "build_deploy.rb_jour_apply"

[[tutorial.ui]]
label = "Wire New Game → the hub (the player picks a story there)"
widget = "build_deploy.rb_ng_hub"

[[tutorial.ui]]
label = "Package (zip)…"
widget = "build_deploy.pack_btn"

[[tutorial.ui]]
label = "Find…"
widget = "import_field.find_btn"

[[tutorial.ui]]
label = "Only these stories"
widget = "form:journey-menu.journeys"
```

A **hub** is the room your stories start from and lead back to. One save holds all of them: the player can leave a
story, play another, and go on with the first where they left it. This step makes a hub, turns your
campaign into a story in it, and gives that story a way back.

> **Not played yet.** This step is new. It was walked through in the Workspace and checked without the game, but nobody
> has played it so far.

**Starting from:** the campaign from [S7](s7-package-a-campaign.md). Any other campaign does as well.

## 1. Make the hub

Choose **Hub ▸ New Hub…** in the toolbar. The form opens on **Hub — your stories start here, and the
player can come back**. Fill in the rest:

- **Hub name** — `My Hub` in this tutorial. Give a hub that you want to share a name of its own: its room and its mod
  folder are called that, so two hubs with the same name can't be in one game.
- **Folder** — the folder that *holds* your campaign's folder. If the campaign is in `C:\FF9Projects\mycampaign`, that
  is `C:\FF9Projects`.
- **Hub field id** — leave it empty. The app takes a number that comes from the hub's name and that none of your rooms has.
- **Hub art (borrow a real field)** — the room of the game that the hub looks like. It starts as Mognet Central.
  To borrow another one, type the name of its picture, such as `GRGR_MAP420_GR_CEN_0`. **Find…** on
  **Fields ▸ Import** lists them.
- **Stories** — the campaigns in that folder. Check yours.

Press **OK**. The tree now shows the hub, with **The hub's room** and a row for each story under it. Two files are new: a
`journeys.toml`, which lists the stories, and the room, `My_Hub/my_hub.field.toml`.

The check runs by itself and warns about two things: nothing says how the story starts, and no room leads back to the
hub. The next two sections see to both.

## 2. Say how the story starts

Right-click the story's row and choose **How the story starts…**:

- **Name** — the story's row in the hub's menu.
- **Before it begins** — a text the player reads after they pick the story. They can still say *Not now*. Leave it empty
  to start at once.
- **First room** and **Entrance** — where the story starts.
- **Party** — everybody who walks along, up to four, with commas between them: `Zidane, Vivi`.
- **Story beat** — how far the game's own story is. Leave it empty, unless you gave your rooms a beat
  ([tutorial 18](18-remix-a-real-field.md)).
- **Continue where the player left off** — check it.
- **Offer to start over** — leave it checked.

**Continue where the player left off** starts unchecked here because the rooms from S1 are verbatim forks. Those run on
the game's own story flags, and a save has only one set of them. Two such stories can change each other's rooms, and the
check warns about that. For one story, or for rooms you author yourself, there is nothing to worry about.

## 3. A way back

Double-click your campaign's row to open it. The hub stays at the top of the tree. Double-click it there to go back.

Open the room that should lead home and add an entry under **Gateways**, as in [S3](s3-gateways.md):

- **To field id** — `hub`, in place of a number.
- Its zone goes on open floor, away from the donor's doors.

The gateway only opens for a player who came from the hub. Your campaign still works as a mod of its own, and the door
stays shut there.

Two more ways lead home:

- **The end of the story.** Set **Then warp to field** to `end` in the **Settings** of the last scene. The player goes
  home when it is over, and the hub shows the story as finished. S5's scene plays when the story begins, so leave that
  one as it is.
- **A save point.** In a room you author yourself, every [`[[savepoint]]`](../FORMAT.md#savepoint-optional-repeatable)
  has a *Go home* row. A verbatim fork can't have a save point of yours.

Press **Ctrl-S**, then **Check**. With verbatim forks one warning is left, the one from section 2 about the game's own
story flags.

## 4. Deploy and play

Go back to the hub, with a double-click on its row at the top of the tree. Then, on **Play ▸ Build & Deploy**:

1. Select **Deploy hub to game (one-shot: every story and the hub, reversible)**.
2. Under **New Game landing**, select **Wire New Game → the hub (the player picks a story there)**.
3. Press **Build / Deploy hub** and confirm. The hub and your campaign go into one mod folder together, here
   `FF9CustomMap-my_hub`, at the top of the game's mod list. **Revert hub** takes all of it back.
4. At the end, the Output console names the folder that your campaign had to itself since S7. You can untick it in the
   launcher: all that it has is in the new one now.
5. Relaunch the game.

**What you should see:**

1. After the opening movie, **New Game** puts you into the hub: a moogle in Mognet Central, with Stiltzkin beside you.
2. Talk to Stiltzkin and pick your story. Your text comes up. Choose *Begin*, and you stand in your first room.
3. Walk into your new gateway. You are in the hub again.
4. Pick the story once more. It now offers *Continue* and *Start over*. *Continue* takes you to the room you left.

Everything the hub knows is in the save file, so it is still there after a load. *Start over* begins the story again, and
S4's chest is closed again. Items, gil and levels belong to the whole save, so the first Potion stays with the player. The hub can
also keep [a set for each story](../JOURNEYS.md#own-things-for-each-story).

## 5. Make the room yours

Double-click **The hub's room**. It opens like any other room, so S2 to S5 work here too: more people, a chest, a scene,
music. What makes it the hub is its **Story menu** row:

- **NPC** — who opens the menu. Start with moving Stiltzkin, or put somebody else in his place.
- **Prompt** and **Last row** — the question, and the row that picks nothing.
- **Only these stories** — the stories this menu offers. Empty means all of them.

Your own painting works as well: [tutorial 03](03-original-art-field.md) shows how a room gets one.

Now that the game has the hub, the quick loop from S2 works for its room: edit it, press **Deploy** (**F9**), then
**~ → Reload field**. The Workspace sends the room to the folder that the hub is in. For a room of a story, select
**Deploy at its own id** first: the doors lead to that one.

## 6. More stories

Make another campaign beside the first ([S7](s7-package-a-campaign.md)). Then right-click the hub's row and choose
**Add story…** ▸ **A story of my own**, say how it starts, and deploy the hub again.

- **You can add stories and rooms at any time**, also when somebody has a save already. A save knows a story and its rooms
  by numbers (`save`, `id` and `flags`), and the Workspace writes them into their rows. Leave those as they are, and never
  delete a row by hand.
- **The hub can have more rooms**, such as a town with an inn. Press **Give the hub more rooms…** on its page, then **Open the
  hub's rooms**, and add them [as in any campaign](../JOURNEYS.md#a-hub-of-several-rooms).
- **Two stories can't use the same story flags.** Rooms that you forked one by one all start counting at 8712. When two
  campaigns have a flag in common, the check names the rooms and free numbers.

Right-click a story to change it later: **Rename…** and **Move up** or **Move down** change its row in the menu, and
**Remove story** takes it out. The hub's row then offers to put it back. The other stories keep their place in every save.
Deploy the hub's room to see it in the game.

To share the hub and its stories, press **Package (zip)…**. The dialog has their folder in your game filled in already. The
rest is as in S7.

The core track ends here. Your mod has connected rooms, an NPC, a chest that remembers being opened, a cutscene, music,
battles, and a hub that the player starts from and comes home to.

## Where to next

- [Everything about stories and the hub](../JOURNEYS.md): what a save holds, several campaigns in one story, older hubs.
- [Fork a larger part of FF9](07-gui-journey.md) (tutorial 07).
- [Make a field with your own art](03-original-art-field.md) (tutorial 03).
- [Edit a character model](10-custom-model.md) (tutorial 10) or
  [add a playable character](15-playable-character.md) (tutorial 15).
- [Make a battle background](09-battle-background.md) (tutorial 09).
- [Put a continent on the world map](16-custom-continent.md) (tutorial 16).
- [Give NPCs behavior, or build a minigame](../BEHAVIOR.md) (reference, no tutorial yet).
- [Do the core track from the terminal](c1-cli-fork-edit-deploy.md) (C1).
- [Look up `field.toml`](../FORMAT.md), block by block.
