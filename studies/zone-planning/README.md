# Planning zones: where the method comes from, and what is not proven

The method itself is in three skills, `.claude/skills/planning-ff9-zones`, `building-ff9-zone-rooms` and
`writing-ff9-zone-stories`; three rules that load with a zone's files, `.claude/rules/zone-work.md`, `zone-scripts.md` and
`highgale-heights.md`; and a program, `tools/zone.py`, with its tests in `ff9mapkit/tests/test_zone_tool.py`. This folder keeps
what stands behind them.

## What was read

On 2026-12-22, the whole record of the two zones made from scratch so far:

- Highgale Heights (`studies/aerie-campaign`): 247 commits, the plan, the style guide and fourteen briefs, every room's plan and
  scene, the script and its history, the balance plan, both procedures, the kit.
- Black Lantern Village (`studies/village-cave-campaign`): its README, handoff, plans, scenes and tools.
- What the owner said about both, in the sessions that built them.
- What the kit can do today (`ff9mapkit/docs/FORMAT.md` and the code), and what older skills already said.
- 18 places of the original game, measured from the install ([`stock/`](stock/)).

Reading it gave about 500 findings; the ones that change what a planner or builder does went into the skills. The Reedwake
Causeway (`studies/marsh-causeway`, a single test room on the branch `claude/field-design-sonnet-test-cbb6a5`) was left out at
the owner's wish.

## How the texts and the tool were checked

Eleven readers went through every skill, rule, reference and module, each with one part of it and the task of proving it wrong
at the source: the code, the engine, the commits, the game's own files. They reported 250 findings, 16 of them serious. Then
three more, after the corrections: one measured the original game's places again with code of its own (14 findings), one read
all pages in one go as somebody who had never seen them (30, one serious), and one *used* them, taking the example below from
its plan to wired rooms in a copy (22, five serious). Two more went over those corrections: one read every changed sentence
against its source (18, two serious), one used the tool again on the same rooms (33, two serious). Every finding was looked at
and mended or answered; the mends for these last two have tests and were not read again. The ones that changed the method:

- **Two doors on one spot under opposite flags are dead.** The first version recommended them for a room that comes back
  changed. The engine asks only the first zone that holds the player, open or shut (`EventEngine.TreadQuad`), and the kit tests
  the flag inside that zone's own function. The check now calls it an error in a ground plan, and `lint` warns
  of it in a room's file. The first way round it was a second door behind the first; then the kit was given the original game's
  own form, one door with a `later` row, and the plan, the check and the scaffold use that.
- **530 is Freya's and Steiner's height, not everybody's.** `zone.py sizes` reads any cast off the game's models.
- **A scene already has its second condition**: it can wait for one flag and carry another as its own. Only the people who stand
  there for it need a helper flag.
- **The art guard could be slipped past** (`--room=cave`), two zones started side by side were given the same flags, and flags
  in the game's own band passed without a word.
- **Stock places have fewer people than they seem to**: the first measurement counted one person again in every room and at
  every moment of the story.
- **What the pages promise about a room that already exists, only use can test.** A floor drawn again and not wired again, a
  camera changed afterwards, a door without its flag, a room taken out and the flags of all later rooms moved with it: the check
  was silent on all of these until somebody did them. It names them now.

Every finding that `tools/zonekit/checks.py` can make is provoked by a case in the tests, and a test fails when one is added
without a case. A new zone made in the tests is wired and drawn with the real room tools.

## The trial

Two requests, what is left on Highgale and a new glassworks town, were each planned twice, with these skills and without them.
Two readers judged each pair, in opposite order and without knowing which was which, by checking about 50 statements of each
plan at the source. All four would build from the plan made with the skills, "clearly", and found no serious mistake in one,
against one or two in each of the others. Both readers of the new town would rather have *played* the one planned without them.

The table, the mistakes and three of the plans are in [`trials/`](trials/README.md).
[`trials/glasswick/`](trials/glasswick/README.md) is the example to open before planning a zone: from one sentence of the
owner's to a plan a program can check and draw. [`trials/highgale-rest.md`](trials/highgale-rest.md) is a plan for the rest of
Highgale, with everything the readers corrected.

Two things came out of the trial and into the method: `zone.py sketch`, which began as one planner's own drawing of every room
as plain blocks through its camera; and the questions under *Is it a place to play?* in references/the-plan.md.

When the doors were changed over to `later` rows, three more went over that change: one planned a zone with it and changed their
mind five times, one tried to break the code, one read every changed sentence. Three others tried to refute what they reported.
Of 42 findings none was wrong altogether and five were half right. Most of the serious ones had one cause: the check judged the
doors of changed rooms without asking *when* the player comes to them. It walks the story now (`registry.stretches`), and
`ff9mapkit/tests/test_zone_doors.py` plays random towns door by door and compares.

Three others then went over that walk. One wrote a simulator of its own from the pages and played 5,000 random zones: it named
exactly the doors that the check names. What the three found lay outside the walk, 36 findings, three of them half right. The
serious ones: a story told half in the beats and half in `story.toml` (now one list, joined by the scenes' ids); a bed that ends
the night, called wrong; a flag that the plan and a room's file set in two places. And the plan had no place for a new room that
opens later: it has one now, `from` in that room's row.

Two more looked at what those cures had brought. One planned a drowned abbey from the pages, built its twelve rooms, trod on every
door and then made 164 small slips in it; the other told random stories, half in the beats and half in the script. Twelve
findings, one of them half right, all worked in. The one to remember: the check's own advice, to shut a door for a time, had
locked the party in for good, and nobody said so. Now it says until which flag, and once every room has its file it asks whether
the party can get from one beat to the next.

## The original game's places

`stock/stock_zones.py` measures them again from the install; `stock/rooms.tsv` is its output, one line a room. What a planner
should take from it is in planning-ff9-zones, references/stock-zones.md.

## Not proven

- **No zone has been built with this yet.** The first one will show what is missing.
- The order recommended in running-the-work.md differs from what both zones did in five places: the scene list comes before the
  blockout, the owner plays the blockout with its logic, two pilots are walked before the kit is frozen, later states are
  painted with their base room, and all rooms are reviewed side by side once. Those come from what their absence cost, not from
  having been tried.
- The scaffold's rooms have been wired, drawn without Blender, linted and (five of them) built, not rendered, deployed or
  walked. A door with a `later` row and a scene that names its arrival were walked on test rooms (30971 to 30973,
  `studies/later-doors`), not in a zone.
- The trial compared plans, not zones, and four of them. The skills were still being corrected while the second pair of planners
  read them.
- Rules marked in the references as one case rest on one room.

## Left to do

- **The room walk through a door that turns has not run in the game yet.** `walk_room.py` reads the `later` rows and walks such a
  door once for each turn; a test plays it against a stand-in for the game. The first room that gets such a door is the proof.
- **The fight simulator does not know Quina**: it has no formula for forks and no healer who casts White Wind.
- **Two `[[choice]]` menus on one spot leave one dead**, and `lint` says nothing.
- **Move the shared room tools to a neutral place.** A new zone now borrows them from Highgale's folder
  (`tools/zonekit/borrow.py`), which borrows from the village's, which borrows from `studies/field-painting/vivi-house`. Do it
  when no session is working on Highgale; only `borrow.py` then changes for the zones made in between.
- **Give the square rock beds a home in a shared kit.** They live as copies in eleven of Highgale's room scripts.
- **The layout probe draws everything at height 0** (`tools/field_layout_probe.py`), so its off-screen warnings are wrong on a
  room with levels.
- **`lint` and `build` repeat one line for each look-at without words** ("[[event]] needs at least one action") **and do not say
  which row**, nor which `[[gateway]]` lacks its `to` (`ff9mapkit/ff9mapkit/build.py`).
- **Lint calls a camera steeper than 50 degrees or looking up unlike the game's** (`ff9mapkit/ff9mapkit/scene/cam.py`,
  `pitch_warning`; also said in `studies/aerie-campaign/blockout/rooms.py`). Measured over all 674 backgrounds, 207 are outside
  0 to 50.
- **`lint-campaign` sees no doors in Highgale**: its `campaign.toml` has no `[[edge]]` rows. `zone.py rooms` writes them for a
  new zone.
