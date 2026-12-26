# The hub of the two zones

One room that two stories start from and lead back to: [Highgale Heights](../aerie-campaign/README.md) and
[Black Lantern Village](../village-cave-campaign/README.md). One save holds both. The player picks a story with Stiltzkin,
goes home from a save point, and goes on with either story later.

**Status:** built, and the computer played it in the game on 2026-12-25 ([how](#let-the-computer-play-it)). All of the
[list below](#what-to-try-in-this-order) holds. It found one fault, the pair's old gear left in the bag, and after its repair
everything was right. For point 7 the test loaded the game's own autosave. Still untested: a save at a moogle, any battle, the
rooms that are not on its way, a save from the end of the game, and how it all looks to a person.

| File | What it says |
|---|---|
| [`../journeys.toml`](../journeys.toml) | which stories there are, and which room is the hub |
| [`story_hub.field.toml`](story_hub.field.toml) | the hub's room, field 4650. For now it borrows the picture of Mognet Central |
| `[journey]` in [Highgale's](../aerie-campaign/campaign.toml) and [the Village's](../village-cave-campaign/campaign.toml) `campaign.toml` | how each story starts: the text before it, and the party |
| [`play_hub.py`](play_hub.py), [`hubplayer.py`](hubplayer.py) | the command that plays the hub in the game, and what it plays with |

How it works, and what else can stand in these files: [JOURNEYS.md](../../ff9mapkit/docs/JOURNEYS.md).

## Let the computer play it

Close the game and its launcher, then run this from the repository's root. It takes about half an hour. In a new worktree,
run `py -m ff9mapkit extract-templates` in `ff9mapkit/` first.

```bash
py studies/story-hub/play_hub.py --deploy
```

It puts the hub into the game as described under [Put it into the game](#put-it-into-the-game), the
[test room](../own-things/README.md) into `FF9CustomMap`, and the [test town](../test-town/README.md) into two folders of its
own. Then it starts the game four times and goes through [the list below](#what-to-try-in-this-order), through the test room and
through the town: a hub of several rooms, somebody who waits for the end of a story, and the original game's row in the menu.
Your own saves are not touched. At the end it opens a report: what was right, what was wrong, and a few pictures with a
question each, because it can't judge how things look. The same as text is in `report.txt`, to paste into a chat.

| Option | What it does |
|---|---|
| *(none)* | plays what is in the game already |
| `--deploy` | puts all that it plays into the game first |
| `--only hub`, `--only things`, `--only town` | plays only the hub, only the test room, or only the test town |
| `--only own` | plays the [hall of two stories](../test-things/README.md), a hub whose stories have levels, gear, items and gil of their own. It is not among the rest: play it once the test room is right |
| `--save 0/2` | with `--only own` or `--only things`: begins with a copy of a save of yours, here the third one in slot 0. `ff9mapkit save-edit <SavedData_ww.dat> --list` shows them. Your files are only read. The save has to be made in a room that is in the game now; the command says so if it is not |

A part that goes wrong does not end the test: the next one starts again from the hub. It needs the kit's own engine with the
[test harness](../../ff9mapkit/docs/TEST_HARNESS.md) in it.

What it leaves to you: saving at a moogle by hand (it loads the save that the game makes by itself), any battle, and the rooms
that are not on its way.

## Put it into the game

The deploy makes one mod folder of its own, `FF9CustomMap-story_hub`, with the hub and a copy of all 25 rooms. It changes no
other folder, so it is not the `deploy-campaign` that both zones forbid.

1. Run this from the repository's root. Without `--apply` it only says what it would do. In a new worktree, run
   `py -m ff9mapkit extract-templates` in `ff9mapkit/` first.

   ```bash
   py tools/deploy_journey.py studies/journeys.toml --newgame hub --apply
   ```

   Or in the Workspace: open `studies/journeys.toml` and go to *Play ▸ Build & Deploy*. Select *Deploy hub to game*,
   select *Wire New Game → the hub*, and press *Build / Deploy hub*.

   The deploy also puts the folder at the top of the game's mod list. If the game's launcher is open, close it: it would put
   its own list back. Leave `FF9CustomMap` in the list: the battles of both bosses are only there.
2. Restart the game and choose *New Game*.

While the folder stands at the top:

- *New Game* leads to the hub, for every session that uses this install.
- The game shows this folder's copies of the 25 rooms. A change to one room needs only that room. Leave out `--mod-folder`,
  and it goes into this folder:

  ```bash
  py tools/deploy_field.py studies/aerie-campaign/HG_LIFT/hg_lift.field.toml --id 31700 --name HG_LIFT
  ```

  Then *~ ▸ Reload field*. In a worktree that pins a folder of its own (`.ff9deploy.toml`), name this one. A room deployed
  into `FF9CustomMap` does not show, and `deploy_field.py` says so.
- The Root Chamber (`HM_LAIR`) is this branch's version. The later one in `FF9CustomMap` stays as it is.

To take it out again, untick the folder in the launcher (*MODS ▸ Installed Mods*): *New Game* and the rooms are as they were
before. Only a save made in the hub's room does not load without it, an autosave too. To remove the folder as well, from the
disk and from the list, run the `revert_journey.py` that the deploy names in its last line, in
`tools/scroll_out/journey-4650/`. It takes back one deploy. After a second one it puts the first one's folder back, so then
untick the folder and delete it by hand.

Each of the two stories has [its own levels, gear, items and gil](../../ff9mapkit/docs/JOURNEYS.md#own-things-for-each-story)
(`own_things = true` in `journeys.toml`). A save in which one is under way already goes on with what the player has.

## What to try, in this order

1. **The hub's room.** You are a moogle, and Stiltzkin stands beside you. Are both on the floor, and can you walk around? If
   one of the two places was off the floor, the deploy has moved it and written the new one into `story_hub.field.toml`.
2. **Highgale Heights, *Begin*.** The Lift Landing with Freya. The menu shows Freya and Steiner, and nobody else. Both are
   at level 22 with full HP and MP. The bag holds 10 Potions, 4 Hi-Potions, 3 Phoenix Downs and a Tent, and there are
   2,500 gil. Freya knows Lancer and Reis's Wind, Steiner knows Minus Strike and Cover.
3. **The Cloister, Mobell, *Go home*.** The hub again. You are the moogle, and the menu shows Zidane.
4. **Black Lantern Village, *Begin*.** The square with Zidane, at level 1, with a New Game's bag and 500 gil. Go into the inn, talk to the moogle there, and *Go home*.
5. **Highgale Heights, *Continue*.** The Cloister, by the door you came in by, with Freya and Steiner. The first scene does
   not play again. They have the levels, gear, items and gil that they had.
6. **Black Lantern Village, *Start over*.** The village begins again. Highgale's *Continue* still leads to the Cloister.
7. **Save in a story, quit, and load.** *Go home* and *Continue* still work.
8. **The end of Black Lantern Village.** It comes once the Elder has the stone back: walk up to the shrine in the square.
   The stone glows in its cage as you come in. At the shrine there is one line, then the hub, which now calls the story
   *(finished)*. *Continue* leads back to the square, and no scene starts again. To see it without playing there, begin the
   Village at the hub, set story flag 8803 under **~ ▸ Flags**, and choose **~ ▸ Reload field**.
9. **Highgale Heights, *Start over*.** The pair sets out as in point 2, with the same bag and purse. The Village keeps its own.

The first room of a story (`HG_LIFT`, `HM_SQUARE`) also applies its card when you warp there with **~** in a save that has
not been at a hub, and also where the room is deployed by itself: the party and the story point become the story's, once per
save. The other rooms change nothing.

## What is still missing

- **An ending for Highgale.** The Village ends at its shrine. No room of Highgale ends its story yet, so the hub never
  calls it *(finished)*. It takes `"end"` as the place that a scene or a door leads to
  ([the way home](../../ff9mapkit/docs/FORMAT.md#the-way-home-to--hub-to--end)). Where a story ends, the owner decides.
- **A face of its own.** The room has no picture, no name in the menu (`[field] location`), no music and no save point yet.
- **The two texts before the stories** are drafts for the owner.
- **A save from the end of the game** has not been tried with own things for each story. One from the middle was right in the
  [test room](../own-things/README.md) and in the [hall of two stories](../test-things/README.md), not yet in this hub.
- Learned abilities and cards still belong to the whole save, not to a story.
