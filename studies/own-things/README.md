# Own things for each story: a test room

The stories of a hub share one set of levels, gear, items and gil. Whoever comes to Highgale at level 40 goes home at
level 22 ([the hub review](../journey-hub-review/REVIEW.md), N2). Can each story keep its own, on the engine as it is?

This is one room that tries it. Somebody in it takes away what the player has, gives out what a story has, and gives the
player's own things back later.

**A hub can do this too now**, with `own_things = true` ([the guide](../../ff9mapkit/docs/JOURNEYS.md#own-things-for-each-story)).
It is off unless a hub asks for it. This room and [the hall of two stories](../test-things/README.md) were both right in the game
on 2026-12-25 with what a New Game has, and on 2026-12-26 with a save from the middle of the game. Room and hub run the same script for the trade, [`things.py`](../../ff9mapkit/ff9mapkit/things.py), so the room
tests what the hub does.

**Status:** built, played on random saves without the game (`check.py`), and played in the game by the computer on 2026-12-25:
nothing was wrong on any arrival, the sixty trips took 4 seconds, all five mistakes made on purpose were found, and after a new
start of the game *Go home* gave everything back. One trade took 0.2 to 0.5 seconds from the pick to its window, and the
picture stood still for less than half a second of it. That was with what a New Game has.

**With a save of the owner's** (2026-12-26): Alexandria Castle, the middle of the game, levels 16 to 24 and three guests at
level 1, 27,138 gil, 800 items of 116 kinds, 21 key items, 40 support abilities on. All 14 checks were right, and after a new
start of the game too. The first trade took 1 second, the next ones 0.3, the sixty trips 7. Everybody still knew what they had
learned. **12 of the 40 support abilities were off afterwards**, for this room gives everybody random levels, low ones too. That is
the cost that no script can undo; the player can switch them on again in the menu. A save from the end of the game is untested.

| File | What it is |
|---|---|
| [`own_things.field.toml`](own_things.field.toml) | the room, field 31070: a floor, one person with a menu, a door back into the same room |
| [`own_things.py`](own_things.py) | the menu, the random stories and the comparing around the kit's script, and the deploy |
| [`check.py`](check.py) | plays the menu without the game: `python studies/own-things/check.py` |

## Play it

The computer can do it: this puts the room into the game, starts the game twice and writes a report
([more about it](../story-hub/README.md#let-the-computer-play-it)). With `--save` it begins with a copy of a save of
yours; without, it only has what a New Game has.

```bash
py studies/story-hub/play_hub.py --deploy --only things
```

```bash
py studies/story-hub/play_hub.py --only things --save 0/2
```

By hand:

1. Run this from the repository's root, then restart the game. In a new worktree, first run
   `py -m ff9mapkit extract-templates` in `ff9mapkit/`.

   ```bash
   py studies/own-things/own_things.py
   ```

   It goes into `FF9CustomMap` and changes no other room there. It also shows while the hub's folder stands above that one.
2. Load a save from late in the game. The more levels, gear and abilities it has, the better the test. **The game overwrites
   the autosave when you enter the room**, and the test changes what you carry. So do not save over a save that you need.
3. **~ ▸ Warp to field ▸ 31070**, and talk to the person on the right.
4. **Go into the story.** Then look in the main menu. Freya and Steiner are at level 22 with Highgale's first gear. There are
   2,500 gil, 10 Potions, 4 Hi-Potions, 3 Phoenix Downs and a Tent. Everybody else is as before.
5. Change something: other gear, a Potion used.
6. **Go home.** Levels, gear, items and gil are your own again. *Go into the story* once more has your changes from step 5.
7. **Make sixty trips.** It takes a few seconds. They go into two more stories and back, and in each of them everybody gets
   random levels, gear, items and gil.
8. Only if you like: go into the story, walk onto the green strip (the room loads again, and the game saves), quit the game,
   choose *Continue*, and go home.
9. Load your own save again. That undoes the whole test.

Take the room out with `py tools/scroll_out/revert_deploy_31070.py`.

## What the windows say

| Line | What it should say |
|---|---|
| *Wrong on arrival: gil, levels, gear, items, HP or MP* | **0 five times.** Any other number is how many of them are not as they were left |
| *Abilities on: 41, now 33* | how many support abilities are switched on, over everybody. **The second number may be lower**, see below |
| *Of 5 mistakes made on purpose, 5 were found* | **5.** The script spoils one thing of each kind and looks whether its own check sees it |

Please also watch how long the picture stands still when you go into the story or home.

Two things look wrong and are not:

- **Sixteen items stay where they are**, in the bag or on whoever wears them: the Hammer, The Tower, the Ultima Weapon, both
  Excaliburs, Kain's Lance, the Rune Claws, the Tiger Racket, the Whale Whisker, the Angel Flute, the Mace of Zeus, the Gastro
  Fork, the three Genji pieces and the Moonstone. A Steam achievement hangs on getting each of them, and a test must not give
  one away. A Steiner with an Excalibur keeps it in the story.
- **Fewer abilities are on afterwards.** At a lower level the magic stones do not pay for all of them. The engine switches the
  rest off, and no script command can switch one on again. The test's random levels make this much worse than a real story
  would, where only people whose level changes lose any.

## How it works

- Each story has one saved list, and home has one: the gil, then level, experience, HP, MP and five pieces of gear for twelve
  people, then how many there are of each of 512 items and key items. That makes 621 numbers. It is the engine's
  `gScriptVector`, which [persistent tables](../persistent-tables/PLAN.md) use too.
- A trip writes down what the player has, then gives out what the other list says, and touches only what differs. If the list
  is not there, the player keeps what they carry. That can happen, because the lists are only in Memoria's own save file.
- The order matters: first gear that differs comes off and items go, and only then gear and items come. The level before
  the experience, and the people in the order of their numbers.
- The first visit starts with a copy of what the player has. Then Highgale's start is written over it.

## What was read

In Memoria v2026.11.09, under `Assembly-CSharp/`. The kit's own engine is built on the same base.

| What | Where |
|---|---|
| a saved list: reading, writing and growing it from a script | `Global/EBin.cs` 1552-1572, 1849-1881 |
| who wears what, levels, experience, the experience a level needs, which support abilities are on | `Global/EBin.cs` 383-399, 415-420 |
| `SetCharacterEquipment`: the old piece goes into the bag, the new one comes out of it if it is there | `Global/Event/Engine/EventEngine.DoEventCode.cs` 3073, `Memoria/Data/Characters/CharacterEquipment.cs` 102 |
| `SetCharacterLevel`: sets the experience too, but only if the level changes | `EventEngine.DoEventCode.cs` 3086, `Global/ff9play.cs` 215 |
| `SetCharacterExp`: raises the level if it is enough for the next one, never lowers it | `EventEngine.DoEventCode.cs` 3095 |
| `SetHP` and `SetMP`: 9999 and 999 mean all of it. Healing Beatrix heals Cinna, Marcus, Blank and the kit's own characters too | `EventEngine.DoEventCode.cs` 2730-2807 |
| a lower level switches off what the stones no longer pay | `Global/ff9play.cs` 484 |
| gear that goes switches off the abilities it lent, unless they are learned | `Global/ff9feqp.cs` 26 |
| the items with an achievement. Every Moonstone added counts, also one that only comes back | `Memoria/Data/ff9item.2.cs` 349-412 |
| reaching level 99 through experience is an achievement, being set to it is not | `Global/ff9play.cs` 465 |
| paying 333, 444, 555, 666, 777, 888, 2,222 or 5,555 gil counts as buying from Stiltzkin, if the script that takes it runs on somebody with his model | `Global/EMinigame.cs` 46 |

## What the hub does with it

`own_things = true` in the `[hub]` of a `journeys.toml`. How it looks to the player is in
[the guide](../../ff9mapkit/docs/JOURNEYS.md#own-things-for-each-story). Why it is so:

- **When it trades.** Only when the player enters another story than the one whose things they carry. One more list says whose they
  are. Coming home trades nothing, for every change of level can switch abilities off. So in the hub the player has what they had in
  the story.
- **A door out of the hub** gives the player's own things back first. The kit finds every warp in the hub's rooms that leads
  to none of its own rooms or the stories'.
- **A story's start** writes the numbers of a New Game, and only for its own cast. For everybody else nothing differs, so they lose
  no abilities.
- **Moonstones in the bag never move.** Four of them make an achievement, and the engine counts one more at every return. One that
  somebody wears may: taking it off and putting it on counts nothing in the end.
- **First take away, then give.** Two Genji pieces from home and the third from a story would unlock the set for a moment.
- **Never in Stiltzkin's own script**, and he is the one who has the hub's menu. The amounts above would count as his sales.
  The trade stands in an entry of the room that nobody's model belongs to.

Not done:

- **Support abilities** need a small patch: one command that switches an ability on. The kit's engine could have it, and on
  another engine a trip would do without.
- **Key items** lose their mark for having been looked at.
- **Still shared by all stories:** learned abilities, hidden growth, trance, status, cards, and the characters (from 12) and
  items (from 1000) that the kit adds.
- **Co-op** was not looked at for this. The guest runs the same script on its own copy.
