# A zone's style guide and its room briefs

Open this to write the guide all rooms follow (section 1: items 1 to 5 with the plan, the rest after the blockouts)
and each room's brief, and to strike out what the camera, the sun or the game's window rules out before any render.

In the evidence, "README" with a room's name is that room's section of `studies/aerie-campaign/README.md` (Highgale
Heights); `brief/`, `artpass/` and `blockout/` are beside it; "Village" is `studies/village-cave-campaign/README.md`
(Black Lantern Village). North is into the picture. Rows are game pixels down a canvas of 448; the game shows 224.

Yours are `studies/<zone>/brief/STYLE.md` and `studies/<zone>/brief/<key>.md`; the tools look for the briefs there. The
"real rooms" of this page are `mood` in `zone.toml` and in the tools.

Contents: 1. What the style guide settles. 2. What one sun gives each side of a thing. 3. A room brief, part by part.
4. The checks before a brief is handed over. 5. One brief in short form.

## 1. What the style guide settles

Items 1 to 5 belong in the plan, because the blockouts are built to them (the fact and the laws in the README, the sun in
`zone.toml`, the wind in `artpass/kit.py`, the sizes in the README's *Sizes*); write the rest when the blockouts stand,
before the first painted room. Highgale's guide is `brief/STYLE.md`, 312 lines. Copy its form and not its numbers: it
still has a person at 560 (530), a window of "roughly 150 rows above their feet" (there is no fixed number:
`artpass/ARTPASS.md`, *Found on the Bell Loft*), doors of 420 by 720 (the monastery's were built 400 to 420 by 680 to 880,
the camp's and the caves' 300 to 340 by 620) and a great bell of 900 (built 600). When a room proves one of yours wrong,
correct it in the same commit. The village had no guide, and the second reviews of its eleven rooms found no plan of light
and dark in nine (Village, *Follow-up pass*).

1. **The place's one physical fact, and each side's answer to it**: its stone, cloth, rope, walls, plants, habits, and
   what it lacks ([the-plan.md](../../planning-ff9-zones/references/the-plan.md)). Highgale's is a dry wind: the
   monks' side combs water out of fog with nets, the deserters' side lives behind reed windbreaks. So one object can
   say who was there: tarred rope on the monks' pale posts says that soldiers rigged the pulley (`brief/shrine.md`).
2. **The laws: three or four sentences that hold in every room.** For each: the sentence, the story's reason, where it
   starts and stops, the one place it breaks on purpose, how it is checked. Highgale's best is that red belongs to
   Alexandria: west of the Roost it appears once, on a far pennant, and it is counted in the game's frames (README,
   The Roost). It came after the blockouts, which had a third of the prayer flags red. What no guide says gets broken:
   in the village only the inn is lit, and two huts had lit windows (Village, Pond Lane, North Gate).
3. **One sun for every outdoor room and every window**: the way its light travels, what it gives each facing (section 2),
   and how far a room may tilt its height (10 degrees at Highgale; nobody turns its direction; a new zone's `kit.sunlight`
   has no `lift=` until you add it). The Rain Hall, the Windpipe and the Captain's Quarters were blocked out with suns of
   their own, and the art pass could use none of them. The blockout scenes that `zone.py rooms` writes, and a new zone's
   `artpass/kit.py`, read the sun from `zone.toml` as they run; `S.sun()` with nothing in it is the village's, and
   BUILDING.md's line is Highgale's.
4. **The wind, 45 degrees or more off the sun's way, and where it stops.** Highgale's blows the way the light travels,
   so every flag is edge-on to the sun: pennants came out near black (`#560107`, README, The Drill Yard) and had to be
   made to glow. A little is not enough: the Signal Tower's wind was turned 22 degrees, and its flags were still a quarter
   as bright as the ground. Under Highgale's sun a pennant takes 0.21 of it at 20 degrees off, 0.30 streaming due east, no
   more than a south wall, and 0.44 at 45 (arithmetic); one turned further north than the light shows its dark side. A new
   zone's `kit.py` turns its `WIND` 45 degrees to the lit side. Indoors, things hang plumb.
5. **Sizes for the zone's own people** (the table in [SKILL.md](../SKILL.md) is for 530), and when they are checked:
   `people.py` on the blockout and on the first test render. No step compared Highgale's rooms with its table: sizes were
   wrong in twelve of fourteen, and all were rendered again (README, each room's *scale pass*; 70db5f329).
6. **The palette as things look in the light**, kept as data the builders import (`PAL` in `artpass/kit.py`). The
   material's own color is another one: the palette's beige used for the rock itself came out ochre, and was right
   with a third of the sun's warmth taken out (README, The Cloister Terraces). Give each room of pale stone one
   strongly colored thing of real size: the Lift Landing had none and stayed gray (README, The Lift Landing, *Weak*).
7. **The reserved color, and what can drift into it**: which color, for whom, where it is first met close. Clay jars
   came out vivid orange, and saffron cloth goes orange under lamps (README, The Cloister Terraces, The Rain Hall).
8. **What surrounds the zone, and what it must not be mistaken for.** Words and numbers were not enough: Highgale's guide
   gave the Mist below it three colors and a warning against snow, and it still came out as snow (4a6397825), pink-gray
   (ec565af0b), a heap of snowballs (365780727) and then, made quiet, one flat field in nine rooms (README, *stronger
   pass*). Prove a patch of it at the game's size, through each camera and each color grade the zone will use, before the
   first room is painted: the pink came from the grade alone (advice, not tried).
9. **The real rooms each room is graded against**: three, chosen for light and color and not for subject, and about
   equally bright, unless the room itself runs from dark to light (the Windpipe's three do, on purpose). The village's Old
   Road came out one dull green because its three were two night forests and a village (one case: Village, Old Road,
   *Follow-up pass*).
10. **Who makes the shared pieces first**: one pilot room for each side, walked by the owner before the others; then,
    first of the rest, one room of the ground between, which Highgale's guide forgot (the Flag Stair had to build its
    floors, steps and way-marks, and the Long Ledge its cliff). Rooms that share one place are made together.
11. **In a line each**: the floor is the readable middle, and no large surface is the brightest thing; what changes
    along the path (Highgale dries out from west to east); which rooms show each other, and which of the two changes;
    what a later state takes apart; what will move (`studies/drawn-motion/PLAN.md`).

## 2. What one sun gives each side of a thing

Write the sun as the way its light travels, (east, north, up), with length 1. Highgale's is (0.55, 0.30, -0.78): from
the west-southwest, 51 degrees up. For any sun (e, n, u) a floor takes -u of its light, a wall facing west e, south n,
east -e and north -n, and a wall between two of these 0.71 times their sum; zero and less is shade. Highgale's gives a
floor 0.78, west 0.55, south 0.30, southwest 0.60, and southeast, east and north nothing.

- **Shadows** reach 0.80 of a thing's height, 0.71 of it east and 0.38 north (for another sun, e and n over -u). With
  the sun lowered 10 degrees they reach 1.14.
- **Openings** let the sun in only on the sides it lights, here west and south. The patch lands as far east and north
  of the opening as a shadow of that height would, less what the wall's thickness takes.
- **List which way each room's subject faces before choosing the sun.** Thirteen of Highgale's cameras look north, so
  what the player sees faces south, or is a flank that faces east. The gate's wall took 0.30 and the hull's flank nothing:
  both needed an extra light and paint 25 to 30 percent lighter (README, The Drill Yard; `artpass/ARTPASS.md`, *Found on
  the Spur Gate*). A sun of (0.50, 0.50, -0.71) would give south and west 0.50 each, and that flank still nothing: turn
  such a thing toward the light (arithmetic, not tried).
- A room whose camera looks another way turns the sun and the wind with it (README, The Signal Tower).

## 3. A room brief, part by part

Fifty to seventy lines, in this order. *Seen from* and *Texts* are parts that Highgale's fourteen briefs lacked.

| Part | What it is for |
|---|---|
| Header line | key, camera, floor heights, the three real rooms, which grade, and whether it is a pilot or one of a pair |
| The room | two to four sentences: what it is, what happens here, what it should feel like |
| What the picture must say | three or four story facts, each beside the thing that shows it |
| Keep | floor heights, front pieces by number, people, look-at spots, markers, and the floor that must stay empty and for which scene (`brief/cabin.md`). Look for faults in it first: the Windpipe's kept a crack 400 wide, which a person could jump |
| Seen from | for each of the first five changes, its rows on the canvas and the standing places that show it whole. Without it ten art passes each had to work it out |
| Light | where the light gathers and why this sun puts it there; what is dark and what shades it; the one warm point; what breaks up the largest pale surface |
| Change, most important first | six to twelve things, each as what the blockout has, why that is wrong, what it becomes. A room gets three final renders (`artpass/ARTPASS.md`, step 3), so the order decides what is never reached |
| Texts | the look-at lines and spoken lines that name something in the picture |
| Only where they apply | a lit subject for each screenful of a wide room; what moves and what is behind it; what a later state takes apart; which room of a pair draws the shared place |
| Leave out | three or four lines: placeholders, broken laws, wrong plants, and where detail would never be seen |

## 4. The checks before a brief is handed over

Put every ranked item and every sentence about light through these. Highgale's briefs were written a day before the
window could be printed as a table (bf6f8cc71, 4dda3d64e). **Ten of the fourteen asked for light that this sun does
not give where they asked for it, and nine asked for something that the window or the canvas cuts:**

| Brief | Light it cannot have there | What the window or the canvas cuts |
|---|---|---|
| Bell Loft | three patches of sun through arches that face north | cumulus (this camera has no sky); the carved keystones, over row 19 |
| Flag Stair | the post's shadow on the lowest level: it falls on the middle one | the Mist "far down": at 1,875 below the path almost none of it is on the canvas (built 1,100 below) |
| Long Ledge | "the whole face is lit": the wall behind the planks faces southeast, and shaded them until it was rebuilt as a terrace | Mist along the bottom (rows 363 to 447 are never shown); sky |
| Offering Shrine | light gathered on the saddle, the lower shelf in shadow: both lie open to the sun | |
| Roost | the wall over the shelf in shade: it faces south with nothing before it | the great nest on a pillar of 1,100 (built 820) |
| Watch Steps | the winch ledge half in shade: nothing stands between it and the sun | |
| Spur Gate | light gathered on the gateway: nothing shades the ground around it | the Signal Tower and the forge's smoke over the wall |
| Drill Yard | light on the hull's flank, which faces east | |
| Captain's Quarters | five patches of sun: the fifth lands on the wall that is sawn away | the deck beam, from every place but one; half the crest in the room's main scene |
| Signal Tower | the cliff under the lip in shade: it faces the sun | "a true sky" from the deck, whose window starts below the horizon |
| Rain Hall | | the carved wheel, rows 6 to 71, never whole on the screen (hung 390 lower) |
| Windpipe | | the top of the carved bird, above the 1,400 that the window reaches on that wall |

(Each room's section of the README; the rows worked out again from the plans at 69d52bb0c.) The Rain Hall and the
Windpipe got their shafts of light only after a window and a lever had moved, and the Lift Landing's white banner,
flat on a wall that faces south, came out gray. Only the Cloister's brief asked for nothing of the kind.

1. **Is it in the window from the place where it should be seen?** Give it a `[[show]]` row in the zone's `zone.toml`
   (`at`, `high`, `from`, `faces`, `sunlit`; the third number of `at` is a height in the plan, not over the level it
   stands on) and run `py tools/zone.py check studies/<zone>`. Once the room has a plan and its camera file
   (`run.py --room <key> --only cams`, again in every new worktree, since `out/` is not in git),
   `py studies/<zone>/artpass/art.py window --room <key> --at "name:east,north,up; ..."` lists every standing place. A
   thing on a wall can hang lower; a far thing must come nearer or stand lower; otherwise strike it.
2. **Is there sky, and how many game pixels high is the thing?** The horizon lies 88 rows above the canvas on `ext`,
   75 on `int`, 177 on `cave` and 427 on `high`; only `low` has it on the canvas, at row 127. At mid floor 100 units
   of height are 9 pixels on `ext` and `cave`, 12 on `int`, 7 on `high`, 10 on `low`. Under about 10 pixels a thing
   does not read as itself: a hand-length feather was 4, a painted thistle 7 (README, The Long Ledge, The Drill Yard).
3. **Which way does the side that must be read face?** To a camera that looks north, an east or west face is a line in the
   middle of the picture, and a third to a half of its width near the ends of a wide canvas (the captain's door is one, 18
   pixels wide, and reads): axe notches on a post's east side had to be turned, a tally on an arch's jamb was 7 pixels
   wide, a sword on the west wall was a hilt at the picture's edge (README, The Watch Steps, The Bell Loft, The Captain's
   Quarters).
4. **Does the sun reach it?** Take the facing from section 2, then lay the shadows of taller things on the plan. A clean
   check is no approval of the light: the tool knows facings and not shadows, and passes a patch of sun promised on a
   floor that no opening lights. (Of the ten in the table it would have found two: the Long Ledge's wall and the hull.) If
   the light cannot be had, darken the rest with one broad cloud's shadow, as at the Spur Gate, but never leave a lone
   pool of light that nothing in the picture explains (the owner sent the Bell Loft back for one); or move the opening,
   reshape land beyond the floor (the Roost's notch, the Long Ledge's terrace), or ask for other light.
5. **Does a person of 530 fit?** The Shrine's cave door was 400 high, the captain's door 244 by 450, a lever's grip
   780 up; a gorge 670 wide and a crack 400 wide were both meant to stop the party (README, those rooms).
6. **What stands in front of it, and what is it in front of?** The rain shrine's posts hid two alcoves, and the great
   bell hides one of three arches. The player covers what is straight behind the look-at spot: the cairn, the red nest
   and the lookout's desk all moved sideways. Anything strung or roofed in the air over floor must be a front piece:
   name it in *Keep* (the Flag Stair and the Cloister each gained six).
7. **Is the far ground visible past the land?** Under a front lip the camera shows 40 to 70 rows of the cliff's own
   face, never a sea (`artpass/ARTPASS.md`, *Found on the Long Ledge*). Far ground shows only beside the land or over
   its back edge: 1,875 below the Flag Stair, the Mist was 9,000 of 2.7 million picture pixels.
8. **Does the brief agree with itself and with the text?** The Long Ledge's ranked Mist at the bottom second, and its
   *Leave out* says the window does not reach the bottom fifth. The Windpipe's turned the monks' backs to the wind,
   and their look-at had them bowed into it for eleven days more (7fb65c277).
9. **Does it ask a person to be part of the picture?** People are models drawn over it: they cannot sit in a basin or
   throw a painted shadow (README, The Rain Hall, The Captain's Quarters).

## 5. One brief in short form

`brief/roost.md`, cut down. Its art pass had to find out the rows, the pillar's height, the notch and the cloud.

```text
The Roost (roost, 31708) | ext_wide | floor 0, shelf to 350 | real rooms 455, 853, 456 | cool grade (--warm 0.0)
The room: the Stormroc's ground, a bowl of bare rock under cliffs white with droppings, a nest the size of a house.
The boss fight is here. Walking in should feel like trespass.
What the picture must say
- Everything the bird has made or dropped is too big.
- Both towns have lost people here: a Burmecian spear and an Alexandrian helmet lie on the same floor.
- The clue: woven into two nests is the first red cloth the player sees close.
Keep: the floor and shelf; front piece 10, the cave's mouth; the four look-at spots; the Stormroc's marker. The
middle of the floor stays open for the fight.
Seen from: the red nest and its hanging cloth, rows 175 to 200, from both west arrivals and its own spot (draw it 160
east of the plan's place, or the player covers it); the great nest's rim, row 115 on a pillar of 820, from its spot
and the east arrival; the ribcage, spear and helmet, row 286, from three quarters of the floor.
Light: the buttress on the left faces southeast, so it is dark and shades both west arrivals; a notch cut in it along
the sun's rays lights the red cloth. The great nest is in full sun. The wall over the shelf faces south, so a cloud's
shadow lies on it. Shelves, white streaks and ledge shadows break up the pale cliffs.
Change, most important first (five of nine)
1. The cliffs are smooth: beds stepped into shelves, a white wash down the rock under every nest.
2. The nests: twigs, rope ends, prayer flags, blue washing. Red in two only.
3. The red nest must read at a glance from the cave's mouth: red woven round its front, one long piece hanging.
4. The great nest: thick timbers, a lift basket's rim, a blue and a red banner with the pillar between them.
5. The floor: scoured rock, claw marks fanning from the landing spot, feathers as long as a person, lying flat.
Texts: the four look-ats; the scene here names an Alexandrian tabard, a Burmecian banner and a lift basket's rim.
Later: the fight's arena is baked from this scene, so the ribcage must come out.
Leave out: green on the floor; red anywhere else; a nest's rim beside the lip, which reads as a step across.
```
