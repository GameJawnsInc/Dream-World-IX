# The hub and its stories

> **In the Workspace:** **Hub ▸ New Hub…** makes a hub, and
> [tutorial S8](tutorials/s8-give-your-stories-a-hub.md) walks it through. **On the command line** it is
> `ff9mapkit new-hub`, in [tutorial 05](tutorials/05-journey.md). This page is the reference: what goes into which file,
> and what the kit does with it.

A **hub** is the room in which the player picks a **story**, and to which the story leads back. One save holds
every story of the hub. The player can leave one half way, play another, and go on with the first where they left it.

| Word | What it is | Where it is written |
|---|---|---|
| **Room** | one screen, which the game calls a field | its `field.toml` |
| **Campaign** | rooms that are built and installed together | `campaign.toml` |
| **Story** | one that the player can start and finish | a card in its `campaign.toml`, and a row in `journeys.toml` |
| **Hub** | the room that offers the stories, or [several](#a-hub-of-several-rooms) | a room of yours, or a campaign, which `journeys.toml` names |

> **Not played yet:** the hub's memory of each story, its *Continue* and the ways back are built and checked without the
> game so far. The rows with an [`entry`](JOURNEYS_OLDER.md#rows-with-an-entry) and the links between forked campaigns are
> proven in the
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

- **It starts in the campaign's `entry_field`**, by its `entry_entrance`. When a story has several campaigns, the card of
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

One `[[journey]]` row per story. In the Workspace, **Add story…** writes one.

| Key | What it does |
|---|---|
| `campaigns` | the story's campaigns, in the order they are played: folders with a `campaign.toml` in them. The story starts in the first one. |
| `save` | its number in a player's save. The kit writes it, and no other story may ever have it ([more](#the-numbers-that-saves-go-by)). |
| `id` | its short name in a menu's `journeys` list: letters, digits and `_`. Default: the name of the first folder. It has to stay once there are saves: before you rename that folder, write the old name here. |
| `[[journey.link]]` | sends a forked room's exit to a room of another campaign ([below](#how-one-campaign-leads-to-the-next)) |
| `exits` | ids of the game's own fields that the story's forked rooms lead out to on purpose, so the check stays quiet about them |
| `removed` | takes the story out of the hub. Its row stays ([why](#rename-move-or-remove-a-story)). |
| `[journey.seed]` | `inventory` and `equipment` for New Game ([one set for the whole mod](#new-games-own-files)), or for this story alone if each has [its own things](#own-things-for-each-story) |
| `[[journey.tuning.<block>]]` | character and ability balance, as a `field.toml` writes it (also one set for the whole mod) |

- **The rows can stand in any order.** To change the menu, or to take a story out, see
  [Rename, move or remove a story](#rename-move-or-remove-a-story).
- **A campaign belongs to one story.** Two rows that name the same one are refused.
- **A hub holds about 23 stories with 170 rooms in all.** The story flags are the limit: every story and every room needs
  some, and one save has 5,952 for all of them. The kit says when they run out. A hub from an older kit
  [holds much less](JOURNEYS_OLDER.md#files-that-dont-say-their-numbers).
- A row can also start in a room that is installed already. That is the older form, [with an
  `entry`](JOURNEYS_OLDER.md#rows-with-an-entry). Both kinds can stand in one file.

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

### The `[hub]` table

It says which room is the hub. The rest is about how the hub looks, and is in that room's file.

| Key | What it does |
|---|---|
| `room` | the hub's `field.toml` |
| `campaign` | in place of `room`: the folder of a campaign, for [a hub of several rooms](#a-hub-of-several-rooms) |
| `order` | the `id`s of the stories in the order of the menu. One that it doesn't name comes after them. Default: the order of the rows |
| `own_things` | `true`: every story has [its own levels, gear, items and gil](#own-things-for-each-story). Default: one set for all |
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
| **Remove story** | Del | `removed` in its row. The hub's page and its right-click menu then have **Put back …**. |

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
  whole hub then leaves the rooms of a removed story out. When that story has a mod folder of its own, the folder stays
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
- **It works in the hub, in every room of every story, and in a room that offers the stories.** It stays set when the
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
it as something to do first, or in a save of its own. In a hub with [own things for each story](#own-things-for-each-story)
everybody begins it with those of a New Game.

The test harness has begun it from a hub, up to its first line. The kit's story trace has shown that a New Game goes on
properly from a warp into that room.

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
- **With `own_things = true` in the `[hub]`**, levels, gear, items and gil move into the left column. The next part has the
  rest.
- The places take the top of the numbers that campaigns have for story flags. A file whose campaigns need every last one
  ([5,952](GLOBAL_RESOURCES.md)) can't have such stories: give it rows with an `entry`.

### Own things for each story

Without this, a player who comes to a story at level 40 may leave it at level 22, and what they earn in one story comes along
into the next. This line gives every story its own levels, experience, HP, MP, gear, items, key items and gil:

```toml
[hub]
campaign = "town"
own_things = true
```

In the Workspace, right-click the hub ▸ **Own things for each story…**. It is off unless you ask for it. The test harness has
played it in the game with two short stories, also with a save from the middle of a normal game (Alexandria Castle, levels up
to 24, 800 items). **Nobody has tried it with a save from the end of the game yet.**

- **A story begins with what a New Game has:** 500 gil, a New Game's bag, and its people at level 1 in their first gear. Then its
  first room gives what its `[[on_entry]]` says, as in a New Game that starts there. For another bag or other gear, write
  `inventory` or `equipment` into its row's `[journey.seed]`.
- **Its people** are the party on its card, and whoever its rooms name: somebody who joins, or gets a level, gear or an ability.
  In a copy of the real game that is everybody. All others stay as they are.
- **Coming home changes nothing.** In the hub the player still has what they had in the story. When they pick another
  story, they get what they had in that one. *Start over* gives them new things, and its question says so.
- **What the player had before the first story is theirs.** They get it back at a door out of the hub into another part of the
  game, and in a row with an `entry`.
- **These stay one set for the whole save:** learned abilities, what gear adds to somebody's growth, cards, the Moonstones
  in the bag, and the characters and items that a mod adds. Four Moonstones are a Steam achievement, and the game would count each one
  again that comes back.
- **Some support abilities may be off after a change of story.** At a lower level the magic stones don't pay for all of them, so
  the game switches some off, and nothing but the player can switch them on again.
- **You can switch it on later.** A save in which a story is under way goes on with what the player has. Leave the `id` of
  every story as it is, because its things lie under that name.
- **They are in Memoria's own save file**, the one beside the game's. Without it, the player keeps what they carry at that moment.
- `lint-journey` names a gift that would come only once although *Start over* takes everything away, because its flag is one
  that the `journeys.toml` names.

## Several campaigns in one story

`campaigns = ["village", "cave"]` plays two campaigns as one story. Each stays a mod of its own, with its own folder.

### How one campaign leads to the next

- **From a room you made: an ordinary door.** Give the room a `[[gateway]]` whose `to` is the field id of a room in the
  other campaign, as inside one campaign. `lint-journey` checks that the room exists.
- **From a forked room: the game's own exits.** The deploy finds every warp to a field that another campaign of the
  story has forked, and points it at the fork. An exit to the world map leads to the next campaign in the list, when no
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
is over: that is [`"<story>.finished"`](#what-waits-for-a-story-to-be-finished). Most stories need the middle one only. A flag
of the `journeys.toml` belongs to no story, so *Start over* leaves it alone.

## Check, deploy, New Game

```bash
ff9mapkit lint-journey journeys.toml                          # check everything
ff9mapkit lint-journey journeys.toml --graph                  # ... and show each story
ff9mapkit deploy-journey journeys.toml                        # dry run: the steps
ff9mapkit deploy-journey journeys.toml --apply --newgame hub  # install; New Game: the hub
```

- **One undo for all of it.** `--apply` installs every campaign, joins them, then installs the hub. It writes one revert
  script, which the Workspace runs with **Revert hub**. If a step fails, the deploy stops there and the script takes
  back what was done.
- **Everything is built before anything is installed.** A fault in one room, or in the hub's camera, stops the deploy while
  the game is still as it was.
- **What would never come, or end in the dark, is said.** `lint-journey` names a story that no menu offers, a row or a person
  behind a flag that nothing sets, a door of the hub to a room that the deploy doesn't install, and the rooms in which the
  player walks as Zidane though he is not in the party.
- **A battle that you made comes along** when the campaign whose room starts it [lists
  it](CAMPAIGN_IMPORT.md#34-battles-of-its-own). The check names every battle that a room starts and that neither the original
  game nor a campaign of the hub has. It also says when two campaigns gave the same number to a battle.
- **`--newgame hub`** starts New Game in the hub. **`--newgame entry`** goes straight into the story, for a file with one
  story. Without it New Game stays as it is, and **~ → Warp to field** gets you to the hub. Only one mod can have New
  Game. The opening movie plays in either case.
- **It all goes into one mod folder**, `FF9CustomMap-` and the hub's name. That folder is the whole mod: **Package (zip)…** and
  `ff9mapkit pack` make a zip of it, and one tick in the launcher turns it on or off. `--single-folder NAME` gives it another
  name. For [a folder for each campaign](#a-mod-folder-for-each-campaign) there is `--separate-folders`.
- **The folder goes to the top of the game's mod list**, and the mods that you have in the list stay in it below. Then relaunch
  once. The undo takes that back too. With `--no-mod-list` the deploy leaves the list alone and ends with the two lines for
  `Memoria.ini`: `FolderNames`, and the same list for `Priorities`, because the launcher makes the first out of the second.
- **Don't deploy one campaign of it by itself.** It would replace the whole folder with its own rooms, or land in a folder of
  its own below it, where nobody sees it. The kit stops both. Deploy the hub again, or [one room](#a-change-to-one-room).
- **The same room may be in another mod folder too**, from the time when you deployed it by itself. The game uses the
  folder that stands higher in the list, so the hub's belongs above the other one. Don't take that one out for this:
  it may hold rooms and battles that are nowhere else, and the deploy says how many. Another room with the same id or
  name stops the deploy: `ff9mapkit reid` gives your campaign other ids. A room that has another name since then is still
  the same room, as long as its campaign [says what it was called](CAMPAIGN_IMPORT.md#33-rename-move-or-remove-a-room).
- **A deploy that would give rooms or stories other numbers stops**, because saves hold them. It looks at the mod in the
  game, and at the last build. [What to do then](#the-numbers-that-saves-go-by).

### A change to one room

Once the hub is in the game, a change to one room, the hub's too, needs only that room. In the Workspace, open it and
press **Deploy** (**F9**) with **Deploy at its own id** selected. On the command line, `--id` and `--name` are the room's own:

```bash
ff9mapkit deploy highgale/GATE/gate.field.toml --id 6003 --name GATE --apply
```

Then **~ → Reload field**.

- **It goes where the game shows it**: into the hub's folder, or its campaign's. If you name another folder
  (`--mod-folder`, `$FF9_MOD_FOLDER`, a `.ff9deploy.toml`), it goes there, and the deploy says when it won't show.
- **It is the room that the hub's deploy builds**, on the same story flags and with its lines in the same place. If the campaign
  has changed since its last deploy, the room keeps the numbers that the game has, because your saves go by them.
- **Its undo** puts the room back as it was.
- **These need the whole hub again:** a new room or a removed one, how a story starts, and a new story. When the stories
  in the game are numbered otherwise, the kit refuses the room alone.
- **A room with a new name** can go alone. The game finds it after a restart.

### A mod folder for each campaign

`--separate-folders`, in the Workspace **A mod folder for each campaign**, puts every campaign into the `mod_folder` of its
`campaign.toml` and the hub into one of its own. That is for large forked campaigns, where you want to deploy one again without
building the others.

- **Each needs a `mod_folder` of its own.** Two campaigns with the same one are refused, because a deploy replaces the whole
  folder.
- **After you deploy one campaign by itself**, run `ff9mapkit deploy-journey journeys.toml --apply-links` when forked rooms join
  it to another one. Its deploy takes the rewritten exits out. Ordinary doors need nothing.
- **From several folders to one:** deploy once without the option. The game shows the one folder from then on, and the deploy
  names the old ones that you can untick in the launcher.
- **From one to several:** deploy with the option. The one folder then has only the hub in it.

### New Game's own files

`[journey.seed]` `inventory` and `equipment`, and every `[[journey.tuning.<block>]]`, go into files that the game reads
once, at New Game, for the whole mod. All stories of a hub share them, and `lint-journey` says when two rows want
different ones. What only one story gives belongs into its first room, in an `[[on_entry]]`. In a hub with [own things for each
story](#own-things-for-each-story), `inventory` and `equipment` are for the story of that row, and New Game's files stay as
they are.

```toml
[[journey]]
campaigns = ["highgale"]

[journey.seed]
inventory = [["Potion", 5], ["Tent", 2]]

[[journey.tuning.character]]          # the same blocks as in a field.toml
character = "Vivi"
magic     = 50
```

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
  every room. The campaigns of one story lie end to end. The next story starts at the next step of 1024, so the one
  before it can grow. A campaign of a story that names another `flag_base` than 8712 in its `campaign.toml` keeps it, while
  nothing else in the file has those numbers. When a file has more rooms than there are numbers, a row with an `entry`
  shares those of another one, and `lint-journey` says which. Stories that the hub remembers never share: the check refuses
  the file.
- **The hub's memory.** 14 bytes for the hub and 14 for each story, below flag 14664, and one byte that says which story
  the player is in. Only the hub sets that byte. A room of a story looks at it before it does anything, which is why the
  same room also works without the hub. Every hub writes to the same places, so a story's 14 bytes also say whose they are.
  In a save that was in another hub, no story of yours looks finished or begun. The layout is at the top of
  `ff9mapkit/home.py`.
- **Dialogue.** The game finds the lines of a room by a number, its text block. In a hub that is the room's own id, so
  no two campaigns have the same one, and neither have two hubs in one game. Rooms of one campaign whose files name the
  same `text_block` go on sharing one: the lowest of their ids. This holds in the hub's mod folder, also for a room
  that you deploy there by itself. In any other folder the `text_block` in the room's file counts, or its id if the file
  names none. No save goes by these numbers. The game reads them when it starts, so restart it after a deploy.
- **Exits of forked rooms** are rewritten in the installed files, in one of two ways. A warp to a field gets the new field's
  id (`field_remap`). An exit to the world map becomes a warp, on the spot where that exit was (`worldmap_inject`). A room
  whose only way to the world map is a menu or a vehicle can't be linked, and the check says so.
- **The steps.** Everything is built and put together first, with the exits of the forked rooms rewritten. Then the folder goes
  into the game, in place of the last one, and New Game is pointed at the hub if you asked for it. With `--separate-folders`
  each campaign, the exits and the hub are steps of their own. Every step can be undone, and `revert_journey.py` undoes all of
  them in reverse order. The one that the deploy names in its last line stays that hub's own, also when you deploy another hub
  after it.
