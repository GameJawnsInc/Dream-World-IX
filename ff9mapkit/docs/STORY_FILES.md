# Story files (`story.toml`): a campaign's script as data

A campaign's script — its acts, scenes and lines, its optional ATEs, the conversations along the path, and the NPC
lines and examine text that change as the story moves — can live in one file, `story.toml`, beside the
campaign's `campaign.toml`. The kit reads it as data, so it can check it before anything is built.

In the Workspace, open the campaign's **Maps ▸ Screenplay** tab: it checks the script as it reads it, and
**Review page** writes the browser page described below. From a terminal:

```
ff9mapkit story lint path/to/campaign
ff9mapkit story review path/to/campaign
```

`story review` writes a page to read and mark the script in a browser (*The review page* below). `story lint` takes the campaign folder, its `campaign.toml`, or the `story.toml` itself. It prints each problem as
`error:` or `warning:` and ends with a summary; it exits 2 when there is an error.

The story file is the script's plan. It does not build anything into a room: a room's own `field.toml` still
holds its NPCs, their lines and its `[[cutscene]]` blocks (FORMAT.md). Turning a planned scene into a room's
`[[cutscene]]` is a later step. The Workspace's **Screenplay** tab shows this file: the route, an outline with a
find box and a speaker filter, each scene's page, the text standing in its rooms, and the lint's problems, each
one a click from its line. Beside **Read**, its **Lines** view edits who says what (add, remove, reorder, change a
line's kind, with the game's window wrap under the words) and its **Details** view a scene's title, act, start,
flags, rooms and cast; Move up / Move down under the outline reorder scenes within an act, and acts. Every edit can
be undone, and Save writes this file in its canonical layout (a commented original is kept as a `.bak`); a file
changed outside the tab is not written over without asking. Adding a scene, renaming an id and editing the lines
that change are not in the tab yet (`studies/story-editor/PLAN.md`).

**The review: `story.review.toml`.** Under the tab's centre, Keep / Rework / Cut and a note mark the picked scene,
ATE or path talk; they are saved as they are made to `story.review.toml` beside `story.toml`, one `[[verdict]]` per
entry (`id`, `verdict`, `note`). The script never reads this file and editing the story leaves it alone. The
outline shows each verdict and filters by it. The review page (`ff9mapkit story review`) starts from this file;
its Copy notes text comes back into it with the tab's Paste notes, and the tab's Copy notes writes the same text.

Somebody else may write to that file while the tab is open. The tab reads it again at every save, keeps and shows what
changed there, and names the scenes in the line under its title. A scene changed in both places keeps the tab's verdict
and both notes, joined line by line, so put each remark on a line of its own. A file the tab cannot read is left alone:
the marks stay in the tab, and **Reload** saves them once the file is fixed. To clear a review from outside, empty the
file; one that is deleted is written again at the next save, unless you press **Reload** first.

## A short example

```toml
[story]
title = "The Lamplighter's Errand"
when  = "A quiet evening in a harbour town."

[[side]]
name  = "Harbour folk"
color = "#8f6a2f"

[[character]]
name = "Zidane"

[[character]]
name = "Marta"
side = "Harbour folk"
npc  = "Old_Marta"                # her [[npc]] name in the rooms, when it differs

[[character]]
name = "Vivi"

[[act]]
id    = "I"
title = "The Dark Lamps"

[[scene]]
id     = "S01"
act    = "I"
title  = "The lamps are out"
requires_clear = ["met_marta"]
sets   = ["met_marta"]
staging = """
Zidane and Vivi come down the pier. Marta waits by the unlit lamp."""
room   = "PIER"                   # a [[field]] name from campaign.toml
cast   = ["Marta", "Vivi"]
player = "Zidane"
lines = [
  {who = "Marta", do = "turns", say = "Every lamp on the pier, out at once. That's never happened."},
  {who = "Vivi", say = "Maybe the oil ran out?"},
  {who = "Zidane", say = "We'll take a look."},
  {narration = "Out on the water, a single light blinks."},
]
```

## The tables

Every table is optional except `[story]`. A key the format does not know is an error (with a guess at what was
meant), and it is kept when the file is saved.

| Table | Keys | |
|---|---|---|
| `[story]` | `title` (required), `when`, `about` | The script's title, when it is set, what it is about. |
| `[[side]]` | `name`, `color` (both required; `#rrggbb`), `note` | A group whose speakers' names share a colour. |
| `[[character]]` | `name` (required), `side`, `npc`, `note` | Everyone who is in a cast or speaks. `npc` is their `[[npc]]` name in the rooms when it differs. |
| `[[room]]` | `name` (required), `short`, `planned`, `note` | Optional. `short` is a code to show (`M1`). `planned = true` marks a room the story uses that is not a campaign member yet. |
| `[[act]]` | `id`, `title` (both required), `note` | Acts, in order. |
| `[[scene]]` | see below | A scene that holds control. |
| `[[ate]]` | `id`, `title` (required), `act`, `requires`, `requires_clear`, `note`, and its parts | An optional ATE (press SELECT). |
| `[[talk]]` | `id`, `room` (required), `act`, `where`, `requires`, `requires_clear`, `sets`, `note`, `lines` | A short conversation at a place along the path: no cast, once. |
| `[[line_change]]` | `room`, `npc`, `after` (required), `say`, `absent`, `new`, `note` | What an NPC says from the flag `after` on. `absent = true`: the NPC is gone (no `say`). `new = true`: an NPC row the room does not have yet. |
| `[[examine_change]]` | `room`, `event`, `after`, `text` (required), `mode`, `note` | An `[[event]]`'s examine text from the flag `after` on. `mode = "add"` adds to the text; `"replace"` (the default) replaces it. |
| `[[flag]]` | `name` (required), `set_by`, `note` | A flag the story reads that no scene sets: `set_by` says what sets it (a battle, a lever). |

Scenes, ATEs and talks share one set of ids.

### `[[scene]]`

| Key | |
|---|---|
| `id`, `title` | Required. |
| `act` | The act it belongs to. Required once the story has acts. |
| `starts` | How it starts: `"entry"` (the default: entering the room), `"talk"` (talking to `talk_to`, a cast member), `"step"` / `"press"` (walking onto, or pressing at, the zone `zone`), `"after"` (straight after the scene `after_scene`). |
| `requires`, `requires_clear` | Flags that must be set, or clear, for it to play. |
| `sets` | Flags it sets. |
| `ambient` | `true` when it plays with the player free to walk. |
| `note`, `staging`, `ending` | Prose: a note for readers, how the scene is staged, how it ends. |

A scene that plays in one room writes `room`, `cast`, `player` and `lines` on the scene itself. A scene that plays
in more than one room writes one `[[scene.part]]` per room instead, each with `label`, `room`, `cast`, `player`,
`staging` and `lines`:

```toml
[[scene]]
id = "S05"
act = "II"
title = "Every lamp at once"
starts = "after"
after_scene = "S04"
sets = ["lamps_lit"]

[[scene.part]]
label = "the lighthouse"
room = "LIGHTHOUSE"
cast = ["Marta"]
lines = [
  {caption = "The lighthouse."},
  {who = "Marta", do = "at the great lamp", say = "Now, all together!"},
]

[[scene.part]]
label = "the pier"
room = "PIER"
cast = ["Vivi"]
lines = [
  {who = "Vivi", do = "watches the lamps come on", say = "They're all lit!"},
]
```

`cast` lists the scene's NPCs; `player` is the character the player is in that room (leave it out when the
player is hidden). Everyone who speaks must be one of them. A part with no `cast` at all is a narration scene, the
kit's other kind: its lines carry a speaker's name and put nobody on stage, so its speakers need only be
characters.

An `[[ate]]` takes parts the same way (`[[ate.part]]`: `label`, `room`, `requires`, `requires_clear`, `lines`), so
a letter in one room and its reply in another, each with its own gate, are one ATE.

### Lines

A line is one inline table, of exactly one kind:

| Line | |
|---|---|
| `{who = "Freya", say = "..."}` | A line said. |
| `{who = "Steiner", do = "salute"}` | Something a character does. `do` and `say` may share a line: the action first, then the words. |
| `{narration = "..."}` | A narration window. |
| `{blackout = "..."}` | Narration over a black screen. |
| `{caption = "..."}` | An ATE's caption. |
| `{direction = "..."}` | A stage direction with no speaker. |
| `{wait = 60}` | A pause, in frames (30 to a second). |

Any line may also carry `note`, a note for readers that never shows in the game.

## What `story lint` checks

Errors:
- the file's shape: an unknown key or table, a value of the wrong type, a key a table must have, a line that is
  not exactly one kind, a speaker kind with no `who`, an empty line, a wait of no frames;
- a scene that writes `room` / `cast` / `lines` and also has parts;
- an id, act, character, side, room or flag defined twice;
- a scene in no act (once there are acts), or in an act that does not exist;
- a cast member, a player or a speaker who is not a `[[character]]`, a speaker not in the scene's cast (in a part
  that has one), and a character on a side that does not exist;
- a room that is not a member of the campaign beside the story (a room not built yet needs a `[[room]]` row with
  `planned = true`);
- a flag read (`requires`, `requires_clear`, a change's `after`) that nothing in the story sets: no scene's or
  talk's `sets`, and no `[[flag]]` row with `set_by`;
- a `starts` that is not one of the five, and its companion key missing or misplaced (`talk_to` with `"talk"`,
  `zone` with `"step"` / `"press"`, `after_scene` with `"after"`), a `talk_to` outside the cast, an
  `after_scene` that is no scene or is the scene itself;
- a `[[line_change]]` with both `absent` and `say`, or neither; an `[[examine_change]]` `mode` other than
  `replace` / `add`.

Warnings:
- no `campaign.toml` beside the story, so rooms are not checked;
- a `planned` room that is a campaign member now;
- an act with no scenes, a scene part with no lines yet, a `[[flag]]` row nothing reads;
- a line with a word too wide for the dialogue window even after wrapping (the same check the build makes on a
  room's dialogue). The kit wraps long lines on its own; this catches the single word it cannot break.

It does not yet check the rooms themselves: whether a cast member has an `[[npc]]` row in the room, or whether a
flag has an index in the campaign. Those belong to turning a scene into a room's `[[cutscene]]`.

## The review page

```
ff9mapkit story review path/to/campaign
```

writes `story-review.html` beside the story (`--out` to put it elsewhere): one self-contained page for reading
and marking the script in a browser, fetching nothing when it opens. It shows:
- a route strip of the scenes act by act, and who speaks most (pick a speaker to follow their lines);
- each scene as a card: where it plays, how it starts (in words: "Talking to Hilde, until `hilde_confessed`"), the
  flags it sets, its staging, every line, and its ending;
- the optional ATEs, the conversations along the path, and the lines and examine text that change;
- the text standing in every campaign room today (NPC lines, examine text, choices), read from each member's
  `field.toml`;
- the story lint's problems, when there are any;
- a search over every line.

Each scene, ATE, talk and room has keep / rework / cut and a note. They are kept in the browser that shows the page
(nothing is written back to the campaign), and **Copy notes** copies them out as one list. `--preface FILE.md`
shows a Markdown file first, as *The story*: a synopsis, say. Speaker names take their `[[side]]`'s colour, made
darker or lighter where needed so it reads on the page's light and dark paper.

## Saving

The kit writes a story file in one canonical layout: tables in the order above, keys in a fixed order, one script
line per text line, and the short form for any scene or ATE with one plain part. A save checks that its text reads
back as exactly the story before it writes, and leaves the file untouched when it would not. Like the kit's other
writers it does not keep comments: when the file on disk holds any, it is kept beside itself as `story.toml.bak`
first. Prose belongs in `note`, `staging` and `ending`, which are kept.
