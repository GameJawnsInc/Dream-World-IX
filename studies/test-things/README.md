# The hall of two stories

A hub whose two stories have [levels, gear, items and gil of their own](../../ff9mapkit/docs/JOURNEYS.md#own-things-for-each-story),
for the computer to play in the game. It is a test and no part of a story: the floors are painted squares, green where a door is.

The [test room](../own-things/README.md) tries the trade itself, with sixty random sets. This tries what a hub does with it: when
it trades, how a story begins, and the door out of the hub. So play the test room first.

**Status:** built, and the computer played it in the game on 2026-12-25. All that is listed under *What it checks* was right. On
2026-12-26 it played it with a save from Alexandria Castle, the middle of the game: all 25 checks were right. At the door out the
party had their own levels, gear, 800 items, 21 key items and 27,138 gil again, and knew all that they had learned. Of 40 support
abilities 4 were off: 2 of Zidane's and 2 of Steiner's, who are the ones in the stories. Nobody else lost any.

| Room | Field | What is in it |
|---|---|---|
| [`TH_HALL`](hall/TH_HALL/th_hall.field.toml) | 31090 | the hub. It brings Zidane to level 7 and the purse to 4,321 gil: the player's own things. Left: out of the hub, into the test room |
| [`TH_NORTH`](north/TH_NORTH/th_north.field.toml) | 31091 | a story for Zidane and Steiner, whose first room gives levels, gil, Ethers and a sword. Right: home |
| [`TH_SOUTH`](south/TH_SOUTH/th_south.field.toml) | 31092 | a story for Zidane, who begins with a New Game's things and gets nothing more. Right: home |

## Play it

The computer does it: this puts the test room and the hall into the game, plays the hall, and writes a report
([more about it](../story-hub/README.md#let-the-computer-play-it)). It starts the game twice.

```bash
py studies/story-hub/play_hub.py --deploy --only own
```

With `--save 0/2` it begins with a copy of that save of yours in the place of a New Game.

What it checks:

1. The north begins with a New Game's 500 gil, bag, level 1 and gear for its two people. Everybody else is as before. Then the first
   room gives what it has.
2. Coming home changes nothing.
3. The south begins with a New Game's things too, and the north still has its own afterwards.
4. At the door out of the hub the player has their own level, gear, items and gil again.
5. All of it is still right after the game was closed and started again.
6. *Start over* says that everything in the story will be lost, and begins with new things.

By hand: run both commands from the repository's root, start the game again, and choose **~ ▸ Warp to field ▸ 31090** in a
new game.

```bash
py studies/own-things/own_things.py
```

```bash
py tools/deploy_journey.py studies/test-things/journeys.toml --apply
```

## Take it out again

The deploy leaves *New Game* as it is. It adds one mod folder, `FF9CustomMap-th_hall`, and puts it at the top of the game's mod
list. After one deploy, this takes it out (after a second one it goes back to the first: untick the folder in the launcher then):

```bash
py tools/scroll_out/journey-31090/revert_journey.py
```

Run it from the main checkout. It uses the kit of the checkout that made the deploy, so keep that worktree until then, or
merge its branch first.

## Numbers

Its stories have the numbers 12 and 13 in a save, which no other hub here uses, so one save can visit them all.
