---
name: planning-ff9-zones
description: Plan a themed zone of connected original rooms for FF9 (a village, a cave, a cliff monastery) before anything is built, and run the work that follows. Use when the user describes a setting for a new area, town, dungeon or campaign of from-scratch rooms and wants concept, story beats, rooms, cameras or an order of work; asks what is left on a zone such as Highgale Heights or Black Lantern Village; wants rooms handed to several agents; or for `tools/zone.py` (`new`, `check`, `sketch`, `rooms`, `status`) and a `studies/<zone>/zone.toml`. Covers theme from one physical fact, the room table as data a program checks (gaps one could jump, things the game's window never shows, narrow pockets, doors past a later state, a boss far from a save), what a room can do, fights and rests, how the game lays places out, what to ask the owner, when to stop polishing. To build or paint one room see `building-ff9-zone-rooms`; for scenes and lines see `writing-ff9-zone-stories`; to fork real fields see `building-ff9-campaigns`.
---

> Thin router — link the canonical doc (Layer 3) and the memory recipe (Layer 2); do NOT recopy opcode tables, TOML schemas, or coast laws — those live once in docs/ and memory/ and would rot if forked here.

# Planning a zone

A zone is one place made of ten or so connected rooms, drawn from scratch, with its own look, people, story and fights. There
are two:

- **Highgale Heights** (`studies/aerie-campaign`): 14 rooms, all painted. Its four later states, the fights on its path and most
  of its scenes are still to build. Copy it for the way a place is thought out.
- **Black Lantern Village** (`studies/village-cave-campaign`): 11 rooms, painted, played through once by the owner. Their notes
  2 and 3 on its boss are answered on two branches that were never merged (`zone.py status` names the commits), so do not deploy
  HM_LAIR or HM_WARDEN from master.

What they cost is on record, and most of what was built twice was decided on paper: a gap a person could jump, a subject the
game's window never shows, a story with an easy way out, a night scene in a sunny room. So the plan is data, and a program
checks it before the first room exists.

## Start

From the repo root:

```
py tools/zone.py new mill-valley --title "The Mill Valley" --prefix MV     # README.md and zone.toml, with ids free here and in the game, flags free here
py tools/zone.py check studies/mill-valley                                 # run it after every change
py tools/zone.py sketch studies/mill-valley                                # every room as plain blocks through its own camera, on one sheet
py tools/zone.py rooms studies/mill-valley                                 # after the owner agrees: files for each room, ready to wire
py tools/zone.py status studies/mill-valley                                # how far each room is, read from its files
py tools/zone.py sizes vivi quina old_man                                  # how tall and wide the cast is, off the game's models
py tools/zone.py builders cliff                                            # which shared Blender builders exist
```

`.claude/rules/zone-work.md`, and `highgale-heights.md` for Highgale, load by themselves only when a zone's file is opened with
the Read tool: read them yourself if you work with `cat` and `sed`.

On a zone that is already going, run `status` and `check` before reading any document (the hand-written status lines in the
older READMEs are out of date), then follow *Picking up a zone half-way* in
[running-the-work.md](references/running-the-work.md).

## The order

1. **Ask in one round, four questions at most, each with your suggestion**: whatever the request leaves open of when it is set,
   who the player walks as, what the threat is, how large, how hard the fights should be, and which model does the art. The last
   two never carry over from another zone.
2. **Find the one physical fact the place rests on**, and let every group's buildings, tools and habits answer it. Put the
   secret in things.
3. **Check the premise against the original game's text**, with a field id beside each fact.
4. **Beats**, one row each: room, who leads, hour, flags. For every plan a character makes: why do they not just do the simple
   thing? Then three or four laws that hold in every room.
5. **Rooms**, all of them, later states too, with what each picture must show, every gap in persons, and every two rooms that
   see each other.
6. **Check, sketch, then show the owner** one page: the place, the beats, the table, the sheet of rooms, what has never been
   built before, at most four questions with your suggested answers.
7. **Build in the order of [running-the-work.md](references/running-the-work.md)**: scratch rooms, scene list, blockout, the
   owner plays it, briefs, two pilots, the rest, one review, lines and scenes.

Steps 1 to 6 in full, with Highgale as the example: [the-plan.md](references/the-plan.md).

## What a plan must settle, because it was dear to settle later

- A person is **530** units tall if the cast is Freya and Steiner; measure any other (`py tools/zone.py sizes vivi quina`).
  For 530, doors are 620 high and more, ways 200 wide and more, and a gap nobody may cross 1,060 and more.
- The game shows **224 of 448 rows** of a picture, following the walker; no sky on the usual cameras; only faces that look
  south.
- **One leader a room, one hour a room, one flag a row.** Who stands in a room is settled when it loads.
- **A door to a room that comes back changed stays one door.** The plan names the room it leads to first and needs no second
  door; in the game it has a `later` row. Of two doors on one spot one is dead: the engine asks only the first zone that holds
  the player, open or shut.
- **A save next door to every boss.** Fights at named spots: three rooms of walking give about one random fight a crossing at
  the highest rate there is.
- **Two zones' ids or flags never meet.** One block of ids for rooms, later states, battles and test rooms together.
- **The owner sees the scale early**: the blockout, with people standing in it, before any room is painted.

## What a program cannot tell you

Whether anyone would want to walk there. Before you show a plan, answer in a sentence each: What will the player remember? What
do they do here that they could do nowhere else, and does the place's one fact change how they walk? Who is there to lose? What
do they know at the end that they could have guessed at the start? Which room is the one it was all for, and does it get the
best view, the most open floor and the most time? Which room could be cut?

## Boundary

This skill owns the plan (premise, beats and rooms of a zone that is not built yet), the order of work and what the owner is
asked. It does not own how a room is made (`building-ff9-zone-rooms`), scenes, lines and holes in a story that is written
(`writing-ff9-zone-stories`), spacing and facing (`laying-out-ff9-fields`), TOML keys (`ff9mapkit/docs/FORMAT.md`), battles
(`authoring-ff9-battles`), deploying (`deploying-ff9-mods`), or places made of forked fields (`building-ff9-campaigns`). Do not
take the Reedwake Causeway (`studies/marsh-causeway`, on another branch) as an example: the owner asked for that.

## Additional resources

| Open | When |
|---|---|
| [references/the-plan.md](references/the-plan.md) | making or changing a plan |
| [references/what-was-done-twice.md](references/what-was-done-twice.md) | before the plan is agreed, and before each stage |
| [references/what-a-room-can-do.md](references/what-a-room-can-do.md) | the plan wants a jump, a lever, a lift, a crowd, a flag that moves |
| [references/fights-and-rests.md](references/fights-and-rests.md) | placing and tuning fights, bosses, saves, shops |
| [references/stock-zones.md](references/stock-zones.md) | how many rooms, doors, people and finds a real place has |
| [references/running-the-work.md](references/running-the-work.md) | handing out rooms, asking the owner, picking up a zone half-way, deciding to stop |
| `tools/zonekit/templates/zone.toml` | what a key of the plan means |

A whole plan made this way, to look at first: `studies/zone-planning/trials/glasswick/` (its sheet of rooms is `sketch.png`).
Where all this comes from, and what is not proven: `studies/zone-planning/README.md`. Memory: [[project-ff9-zone-planning]],
[[project-ff9-highgale-heights-campaign]], [[project-ff9-hollowmere-blockout]], [[feedback-campaign-art-model-split]],
[[feedback-campaign-balance-by-simulator]].
