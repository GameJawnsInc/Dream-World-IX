# The test town

A hub of several rooms and one short story, for the computer to play in the game. It is a test and no part of a story: the
floors are painted squares, green where a door is and yellow where the tale ends.

It is here because the [hub of the two zones](../story-hub/README.md) is one room, and what it can't show has to be seen in
the game too:

- **a town as the hub** ([how that works](../../ff9mapkit/docs/JOURNEYS.md#a-hub-of-several-rooms)): the square has the menu, and
  so has the inn. A door of the tale leads right into the inn, and there the player has to be home
- **somebody who waits for the end of a story**: the inn's guest is there once the tale is finished
- **the original game's row** in the menu

**Status:** built, and the computer played it in the game on 2026-12-25. Everything in the list above holds.

| Room | Field | What is in it |
|---|---|---|
| [`TT_SQUARE`](town/TT_SQUARE/tt_square.field.toml) | 31080 | the keeper with the menu. Left: the inn |
| [`TT_INN`](town/TT_INN/tt_inn.field.toml) | 31081 | the innkeeper, who has the menu too, and later the guest. Right: the square |
| [`TT_ROAD`](tale/TT_ROAD/tt_road.field.toml) | 31082 | the tale begins, with Zidane and Vivi. Right: the hut |
| [`TT_HUT`](tale/TT_HUT/tt_hut.field.toml) | 31083 | Left: the road. Right: the inn. Back: the end |

## Play it

The computer does it: this puts the town into the game, plays it, and writes a report
([more about it](../story-hub/README.md#let-the-computer-play-it)). It takes about five minutes.

```bash
py studies/story-hub/play_hub.py --deploy --only town
```

By hand: run the deploy below from the repository's root, start the game again, and choose **~ ▸ Warp to field ▸ 31080** in a
new game. **Don't do it in a save that you need:** the last row of the menu starts the original game over.

```bash
py tools/deploy_journey.py studies/test-town/journeys.toml --separate-folders --apply
```

## Take it out again

The deploy leaves *New Game* as it is. A hub usually goes into one mod folder. This one goes into a folder for each campaign, so
that both ways are played. It adds two mod folders, `FF9CustomMap-test_town` and `FF9CustomMap-test_tale`, and
puts them at the top of the game's mod list. After one deploy, this takes both out again:

```bash
py tools/scroll_out/journey-31080/revert_journey.py
```

It takes back one deploy. After a second one (each `play_hub.py --deploy` is one) it puts the first one's folders back: then untick
both in the launcher (*MODS ▸ Installed Mods*) and delete them by hand.

The hub's own undo lies beside it, in `journey-4650/`. Neither touches the other.

## Numbers

Its story has the number 11 in a save, which the hub of the two zones does not use, so one save can visit both.
