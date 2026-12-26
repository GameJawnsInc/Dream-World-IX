# The hub and its stories: what the design can't carry

A third look, written 2026-12-25 at `17d34595f`. [REVIEW.md](REVIEW.md) went over features and bugs. This page asks whether
the design holds when a hub grows, is released and meets other people's mods.

**Status: everything here is built, tested without the game and not played yet.** Each part describes the kit as it was, and
ends with what it does now. Open are the same town in two stories (part 5) and the rest of part 7.

**How it was checked.** *(ran)* means built with the kit's own code and played by the test suite's stand-in for the game;
the word behind it is the part of [`probes/hub_growth.py`](probes/hub_growth.py) that repeats it, for files as they were
and for files as the kit writes them now. *(read)* means read in the code only. Nothing here was tried in the game.

## In short

1. **One visit can wipe a real playthrough.** A story that starts afresh at every visit clears the original game's story
   flags. The player isn't asked, and the check says nothing. *Fixed.*
2. **What a save remembers goes by places in a file.** Add a room or a story, and older saves mix up what was done. A hub
   that grows gets stuck after about 25 additions, with most of the numbers unused. *Fixed: the numbers are written down.*
3. **A story only knows its rooms.** A boss of its own is not installed, is not in the zip for players, and nothing says so.
   *Fixed, and so is a gap in the numbers of songs and models.*
4. **Two hubs in one game get in each other's way**, because every new hub starts from the same numbers. *Fixed.*
5. **The hub is one room with one menu.** It can't lock a story until another is finished, have a second room, or offer the
   original game. *It can do all three now.*
6. **Some mistakes build and install without a word**, such as a story that no menu offers. *`lint-journey` says them now.*

One rule cures 2 and 4, and the kit already had it for field ids: **write a number down once, where it belongs, and never
work it out from a position.** This was the cheapest time for it: the hub as a home is on this branch only, in no release.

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

**Now** (`29e1bc12`): just that. After the same visit all 900 flags are left. *(ran: `wipe`)*

## 2. What a save remembers goes by places in a file

A room keeps its field id whatever happens around it, because the id is written in its row. Most of what a save knows of a
story is worked out from where a row stands:

| What | Was known by | Proposed, and built |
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

### How it looks

```toml
# campaign.toml
[[field]]
name  = "LAMP_CELLAR"
id    = 6003
flags = 12440         # 16 numbers from here on. The kit writes this when the room is added.
toml  = "LAMP_CELLAR/lamp_cellar.field.toml"

# journeys.toml
[[journey]]
campaigns = ["lamp"]
save = 1              # its place in a save
```

- The kit picks a block that nothing in the hub uses. A room or a story can then come, go or move without changing another.
  Only the row of a removed one still has to stay, or a new room could get its numbers.
- A room that needs more than 16 gets a second block: `flags = [12440, 12488]`.
- The app already writes a number into each chest and event it adds. `ff9mapkit write-numbers` does the same for rows typed
  by hand.
- A deploy compares with the installed mod as well, and `pack` with the last zip.
- Files without these keys go on building as before, and `write-numbers` writes today's numbers into them. No save changes.

**What it costs:** one more key in a row. A row copied by hand needs a new number, which the check says. Two stories made
apart may need new numbers the first time they meet in a hub, as with `ff9mapkit reid` for ids
(`write-numbers --new-flags`). And until the old form is dropped, the kit has two ways to number a room.

Two other ways that I would not take:

- **Working the block out from the room's id.** The ids are written down, but there are about 8,600 of them and 372 blocks of
  16, so two stories would meet by chance, and only a new id would part them.
- **A file of its own for the numbers.** It could remember removed rooms, but it would know a room by its name only, so a room
  renamed by hand would look like a new one.

### What it brought

| | Files as they were | Numbers in the rows | |
|---|---|---|---|
| a hub that grows, a room or a story at a time | the middle one gets stuck at the 25th addition, with 46 rooms in 7 stories | all three went past the 100th, to 157 to 178 rooms in 23 or 24 stories, and no number ever changed | *(ran: `grows`, `fills`)* |
| a new story or room, seen from an older save | 40 things done land in another room, or are gone | they stay, also when the new story stands first in the list | *(ran: `update`)* |
| a one-time scene typed by hand is taken out, the next one | never plays | plays, once `write-numbers` has given both a number | *(ran: `event`)* |
| two stories made apart, a chest each | the same flag | flags of their own | *(ran: `chests`)* |

A hub is full when there is no place left in a save for one more story, or no story flags for one more room.

- The numbers of a room: `d424b84f`, `59302eb2`. Of a story: `7520d3c6`, `cae5cc11`. A gift added to a forked room shared its
  flag with an event, which came out here: `addd3153`.
- The command, and the app's **Write the save numbers down…**: `179608c3`.
- **The holes in the check are closed** (`e29c59a2`). Files without numbers are compared with the game's copy and the last zip
  too, so the deploy from a fresh copy and the zip are both refused now *(ran: `clone`, `update`)*.
  `write-numbers --from game` puts the old numbers back.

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

**Fix:** `[[battle]] toml = "BOSS/battle.toml"` rows in `campaign.toml`. The build makes the battles into the same folder, and
the check looks up every battle number among the game's own and these.

**Now:** just that, and the deploy, its undo and the zip have a listed battle like a room *(ran: `battle`)*.

- **Every check names a battle that a room starts and that nothing brings** (`9e600490`): `lint`, `lint-campaign`,
  `lint-journey`, the app and each deploy. `pack` reads the finished scripts for it. It is a warning and stops nothing,
  because you may have installed the battle by itself.
- **`add-battle` copies one of the game's battles** with a free number and a map of its own, or takes in one that you have
  (`82943249`). In the app: right-click the campaign ▸ **Add battle…** or **Add existing battle…** (`d9368c4f`).
- Two battles with the same number are refused, in one campaign and between the campaigns of a hub. The rows themselves:
  `db393c43`.

The three bosses of this project are not listed yet. Their zones install as before, now with a warning.

**Songs and models: the numbers are the gap** *(ran: `songs`)*. A room's own song (`[music] file`) and own model (`[[mint]]`)
are built into its campaign, so they do travel. But:

- **Two stories in one mod folder play one another's songs.** A song gets the next free number of the folder that it is built
  into, and every campaign begins at 1000. Both rooms ask for song 1000, and the campaign that is joined last has it. The
  check has not a word about it. One mod folder is what the zip of a whole hub needs.
- **A campaign grows with every build.** Each build gives its songs new numbers and keeps the old ones: two songs are six after
  the third, in the game and in the zip.
- In folders of their own, the game reads only the list of songs in the topmost folder that has one
  (`AssetManager.LoadString`). A room of another folder then has the wrong song, or silence. *(read)*
- The number of a model is typed by hand. Two campaigns with the same one show the same model, and no check compares them.
- What `audio-import`, `model-mint` and `model-anim-new` write straight into a mod folder is gone after the next deploy of the
  whole. *(read)*

**Proposal:** a song gets the id of its room, which is unique already and never moves. The lists of songs are joined wherever
mods are, and the checks compare the numbers of models as they do those of battles.

**Now:** just that *(ran: `songs`)*.

- **Both stories play their own songs**, in one mod folder and in two. A deploy writes the songs of all mods into the list that
  the game reads, and into the kit's other lists, so that none is missing when the top folder goes. It only adds rows.
- **Three builds have two songs.** What older builds left is taken out, unless a room of the mod plays it.
- **Two different models with one number or one name are an error**, and the same model twice is none. A deploy compares with the
  other mods in the list as well.
- **A song that a room asks for and that nothing brings is named** by the checks, the deploys and `pack`. A deploy says which
  song, put into the folder by hand, it takes out.

By the engine's code (Memoria v2026.11.09): a song's number is a signed 16-bit operand (`EventEngine.getv2`), so every field id
is one. One number twice in a list ends the reading of all lists with an exception (`SoundMetaData.IndexingSoundData`), which is
why lists are joined and never put one behind the other. A model's files are found by its name (`ModelFactory.GetGEOID`). *(read)*

A second branch had solved the songs of a journey with one shared count from 1000 up (`claude/laughing-cerf-nzas4f`). There a
song's number depends on what was built before it, and two campaigns that are deployed one by one still meet. This replaces it.

Left: undoing a deploy brings the whole folder back as it was. If the game reads its list, songs that other mods got into it
later are gone until one of them is deployed again.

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

**Now:**

- A new hub's field id and a new campaign's flags start where the name says (`f4fd80ec`, `d424b84f`), and a room's dialogue lies
  under the room's id (`54804580`). Two hubs of the same name still can't be in one game, whatever their ids are.
- The byte holds a mark that follows from the story's `id` (`ba13dd15`). So that `id` has to stay, and a deploy that finds
  another one under the same number stops. A story of another hub reads as one that nobody has begun *(ran: `foreign`)*.
- `start_flag` on the card says which flag remembers the start (`80387bb0`). The kit writes it on new cards. A card typed by
  hand without it goes on sharing the one bit *(ran: `cards`)*.

## 5. What the hub can't do

| Wish | Today |
|---|---|
| a story that opens when another is finished, or somebody in the hub who mentions it | `requires_flag = "lamp.finished"` is refused. It takes a shared flag, set by hand in the last scene, and a menu written by hand *(ran: `finished`)* |
| a hub of several rooms, such as a town | a second room is not installed, and a room of a campaign can't be the hub |
| the original game | New Game goes to the hub, and there is no way to the original game but switching the mod off. A menu row with `warp = 50` passes the check. Whether the game starts properly from there has to be seen in the game |
| the same town in two stories | refused, so its rooms have to be copied |

**Proposal:** `finished` as a condition wherever a flag can be one, a hub that is a campaign (`[hub] campaign = "town"`), and
a ready-made row for the original game.

**Now** *(ran: `finished`, `town`, `original`)*:

- **`requires_flag = "lamp.finished"` works wherever a flag can be a condition**, in the hub, in the rooms of every story and
  in a town that offers them. The number that says "finished" in a story's record can be about another hub's story, so nobody
  may wait for that one alone. The hub therefore works out the answer for each of its stories at every visit and leaves it in a
  second place, a flag like any other. A story can only end by coming home, so that answer is never old.
- **`original_game = true` gives the menu a row for the original game.** It asks the player, clears the game's own story
  flags and goes to field 50, where a New Game goes when its film is over. The kit's story trace has played the game from a
  warp to that room, out of a New Game (`studies/story-trace`, O1). From a hub nobody has tried it yet. What it can't put back is
  what a save has one of: levels, gear, items and gil.
- **`[hub] campaign = "town"` makes a campaign the hub.** Its first room, the `entry_field`, is the one that the stories lead back
  to. Every room of it is home: whoever gets into the inn out of a story has left that story as if they had come to the square,
  and the menu may stand in any of them. Its ids, names, story flags, battles and songs are checked together with those of the
  stories, because it goes through the same checks as they do. It is the last campaign that a deploy installs and the first in
  the game's list. A campaign's deploy replaces a whole folder, and this folder has the New Game entry, so the entry is put back.
  `convert-journey --more-rooms`, in the Workspace *Give the hub more rooms…*, makes a campaign of a hub that is one room. The room
  keeps its file, id, mod folder and story flags.
- **The same town in two stories** stays refused until a story has a set of flags that is put away with it (the table below).

## 6. Mistakes that nothing reports

`lint-journey` has not a word about any of these *(ran: `unsaid`)*:

- a story that no menu offers
- a story behind a flag that nothing sets
- a door from the hub to a room that is not installed, which is a black screen
- ~~a shared flag with one of the kit's own numbers (14664 to 16047), though the guide promises a message~~ *(it warns now)*
- a party without the person you walk as: `party = ["vivi"]` is walked as Zidane until each room has a `[player] model`

**Now** `lint-journey` says all of them, and what to write *(ran: `unsaid`)*. A flag counts as set when any room of the
project sets it, of a story or beside them, or a start does. That ended an older silence too: a room of a story that waits
for a flag of the `journeys.toml` which nothing sets is named now. `lint-campaign` says the part about the party as well.

## 7. How much there is to learn

One story of your own takes three kinds of file, and "journey" and "story" mean the same thing in about equal shares of the
guide and the app. `[journey]` is a start card, `[[journey]]` a row of the hub. A start can be said in several places, and
`party = ["vivi"]` means Vivi alone on a card, but Zidane and Vivi in an older row. There are two folder layouts, and our own
hub and a zip of a whole hub need the one that is not the default. More than a third of
[JOURNEYS.md](../../ff9mapkit/docs/JOURNEYS.md) is about older or generated forms.

**Proposal:** three words in the app and the guide: *room*, *story*, *hub*. One mod folder by default. The card as the only
place for a start. Older forms on a page of their own.

**Now:**

- **A story is a *story*, and what holds them all is a *hub*,** in the app, the messages and the guides. "Journey" is left in the
  names of files, keys and commands (`journeys.toml`, `[[journey]]`, `deploy-journey`), because files and scripts have them. A
  room is still a *field* in the rest of the app, as in its file and in the game.
- **A deploy puts a hub and all of its stories into one mod folder.** `--separate-folders` gives each campaign its own. The deploy
  names the old folders that can be switched off then, and one campaign alone can't replace the folder of all any more.
- **[JOURNEYS.md](../../ff9mapkit/docs/JOURNEYS.md) is a third shorter.** The older and generated forms have
  [a page of their own](../../ff9mapkit/docs/JOURNEYS_OLDER.md).
- **The card is the place for a start:** everything new gets one, and `lint-journey` and the hub's page say how to move an older
  row's onto it. A row still says it in one case: for a room that is installed already, which has no campaign.
- **The starting file for FF9's own story has a card too** (`reference-arcs --emit`, and *One story* with regions of the game):
  the first fork command writes it, `import-chain --story-name`. There is nothing left to fill in after the forks, and the hub
  is a room. Files from before keep `--reconcile` and **Fill entry from forks**.
- **Left:** the pictures in the tutorials still show the old button names, and `docsite/shots.py` can only take new ones on
  Windows.

## What holds

- **Stories stay apart while they are played.** 700 random visits, with older saves loaded in between, never mixed two
  stories, and the same test noticed both faults that I put in on purpose. *(ran: `apart`)*
- *Continue* to a room that is gone leads to the story's first room. *(ran, not in the script)*
- When two people change the same list of rooms or stories, git reports a conflict instead of merging it silently. *(ran, not
  in the script)*

## Four ways to keep stories apart

| | Divide at each build (older files) | Write numbers down (now) | Trade at the hub's door | The engine keeps a set per story |
|---|---|---|---|---|
| saves survive an update | no | **yes** | only with written numbers too | only with written numbers too |
| levels, gear, items and gil apart | no | no | **yes** | **yes** |
| forked slices can go on | no | no | **yes** | **yes** |
| a town in two stories | no | no | **yes** | **yes** |
| needs | nothing | nothing | Memoria's extra save file | your engine on every player's computer |
| the risk | numbers move, hubs fill up | one renumbering when stories first meet | if that file gets lost, so does everything put away | a patch to keep up |

*Trading* means: the hub puts a story's flags into a list in the save when the player comes home, and takes them out for
*Continue*. I tried it in a sketch ([`probes/trade_flags.py`](probes/trade_flags.py)): 14 stories with all 12,928 flags each,
hundreds of random visits, no mistake, and the test noticed three faults put in on purpose. With every flag the hub's script gets
just too big for the game (67,426 bytes of at most 65,535). With the 1,024 flags of a story of 16 rooms, the trade takes 4 KB.
A second agent, which did not see my notes, found the same causes and preferred trading for everything.

**I would do both, each for what it is good at.** Written numbers for story flags: they need no second file, and only they
survive an update. Trading for what can't be divided: levels, gear, items, gil, and a slice's own set of the game's flags.
Levels, gear, items and gil are built that way now: `own_things = true` in the `[hub]`, off unless a hub
asks for it. The [test room](../own-things/README.md) and a hub with it are right in the game. A slice's set of the game's flags is not.

## The order I would take

1. **The wipe** (part 1). *Done.*
2. **Numbers written down** (parts 2 and 4), before anything is released. *Done.*
3. **Battles that belong to a story** (part 3). *Done.*
4. **Songs and models** (the end of part 3). *Done.*
5. **One command that plays the hub in the game.** *Done, run there on 2026-12-25:*
   [`play_hub.py`](../story-hub/README.md#let-the-computer-play-it) goes through the hub's list, the test room and a
   [test town](../test-town/README.md) with the [test harness](../../ff9mapkit/docs/TEST_HARNESS.md) and writes a report. On a
   stand-in that runs the real rooms' scripts it calls a working hub right, and finds each of 26 faults that were built in on
   purpose. What the game has shown, in four starts of it and 16 parts, all right in the last run:
   - **the hub of the two zones, in one mod folder:** *Begin*, *Go home*, *Continue*, *Start over*, the ending of the Village and
     *(finished)*, and the same after a new start of the game. The party, levels, gear, bag and gil are what Highgale's file says
   - **the test town, in a folder for each campaign:** a hub of several rooms, a door of a story that leads home into the inn,
     *Continue* from there, somebody who waits for the end of a story (`finished`), and the original game's row, up to its
     first line in field 50
   - **the test room:** own levels, gear, items and gil for a story, with what a New Game has
   - **the hall of two stories** (`--only own`, two more starts and 7 parts, all right): a hub with `own_things = true`, see 8

   Two faults came out, and both are repaired: the later `[[on_entry]]` rows of a full room ran first, so Highgale's old gear
   stayed in the bag, and a room in which nobody speaks had no text file, which was an error in the game's log on every visit.
   Not played: battles, a save at a moogle, the original game beyond its first line, a hub with a save
   from the end of the game, forked slices, two stories with battles, songs or models of their own (part 3), and an update of a
   story under an old save (parts 1, 2 and 4). No old folders were in the game, so the deploy had none to name.
6. **What the hub can't do, and the silent mistakes** (parts 5 and 6). *Done.*
7. **Words, one folder, a shorter guide** (part 7). *Done, but for the pictures.*
8. **Levels, gear, items and gil for each story.** *Built, off by default, and right in the game on 2026-12-25:*
   [what a hub does](../own-things/README.md#what-the-hub-does-with-it). The test room was right, and so was the
   [hall of two stories](../test-things/README.md) (`play_hub.py --deploy --only own`): both stories begin with a New Game's things
   and keep their own, coming home changes nothing, the door out of the hub gives the player's own back, all of it also after a new
   start of the game, and *Start over* begins with new things. On 2026-12-26 room and hall were
   right with a save of the owner's too, from the middle of the game, key items and all; a lower level switched off some support
   abilities, as expected. Not tried: a save from the end of the game, and a room that takes in more people. The hub of the two zones has it on now,
   and was right with it in all 10 parts, *Start over* in Highgale among them.

## To repeat it

```bash
python studies/journey-hub-review/probes/hub_growth.py          # every part, less than a minute
python studies/journey-hub-review/probes/hub_growth.py wipe     # one part
python studies/journey-hub-review/probes/trade_flags.py
```

They need Python with pytest and `ff9mapkit`'s requirements, and no game.
