---
name: planning-ff9-zones
description: Plan a themed zone of connected original rooms for FF9 (a village, a cave, a monastery and the path to it) before anything is built, and run the work that follows. Use when the user describes a setting for a new area, town, dungeon or campaign of from-scratch rooms and wants concept, story beats, rooms, cameras or an order of work; asks what is left on a zone such as Highgale Heights or Black Lantern Village; wants rooms handed to several agents; or for `tools/zone.py` (`new`, `check`, `rooms`, `status`, `builders`) and a `studies/<zone>/zone.toml`. Covers making a theme out of one physical fact, the room table as data a program checks (gaps one could jump, things the game's window never shows, narrow pockets, doors past a later state, a boss far from a save), what a room can and cannot do in the kit, fights and rests, how real FF9 places are laid out, what the owner decides and how to ask, when to stop polishing. To build or paint one room see `building-ff9-zone-rooms`; for its script and scenes see `writing-ff9-zone-stories`; to fork real fields see `building-ff9-campaigns`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Planning a zone

A zone is one place made of ten or so connected rooms, drawn from scratch, with its own look, people, story and fights. There
are two: Black Lantern Village (`studies/village-cave-campaign`, 11 rooms, finished) and Highgale Heights
(`studies/aerie-campaign`, 14 rooms and four later states, painted, its story still being wired). Copy Highgale for the way
a place is thought out; both for the way a room is made.

What they cost is on record, and most of what was built twice was decided on paper: a gap a person could jump, a subject the
game's window never shows, a story with an easy way out, a night scene in a sunny room. So the plan is data, and a program
checks it before the first room exists.

## Start

```
py tools/zone.py new mill-valley --title "The Mill Valley" --prefix MV     # README.md and zone.toml, with free ids and flags
py tools/zone.py check studies/mill-valley                                 # every fault it can see; run it after every change
py tools/zone.py rooms studies/mill-valley                                 # after the owner agrees: files for each room, ready to wire
py tools/zone.py status studies/mill-valley                                # how far each room is, read from its files
py tools/zone.py builders cliff                                            # which shared Blender builders exist
```

On a zone that is already going, run `status` and `check` before reading any document (the hand-written status lines in the older
READMEs are out of date), then follow *Picking up a zone half-way* in [running-the-work.md](references/running-the-work.md).

## The order

1. **Ask at most four things**: when it is set, who the player walks as, what the threat is, how large. Then how hard the fights
   should be and which model does the art; neither carries over from the last zone.
2. **Find the one physical fact the place rests on**, and let every group's buildings, tools and habits answer it. Put the secret in
   things. Write three or four laws that hold in every room.
3. **Check the premise against the original game's text**, with a field id beside each fact.
4. **Beats**, one row each: room, who leads, hour, flags. For every plan a character makes: why do they not just do the simple
   thing?
5. **Rooms**, all of them, later states too, with what each picture must show, every gap in persons, and every two rooms that see
   each other.
6. **Check, then show the owner** one page: the place, the beats, the table, what has never been built before, at most four
   questions with your suggested answers.
7. **Build in the order of [running-the-work.md](references/running-the-work.md)**: scratch rooms, scene list, blockout, the owner
   plays it, briefs, two pilots, the rest, one review, lines and scenes.

Steps 2 to 5 in full, with Highgale as the example: [the-plan.md](references/the-plan.md).

## What a plan must settle, because it was dear to settle later

- A person is **530** units tall. Doors are 620 high and more, ways 200 wide and more, and a gap nobody may cross 1,060 and more.
- The game shows **224 of 448 rows** of a picture, following the walker; no sky on the usual cameras; only faces that look south.
- **One leader a room, one hour a room, one flag a row.** Who stands in a room is read once, when it loads.
- **A save next door to every boss.** Fights at named spots: three rooms of walking give less than one random fight a crossing.
- **Two zones' ids or flags never meet.** One block of ids for rooms, later states, battles and test rooms together.
- **The owner sees the scale early**: the blockout, with people standing in it, before any room is painted.

## What a program cannot tell you

Whether anyone would want to walk there. Before you show a plan, answer in a sentence each: What will the player remember? What
do they know at the end that they could have guessed at the start? Which room is the one it was all for, and does it get the best
view, the most open floor and the most time? Which room could be cut?

## Boundary

This skill owns the plan, the order of work and what the owner is asked. It does not own how a room is made
(`building-ff9-zone-rooms`), lines and scenes (`writing-ff9-zone-stories`), spacing and facing (`laying-out-ff9-fields`), TOML keys
(`ff9mapkit/docs/FORMAT.md`), battles (`authoring-ff9-battles`), deploying (`deploying-ff9-mods`), or places made of forked fields
(`building-ff9-campaigns`). Do not use `studies/marsh-causeway` as an example: the owner asked for that.

## Additional resources

| Open | When |
|---|---|
| [references/the-plan.md](references/the-plan.md) | making or changing a plan |
| [references/what-was-done-twice.md](references/what-was-done-twice.md) | before the plan is agreed, and before each stage |
| [references/what-a-room-can-do.md](references/what-a-room-can-do.md) | the plan wants a jump, a lever, a lift, a crowd, a flag that moves |
| [references/fights-and-rests.md](references/fights-and-rests.md) | placing and tuning fights, bosses, saves, shops |
| [references/stock-zones.md](references/stock-zones.md) | how many rooms, doors, people and finds a real place has |
| [references/running-the-work.md](references/running-the-work.md) | handing out rooms, asking the owner, deciding to stop |
| `tools/zonekit/templates/zone.toml` | what a key of the plan means |

Memory: [[project-ff9-highgale-heights-campaign]], [[project-ff9-hollowmere-blockout]], [[feedback-campaign-art-model-split]],
[[feedback-campaign-balance-by-simulator]].
