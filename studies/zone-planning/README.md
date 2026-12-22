# Planning zones: where the method comes from, and what is not proven

The method itself is in three skills, `.claude/skills/planning-ff9-zones`, `building-ff9-zone-rooms` and
`writing-ff9-zone-stories`; three rules that load with a zone's files, `.claude/rules/zone-work.md`, `zone-scripts.md` and
`highgale-heights.md`; and a program, `tools/zone.py`, with its tests in `ff9mapkit/tests/test_zone_tool.py`. This folder keeps what
stands behind them.

## What was read

On 2026-12-22, the whole record of the two zones made from scratch so far:

- Highgale Heights (`studies/aerie-campaign`): 247 commits, the plan, the style guide and fourteen briefs, every room's plan and
  scene, the script and its history, the balance plan, both procedures, the kit.
- Black Lantern Village (`studies/village-cave-campaign`): its README, handoff, plans, scenes and tools.
- What the owner said about both, in the sessions that built them.
- What the kit can do today (`ff9mapkit/docs/FORMAT.md` and the code), and what older skills already said.
- 18 places of the original game, measured from the install ([`stock/`](stock/)).

Reading it gave about 500 findings; the ones that change what a planner or builder does went into the skills, each checked again at
its source. `studies/marsh-causeway` was left out at the owner's wish.

## What was measured for it

**The checks in `tools/zone.py`** were tried on plans whose answer is known:

- The Offering Shrine's plan before its floor was cut (`d992b429e`) has two pockets that trapped a walker in the game. The first version
  of the narrow-way check found nothing there, because it asked how wide a way is; the one in use asks how far a walker can push
  past the last place with room to turn, and finds both.
- The game's window agrees with `artpass/art.py window` to 0.05 of a game pixel over 96 points in four rooms.
- Every other check is held by a test that breaks one thing in a sound plan and expects that finding.
- A made-up zone of six rooms went from `zone.py new` through wiring, cameras, the drawing without Blender, the window table, lint and
  `lint-campaign --graph` with nothing written by hand.

**The original game's places**: `stock/stock_zones.py` measures them again from the install; `stock/rooms.tsv` is its output, one line
a room. What a planner should take from it is in planning-ff9-zones, references/stock-zones.md.

## Not proven

- No new zone has been made with this yet. The first one will show what is missing.
- The order recommended in running-the-work.md differs from what both zones did in three places: the owner plays the blockout with its
  logic, two pilots are walked before the kit is frozen, and all rooms are reviewed side by side once. Those come from what their
  absence cost, not from having been tried.
- The scaffold's rooms have been wired, projected and linted, not rendered in Blender, deployed or walked.
- Rules marked in the references as one case rest on one room.

## Left to do

- **Move the shared room tools to a neutral place.** A new zone now borrows them from Highgale's folder (`tools/zonekit/borrow.py`), which
  borrows from the village's, which borrows from `studies/field-painting/vivi-house`. Do it when no session is working on Highgale;
  only `borrow.py` then changes for the zones made in between.
- **Give the square rock beds a home in a shared kit.** They live as copies in eleven of Highgale's room scripts.
- **The layout probe draws everything at height 0** (`tools/field_layout_probe.py`), so its off-screen warnings are wrong on a room with
  levels.
- **Lint calls a camera steeper than 50 degrees or looking up unlike the game's** (`ff9mapkit/ff9mapkit/scene/cam.py`, `pitch_warning`; also
  said in `studies/aerie-campaign/blockout/rooms.py`). Measured over all 674 backgrounds, 207 are outside 0 to 50.
- **`lint-campaign` sees no doors in Highgale**: its `campaign.toml` has no `[[edge]]` rows. `zone.py rooms` writes them for a new zone.
