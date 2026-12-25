# The hub and its stories: what the design can't carry

A third look, written 2026-12-25 at `17d34595f`. [REVIEW.md](REVIEW.md) went over features and bugs. This page asks whether
the design holds when a hub grows, is released and meets other people's mods. No kit code was changed for it.

**How it was checked.** *(ran)* means built with the kit's own code and played by the test suite's stand-in for the game;
the word behind it is the part of [`probes/hub_growth.py`](probes/hub_growth.py) that repeats it. *(read)* means read in the
code only. Nothing here was tried in the game.

## In short

1. **One visit can wipe a real playthrough.** A story that starts afresh at every visit clears the original game's story
   flags. The player isn't asked, and the check says nothing. Fix this first.
2. **What a save remembers goes by places in a file.** Add a room or a story, and older saves mix up what was done. A hub
   that grows gets stuck after about 25 additions, with most of the numbers unused.
3. **A story only knows its rooms.** A boss of its own is not installed, is not in the zip for players, and nothing says so.
4. **Two hubs in one game get in each other's way**, because every new hub starts from the same numbers.
5. **The hub is one room with one menu.** It can't lock a story until another is finished, have a second room, or offer the
   original game.

One rule cures 2 and 4, and the kit already has it for field ids: **write a number down once, where it belongs, and never
work it out from a position.** Now is the cheapest time for it. The hub as a home is on this branch only, in no release.

## 1. One visit can wipe a real playthrough

A story with `resume = false` starts afresh at every visit. Its start clears the story's own flags and the original game's
(`journey._clears`). For a forked slice of the game that is right, because its rooms run on those flags. The kit does it for
rooms of your own too, which never touch them.

A player of the original game, at story point 6500 with 900 of the game's flags set, looks into such a story and goes home.
The story point is 6500 again. Of the 900 flags, none are left. *(ran: `wipe`)* The hub asked nothing. The author is told in
the app only, in the small text under *Continue where the player left off*. `lint-journey` says nothing. The guide says that a
hub can stand in the middle of a normal game, and then warns about forked slices only.

**Fix:** clear the game's flags for slices only. When a player who comes from the original game picks a slice, the hub asks
first. `lint-journey` names the slices of a hub.

## 2. What a save remembers goes by places in a file

A room keeps its field id whatever happens around it, because the id is written in its row. Most of what a save knows of a
story is worked out from where a row stands:

| What | Known today by | Proposed |
|---|---|---|
| a room | its id, written down | the same |
| the flags of a room's scenes, chests and events | the place of its story and of its row, times `flags_per_field` | a block written in the room's row |
| a one-time row without a `flag` (rows you type by hand) | its place among such rows | a number written in the row |
| a story's place in a save | the place of its row | `save = 1` in the row |
| a room's dialogue in a journey | the place of its story and room, from 20000 | the room's own id |
| a hub | nothing; a new one is field 4600 unless you say otherwise | an id from its name, and a mark in the save |

**What the player gets after an update** *(ran: `update`, `event`)*

- A sixth story is added at the end. In a save of the last release, the 40 things done in the first room of the fifth story
  now count as done in its ninth room.
- The first story gets a 17th room. The second story forgets all 40 things done in it.
- You take the first of two one-time events out of a room that you wrote by hand. The second one never plays for anybody who
  saw the first.

**What the author gets**

- **A hub that grows gets stuck.** Twelve hubs started with two stories of five rooms each. Four times in five a story got
  a room, otherwise a new story came to the end. In the middle case the 25th addition did not fit, at 46 rooms in 7 stories.
  In the others it was the 12th to the 38th that did not fit or moved a released story's numbers. *(ran: `grows`)*
- **Full while empty.** With five rooms a story, the seventh story is refused while 56% of the flags are free. With one room
  each it is the ninth, at 88%. *(ran: `room`)* A room gets 64 by default. No room of the repo's four campaigns uses more
  than 6.
- **Two stories made in the app, with one chest each, can't share a hub**: both chests got flag 8775. The number that
  `lint-journey` suggests instead is the last one below the hub's memory, so it is wrong again once a third story comes.
  *(ran: `chests`)* The app writes numbers that never move but clash. The build gives out numbers that never clash but move.

**The check against it has holes**

- A deploy refuses to move the numbers of a released story, and that works. But it takes the old numbers from the `dist`
  folder of the last build on this computer, which git leaves out. From a fresh copy of the project the same deploy goes
  through, over an install that still has the old numbers. *(ran: `clone`)*
- `ff9mapkit pack` compares with nothing. The zip of the update that scrambles saves gets no warning. *(ran: `update`)*

**It also costs rules** that authors have to know: new stories go to the end, the row of a removed one stays, the files of a
removed campaign stay on the disk, a story's flags start in steps of 1024, and `--reflow-flags`.

A campaign that names its `flag_base` already keeps it. That alone is not enough: the middle hub then gets stuck at the 31st
addition instead of the 25th, because a story still outgrows the space up to the next one. The number has to be on the room.
With blocks of 16 for each room it is the 120th, at 181 rooms in 27 stories. *(counted, in `grows`)*

### How it would look

```toml
# campaign.toml
[[field]]
name  = "LAMP_CELLAR"
id    = 6003
flags = 8744          # 16 numbers from here on. The kit writes this when the room is added.
toml  = "LAMP_CELLAR/lamp_cellar.field.toml"

# journeys.toml
[[journey]]
campaigns = ["lamp"]
save = 1              # its place in a save
```

- The kit picks a block that nothing in the hub uses. A room or a story can then come, go or move without changing another.
  Only the row of a removed one still has to stay, or a new room could get its numbers.
- A room that needs more than 16 gets a second block: `flags = [8744, 9120]`.
- The app already writes a number into each chest and event it adds. A command would do the same for rows typed by hand.
- A build compares with the installed mod as well, and `pack` with the last zip.
- Files without these keys go on building as they do now, and a command writes today's numbers into them. No save changes.

**What it costs:** one more key in a row. A row copied by hand needs a new number, which the check can say. Two stories made
apart may need new numbers the first time they meet in a hub, as `ff9mapkit reid` does for ids today. And until the old form
is dropped, the kit has two ways to number a room.

Two other ways that I would not take:

- **Working the block out from the room's id.** The ids are written down, but there are about 8,600 of them and 372 blocks of
  16, so two stories would meet by chance, and only a new id would part them.
- **A file of its own for the numbers.** It could remember removed rooms, but it would know a room by its name only, so a room
  renamed by hand would look like a new one.

## 3. A story only knows its rooms

A `campaign.toml` lists rooms. If one of them starts a fight that you made, nothing in the campaign knows the fight
*(ran: `battle`)*:

- `lint-journey` doesn't mention a battle number that no file of the project has.
- The deploy installs the story without the fight and ends normally. By the engine's code the fight then stops with an error
  while it loads (`HonoluluBattleMain.cs:176`). *(read)*
- `battle-deploy` can put it into the story's folder. The next deploy of the story takes it out again, with a warning.
- The zip for players doesn't have it, and `pack` doesn't say so.

A deploy replaces the story's folder with what the campaign lists, and a campaign can't list anything but rooms. This project
already lives with rules made around that: `FF9CustomMap` stays on because the bosses are only there, the zones are never
deployed with `deploy-campaign`, and the overworld has a mod folder of its own.

**Fix:** `[[battle]] toml = "BOSS/battle.toml"` rows in `campaign.toml`. The build makes the fights into the same folder, and
the check looks up every battle number among the game's own and these. Models and songs that have their own install commands
may have the same gap. I have not checked them.

## 4. Two hubs in one game

Everybody's first hub is field 4600, its stories' flags start at 8712 and its dialogue at 20000.

- **Different ids, both installed:** Anna's first room shows Ben's lines. *(ran: `authors`)* Rooms outside a journey use their
  own id for their dialogue and can't meet like this (`build.default_text_block`); a journey gives that up.
- **The same id:** only the upper one is there. A save of the other then shows a story as finished, offers *Continue* for one
  that nobody began, and has 25 things done in a room never entered. *(ran: `foreign`)*
- **No hub at all:** a save has one bit for "a start card was used". The second campaign's party and story point never come.
  *(ran: `cards`)*

**Fix:** the last two rows of the table in part 2. Each story's record in the save has a byte to spare, which can say whose it
is. The bit for a campaign without a hub moves into the flags of its first room.

## 5. What the hub can't do

| Wish | Today |
|---|---|
| a story that opens when another is finished, or somebody in the hub who mentions it | `requires_flag = "lamp.finished"` is refused. It takes a shared flag, set by hand in the last scene, and a menu written by hand *(ran: `finished`)* |
| a hub of several rooms, such as a town | a second room is not installed, and a room of a campaign can't be the hub |
| the original game | New Game goes to the hub, and there is no way to the original game but switching the mod off. A menu row with `warp = 50` passes the check. Whether the game starts properly from there has to be seen in the game |
| the same town in two stories | refused, so its rooms have to be copied |

**Proposal:** `finished` as a condition wherever a flag can be one, a hub that is a campaign (`[hub] campaign = "town"`), and
a ready-made row for the original game.

## 6. Mistakes that nothing reports

`lint-journey` has not a word about any of these *(ran: `unsaid`)*:

- a story that no menu offers
- a story behind a flag that nothing sets
- a door from the hub to a room that is not installed, which is a black screen
- a shared flag with one of the kit's own numbers (14664 to 16047), though the guide promises a message
- a party without the person you walk as: `party = ["vivi"]` is walked as Zidane until each room has a `[player] model`

## 7. How much there is to learn

One story of your own takes three kinds of file, and "journey" and "story" mean the same thing in about equal shares of the
guide and the app. `[journey]` is a start card, `[[journey]]` a row of the hub. A start can be said in several places, and
`party = ["vivi"]` means Vivi alone on a card, but Zidane and Vivi in an older row. There are two folder layouts, and our own
hub and a zip of a whole hub need the one that is not the default. More than a third of
[JOURNEYS.md](../../ff9mapkit/docs/JOURNEYS.md) is about older or generated forms.

**Proposal:** three words in the app and the guide: *room*, *story*, *hub*. One mod folder by default. The card as the only
place for a start. Older forms on a page of their own.

## What holds

- **Stories stay apart while they are played.** 700 random visits, with older saves loaded in between, never mixed two
  stories, and the same test noticed both faults that I put in on purpose. *(ran: `apart`)*
- *Continue* to a room that is gone leads to the story's first room. *(ran, not in the script)*
- When two people change the same list of rooms or stories, git reports a conflict instead of merging it silently. *(ran, not
  in the script)*

## Four ways to keep stories apart

| | Divide at each build (today) | Write numbers down | Trade at the hub's door | The engine keeps a set per story |
|---|---|---|---|---|
| saves survive an update | no | **yes** | only with written numbers too | only with written numbers too |
| levels, gear, items and gil apart | no | no | **yes** | **yes** |
| forked slices can go on | no | no | **yes** | **yes** |
| a town in two stories | no | no | **yes** | **yes** |
| needs | nothing | nothing | Memoria's extra save file | your engine on every player's computer |
| the risk | numbers move, hubs fill up | one renumbering when stories first meet | if that file gets lost, so does everything put away | a patch to keep up |

*Trading* means: the hub puts a story's flags into a list in the save when the player comes home, and takes them out for
*Continue*. I tried it in a sketch ([`probes/trade_flags.py`](probes/trade_flags.py)): 14 stories with all 12,928 flags each,
520 random visits, no mistake, and the test noticed three faults put in on purpose. With every flag the hub's script gets
just too big for the game (66,754 bytes of at most 65,535). With the 1,024 flags of a story of 16 rooms, the trade takes 4 KB.
A second agent, which did not see my notes, found the same causes and preferred trading for everything.

**I would do both, each for what it is good at.** Written numbers for story flags: they need no second file, and only they
survive an update. Trading for what can't be divided: levels, gear, items, gil, and a slice's own set of the game's flags.
That part waits for the [test room](../own-things/README.md).

## The order I would take

1. **The wipe** (part 1). Small.
2. **Numbers written down** (parts 2 and 4), before anything is released.
3. **Battles that belong to a story** (part 3).
4. **One command that plays the hub in the game.** Nothing of the hub has been proven there yet. The
   [test harness](../../ff9mapkit/docs/TEST_HARNESS.md) can start a New Game, walk, talk, pick menu rows, read flags, and
   start a fight to see who is in the party. It could play the hub and the test room on your computer and write a report.
   (read, not tried)
5. **What the hub can't do, and the silent mistakes** (parts 5 and 6).
6. **Words, one folder, a shorter guide** (part 7).
7. **Levels, gear, items and gil for each story**, once the test room holds.

## To repeat it

```bash
python studies/journey-hub-review/probes/hub_growth.py          # every part, less than a minute
python studies/journey-hub-review/probes/hub_growth.py wipe     # one part
python studies/journey-hub-review/probes/trade_flags.py
```

They need Python with pytest and `ff9mapkit`'s requirements, and no game.
