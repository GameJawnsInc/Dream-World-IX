---
name: building-ff9-campaigns
description: Assemble multi-field FF9 campaigns, journeys, and the hub they start from and come home to, and wire the New Game entry. Use for `import-chain` (`--whole-zone` / `--ids` to scope one story-state visit), `build-all`/`lint-campaign`/`new-campaign`/`add-field`/`deploy-campaign`, `new-hub`/`convert-journey`/`gen-hub`/`lint-journey`/`deploy-journey`, a `[journey]` card, `[journey_menu]`, `reference-arcs`, or `newgame`. Covers `import-chain` door-walk misses ~41% -> `--whole-zone`; a place's revisits are separate id clusters -> `--ids 100-117` forks one visit, not all 48 screens; `deploy-campaign` wholesale-replaces its mod folder (everything else in it is lost) and points New Game at its own entry; journey single-folder merge must concatenate EVERY root `*Patch.txt`; `reference-arcs` scaffolds a PLAN not a one-click rebuild; New Game lands via the stock field-70 `Field(<id>)` override (target must be a registered field). For forking a single field see `forking-ff9-fields`; for deploy mechanics see `deploying-ff9-mods`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Building FF9 Campaigns

Multi-field campaigns (`campaign.toml`), multi-campaign journeys (`journeys.toml`), the hub that
offers them, and New-Game wiring. A NEW place of rooms made from scratch (its premise, rooms, doors, art, scenes)
is planned with `planning-ff9-zones`. For forking/authoring a SINGLE field, use the `forking-ff9-fields`
skill; for mod-folder / id-band / test-slot deploy mechanics, use `deploying-ff9-mods`.

## Scoping a fork

`import-chain <seed>` walks the door graph only — scripted cutscene transitions (~41% of FF9
connectivity) are recorded as seams, not followed, so cutscene-driven zones fork tiny. Fix =
`--whole-zone` (seed every forkable field in the seed's zone). But a place's revisits are
SEPARATE id clusters sharing one zone: `--ids 100-117` forks Alexandria's opening visit
(18 fields), not all 48 revisit screens. Details, real numbers, and the cross-zone leak lint ->
`references/scoping-and-newgame.md`.

## Campaign build / lint / deploy

`new-campaign` (empty manifest) · `add-field` (blank room, or fork a real field in) · `build-all`
(compile every member into ONE staged mod; auto-lints) · `lint-campaign` (offline: ids, edges,
flags, leak warnings) · `deploy-campaign` (reversible but DESTRUCTIVE: one snapshot, then a
wholesale mod-folder replace — never a per-id merge). Canonical doc + worked Ice Cavern example:
`ff9mapkit/docs/CAMPAIGN_IMPORT.md`.

**A battle made for a story belongs in its campaign**: a `[[battle]]` row, written by `add-battle` (copies one of the
game's, or takes in an existing `battle.toml`), puts it into the same build, checks, deploy, undo and zip as the rooms.
A battle that is only deployed by itself is missing from the zip and goes with the next whole-folder replace. A new one
needs a relaunch. -> CAMPAIGN_IMPORT.md section 3.4.

**A song or a model of its own is said in the room** (`[music] file`, `[[mint]]`). A room's song has the room's number; a
model's is typed by hand, and the checks compare them. The game reads ONE list of songs, that of the highest mod folder
that has one, and one number twice in it breaks all sound: only `sound.share_lists` and `sound.join_lists` put lists
together. -> CAMPAIGN_IMPORT.md section 3.5.

## The hub: assembly + the one mod folder

The app and the guides say **story** (a `[[journey]]` row) and **hub** (the whole `journeys.toml`); *journey* is left only in
file names, keys and commands. Write new texts that way.

`new-hub` (a `journeys.toml` + the hub's room) · `lint-journey` (`--graph`) ·
`deploy-journey` (dry-run playbook by default; `--apply` one-shot). Cross-campaign links auto-wire
from the forks' real `.eb` seams — a journey needs ZERO `[[journey.link]]` rows; both link modes
are proven: `field_remap` (a `Field()` seam retargeted) and `worldmap_inject` (an overworld
walk-out region body-replaced). A deploy merges the whole hub into ONE mod folder, `FF9CustomMap-<hub>`
(`--separate-folders`: one for each campaign, for large forked ones that are deployed again one at a time). A campaign of
it can't be deployed alone then: the kit refuses, since that would replace the folder or land below it. The merge MUST concatenate EVERY root `*Patch.txt` (copying `ForkDonorPatch.txt` entry-last-wins
instead of concatenating broke the fork-donor engine gates), except `JournalPatch.txt`, the kit's whole catalog,
which is the same in every campaign. A change to ONE room of an installed journey needs only that room: deploy it at its
own `--id` and `--name`. Schema: `ff9mapkit/docs/JOURNEYS.md` (older and
generated hubs, `story-seed --hub`: `JOURNEYS_OLDER.md`); merge recipe + live-fix: read memory [[project-ff9-journey-single-folder]].

## The hub is a home

New Game -> hub -> a story -> back to the hub; one save holds every story. The hub is a ROOM
(`[hub] room` in `journeys.toml`) with a `[journey_menu]` in it; its folder is highest-priority and owns
the field-70 override. What to know before you touch one (schema: `ff9mapkit/docs/JOURNEYS.md`):

- **How a story starts is its card**, `[journey]` in the first campaign's `campaign.toml`. The row in
  `journeys.toml` is only `campaigns = [...]` and `save = N`, its number in a player's save (next section).
- **Ways home** (`to = "hub"` / `"end"`, `warp`, `then_warp`, the *Go home* row at a `[[savepoint]]`) open
  only for a player who picked the story in the hub. A `~` warp into the story is not that.
- **`requires_flag = "<story id>.finished"`** works on anything that a flag can gate, in the hub and in the stories. Only the
  hub sets it. No shared `[[flag]]` for that.
- **A hub of several rooms** is a campaign: `[hub] campaign = "town"` in place of `room`. Its `entry_field` is where the stories
  lead back to, every room of it is home, and it is no story (no row, no card). `convert-journey --more-rooms` makes one of a hub
  that is one room. Between its rooms use ordinary doors, not `to = "hub"`.
- **`original_game = true`** in a `[journey_menu]` or on a `[[choice]]` row starts the original game. Never a bare `warp = 50`.
- **A story of `--verbatim` rooms starts anew at every pick** (`resume = false`): it runs on the game's own
  flags, and a save has one set of them.
- **Own levels, gear, items and gil for each story**: `[hub] own_things = true` (`ff9mapkit/things.py`). Off by default and NOT
  proven in the game: don't switch it on for the owner's hubs before `play_hub.py --only things` and `--only own` are right there.
- The save record is `ff9mapkit/home.py`; `tests/_playthrough.py` plays whole hubs without the game. In
  the game it is NOT proven yet: `py studies/story-hub/play_hub.py --deploy` plays the owner's hub there and writes a report.
- **The older form still works:** a row with an `entry` (select -> seed -> warp, from the start each time)
  under a generated hub (`gen-hub`). `convert-journey` turns one into the above.

Read [[project-ff9-world-hub]] for the generated hub — it also carries the fade-before-`Field()` warp rule
and the vehicle-field seam edge case (a `WorldMap` op in a nav-menu func is NOT a walk-out boundary).

## Changing a campaign or a hub later

**A save goes by numbers in the rows:** `flags` and `id` of a `[[field]]`, `save` of a `[[journey]]`, `flag` of
what happens once. The kit writes them (`add-field`, `new-hub`, the Workspace). Never change one, give one out
twice, or delete a row: that frees its numbers for something else. **Where the rows say none** (files from
before), the places of the rows count, so a new one goes to the end and none may move. `ff9mapkit
write-numbers <journeys.toml or campaign.toml>` shows what it would write, `--apply` does it; no number changes,
but ask the owner before you convert a zone's or a hub's files. A deploy that would move numbers stops:
`write-numbers --from game` brings the old ones back, `--reflow-flags` gives up the saves. Two campaigns with
flags in common: `write-numbers <campaign.toml> --new-flags` on the one nobody has a save of. Why and how:
`JOURNEYS.md`, *The numbers that saves go by*.

Take a row out with `removed`, list them in
another way with `order`, and keep a renamed room's old names in `was`: without that, a deploy takes the copy
in another mod folder for a foreign room on the same id. `ff9mapkit/rearrange.py` does all of it, and a rename
there also moves the folder and files and follows into `journeys.toml`, `story.toml` and the floor plan. In
the Workspace it is a right-click. The keys: `CAMPAIGN_IMPORT.md` §3.3, and *Rename, move or remove a story*
in `JOURNEYS.md`.

## reference-arcs (a plan)

`reference-arcs --emit` scaffolds FF9's real story arcs (`data/reference_arcs.toml`, the disc-1 spine)
as a hub with one story + a per-arc `import-chain` fork playbook. It is a PLAN, not a one-click rebuild:
fork each arc, deploy, playtest. Nothing is filled in by hand: the first fork command writes the story's card
(`--story-name`), and the arcs' warps connect at the deploy. `--reconcile` is only for files with `ENTRY_MEMBER`,
from kit 1.0.0b24 and before.

## New-Game entry + the re-wire trap

New Game lands via the stock mod field-70 override (`Field(<id>)`), NOT a DLL edit; the target
must be a REGISTERED field with deployed assets. `deploy-campaign --apply` points every live override at its own
campaign's entry, whoever had New Game before, and makes one from stock when its folder replace wiped the last
(`deploy.wire_new_game_after_install`; `--no-warp` skips it). Run `py tools/wire_newgame_from_stock.py <entry-id>`
by hand to give New Game back, when it prints a WARNING, or after another tool's edit. Full checklist (incl. `deploy-journey --newgame` and
the run-`--apply-links`-last rule): `references/scoping-and-newgame.md`; deep recipe:
[[project-ff9-new-game-entry]].

**The override's ambient handoff (F-NG, fixed; proven in game by F-PROBE 7/7).** Stock 70 marks
`Byte[13] := 2` and plays its ambient 643 right before `Field(50)`: a same-id handoff, since 50 owns 643. The
override now keeps that handoff only when the TARGET's own script owns 643 (a fork of 50, e.g. 6000).
Otherwise it inserts 70's own 28-byte exit stop before `Int16[2] := 0; Field(<id>)` (`newgame.set_handoff`).
`retarget` inserts or removes it for the new target, so re-wiring is a byte insertion, not a 2-byte swap. A
live override changes only when re-wired; an override not in 70's warp shape is refused ("not wired"), and the
fix is to recreate it with `wire_newgame_from_stock.py`. In-game proof: `studies/story-trace/f_ng_probe.py`
(the trace shows 70 writing `Byte[13]` 2 → 3 at the stop before the warp, and the target's prologue 3 → 0).

## Flag scope at campaign / journey tier

field-local < campaign-shared < journey-global `[[flag]]` — all the SAME `gEventGlobal` array,
only the naming scope differs; the campaign tier is the workhorse. Read
[[project-ff9-story-flags]] — its "Flag scopes (field/campaign/journey)" section OWNS the 3-tier
detail (who shares the name, the GUI editors, the propagation plumbing, and the cross-tier
collision rules). The allocation-band table lives in `ff9mapkit/docs/GLOBAL_RESOURCES.md`.

## Additional resources

- `ff9mapkit/docs/CAMPAIGN_IMPORT.md` — import-chain / build-all / deploy-campaign, schema + worked example.
- `ff9mapkit/docs/JOURNEYS.md` — the hub, the cards, the ways home, the `journeys.toml` schema.
- `ff9mapkit/docs/JOURNEYS_OLDER.md` — rows with an `entry`, the generated hub, converting one, `story-seed --hub`.
- `ff9mapkit/docs/tutorials/s8-give-your-stories-a-hub.md` (Workspace) and `05-journey.md` (command line).
- `ff9mapkit/docs/GLOBAL_RESOURCES.md` — global id/flag namespaces + the kit's allocation bands.
- Memory: [[project-ff9-import-chain-coverage]], [[project-ff9-journey-single-folder]],
  [[project-ff9-new-game-entry]], [[project-ff9-first-continent-proposal]].
