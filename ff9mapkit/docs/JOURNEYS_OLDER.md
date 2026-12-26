# Older and generated hubs

[The hub and its stories](JOURNEYS.md) says how a hub works today. This page is for files that look different:

- a `[[journey]]` row [with an `entry`](#rows-with-an-entry), for a room that is installed already, or from the time before
  the hub remembered its stories
- a `[hub]` without a room of yours, which [the kit generates](#the-generated-hub)
- rows [without the numbers that saves go by](#files-that-dont-say-their-numbers)
- rows that [`story-seed --hub` writes](#rows-generated-by-story-seed---hub) for chains of forks

All of them go on working. [Make an older hub a home](#make-an-older-hub-a-home) turns the first two into today's form.

## Make an older hub a home

```bash
ff9mapkit convert-journey journeys.toml            # say what would change
ff9mapkit convert-journey journeys.toml --diff     # ... and every line
ff9mapkit convert-journey journeys.toml --apply    # change the files
```

In the Workspace, the hub's page has **Make this hub a home…**. It shows the same before it changes anything.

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

A message that ends in *"docs/JOURNEYS_OLDER.md says what to change by hand"* means that a file is written in a way the kit
can't edit without risking the rest of it. Nothing was changed. Do it yourself:

1. **In the first campaign's `campaign.toml`:** set `entry_field` to the room's name and `entry_entrance` to the entrance,
   both under `[campaign]`. Add a `[journey]` table and give it what the row said: `name`, `scenario`, `flags`, `words`, and
   `party` with everybody who is in it at the start.
2. **In `journeys.toml`:** take `entry`, `entrance`, `name`, `set_scenario`, `set_flags`, `set_words`, `party_add` and
   `party_remove` out of the row, and `scenario`, `flags` and `party` out of its `[journey.seed]`. `id` and `campaigns` stay.
3. **For the hub:** run `convert-journey` again. If it still can't, copy `hub.field.toml` into a folder of its own, replace
   its `[[choice]]` with a `[journey_menu]` that has the same `npc`, and write `[hub] room = "<folder>/<file>"` in place of
   the other `[hub]` keys.

`ff9mapkit lint-journey journeys.toml` says whether it all fits.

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

**A row with `field = "ENTRY_MEMBER"`** is from a starting file of kit 1.0.0b24 or older, for regions of the game. Fork
the regions, then run `ff9mapkit reference-arcs --reconcile journeys.toml`, or click **Fill entry from forks** in the
Workspace: it puts the first room's name there. The files that the kit writes today have nothing to fill in.

## The generated hub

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

## Files that don't say their numbers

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
