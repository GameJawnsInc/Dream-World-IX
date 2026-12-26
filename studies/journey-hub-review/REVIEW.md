# Journeys, campaigns, fields and the hub: review and proposals

**Status:** written 2026-12-24, at `513e44fe`. A1 to A7, B1, C1 to C5, C8 and C9 have since been fixed; the table
below says how. Then the owner chose the hub as a home, and steps 3 to 5 of [§8](#8-order-of-work) were built;
[§9](#9-your-call) says what came out differently from the proposal. The first real hub, over Highgale Heights and Black
Lantern Village, is [`studies/story-hub`](../story-hub/README.md). All of it is tested without the game, and none of it has
been played. [What is still open](#what-is-still-open) is from a second pass, at `bd8e2af8`. Of its two findings N1 is fixed,
and for N2 there is a test room to try in the game. A third pass asked whether the design holds when a hub grows, is released
and meets other mods: [ARCHITECTURE.md](ARCHITECTURE.md), and its order of work is the current one. Steps 1 to 4 of it are
built. The rest of the text, its line numbers included, describes the kit before all that.

| Finding | What the kit does now | Commit |
|---|---|---|
| A1 | every command that makes a hub writes the same whole starting state, and `lint-journey` names a key nothing reads | `9a3ff573` |
| A2, A5 | the hub's menu sets the starting state once, at the pick, for each journey by itself; with New Game straight into the story, its first room does it, once per save | `b053f8d0` |
| A3, C2 | two campaigns with a same-named room are refused, and new campaigns get ids, a folder and room names of their own | `6654c1c6` |
| A4 | every campaign of a `journeys.toml` has its own flags and dialogue ids | `233fd7dd` |
| A6, A7 | New Game only goes to a room that is deployed, and no room can have id 16000 | `e1870f09` |
| B1 | an ordinary door joins two campaigns, and a `[[journey.link]]` that can do nothing says so | `a62dea0c` |
| C1 | the Map and the checks read the doors in the rooms' own files | `01c86f93` |
| C3 | `lint-campaign`, `lint-journey` and the app's Check look at every room as its build does | `12664607` |
| C4 | the New Game line reads the entry the game uses, in whichever folder it is, and `newgame` replaces it there | `cf3cb6aa` |
| C5 | the app calls a fork a fork, and your own rooms your own | `4712ee89` |
| C8 | the app renames, moves, removes and puts back the rooms of a campaign and the stories of a hub, and no other room or story loses its place in a save | `c35e5833`, `97c93ad6`, `edef7161`, `26987c60` |
| C9 | every deploy of a room, a battle, a campaign or a journey puts its mod folder into the game's mod list, and its undo takes it out again | `b691c857` |
| N1 | a room that is checked or deployed by itself is the one that its campaign builds, and goes into the folder that the game shows it from | `82e71a80` |

**How each finding was checked** (the tag at its end):

- **ran:** [`probes/journey_probe.py`](probes/journey_probe.py) builds small projects with the kit's own code and
  shows the problem. It needs no game and takes a few seconds. It prints PRESENT or GONE for each finding, so it can
  check the fixes too: I tried six of them in memory (A1 to A4, A7 and C1), and each check turned to GONE. By now all ten
  say GONE, and N1 with them. N2 says PRESENT.
- **seen:** in the Workspace, opened with real projects.
- **read:** in the code, not run.

There was no FF9 install here, so compiled scripts were stand-in files that say whose they are. Paths are under
`ff9mapkit/ff9mapkit/` unless they say otherwise. Engine facts come from the public Memoria source.

## What is still open

A second pass, after the hub was built, looked for new problems and went over every finding that had no row above. Nothing
in this section was played in the game. N1 is fixed since.

### New

**N1. A room that is checked or deployed by itself does not know its campaign.** *Fixed, see below.* `ff9mapkit lint <room>`,
`ff9mapkit deploy <room>` and the app's Check and Deploy read the room's file alone. Three things that its campaign gives it
are then missing:

- **The names of flags.** A room that uses a flag of its `campaign.toml` cannot be checked or deployed: *unknown flag name
  'chapel_open'. Define it in a [[flag]] table.* All three rooms of *The Stolen Ember*, the repo's own example, fail like
  that. The advice is wrong too: the flag is defined.
- **Its own range of flags.** A scene or an event without a `flag` gets a number from a range that all such rooms share. Of
  two rooms deployed one after the other, the second one's scene never plays in that save, and nothing says so. The app
  writes a number into each row, so this happens to rooms written by hand.
- **Its folder and dialogue block.** With a hub installed on top, a room deployed alone into another folder does not show.
  The deploy says so and asks for the whole journey again, so every small change costs a whole journey deploy.

*Fixed.* A room already found its journey for the way home (`journey._campaign_of`). Now it takes the names and the range from
there too (`campaign.MemberOf`). A deploy without a named folder goes where the game shows the room, and keeps the flags and
the dialogue block that the game has it with. Each of the hub's 26 rooms, deployed alone on top of the whole journey, changed
no file. Three more bugs came up on the way and are fixed: the undo of such a deploy left a room that led to a
black screen; two campaigns' shops in one folder lost those of the first; and the completion journal listed its chapters once
per campaign. (ran)

**N2. A visit to a story can cost the player their levels, and a new start pays again.** Levels, gear, items and gil are one
set for the whole save, and a story may set them: Highgale's first room does. A player who comes to the hub in the middle
of a normal game with Freya at level 40 has her at 22 after a visit. `docs/JOURNEYS.md` says that a hub can stand in a
normal game, and no check says a word about this. *Start over* pays Highgale's 2,500 gil every time, and what was bought
with it stays. A story also starts with the wounds that the last one left.
*Fix:* a set of things for each story, below. A hub can have it now with `own_things = true`, which is off until the test room is
right in the game. (ran; the wounds read)

### A set of things for each story

§4 and §5 said that this takes a large engine patch. By the engine's code it does not: a room's script can read all of it and
set all of it. [`studies/own-things`](../own-things/README.md) is **one test room for the game** that does it, with a menu to
go into a story and home again, and a window that says what arrived wrong. Played without the game, on random saves with
random levels, gear, bags and gil, nothing did, and eight versions broken on purpose were noticed. **What the game does is
still to be seen.** The hub can do it too ([how](../own-things/README.md#what-the-hub-does-with-it)), and nobody should switch
it on before.

| Each story would have its own | Still one for the whole save |
|---|---|
| levels, experience, HP and MP | learned abilities |
| gear | the hidden growth from gear at a level-up |
| items and key items | the order of the bag |
| gil | cards |

One thing gets lost: **support abilities can go off and stay off.** When somebody comes to a lower level, the magic stones no
longer pay for all of them, the engine switches the rest off, and a script cannot switch one on again. That needs a small
patch, one new command. Without it, whoever changes level between home and a story has to switch some on by hand.

It ends N2 where it is switched on. A new start has the levels, gear, bag and gil of a New Game, then the first room gives what it
has. Left:

- Characters and items that the kit adds need places of their own in a list.

### From the first pass

| Finding | Today | Worth doing |
|---|---|---|
| B2, B3 | done: §8, steps 3 and 4 | |
| C6, C7 | mostly done: a story's start is on its card, and tutorial S8 reaches the hub. *New journey…* still asks for the hub's name, id and art first | no |
| C8 | done, but for one thing: which campaigns make up a story is still changed by hand. That is safe, because the build refuses what would break a save | no |
| C9 | done: `modlist.py`, for every deploy of a room, a battle, a campaign or a journey. The commands for the world map, summons and models still only say what to do | no |
| C10 | half done: `docs/JOURNEYS.md` is new, `docs/CAMPAIGN_IMPORT.md` still opens with 85 lines of build status | small |
| B5 | a way round: deploy with *Single mod folder*, then *Package (zip)…* (tutorial S8) | no |
| B4 | open, and needs a patch: a list at New Game of the stories of every installed mod | later |
| *Play from here* (§5) | mostly possible without a patch: New Game can already go to any room, and a room can apply its story's card. It waits for levels, gear, items and gil on the card | after the set of things |
| Slices of the real game | start afresh at every pick, and have no way home unless somebody adds a door or a menu row (`lint-journey` says so). The game's own story flags can be put away in the same lists: tried without the game ([ARCHITECTURE.md](ARCHITECTURE.md#four-ways-to-keep-stories-apart)) | after the set of things |

### Looked at, nothing wrong

- A story moved in the file, or a room taken out of it: the build refuses what would break a save, and *Continue* to a room
  that is gone leads to the story's first room. (ran)
- Two campaigns with the same saved table: `lint-journey` says so. (read)
- A countdown that runs when the player goes home: every way home stops it. (read)

### The order I would take

The third pass puts its own findings before what is left here: [ARCHITECTURE.md](ARCHITECTURE.md#the-order-i-would-take).

1. N1: done.
2. The set of things for each story: play the test room, then build it into the hub.
3. C9 and C8: done.
4. Slices that go on where they were left, and *Play from here*.
5. B4, with the next engine patch.

## The short version

1. **Fields and campaigns are sound. The journey layer is not, yet.** It joins forked regions, sets a story's starting
   state, and draws the hub menu. For a story you made yourself, only the menu works.
2. **Five ordinary uses install something wrong while every check passes** (A1 to A5). The one closest to you: deploying
   your Dali start from the app would drop its story words and its party.
3. **Yes, do more with the hub.** Today it is a generated menu with no way back. Make it a room you design, with a way
   back, finished marks and *Continue*. Nearly all of that runs on stock Memoria.
4. **The change I recommend:** each journey gets one **start card** (name, first room, starting state, ending), kept with
   its campaign. New Game, the hub, a world-map entrance or a moogle in a real town all use the same card.
5. **None of that needs an engine patch.** Two patches are worth having later: *play from this room*, and a journey list
   at New Game, so several story mods can be installed side by side.

## 1. How it fits together today

```
field.toml ──doors──> campaign.toml ──> journeys.toml ──generates──> hub.field.toml <── New Game
one room              rooms that         a hub, its rows,             rewritten at
                      ship together      joined campaigns             every deploy
```

`journeys.toml` does three separate jobs:

| Job | Forked regions | Rooms you made |
|---|---|---|
| Join campaigns into one story | works, proven in the game | fails (B1) |
| Set the starting state | works through `gen-hub`; lost or rewound by the other routes (A1, A2) | the same |
| List stories in a hub | works | works |

Both hubs in the repo are plain lists whose rows set only the story counter. No `journeys.toml` in the repo joins
campaigns, and each original zone is a single campaign.

## 2. What is wrong

### A. It installs something wrong and every check passes

**A1. The app's Deploy drops most of a story's starting state.** A hub row can carry the story counter, flags, words and
party changes. `gen-hub` writes all of them into the hub. `assemble-journey`, `deploy-journey` (the route tutorial 05
teaches) and the Workspace write only the counter and the arrival point, because `manifest_to_hub_spec` copies five keys
(`journey.py:944`). `lint-journey` says OK. Your Dali start works because `story-seed` tells you to run `gen-hub`. Deployed
from the app, the same file loses its party and both its story words. One of them, word 297, is the switch that lets the
morning's required Active Time Event start, and without that event your rounds 3 and 4 softlocked.
*Fix:* one function that reads a row, used by both routes. (ran; the softlock is from your playtest notes)

**A2. A journey's starting state is applied every time its first room loads.** *Set base party / seed…* writes
`[journey.seed]`. In a journey with campaigns, that is built into the first room with no guard (`journey.py:1407`). Walk
back into the room at story counter 900 and it is 100 again, with the seeded flags reset. Your Dali playtest hit this in
chained rooms, and the `once` guard was written for it (`studies/narrative-state/PLAYTEST.md`, rounds 5 to 7).
`[journey.seed]` never got it.
*Fix:* apply the state when the player picks the journey, as you decided in round 7. Use `once` when New Game goes
straight to the room. (ran)

**A3. Two campaigns with a same-named room run the wrong script.** The game finds a room's files by name, and the first
folder wins. Two hand-made campaigns that each have a `ROOM1` pass lint and install with exit code 0. The second
campaign's room then runs the first one's script. `new-campaign` suggests the name `ROOM1` every time. The guided region
fork avoids this with a prefix per region; a plain `import-chain` does not, and 453 of the 818 real rooms would get the
same name as another one.
*Fix:* `lint-journey` compares room names the way it compares ids, and new campaigns suggest prefixed names. (ran)

**A4. A hub cannot hold two journeys of several campaigns each.** Flag and dialogue ranges restart at the same number for
every journey (`journey.py:331` and `:358`). With *Single mod folder* on, the install reports success and 4 of 8 rooms show
the other story's dialogue. With it off the deploy refuses, and its first advice is to remove a folder it does not name.
*Fix:* give each journey its own ranges. (ran)

**A5. One campaign cannot be offered with two different starts.** Ask for "The Story" at counter 100 with Vivi and "New
Game Plus" at 5000 with Freya and Steiner, and only the first is installed, with no warning (`journey.py:1546`).
*Fix:* the same as A2. (ran)

**A6. New Game can be pointed at a room that is not installed.** `ff9mapkit newgame` and *Set New Game* accept any
number, and the function's own comment says an unregistered one is a black screen (`newgame.py:207`).
*Fix:* check `deploystack.registered_field_ids`, which already exists. (read)

**A7. Field id 16000 is accepted**, but the engine treats a warp to it as the game's ending
(`HonoluluFieldMain.cs:240`).
*Fix:* refuse it, as 9000 to 9012 already are (`pack.py:69`). (ran; the engine half read)

### B. It cannot be done

**B1. Two campaigns you made yourself cannot be joined.** I tried all three ways:

- An ordinary door to the other campaign's room passes `lint-journey`, then the build refuses it.
- A `[[seam]]` row as well lets it build, but lint still calls the second campaign unreachable.
- A `[[journey.link]]` row passes with the promise that "the assembler will inject a fresh warp" (`journey.py:830`). No
  code does that. The deploy installs both campaigns and ends normally, with one line saying no link was wired.

*Fix:* small. `lint_campaign` already has a mode that allows the door (`in_journey=True`), but the deploy's build does not
use it (`campaign.py:609`). The connection check should count the rooms' own ids, not only the real rooms they were
forked from (`journey.py:1215`). (ran)

**B2. The hub is one-way and remembers nothing.** There is no way back, no ending, no finished mark, and every pick
starts over. One-way was a deliberate decision (`docs/JOURNEYS.md` §6). It is also what keeps the shared ranges in A4 safe:
two stories played in one save would see each other's flags. So A4 has to be fixed first. (read)

**B3. The hub is not yours to edit.** `hub.field.toml` is rewritten at every deploy (`hub.py:417`). The Southern Ring's hub
already has a hand-made addition with a note to put it back each time. The hub also has no place name, so the menu shows
a blank one. (read)

**B4. Two story mods cannot share a start.** New Game has one owner, and each hub lists only its author's stories. With
two story mods installed, New Game reaches only the one in the higher folder. (read)

**B5. A journey cannot be zipped without installing it.** The links between its campaigns exist only as edits to the
installed files (`deploy.py:437`). (read)

### C. It is hard to understand

**C1. The Map shows your own rooms as unreachable.** Highgale has 14 rooms and 26 connections. The Map draws none of them
and marks 13 rooms red. Lint adds 28 warnings: 26 come from the same mistake, and the other two are harmless. The Map
reads `[[edge]]` rows in `campaign.toml`, not the doors in the rooms. The kit already has the cure, `sync_gateway_edges`
(`campaign.py:1767`). On a copy it drew all 26 connections, left no room red and cleared the 26 warnings. Only *Add
existing field* calls it. (ran, seen)

![Highgale's Map today, and after the kit reads the rooms' doors](map-before-after.png)

**C2. The defaults collide.** Two campaigns made with the default settings both get field id 4000, the folder
`FF9CustomMap` and a `ROOM1`. (ran)

**C3. "OK" means less than it says.** `lint-campaign` passes a campaign with a door that cannot build, because it does not
check the rooms. `lint-journey` passes the bundled World Hub, whose two destinations are not in the project, without
saying so. (ran)

**C4. The New Game line is wrong after a journey deploy.** With New Game on a hub, the Build tab says "stock opening",
because it reads only `FF9CustomMap` (`workspace/builddoc.py:366`). (seen)

**C5. The words assume forks.** For two campaigns made by hand, the journey page says "Fork the arcs (2/2 forked)". A room
you made says "source: real field 0". A hub says "Your field is ready". (seen)

**C6. One idea has several shapes.** `entry` is a number, or a campaign and a room, or a campaign's `entry_field`. The
starting state has two layers that work for different kinds of row. A connection is a gateway, edge, seam, link or exit
depending on the file. An *arc* is a whole journey in `docs/JOURNEYS.md` and one campaign in the app's *Fork the arcs*.
(read)

**C7. The hub comes too early, then disappears.** *New Journey…* asks for the hub's name, id and art before anything about
the story, and offers "World Hub" as a *type of journey*. The app's journey tutorial has you name a hub and then choose
"straight into the opening (no menu)". The core track, S1 to S7, never reaches a hub. (seen, read)

**C8. Most choices cannot be changed later.** There is no form for the hub's settings, or for a journey's name, first room,
order or campaigns. A room cannot be removed, renamed, reordered or made the first room. (seen)

**C9. Installing needs hand edits.** A journey of N campaigns needs N+1 folder names typed into two lists in `Memoria.ini`.
The kit already does this safely, with a backup, but only for co-op (`coop.py:584`). (read)

**C10. The reference pages open with build history.** `docs/CAMPAIGN_IMPORT.md` has 85 lines of implementation status
before it says what a campaign import is for. `docs/JOURNEYS.md` mixes the file format with the job list, decisions and
status from when the assembler was built. (read)

### What works and should stay

- Rooms joined by doors, shipped as a campaign.
- New Game through field 70: stock engine, and the opening movie still plays.
- Deploys that take a snapshot and can be undone.
- The guided region fork, with its own ids, folder, prefix and flags per region.
- Derived starts from `story-seed`. Nothing else here starts you in the middle of FF9.

## 3. Recommendation: one start card per journey

### The words

| Word | Meaning | What changes |
|---|---|---|
| Field | one room | nothing |
| Campaign | rooms that ship together | no longer "forked together" |
| Journey | a story the player can start: name, first room, starting state, ending | no longer "chains campaigns" |
| Hub | a room that offers journeys | no longer a generated file, or also called *World Hub* |

### Where each fact lives

| Fact | Today | Proposed |
|---|---|---|
| Which rooms connect | the doors, and again as `[[edge]]` rows | the doors |
| Which campaigns connect | patched into the installed files | the doors, at build time |
| Where a story starts | `campaign.toml`, `journeys.toml` and New Game's target | the card |
| Its starting state | the room, `[journey.seed]` and the hub row | the card |
| Which stories are offered | `journeys.toml` | the hub room |
| How the hub looks | `[hub]` keys | the hub room |

### What it looks like

```toml
# campaign.toml: the story says how it starts
[[journey]]
id    = "highgale"
name  = "Highgale Heights"
blurb = "One line the hub shows before you go."
start = "HG_LIFT"               # a room of this campaign, by name
party = ["Freya", "Steiner"]    # a forked start adds its story beat, flags and words here
ends  = "hub"                   # where the last scene sends the player
```

```toml
# the hub's own field.toml: this room offers journeys
[journey_menu]
npc      = "Keeper"             # or a prop, a zone, a save moogle, or Press SELECT
journeys = ["highgale", "black-lantern"]
```

- The way in applies the state: the hub's row, the moogle, the world-map entrance. When New Game goes straight to a
  story, its first room applies it, once.
- `party` is the whole party, not a list of changes, so a second story does not inherit the first one's.
- A journey through several campaigns lists them on its card, and ordinary doors join them.
- `story-seed` and `reference-arcs` write cards. Old `journeys.toml` files keep loading, and a command converts them.

This removes the cause of A1, A2, A5 and B3 and most of C, instead of patching each one.

## 4. More from the hub

The hub is our own invention, but FF9 comes close to it. In Lindblum (field 552) and on the Prima Vista (206), *Press
SELECT* opens a list of scenes and sends the player to the one they pick. The moogle and the world map are the other two
devices every player knows. The hub should be built from those three.

**With blocks the kit already has:**

- **Make it a place.** A name (needs the engine bundle), music and a save point.
- **Locked rows, finished marks and a save row.** I wrote a hub as an ordinary room with all three. It passes the kit's
  lint, apart from the backdrop camera, which comes from your install.
- **Journeys as things in the room**, not rows in a list: a door, a boat, a painting. The Southern Ring's Lantern Hall
  already works this way. It also gets past the eight rows that fit one menu.

**With new kit work, on the stock engine:**

- **A way back.** In rooms you made, *Press SELECT* already takes rows that warp, and its menu is proven in the game. A
  *Journeys* row in the save moogle's menu would put the hub at every save point you place. A forked room ignores both
  blocks (`_VERBATIM_IGNORED_BLOCKS` in `build.py`), so there the way back is an added moogle with a choice, or a door.
- **An ending.** The last scene marks the journey finished and returns to the hub.
- **Continue or start over.** Once each journey has its own flag range, *Start over* clears that range and applies the
  card. *Continue* warps to the last room visited without applying it. The parts exist: a room can record its own id on
  entry (`outpost`), and the warp to a recorded id is proven in the game.

**Limits to design around:**

- Party levels, items and gil are one shared set per save unless the engine is patched. Starting items and equipment are
  read once, at New Game, so a hub's journeys share those too. *Perhaps wrong about the patch: see
  [A set of things for each story](#a-set-of-things-for-each-story).*
- Forked slices use the real game's flags, so they should keep starting fresh.
- A door in the real game shares the player's own save. A card that sets the story counter or the party there would change
  their playthrough. Lint should refuse a story beat on such a door, and the ending should give the party back.
- The free range holds 5,952 flags per save. At the default 64 per room that is 93 rooms across every journey. Highgale
  uses 8 per room.

## 5. Hooks into the game

### Without an engine patch

| Way in or out | What the player sees | State |
|---|---|---|
| New Game | the opening movie, then a hub or a story | works, proven |
| A moogle or door in a real town | leave for your story in the middle of a normal playthrough | supported today through *In-place on the real field*. One mod per room, and only for stories that leave the real one alone (§4) |
| A place on the world map | walk onto it, with a nameplate and an "Enter" prompt | works today with `world-entrance --field-direct`; needs the engine bundle |
| Press SELECT | FF9's own scene picker | works today in rooms you made (`[ate]`); best use is the way back |
| Save moogle | Save / Tent / Mognet / **Journeys** | new kit work, for rooms you made |
| The real ending | credits, "The End", title screen | a warp to 16000; read, not tried |
| Title screen art | your background, logo and button art | works with files alone; the menu items cannot change |
| A story list on the title, from a mod's own code | every installed story, before New Game | read, not tried. Memoria loads each mod's script DLL at the title (`TitleUI.cs:1550`). It could clash with a voice mod |

### With an engine patch

| Patch | What it gives | Size |
|---|---|---|
| A `-memoria-field <id>` launch option | *Play from here* in the app | small; `-memoria-battle` exists |
| Read new rooms without a relaunch | the first deploy of a room shows at once | small; the loader has an unused switch for it |
| Journeys in the `~` menu | start any card, state included, without walking to a hub | small, once cards ship as a file |
| A journey list at New Game | the cards of every installed mod in one list; solves B4 | medium |
| A party and inventory per journey | each story starts and resumes on its own | large. *Perhaps not needed: [a script may do it](#a-set-of-things-for-each-story)* |

The hub itself should never need a patch. Original stories run on stock Memoria today, and that is worth keeping.

## 6. Alternatives

| Option | For | Against | Verdict |
|---|---|---|---|
| **1. Fix today's model** (A and the small Cs) | smallest; no file changes | one file still does three jobs; the hub stays generated and one-way | do it first, then go on |
| **2. Start cards, hub as a room** (§3) | each fact has one home; any door can start any journey | a converter and new pages in the app | **recommended** |
| **3. No journey layer:** one campaign, one mod, one New Game | easiest to explain; Highgale does this today | one story at a time; no "start anywhere in FF9" | keep as the default for a single story |
| **4. The world map is the hub** | the most like FF9 | needs the bundle, and map work for every story | one of the doors in option 2 |
| **5. A story list in the engine** | best for players with several mods | needs the bundle; authors still need cards | later, on top of option 2 |

## 7. Creating and editing

| Task | Today | Proposed |
|---|---|---|
| Start a story | *New Campaign…*, then *New Journey…*, which begins with the hub | *New Journey…* asks for a name, then makes the folder, free ids, a room-name prefix and the first room |
| Say where it starts | type it, or *Fill entry from forks* | pick a room and an arrival point from lists |
| Set the starting state | a dialog for party and story beat; flags and words by hand | all of it on the journey's page |
| Put it in a hub | type a short name, a label and a field id | tick it in the hub's list |
| Change the hub | edit `[hub]` keys | open it like any room |
| Join two campaigns | forks only | draw a door to a room in the other campaign |
| See how it connects | a page of text; the Map goes blank | the Map, with campaigns as groups |
| Rename, remove, reorder | edit the files | right-click |
| Play it | deploy, edit `Memoria.ini`, relaunch, New Game | deploy, with *Turn the folders on for me*; later *Play from here* |

One tutorial closes the gap: S8, *Give your stories a hub*, after S7.

## 8. Order of work

Each step ships alone and gets one check in the game.

1. **Make today's tools tell the truth:** A1 to A3, A5 to A7 and C1 to C5. All small. The probe should turn to GONE. *Done.*
2. **Let journeys live together:** a range per journey (A4), and doors between campaigns (B1). *Done.*
3. **Start cards and the hub room**, with the converter. *Built, not played:* `5a28347d`, `4c0dd7f6`, `0570ef6d`,
   `0d751d74`, `7b4d3872`, `fd8bcd59`.
4. **The way back, finished marks and Continue.** *Built, not played:* `5a28347d`, `0570ef6d`, `36d43630`. The row at a save
   point is in it.
5. **The app pages, tutorial S8 and the two reference pages.** *Built:* `77df4b85`, `745192d6`, `408f7b80`, `fd535fd3`, and
   the pages themselves.
6. **More doors:** *Play from here* first, then the list at New Game. *Open; the order is now
   [this one](#the-order-i-would-take).*

## 9. Your call

1. **Is the hub a home or a menu?** As a home, one save holds every story, and you return with your party and progress.
   As a menu, every pick is a fresh start. I recommend a home for original stories and a fresh start for forked slices,
   chosen on the card.
   **Decided: a home.** Stories of your own go on where the player left them. Slices with `--verbatim` rooms start fresh.
   `resume` on the card changes either.
2. **May cards replace `journeys.toml`?** Everything in §4 is possible without them, but each door would then need its own
   copy of the starting state.
   **Settled in between.** The card holds all of the start. The `journeys.toml` stays, as the list of stories: it says each
   one's number in a save, which campaigns make up one story and which room is the hub.

What came out differently from the proposal:

| Proposed | Built | Why |
|---|---|---|
| `[[journey]]` in a campaign, with `id` and `start` | one `[journey]` table; the story starts in the campaign's `entry_field` | a campaign has one entry already, and two places to say it would disagree |
| `ends = "hub"` on the card | `"hub"` and `"end"` where a field id goes: a door, a menu row, a scene | a story can have several ways back, and only its rooms know where they are |
| a *Journeys* row in the save moogle's menu | a *Go home* row | the choice of a story stays in one place, the hub |
| *Continue* warps to the last room | the same, and it also gives back the party, the story point and the outpost, and gives the hub its own again | otherwise one story would run on with the party of another |

**Levels, items and gil** are one set for all stories (§4). §5 calls that a large engine patch. Reading the engine again,
that is too strong: a field script can read and set a character's level, experience and equipment, and count, give and take
items and gil (`DoEventCode.cs`). So a set for each story may be possible on the stock engine. There is a test room for it
since: [A set of things for each story](#a-set-of-things-for-each-story).

## 10. Not checked

- Nothing was played. A3 and A4 show which file the game would pick, not how it looks on screen.
- The ending warp and the title-screen list are designs from reading the source. *Continue* is built and tested, not played.
- The hub in co-op: read in the co-op notes only.
- The Workspace was opened on Linux, so I judged its content, not its layout.
