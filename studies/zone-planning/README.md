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
  the flag inside that zone's own function. The check now calls it an error, and the scaffold puts one door behind the other.
  Built and read, not yet walked in the game.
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
  walked. The second door behind the first has not been walked either.
- The trial compared plans, not zones, and four of them. The skills were still being corrected while the second pair of planners
  read them.
- Rules marked in the references as one case rest on one room.

## Left to do

- **A door with a second destination under a flag**, as the original game builds it: one zone, one function, an if. Then no
  strip behind another is needed. What `import` writes for a real room's branched door, and what `lint` advises for it ("gate
  each", FORK_FIDELITY.md, 2), are two gated doors on one spot, of which one is dead by the same rule; the same change would
  mend that. Highgale needs it, or a walk of the strips, before its first later room.
- **A scene that closes with a warp cannot say where the party arrives.** `then_warp` takes a field id only, though the function
  behind it takes an entrance (`event.warp`): the party lands where the last door they used points. Both plans of the trial's
  second pair, and Highgale's rest (after S15, S17, S20, S23 and S27), chain scenes from room to room and need it.
- **The fight simulator does not know Quina**: it has no formula for forks and no healer who casts White Wind.
- **`[ate]` rows take a flag's number only**: with a name `lint` passes and `build` stops (`_FLAG_SECTIONS` in
  `ff9mapkit/ff9mapkit/flags.py`). Two `[[choice]]` menus on one spot leave one dead, and `lint` says nothing.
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
