# Journeys and the hub

> **In the Workspace:** **Journey ▸ New Journey…** makes a hub, and
> [tutorial S8](tutorials/s8-give-your-stories-a-hub.md) walks it through. **On the command line** it is
> `ff9mapkit new-hub`, in [tutorial 05](tutorials/05-journey.md). This page is the reference: what goes into which file,
> and what the kit does with it.

A **journey** is a story the player can start. A **hub** is the room they pick one in and come back to. One save holds
every story of the hub. The player can leave one half way, play another, and go on with the first where they left it.

| Word | What it is | Where it is written |
|---|---|---|
| **Field** | one room | its `field.toml` |
| **Campaign** | rooms that are built and installed together | `campaign.toml` |
| **Journey** | a story the player can start | a card in its `campaign.toml`, and a row in `journeys.toml` |
| **Hub** | the room that offers the journeys, or [several](#a-hub-of-several-rooms) | a room of yours, or a campaign, which `journeys.toml` names |

> **Not played yet:** the hub's memory of each story, its *Continue* and the ways back are built and checked without the
> game so far. The rows with an [`entry`](#rows-with-an-entry) and the links between forked campaigns are proven in the
> game.

## The files

```text
my-stories/
  journeys.toml             the stories, and which room is the hub
  Rest/rest.field.toml      the hub: a room like any other, with a menu in it
  highgale/campaign.toml    a story: its rooms, and how it starts
  village/campaign.toml     another one
```

```toml
# journeys.toml
[hub]
room = "Rest/rest.field.toml"

[[journey]]
campaigns = ["highgale"]
save      = 1                          # its number in a player's save, which the kit writes

[[journey]]
campaigns = ["village"]
save      = 2
```

```toml
# highgale/campaign.toml
[campaign]
name        = "Highgale Heights"
entry_field = "HG_LIFT"                # the room the story starts in

[journey]                              # the card: how the story starts
blurb = "Two knights and a very old lift."
party = ["freya", "steiner"]
```

```toml
# Rest/rest.field.toml
[[npc]]
name = "Stiltzkin"

[journey_menu]                         # the menu: a row for every [[journey]]
npc = "Stiltzkin"
```

The snippets show only what belongs to the hub. Keep the folders close: a campaign, and the hub's room, look for the
`journeys.toml` one or two folders above their own, and no further.

## How a story starts: the card

The `[journey]` table of a `campaign.toml` says how the story that starts in that campaign begins. In the Workspace it is
**How the story starts…**, on the campaign and on its row under the hub. Every key is optional. Without the table the story
starts with Zidane alone, at the beginning of the game's story. If its first room has a `[party]` or a `[startup]` of its own,
those count, and the check says what to write here instead.

| Key | What it does | Default |
|---|---|---|
| `name` | the story's row in the hub's menu | the campaign's name |
| `blurb` | a text the player reads before the story begins, with *Begin* and *Not now* | none: the pick begins it |
| `party` | the **whole** party, up to four, by name or id | Zidane alone |
| `scenario` | the story point: a number, or the name of a place such as `"Dali"` | `0` |
| `flags` | story flags that are set (`1`) or clear (`0`): `[{ flag = "lift_down", value = 1 }]`. A `[[flag]]` name of the first room, the campaign or the `journeys.toml`, or a number. | none |
| `words` | 16-bit story values: `[{ byte = 1200, value = 5 }]` | none |
| `resume` | `true`: the hub remembers where the player left the story. `false`: every pick starts it from the beginning. | `true`, or `false` when the story has a `--verbatim` fork ([why](#what-a-save-holds)) |
| `start_over` | `false` takes *Start over* out of the menu | `true` |
| `start_flag` | without a hub: the number of the story flag that remembers that the story has started. The kit writes one into a new card. | one that all cards without it share |

- **It starts in the campaign's `entry_field`**, by its `entry_entrance`. When a journey has several campaigns, the card of
  the first one counts.
- **`party` is everybody.** Whoever is not on it is not in the party, so a story never starts with the party of another.
- **Who one walks as is another matter.** A room shows Zidane unless its `[player]` table has a `model`. `lint-journey` names
  the rooms of a story without him that say none.
- **The card works without a hub.** A campaign that no `journeys.toml` lists applies it in its first room, once per save.
  So the same campaign can be a New Game of its own. Leave its `start_flag` as it is once somebody has a save: with another
  number, the first room starts the story again. Of two campaigns whose cards say none, only the first one that the player
  gets to starts its story.
- **Leave `[startup]` and `[party]` out of the first room.** They belong to the room and run at every visit, after the
  card. `lint-journey` names what they replace.
- **Items, gear, gil, levels and known abilities go into the first room**, in an [`[[on_entry]]`](FORMAT.md) with
  `items`, `equip`, `gil`, `levels` and `learn`. It gives them once, and once more after *Start over*. With
  `top_up = true` the bag and the purse are filled up to those amounts, so what a New Game or another story left there
  counts. What must happen only once in a save, *Start over* or not, takes a [flag that the `journeys.toml`
  names](#story-flags-for-all-campaigns-flag).

## Which stories the hub offers: `journeys.toml`

One `[[journey]]` row per story. In the Workspace, **Add journey…** writes one.

| Key | What it does |
|---|---|
| `campaigns` | the story's campaigns, in the order they are played: folders with a `campaign.toml` in them. The story starts in the first one. |
| `save` | its number in a player's save. The kit writes it, and no other story may ever have it ([more](#the-numbers-that-saves-go-by)). |
| `id` | its short name in a menu's `journeys` list: letters, digits and `_`. Default: the name of the first folder. It has to stay once there are saves: before you rename that folder, write the old name here. |
| `[[journey.link]]` | sends a forked room's exit to a room of another campaign ([below](#how-one-campaign-leads-to-the-next)) |
| `exits` | ids of the game's own fields that the story's forked rooms lead out to on purpose, so the check stays quiet about them |
| `removed` | takes the story out of the hub. Its row stays ([why](#rename-move-or-remove-a-story)). |
| `[journey.seed]` | `inventory` and `equipment` for New Game ([one set for the whole mod](#new-games-own-files)) |
| `[[journey.tuning.<block>]]` | character and ability balance, as a `field.toml` writes it (also one set for the whole mod) |

- **The rows can stand in any order.** To change the menu, or to take a story out, see
  [Rename, move or remove a story](#rename-move-or-remove-a-story).
- **A campaign belongs to one story.** Two rows that name the same one are refused.
- **A hub holds about 23 stories with 170 rooms in all.** The story flags are the limit: every story and every room needs
  some, and one save has 5,952 for all of them. The kit says when they run out. A hub from an older kit
  [holds much less](#files-that-dont-say-their-numbers).
- A row can also start in a room that is installed already. That is the older form, [with an `entry`](#rows-with-an-entry).
  Both kinds can stand in one file.

### The numbers that saves go by

A save doesn't know your rooms and stories by name. It knows them by numbers, and each number stands in the row that it
belongs to:

| Number | Where it stands | What a save has under it |
|---|---|---|
| `save` | the story's row in `journeys.toml` | where the player left the story, and whether it is finished |
| `id` | the room's row in `campaign.toml`, and the room's own file | the room the player is in |
| `flags` | the room's row in `campaign.toml` | what was done in the room: scenes seen, chests opened |
| `flag` | the scene, event, chest or choice itself, in the room's own file | that it has happened |

The kit writes them, and gives out only numbers that nothing else in the hub has. **So you can add, move and remove rooms
and stories, and older saves go on.** Once somebody has a save:

- **Don't change such a number**, nor the `id` of a story. By the `id` the hub tells its own stories from those of another
  hub that a save has been in.
- **Don't delete a row.** [Take it out](#rename-move-or-remove-a-story) instead. Then its numbers stay taken, and nothing
  new gets them.
- **Give a row that you copy by hand numbers of its own.** The check says when two rows have the same, and names free ones.
- **A scene, event or choice that you typed by hand without a `flag`** goes by its place in the room's file. Before you
  move or delete one, run `ff9mapkit write-numbers journeys.toml --apply`, which writes the missing numbers. What you add in
  the Workspace has its own.

**Two stories that were made apart** can have some of the same story flags. The check says so when they meet in one hub.
Then give others to the campaign that nobody has a save of yet:

```bash
ff9mapkit write-numbers village/campaign.toml --new-flags           # shows what it would do
ff9mapkit write-numbers village/campaign.toml --new-flags --apply
```

**When a number has changed all the same**, the next deploy stops and names the rooms, and so does `ff9mapkit pack`, which
compares with your last zip. You can bring the old numbers back, or go on:

- `ff9mapkit write-numbers journeys.toml --from game --apply` writes the numbers of the mod in the game into your files.
  Instead of `game` it takes a zip made by the kit, or a mod folder.
- `--reflow-flags` goes on with the new numbers. Saves from before don't fit any more. In the Workspace, a deploy asks.

#### Files that don't say their numbers

Files made with kit 1.0.0b24 or before have no `flags` and no `save` in their rows. They go on working, and the kit counts:
the first story in the file is number 1, and each campaign's rooms get their story flags in the order of their rows. So
there **the places count**. A new story or room goes to the end, no row may move, and a hub is full after five stories of
ten rooms.

Write the numbers down once, and that is over:

```bash
ff9mapkit write-numbers journeys.toml                # shows what it would do
ff9mapkit write-numbers journeys.toml --apply        # changes journeys.toml and its campaigns
```

In the Workspace, right-click the hub ▸ **Write the save numbers down…**. No number changes: saves go on, and the game gets
the same rooms as before. From then on everybody who works on the files needs a kit that knows these numbers. The published
1.0.0b24 doesn't: it would give the rooms of a campaign other story flags, without a word.

### The `[hub]` table

It says which room is the hub. The rest is about how the hub looks, and is in that room's file.

| Key | What it does |
|---|---|
| `room` | the hub's `field.toml` |
| `campaign` | in place of `room`: the folder of a campaign, for [a hub of several rooms](#a-hub-of-several-rooms) |
| `order` | the `id`s of the stories in the order of the menu. One that it doesn't name comes after them. Default: the order of the rows |
| `savepoints` | `false` takes the *Go home* row out of every save point of the stories |
| `words` | the kit's own words, where you want others: `words = { begin = "Let's go!", stay = "Not today." }` |

The words you can change, and what they are when you don't:

| Word | Default |
|---|---|
| `prompt`, `stay` | "Kupo! Which journey will you take?", "Stay here, kupo..." (a `[journey_menu]` can have its own) |
| `begin`, `not_now` | "Begin", "Not now" |
| `continue`, `start_over` | "Continue", "Start over" |
| `again`, `yes`, `no` | "Begin it again from the start?" with what is lost and what stays, "Yes, start over", "No" |
| `own_game`, `begin_anyway` | what [a copy of the real game](#what-a-save-holds) asks in a save with a normal game in it: "This story is a part of the original game. If you play it in this save, your progress in the original game is lost.", "Begin anyway" |
| `finished` | " (finished)", behind the name of a story that has ended |
| `original_game` | "The original game", [its row in the menu](#the-original-game) |
| `original`, `original_again` | what that row asks: "This starts the original game. Nothing there leads back here.", and in a save with a normal game in it, "This starts the original game anew. Your progress in it is lost, and nothing there leads back here." |
| `home` | "Go home", the row at a save point |
| `leave`, `leave_fresh`, `leave_yes`, `leave_no` | "Go home now? You can come back to this place.", the same for a story that starts anew next time, "Go home", "Stay here" |

### Rename, move or remove a story

In the Workspace, right-click the story. Its page has the same as buttons.

| | Key | What it writes |
|---|---|---|
| **Rename…** | F2 | the `name` on its card, which is its row in the menu. The `id` stays. |
| **Move up**, **Move down** | Alt+Up, Alt+Down | `order` under `[hub]` |
| **Remove journey** | Del | `removed` in its row. The hub's page and its right-click menu then have **Put back …**. |

**The row of a removed story stays in the file.** It holds the numbers of the story and its rooms, so that no other story
gets them. By hand, write the same keys:

```toml
[hub]
room  = "Rest/rest.field.toml"
order = ["village", "highgale"]        # the menu shows the Village first

[[journey]]
campaigns = ["highgale"]
save      = 1

[[journey]]
campaigns = ["lighthouse"]
save      = 2
removed   = true                       # not in the menu

[[journey]]
campaigns = ["village"]
save      = 3
```

- **In the game**, a deploy of [the hub's room alone](#a-change-to-one-room) is enough for all three. The next deploy of the
  whole journey then leaves the rooms of a removed story out. When that story has a mod folder of its own, the folder stays
  in the game, and the deploy tells you to untick it.
- **A save made inside a removed story can't be loaded** once its rooms are out of the game. Any other save still has the
  player's place in it, so *Continue* works again when you put the story back.
- **With `removed = true` its campaigns have to stay on your disk**, because their files say which story flags are taken.
  The Workspace writes these into the row instead, one set for each campaign, and then you can delete the folders:
  `removed = [{rooms = 14, flags_per_field = 16, flags = [[10400, 10623]]}]`.

## The hub's room

The hub is a room like any other. Paint it, furnish it, put people, music and doors in it ([FORMAT.md](FORMAT.md)). What
makes it the hub is the `room` line in `journeys.toml`, and what makes it useful is a
[`[journey_menu]`](FORMAT.md#journey_menu-optional-repeatable--the-menu-of-a-hub): somebody to talk to, or a spot to walk
onto, that opens the menu. That section says what each pick does.

- **A new hub borrows one of the game's pictures**, with the player and a narrator on it. Its camera and its floor come out
  of your own game: a deploy gets them, and `ff9mapkit fetch-assets Rest/rest.field.toml` does it without one. Don't commit
  `camera.bgx` and `walkmesh.bgi`.
- **A new hub does not know the floor of its picture.** Where the player or the narrator would stand off it,
  `deploy-journey` moves them onto it. A place that you give them stays.
- **A hub that is one room is in no campaign.** It is installed by itself.
- **A door is not a start.** When a `[[gateway]]` leads from the hub into a room of a story, nothing is set up and the
  player's place is not kept. Let the menu begin it. A `[[journey_menu]]` with a `journeys` list of one story can stand at
  each door or painting.
- **Other rooms can have the menu too**, as long as they are in no story: a moogle in a town, for example. The player still
  comes home to the hub.

Once the hub is in the game, a change to its room needs only that room, like a change to any room of a story
([below](#a-change-to-one-room)).

### A hub of several rooms

A town with an inn and a shop, a ship with its cabins: make the hub a campaign, and name its folder.

```toml
[hub]
campaign = "town"                      # in place of `room`
```

- **The stories lead back to its first room**, the `entry_field` of its `campaign.toml`. `--newgame hub` starts New Game
  there.
- **In every room of it the player is home.** Whoever gets into the inn by some other way has left their story just the same:
  the place in it is kept, and the hub's own party and story point are back.
- **Any of its rooms can have the menu**, also several, each with stories of its own.
- **Between its rooms, use ordinary doors** with the field id. `to = "hub"` is for the rooms of the stories.
- **It is no story.** It has no row, no `[journey]` card and no number in a save. Its rooms have story flags, like those of any
  campaign, and what happened in them stays when a story starts over.
- **`deploy-journey` installs it with the stories.** Its mod folder comes first in the game's list and has the New Game entry,
  which stays there when you deploy the campaign alone.

**From one room to several:** in the Workspace, press **Give the hub more rooms…** on the hub's page. Then open the hub's rooms
and use **Add field…**, as in any campaign. On the command line:

```bash
ff9mapkit convert-journey journeys.toml --more-rooms --apply  # writes Rest/campaign.toml beside the room, and moves nothing
```

```bash
ff9mapkit add-field Rest/campaign.toml --name INN             # a new room in it
```

The room keeps its file, its id and its mod folder, and what happens once in it keeps its story flags. So saves go on. A room
that you have made already goes in with `add-field Rest/campaign.toml --existing <its field.toml>`.

### What waits for a story to be finished

`"<story>.finished"` is a story flag that the hub sets when the player has seen the end of that story. Use it wherever a
flag can be a condition: `requires_flag`, `requires_flag_clear`, a door's `later`, a character's `available_when`.

```toml
[[choice]]                             # the second story opens after the first
npc = "Stiltzkin"
prompt = "Kupo! Which journey will you take?"
options = [
  { journey = "highgale" },
  { journey = "village", requires_flag = "highgale.finished" },
  { text = "Stay here, kupo..." },
]

[[npc]]                                # somebody who comes to the hub then
name = "Freya"
preset = "freya"
pos = [300, -500]
requires_flag = "highgale.finished"
```

- **`highgale` is the story's `id`**: the name of its campaign's folder, unless its row says another.
- **It works in the hub, in every room of every story, and in a room that offers the journeys.** It stays set when the
  player starts the story over.
- **Only the hub sets it**, when the player comes home by an exit that says [`"end"`](#the-way-home). A `set_flag` on it is
  refused.
- A `[journey_menu]` can wait as a whole: `requires_flag` on it hides the menu until then. So a second person, with a menu of
  their own, can offer the stories that open later.

### The original game

A New Game leads to the hub, so without a row for it nobody can play the original game while the mod is on.
`original_game = true` in a `[journey_menu]` adds that row before the last one. In a `[[choice]]` it is a row of its own:
`{ original_game = true }`, with a `text` if you want another.

The pick asks first, because nothing in the original game leads back to the hub. Then it starts the game as a New Game does
once its opening film is over: in the cargo room of the Prima Vista, with Zidane alone and the game's story flags clear. The
stories keep their places in the save. Levels, items and gil stay as they are too, for a save has one set of those. So offer
it as something to do first, or in a save of its own.

It has not been played from a hub yet. The kit's story trace has shown that a New Game goes on properly from a warp into that
room.

## The way home

A story needs a way back, or the player can only leave it by loading another save. `lint-journey` warns about a story that
has none.

| Way | How |
|---|---|
| A save point | nothing to do: every `[[savepoint]]` of a story has a *Go home* row. `home = false` leaves it out. |
| A door | `[[gateway]] to = "hub"` |
| A row of a menu | `warp = "hub"` |
| The last scene | `[cutscene] then_warp = "end"`: the player goes home, and the story is finished. A door or a row can say `"end"` too. |

They only work for a player who came from the hub, so the same rooms can also be a New Game of their own.
[The way home](FORMAT.md#the-way-home-to--hub-to--end) in the format page has the rules. A room of a `--verbatim` fork
can't have a save point of yours, but it takes a door or a menu row.

## What a save holds

| Each story has its own | One for the whole save |
|---|---|
| the room the player left, and the way they came into it | levels and learned abilities |
| the party | equipment and items |
| the story point | gil |
| its story flags and saved tables | who has ever joined, for *Switch party members* |

- **The hub has a party and a story point of its own too.** The player gets them back on coming home. So a hub can also
  stand in the middle of a normal game. Stories made of your own rooms never touch that game's story flags.
- ***Start over* puts the left column back to the beginning.** The right one stays, but for what the first room sets
  anew: `levels` and `equip` in its `[[on_entry]]` put the party back to those. An opened chest is closed again, so what
  was in it can be had twice.
- **Forked slices of the real game start from the beginning at every pick** (`resume = false`). A `--verbatim` room runs on
  the game's own story flags, and those are one set for all. Such a start clears them, as a New Game has them. A player who
  comes to the hub out of a normal game would lose their progress in it. So in such a save the hub asks first, and
  `lint-journey` names these stories.
- *Continue* brings the player to the room they left by the entrance they had come in by, not to the spot they stood on.
- The places take the top of the numbers that campaigns have for story flags. A file whose campaigns need every last one
  ([5,952](GLOBAL_RESOURCES.md)) can't have such stories: give it rows with an `entry`.

## Several campaigns in one story

`campaigns = ["village", "cave"]` plays two campaigns as one story. Each stays a mod of its own, with its own folder.

### How one campaign leads to the next

- **From a room you made: an ordinary door.** Give the room a `[[gateway]]` whose `to` is the field id of a room in the
  other campaign, as inside one campaign. `lint-journey` checks that the room exists.
- **From a forked room: the game's own exits.** The deploy finds every warp to a field that another campaign of the
  journey has forked, and points it at the fork. An exit to the world map leads to the next campaign in the list, when no
  forked warp joins the two. You write nothing for either.
- **`[[journey.link]]` sends a forked room's exit somewhere else.** `from.field` (alias `seam`) names the room with the
  exit, and the deploy rewrites that exit to `to`'s field. It cannot add an exit: on a room without one it does nothing,
  and `lint-journey` says so.

```toml
[[journey]]
campaigns = ["evil_forest", "ice_cavern"]

[[journey.link]]
from = { campaign = "evil_forest", field = "EVF_EXIT" }
to   = { campaign = "ice_cavern",  field = "IC_ENT", entrance = 0 }
```

`lint-journey` warns when nothing leads to one of the campaigns, and `--graph` lists what joins them.

### Story flags for all campaigns (`[[flag]]`)

A `[[flag]]` in `journeys.toml` is a named story flag that every room of every campaign can use, as in
`requires_flag = "met_quina"`. There are three places for such a name, and they differ only in who knows it:

| Declared in | Known to | In the Workspace |
|---|---|---|
| `field.toml` | one room | the room's **Flags** |
| `campaign.toml` | every room of the campaign | right-click the campaign ▸ **Shared flags…** |
| `journeys.toml` | every room of every campaign | right-click the hub ▸ **Shared flags…** |

```toml
[[flag]]
name  = "met_quina"
index = 12000
```

Its number lies in [8712, 14664), and it is one that no room has, nor the hub's memory. `lint-journey` says when it isn't, and
names a free one. It also says when something waits for such a flag and nothing sets it. You need none to know whether a story
is over: that is [`"<story>.finished"`](#what-waits-for-a-story-to-be-finished). Most stories need the middle one only. A flag of
the `journeys.toml` belongs to no story, so *Start over* leaves it alone.

## Check, deploy, New Game

```bash
ff9mapkit lint-journey journeys.toml                          # check everything
ff9mapkit lint-journey journeys.toml --graph                  # ... and show each story
ff9mapkit deploy-journey journeys.toml                        # dry run: the steps
ff9mapkit deploy-journey journeys.toml --apply --newgame hub  # install; New Game: the hub
```

- **One undo for all of it.** `--apply` installs every campaign, joins them, then installs the hub. It writes one revert
  script, which the Workspace runs with **Revert journey**. If a step fails, the deploy stops there and the script takes
  back what was done.
- **Everything is built before anything is installed.** A fault in one room, or in the hub's camera, stops the deploy while
  the game is still as it was.
- **What would never come, or end in the dark, is said.** `lint-journey` names a story that no menu offers, a row or a person
  behind a flag that nothing sets, a door of the hub to a room that the deploy doesn't install, and the rooms in which the
  player walks as Zidane though he is not in the party.
- **A battle that you made comes along** when the campaign whose room starts it [lists it](CAMPAIGN_IMPORT.md#34-battles-of-its-own). The check
  names every battle that a room starts and that neither the original game nor a campaign of the journey has. It also says
  when two campaigns gave the same number to a battle.
- **`--newgame hub`** starts New Game in the hub. **`--newgame entry`** goes straight into the story, for a file with one
  journey. Without it New Game stays as it is, and **~ → Warp to field** gets you to the hub. Only one mod can have New
  Game. The opening movie plays in either case.
- **Each campaign keeps its own mod folder**, and the hub has one. The deploy puts them at the top of the game's mod list,
  the hub first, and the mods that you have in the list stay in it below them. Then relaunch once. The undo takes that back
  too. With `--no-mod-list` the deploy leaves the list alone and ends with the two lines for `Memoria.ini`: `FolderNames`,
  and the same list for `Priorities`, because the launcher makes the first out of the second.
- **The same room may be in another mod folder too**, from the time when you deployed it by itself. The game uses the
  folder that stands higher in the list, so the journey's belongs above the other one. Don't take that one out for this:
  it may hold rooms and battles that are nowhere else, and the deploy says how many. Another room with the same id or
  name stops the deploy: `ff9mapkit reid` gives your campaign other ids. A room that has another name since then is still
  the same room, as long as its campaign [says what it was called](CAMPAIGN_IMPORT.md#33-rename-move-or-remove-a-room).
- **Two campaigns with the same `mod_folder` are refused**, because a deploy replaces a campaign's whole folder. Give each
  its own in its `campaign.toml`, or put everything into one folder: `--single-folder`, in the Workspace **Single mod
  folder**. The price is that a campaign can't be deployed without the others then. A single room still can.
- **After you deploy one campaign by itself**, run `ff9mapkit deploy-journey journeys.toml --apply-links` when forked
  rooms join it to another one. Its deploy replaces the whole folder, and with it the rewritten exits. Ordinary doors need
  nothing.
- **A deploy that would give rooms or stories other numbers stops**, because saves hold them. It looks at the mod in the
  game, and at the last build. [What to do then](#the-numbers-that-saves-go-by).

### A change to one room

Once the journey is in the game, a change to one room, the hub's too, needs only that room. In the Workspace, open it and
press **Deploy** (**F9**) with **Deploy at its own id** selected. On the command line, `--id` and `--name` are the room's own:

```bash
ff9mapkit deploy highgale/GATE/gate.field.toml --id 6003 --name GATE --apply
```

Then **~ → Reload field**.

- **It goes where the game shows it**: into the journey's folder, or its campaign's. If you name another folder
  (`--mod-folder`, `$FF9_MOD_FOLDER`, a `.ff9deploy.toml`), it goes there, and the deploy says when it won't show.
- **It is the room that the journey builds**, on the same story flags and with its lines in the same place. If the campaign
  has changed since its last deploy, the room keeps the numbers that the game has, because your saves go by them.
- **Its undo** puts the room back as it was.
- **These need the whole journey again:** a new room or a removed one, how a story starts, and a new story. When the stories
  in the game are numbered otherwise, the kit refuses the room alone.
- **A room with a new name** can go alone. The game finds it after a restart.

### New Game's own files

`[journey.seed]` `inventory` and `equipment`, and every `[[journey.tuning.<block>]]`, go into files that the game reads
once, at New Game, for the whole mod. All stories of a hub share them, and `lint-journey` says when two rows want
different ones. What only one story gives belongs into its first room, in an `[[on_entry]]`.

```toml
[[journey]]
campaigns = ["highgale"]

[journey.seed]
inventory = [["Potion", 5], ["Tent", 2]]

[[journey.tuning.character]]          # the same blocks as in a field.toml
character = "Vivi"
magic     = 50
```

## Rows with an `entry`

A `[[journey]]` row can also name the room it starts in. Then **every pick starts it from the beginning**, the way the row
says, and the hub keeps no place of it. Use one for a room that is installed already, such as a single fork, or for a
large forked campaign that needs every story flag there is (in a `journeys.toml` of its own). Files from before the hub
was a home have only such rows, and they work as they always did.

```toml
[[journey]]
id    = "dali"                         # required here
name  = "The Village of Dali"          # its row in the menu
entry = 4100                           # the id of a room that is installed
set_scenario = 2600                    # the story point
```

A row with an `entry` can have `campaigns` too. `entry` then names a room of one of them, and the deploy installs them:

```toml
[[journey]]
id        = "escape_ice"
name      = "Escape to the Ice Cavern"
campaigns = ["evil_forest", "ice_cavern"]
entry     = { campaign = "evil_forest", field = "EVF_START" }   # its name, or its id

[journey.seed]
scenario = 0
party    = ["Zidane", "Vivi"]
```

How it starts is on the row, or in its `[journey.seed]`. Both mean the same, so pick one:

| On the row | In `[journey.seed]` | What the pick does |
|---|---|---|
| `set_scenario` | `scenario` | sets the story point |
| `set_flags` | `flags` | sets story flags: `[{ flag = "met_vivi", value = 1 }]`, by `[[flag]]` name or by number |
| `set_words` | | writes 16-bit values: `[{ byte = 297, value = 1 }]` |
| `party_remove`, `party_add` | `party` | takes people out of the party, then adds some. Whoever else is in the party stays. |
| `entrance` | | the entrance the player arrives by |

If a row has both, the seed's `scenario` replaces the row's, and its flags are written last. The hub's menu sets all of it
at the pick, so walking back into the first room changes nothing. With `--newgame entry` there is no menu: the first room
sets it, once per save.

### The generated hub

Without a `room` in `[hub]`, the kit writes the hub itself: `hub.field.toml` beside the `journeys.toml`, again at every
deploy, from these keys. Don't edit that file.

```toml
[hub]
name         = "WORLD_HUB"
id           = 4500
borrow_bg    = "GRGR_MAP420_GR_CEN_0"  # a real room as the backdrop (any area >= 10 field)
area         = 21
borrow_field = 950                     # the real field of that picture
camera       = "camera_hub.bgx"
prompt       = "Kupo! Which journey will you take?"
stay_text    = "Stay here, kupo..."    # the last row: nothing happens
player_model = 220                     # walk the hub as a Moogle (220 = the save moogle)
player_spawn = [404, 127]
narrator       = "Stiltzkin"
narrator_model = 212                   # Stiltzkin's real rig (GEO_NPC_F3_MOG)
narrator_pos   = [600, 127]            # at least 152 from the spawn
# entry_settle = 45                    # frames held black on entry; 0 = off
```

`ff9mapkit gen-hub journeys.toml` writes the hub alone, for a file without `campaigns`. `ff9mapkit assemble-journey
journeys.toml --extract-camera` writes it for any file and gets the camera out of your game. `deploy-journey` does both.

## Make an older hub a home

```bash
ff9mapkit convert-journey journeys.toml            # say what would change
ff9mapkit convert-journey journeys.toml --diff     # ... and every line
ff9mapkit convert-journey journeys.toml --apply    # change the files
```

In the Workspace, the journey's page has **Make this hub a home…**. It shows the same before it changes anything.

| Was | Becomes |
|---|---|
| a row with `campaigns` and an `entry`, with its start | a row with the `campaigns`. The start is on the card in the first campaign's `campaign.toml`, and the `entry` is its `entry_field`. |
| the `[hub]` keys | `room = "<folder>/<name>.field.toml"`: a room of yours, with the same picture, people and words |

The stories start as before, down to who is in the party once the first room has loaded. The old files stay beside the new
ones, with `.bak-` and the time at the end of their names. Everything the command does not touch keeps its order and its
comments. What it can't move stays as it is, and it says why: a row whose room is installed already has no `campaign.toml`
to put a card in. `--keep-hub` converts only the rows, `--keep-rows` only the hub, and `--room <folder>` says where the
hub's room goes.

**Older saves** go on where they are. The hub does not know about them, though: the ways home stay shut for them, and a
pick begins the story from the start.

### By hand

A message that ends in *"docs/JOURNEYS.md says what to change by hand"* means that a file is written in a way the kit can't
edit without risking the rest of it. Nothing was changed. Do it yourself:

1. **In the first campaign's `campaign.toml`:** set `entry_field` to the room's name and `entry_entrance` to the entrance,
   both under `[campaign]`. Add a `[journey]` table and give it what the row said: `name`, `scenario`, `flags`, `words`, and
   `party` with everybody who is in it at the start.
2. **In `journeys.toml`:** take `entry`, `entrance`, `name`, `set_scenario`, `set_flags`, `set_words`, `party_add` and
   `party_remove` out of the row, and `scenario`, `flags` and `party` out of its `[journey.seed]`. `id` and `campaigns` stay.
3. **For the hub:** run `convert-journey` again. If it still can't, copy `hub.field.toml` into a folder of its own, replace
   its `[[choice]]` with a `[journey_menu]` that has the same `npc`, and write `[hub] room = "<folder>/<file>"` in place of
   the other `[hub]` keys.

`ff9mapkit lint-journey journeys.toml` says whether it all fits.

## Rows generated by `story-seed --hub`

`ff9mapkit story-seed --chain <dir> --beat N --hub journeys.toml --entry <member id>` derives a whole
story seed for a chain of verbatim forks and installs it as one `[[journey]]` row, between
`# --- story-seed journey "<id>" ---` markers. Re-run the command to refresh a row; don't edit inside the
markers. The command also strips any per-member seed from the chain, so the members stay pure verbatim forks
and the hub pick is the only place story state comes from.

**Prerequisite:** `story-seed` reads `research/dominance_census.json`, which is not shipped. In a repo
checkout, generate it once with `py research/dominance_census.py` from the repo root (it reads your install);
`story-seed` finds it by walking up from the current folder, or takes `--census <path>`. An installed kit has
no `research/` folder, so this form needs a repo checkout.

A generated row can carry these keys:

| Key | What the pick does with it |
|---|---|
| `set_scenario` | sets the scenario counter to the beat |
| `set_flags` | `[{ flag, value }]` story bits, set (1) or cleared (0) |
| `set_words` | `[{ byte, value }]` 16-bit words; each row writes bytes `byte` and `byte + 1` |
| `party_remove` / `party_add` | party members; removes run first, then adds |
| `entrance` | the arrival entrance the pick writes before its warp; the entry field's own setup picks the spawn from it |

The pick writes them in the order of this table, then warps to `entry`.

**The rule: a row stamps the state stock holds when its own flow hands control into the entry** (the
member and its entrance). There are two phases:

- **Before the beat's advance** (the default). The room whose script writes SC := beat has not run that
  store yet, so its writes are left to it. The entry path still plays the advance. This is the row every
  earlier version produced, unchanged.
- **After the advance** (`--after-advance --entrance N`), **for a proven hand-over only**. Today that is
  one hand-over: Dali at SC 2600, the wake room (field 352) handing over into the inn lobby (field 351) at
  entrance 6. Every other one is refused (see **Verified only** below). The entry is behind one exit
  gateway of the advance room. Stock ran the advance in place, handed control back, and the player walked
  out through that exit. The row also carries:
    - `entrance = N`;
    - each read bit that holds one literal value on every path through every SC := beat store;
    - what the exit writes on its way to `Field()`, ignoring code that cannot run at that beat;
    - `party_remove` for each member the advance removes with `if PARTYCHK(c) RemoveParty(c)`. A re-add of
      that member that every path from the remove to the store passes cancels the remove; a conditional
      re-add is assumed not taken.

Comments in the row name every site. They also list the bits with no single value at the hand-over (see
below) and the conditional re-adds.

**Flags.**

| Flag | Effect |
|---|---|
| `--entrance N` | adds `entrance = N`. Without `--after-advance`, an entrance that is an exit of the advance room is refused, because the entry lies after the advance. An exit whose warp into the entry cannot run at the beat hands nothing over there, so it does not count. |
| `--after-advance` | the post-advance row. Needs `--entrance`. Accepted only for a proven hand-over. |
| `--pre-phase-control` | with `--entrance`: the plain row, entered through the advance room's exit on purpose, as a calibration control. The row says so in a comment. Refused when the entrance is not such an exit, or together with `--after-advance`. |
| `--name` | the menu label. The default is the nearest milestone and SC, plus the phase or the entrance when one is given. |

The row id is `<chain>_<beat>`, plus `_e<N>`, `_post` or `_control`. A post or control row therefore never
replaces the plain row of the same chain and beat. The library call (`storyseed.hub_journey_toml`) uses the
same id by default. The four flags are refused without `--chain`, `--beat` and `--hub`.

**`--after-advance` refuses**, and never guesses:

- a missing or wrong `--entrance`;
- a beat no member's script advances to;
- an entry into the advance room itself, where stock hands back in place;
- an entry deeper than one exit of the advance room;
- an advance whose own run leaves the scene after the store (that scripted warp IS stock's hand-over);
- a party change after the store (a remove, an add, the Party menu, `SetPartyReserve`);
- a `RemoveParty` on the way to the store that is not `if PARTYCHK(c) RemoveParty(c)` on every path to it;
- a store the advance's own run makes after the SC := beat store that moves the scenario counter, or a
  stamped word, off its value (the same store at the beat's or the stamp's own value is kept, and noted);
- an exit that can re-set the scenario counter (an increment included), or a stamped word, at that beat;
- an exit whose warp into the entry cannot run at that beat;
- removes that would leave the party empty;
- any hand-over not proven in the game, however well it is modelled. This is checked last, so a hand-over
  the model cannot take is named for that instead.

A read bit that has no single literal value at the hand-over keeps the value the plain row gives it; it is
never guessed. When the plain row sets it (1), the row still stamps 1 and the comments list it as `kept at
the pre-phase value 1`; otherwise the row leaves it clear and the comments list it as `not carried`. Either
way the row may differ from stock on that bit, and the comment names it.

**Verified only.** `--after-advance` stamps a row only for a hand-over that has been proven in the game.
Today there is one: Dali at SC 2600, from the wake room (field 352) through its exit into field 351 at
entrance 6. The story-trace session `story-rung5b2` proved it: VERDICT PROVEN on state, latches, party and
walk (`studies/story-trace/PLAN.md`, F5c). The model accepts other hand-overs too, in Dali (354 at SC 2610
into 350) and across the game, but none of them has been checked in the game. Each one is refused (exit
code 1). The message names the hand-over (advance room, beat, entry donor field, entrance), lists the proven
ones, and says how to add one. The check runs inside the library, in the post phase every
`storyseed.hub_journey_toml` call takes, so the CLI and every other caller of it hit it. It has no flag
and no keyword. The one route past it is `storyseed.unproven_candidate_row`, which exists for step 1
below: it is library only (no CLI flag), its row is marked as a candidate, and a tripwire test fails if
anything outside the kit's tests and `studies/story-trace/` calls it.

**What a proven hand-over covers.** The proof covers the hand-over: the advance room, the beat, the exit
and its entrance, and so what that advance and that exit add to the row. The rest of the row still comes
from the chain you pass (the plain-row half, and which read bits the post phase carries), just as a plain
row does. The game checked the row built on the chain the evidence names; for Dali that is F5's 12-member
chain. On a smaller chain the same hand-over is accepted, and its row can differ (a chain of only 352 and
351 stamps no `set_words`).

**Adding a proven hand-over** takes two steps:

1. A story-trace session proves it in the game. A harness under `studies/story-trace/` builds the
   candidate row with `storyseed.unproven_candidate_row` (the same data the proven row will stamp; its id
   ends in `_candidate` unless you pass `slug=`, and its first comment says it is unproven) and installs it
   with `storyseed.update_hub_journeys`. That row, entered past the advance, must land on the state a
   traced stock walk hands over (the F5b/F5c protocol in `studies/story-trace/PLAN.md`).
2. A code change adds it to `storyseed.PROVEN_HANDOVERS`, keyed `(advance room, beat, entry donor, entrance)`,
   with that session's label, its PLAN.md section and the chain it proved as the evidence. The same change
   updates the pin in `tests/test_storyseed.py` (`test_post_phase_refuses_an_unproven_handover` asserts
   the exact list), adds a real-bytes test that the hand-over's row is the row proven in the game (like
   `test_real_dali_only_the_proven_handover_is_accepted`), and adds it to the list on this page.

`--pre-phase-control` builds a plain row and is not affected.

## How a deploy puts it together

What the kit does with the files above, for whoever wants to know what is in a mod or in a save.

- **Ids and names.** The game registers every field of every installed mod when it starts, by id and by name. So no two
  campaigns of a file can share a field id or a room's name, and neither can the hub. `ff9mapkit reid` moves a campaign to
  other ids, and `import-chain --name-prefix` keeps forks apart.
- **Story flags.** They have the numbers in [8712, 14664). `flags = 10400` in a room's row gives it 16 of them, from 10400
  on (`flags_per_field` says how many). A room that needs more has several: `flags = [10400, 11008]`. For a new campaign the
  kit looks for free ones from a place that comes from the campaign's name, so two that were made apart rarely have the
  same.
- **Story flags of files that don't say them.** Campaigns get them at every build, from the bottom up, `flags_per_field` for
  every room. The campaigns of one journey lie end to end. The next journey starts at the next step of 1024, so the one
  before it can grow. A campaign of a story that names another `flag_base` than 8712 in its `campaign.toml` keeps it, while
  nothing else in the file has those numbers. When a file has more rooms than there are numbers, a row with an `entry`
  shares those of another one, and `lint-journey` says which. Stories that the hub remembers never share: the check refuses
  the file.
- **The hub's memory.** 14 bytes for the hub and 14 for each story, below flag 14664, and one byte that says which story
  the player is in. Only the hub sets that byte. A room of a story looks at it before it does anything, which is why the
  same room also works without the hub. Every hub writes to the same places, so a story's 14 bytes also say whose they are.
  In a save that was in another hub, no story of yours looks finished or begun. The layout is at the top of
  `ff9mapkit/home.py`.
- **Dialogue.** The game finds the lines of a room by a number, its text block. In a journey that is the room's own id, so
  no two campaigns have the same one, and neither have two hubs in one game. Rooms of one campaign whose files name the
  same `text_block` go on sharing one: the lowest of their ids. This holds in the journey's mod folder, also for a room
  that you deploy there by itself. In any other folder the `text_block` in the room's file counts, or its id if the file
  names none. No save goes by these numbers. The game reads them when it starts, so restart it after a deploy.
- **Exits of forked rooms** are rewritten in the installed files, in one of two ways. A warp to a field gets the new field's
  id (`field_remap`). An exit to the world map becomes a warp, on the spot where that exit was (`worldmap_inject`). A room
  whose only way to the world map is a menu or a vehicle can't be linked, and the check says so.
- **The steps.** Each campaign goes into its own mod folder, without touching New Game. Then the exits, then the hub, then
  New Game if you asked for it. Every step can be undone, and `revert_journey.py` undoes all of them in reverse order. The
  one that the deploy names in its last line stays that hub's own, also when you deploy another hub after it.
