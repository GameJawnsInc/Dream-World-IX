# What was done twice

The large pieces of work that Highgale Heights (14 rooms) built and then did again, and two from Black Lantern Village
(11 rooms), with the first step at which each could have been seen. Read section 2 while you plan, 3 before the blockout,
4 before the briefs, 5 before and during the art passes, 6 before the script: most of the cost sat in decisions that were
cheap on paper. File paths are under `studies/aerie-campaign/` unless they say otherwise. "The check" is
`py tools/zone.py check`.

Contents: 1. The pattern. 2. Decided in the plan. 3. Decided in the blockout. 4. Decided in the brief. 5. Decided in the
art passes. 6. Decided in the story and the wiring. 7. What the automatic checks said meanwhile.

## 1. The pattern

- Scale, gaps and views come from the room plan, and were found at the first render or, for doors, after seven passes.
- A fault found in one room was in the others too. The gorge was corrected on 2026-12-10; the same fault in the next
  cave was found a day and a half later, with its art already drawn. When one room is corrected, search every other plan
  for the same fault that day.
- The rule often existed and nothing enforced it. The style guide had a table of sizes from the first day; twelve rooms
  broke it for twelve days (`brief/STYLE.md`, *Sizes*; `70db5f329`).
- The owner found scale three times by looking. Agents had seen it in single rooms on the first day and wrote it down
  (`32313e88c`; STYLE.md: several blockouts "drew props against a smaller person"), and nobody then held the other rooms
  against the table.

## 2. Decided in the plan

| What was wrong | What it cost | Who found it | First step that could have seen it |
|---|---|---|---|
| The gorge between two rooms was 670 across: a person is 530, so it looked like a jump. Each plan had fitted the far side onto its own canvas | the gorge redrawn, one room moved to a wide canvas, two lays of one place (`fb72f4361`, `ac3f3485b`, `b31111065`) | the owner, on the first test render | the plan: a `[[gap]]` row; the check |
| The crack under the plank was 400 across: the same fault | floor, plank, hoist, lever and a look-at zone moved after the art was drawn (`f234f383f`) | the owner | the same |
| The setting's date and its Mist contradicted the original game | 8 files, three briefs, the script; phrases still being found ten days later (`18f3476c8`, `7de1b7c6e`) | the owner, reading the script | the premise: look up each fact the plan leans on |
| The main turn of the story was a signal nobody at the far end could read, when Freya could simply walk back | five scenes drafted again, and a new character to carry them (`71c9929a1`) | the owner, twelve days in | the beats: "why do they not just ...?" for every plan a character makes |
| Nobody owned who leads in a room. One room set the player's model, thirteen did not, and drew Zidane | every room's file; four days of walks with the wrong person (`9f51abac0`) | the owner, walking | the plan: a leader column; the check reads the files |
| Scenes set at night, in rooms painted in the afternoon | the script moved into one afternoon (`92f4acf63`) | a session reading both | the beats: an hour for each, and one hour a room; the check compares them |
| Twelve random fights were planned over three rooms that give about one a crossing at the highest rate there is | two agreed sections of the balance plan amended (`aec74e414`, `c21944373`) | a simulation | the room table: nothing starts in the first 2,400 units after a door, so a room 3,200 to 4,300 long gives 0.1 to 0.3 of a fight ([fights-and-rests.md](fights-and-rests.md)) |
| Later-state rooms were promised and not scheduled | six scenes have nowhere to play, and two more (S16, S22) end by moving the party into a room that does not exist | the session that wrote the script, a day in | the plan: each is a row with its own id; the check says which doors must lead to it |
| Both bosses stood several rooms from a save | a third save moogle, proposed and still to be placed in a finished picture (`BALANCE.md`, *What a wipe does*) | the balance work | the room table: a save next door; the check |
| Rooms that show each other were built in play order, so the first drew a guess of the second | rows in the brief naming which room changes, then redraws (`69d52bb0c`) | review | the plan: a `[[pair]]` row that says which is drawn first |
| "Red means Alexandria" was decided in the brief, when all fourteen rooms were blocked out; seven of them had red cloth | taken out again in those rooms' art passes | the brief | the plan: laws of meaning come before the first room |

## 3. Decided in the blockout

| What was wrong | What it cost | First step that could have seen it |
|---|---|---|
| The Signal Tower's subject, a mirror, was outside what the game shows from anywhere on the floor. All 22 of its checks were green | the room rebuilt 17 minutes later (`32313e88c`) | the plan: a `[[show]]` row. The game shows 224 of 448 rows, following the walker |
| The Bell Loft's subject, a day later: the far tower was cut off at the telescope | two finals and ten tests (`acc323c52`) | the same |
| Doors 400 to 450 high, an awning at 470, beds 192 long; stoves, seats and levers too high | all fourteen rooms rendered and walked again, over six hours (`70db5f329`) | the blockout: a person of 530 stood at every door, rail, seat, bed and roof edge |
| Half the front pieces were missing: 27 planned, 54 in the end | rewires in ten rooms, and 1,716 of 5,477 floor spots flagged in the first (`83a7fdc26`) | the end of the blockout: the occlusion audit, one command |
| The village's front pieces were cut as one flat layer each, so Zidane's head and body showed through a tall stalagmite | five finished rooms cut again in depth slices (`87d2ca92b`, `acd95d28f`); every room since is sliced | the first room with a tall front piece: stand behind it in the game |
| A person answered the press meant for the thing beside them | a test point moved, an overlap left standing (`a28ffda34`, `720235686`) | the plan: look-at zones 400 and more from anybody who talks; the check |
| A crashed Blender scene left the last render in place, and the old picture was cut as new | caught by hand on the seventh room (`eb912ee1b`) | the runner now refuses a stale render |

## 4. Decided in the brief

- **Light the one sun cannot give, and things the window cuts.** Most of the fourteen briefs asked for at least one: sun
  through arches that face north, light gathered on a wall in its own shade, a sky from a camera that looks 28 degrees
  down. Each cost tests, some a final. The briefs were written half an hour after the last blockout; the tool that prints
  the window came a day later. Cases and the arithmetic: `building-ff9-zone-rooms`, references/style-and-briefs.md.
- **The one thing every room shares was judged in words.** The sea of Mist read as snow in the first pilot, pink in the
  second, snowballs in the fourth room, drifts in the fifth; then it was made so quiet that nine rooms had one flat field;
  then the swells came back as boulders. Earliest cure: one patch of it, through each camera and each color grade, at the
  game's size, before the first room.

## 5. Decided in the art passes

- **A kit frozen after one room.** The first pilot's rock drew beds that read as pillows at the game's size. It was plain
  in the first picture. The pilot's review looked at color and Mist only; 22 of the 70 later room-passes worked on rock,
  and the cure lives as copies in eleven room scripts, not in the kit. Judge two pilots with different cameras in the
  game, mend the kit, then freeze it.
- **Rendering without the tools.** The first five art passes took 106 to 190 minutes from commit to commit, and each was
  sent back once, for 33 to 83 more. The Shrine, the first room with both the dry run and the window table, still took
  150 and was sent back. The last six took 45 to 75. Six of the last nine rooms were accepted the first time.
- **Finals spent before the walk.** The Bell Loft spent its last on a seam, and the walk afterwards found the subject
  missing (`720235686`). Walk a test plate first.
- **Polishing on.** Five polish passes, 70 room-passes, 77 finals, about 21 hours of machine time. They made about 15
  faults of their own: ten the next pass mended, and five were left for the scale pass. Nobody played in between, and the
  owner's first remark afterwards named what all of them had missed. The stopping rule this gave:
  [running-the-work.md](running-the-work.md).
- **A pass that touches the floor makes its own traps.** The scale pass's new rock left two pockets at the Shrine, 125 and
  160 wide, that a walker enters and cannot turn round in: the floor cut twice, two rooms rendered again (`9d99a3915`).
  Run the check after every change of floor.

## 6. Decided in the story and the wiring

- **Lines before voices.** The first draft gave two characters of the original game a banter they never have. A study of
  their real lines came after 27 scenes were drafted (`a5c9be78c`). Then the owner rewrote the first half themselves
  (`c6e2c754a`), and the second half was rewritten to match (`92f4acf63`).
- **A clue the plot needs, made optional, then cut, then brought back** (`db77cfa45`, `6eb4d5b7f`, `c974e4ccf`). Before
  deleting a scene, name what it tells and move that somewhere.
- **Look-at texts written with the blockout and never read again.** Nine in eight rooms disagreed with the finished
  picture (`cfd9efb3a`, `ea5c816a8`, `873caab2f`).
- **Checks that could not fail.** The walk accepted any text as the answer to a press, and a height with either sign
  (`a28ffda34`, `1766c81bd`). Break a new check once before believing it.
- **Of the village's six playthrough notes five were about behavior** and one about a boss with another body in battle,
  none about the painted pictures: a choice list that typed itself slowly, a boss one could walk up to and chat with, a
  boss who stood there after losing, a fight that could be repeated. They came after two art passes on every room
  (`studies/village-cave-campaign/HANDOFF.md`). Have the owner play the zone as a blockout with its logic before it is
  painted.

## 7. What the automatic checks said meanwhile

They were green. Seams, occlusion, lint, the palette check and the walk passed before and after nearly every fault above.
They keep a room from breaking. None of them says that a room is right, and no report should use them to say so.
