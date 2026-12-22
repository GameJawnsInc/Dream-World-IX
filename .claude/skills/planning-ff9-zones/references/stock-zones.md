# How real FF9 places are laid out

Open this while the rooms of a zone are still rows in `zone.toml`, to compare your counts with a real place of the
same kind and to choose one real room to look at beside yours. The numbers were read on 2026-12-22 from the installed
game by `studies/zone-planning/stock/stock_zones.py`; `rooms.tsv` beside it has one line a room.

Contents: 1. Eighteen places. 2. What to take from them. 3. What they cannot tell. 4. Opening a room. 5. Measuring.

## 1. Eighteen places

The rooms of the first visit; a trail is a road, cave or dungeon. Later visits to Cleyra and Madain Sari have other
rooms. Elsewhere a later visit uses the same field ids (the mage village has new ones for its last), and its people,
finds and shops are counted in. Three numbers in a cell: lowest room, median, highest.

- **Rooms**: pictures, also those only a scene shows (seven of the 63 in settlements); a room under two ids is one.
  **Ways out**: how many rooms a room's doors lead to, in the place or out of it (two doors into one count once), the
  median of the rooms with a door and the most. **Rings**: ways round through three rooms or more, by doors alone.
  **Across**: the most doors between two rooms by the shortest way. A ladder or a ride is a door if the player starts
  it at both ends. What lies behind a scene, or behind a ride with no way back, is left out: Evil Forest's last five
  rooms, Fossil Roo's exit, Oeilvert's last room.
- **Pitch**: degrees; 0 looks level, above 0 down, below 0 up. **Person**: how tall a person of 530 units is drawn at
  the middle of the room's floor, in game pixels (the screen shows 224 from top to bottom). Both by the first camera,
  if a room has two.
- **People**: different characters one can talk to, told apart by the name over their words, without the party (Eiko
  too) and the save moogle. Where that is only a label, all who share it count as one: the 8 of Esto Gaza are 22 who
  stand in its rooms at one time, the 15 of Daguerreo are 17. **Finds**: spots to search that count for the game's
  treasure hunter rank, key items among them (coins, coffee); what does not count for it is left out, as the Mountain
  Path's four stones. **Shops**: a save moogle that sells is one. **Fights**: rooms with random fights, then rooms
  that can start a scripted one.

| Place (field ids) | Rooms | Ways out | Rings | Across | How it is joined | Pitch | Person | People | Boxes, finds | Saves, shops | Fights |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dali, the village (350-359) | 10 | 1.5, 6 | 1 | 4 | a hub: five rooms round the road, two of them joined to each other | 3, 31, 54 | 38, 61, 83 | 14 | 5, 3 | 1, 2 | 0, 0 |
| Cleyra, the settlement (1050-1060) | 11 | 3, 5 | 4 | 6 | a web of six rooms, five more hung on it | -14, 8, 34 | 38, 62, 101 | 19 | 0, 12 | 1, 2 | 0, 1 |
| Black Mage Village (1450-1462) | 12 | 1, 4 | 1 | 5 | two hubs side by side, the houses round them | -9, 9, 38 | 35, 62, 94 | 14 | 2, 5 | 1, 3 | 0, 0 |
| Conde Petie (1500-1509) | 10 | 3, 3 | 2 | 4 | two rings that share a side; gate and inn outside them | -8, 30, 45 | 22, 42, 99 | 22 | 0, 4 | 1, 2 | 0, 0 |
| Madain Sari (1600-1610) | 11 | 2, 3 | 0 | 6 | a path that forks in two | -8, 5, 59 | 16, 44, 167 | 6 | 7, 2 | 0, 1 | 0, 1 |
| Esto Gaza (2300-2305) | 5 | 2, 3 | 0 | 3 | one middle room, three ways on | -8, 12, 78 | 7, 39, 72 | 8 | 0, 1 | 1, 1 | 2, 0 |
| Daguerreo (2800-2803) | 4 | 2.5, 3 | 2 | 2 | four rooms, nearly all joined to each other | 2, 28, 62 | 27, 43, 51 | 15 | 0, 3 | 1, 3 | 0, 0 |
| **Median of the 7 settlements** | 10 | 2, 3 | 1 | 4 | | -8, 12, 54 | 27, 44, 94 | 14 | 0, 3 | 1, 2 | 0, 0 |
| Evil Forest (250-262) | 13 | 2, 3 | 0 | 6 | a line, one side room; after the boss (257) two doors that lead one way and two scenes | -13, 25, 54 | 34, 49, 99 | 0 | 0, 0 | 1, 0 | 6, 4 |
| Ice Cavern (300-312) | 12 | 2, 3 | 0 | 10 | a line, one side room (a save) | -26, 11, 62 | 29, 48, 70 | 1 | 8, 0 | 2, 0 | 7, 5 |
| Dali, the underground (400-408) | 9 | 2, 3 | 0 | 6 | a line that branches at its far end | -26, 8, 49 | 26, 51, 102 | 0 | 11, 0 | 1, 0 | 4, 1 |
| Gizamaluke's Grotto (701-707) | 7 | 1.5, 3 | 0 | 4 | a short line into a hub | 0, 9, 26 | 26, 55, 89 | 4 | 1, 3 | 1, 0 | 3, 2 |
| Burmecia (750-769) | 18 | 2, 4 | 1 | 9 | a line with side rooms; the story opens the palace at its end | -20, 1, 36 | 26, 51, 96 | 12 | 10, 2 | 1, 1 | 10, 5 |
| Cleyra, the trunk (1000-1018) | 16 | 2, 3 | 0 | 12 | a line, two short dead ends; a press at the end of one (1007) fills 1004 with sand and opens the way on | -2, 18, 51 | 24, 51, 82 | 0 | 18, 0 | 1, 0 | 13, 3 |
| Fossil Roo (1400-1425) | 26 | 1, 5 | 0 | 12 | four junction caves, tied together by rides | -8, 6, 74 | 16, 39, 68 | 2 | 3, 2 | 2, 3 | 21, 2 |
| Mountain Path (1550-1557) | 8 | 2, 2 | 0 | 7 | a line; some rooms joined by two or three doors | 8, 22, 76 | 17, 43, 69 | 1 | 3, 1 | 1, 0 | 8, 1 |
| Oeilvert (2250-2260) | 11 | 2, 4 | 1 | 5 | a hub with branches | -21, 18, 77 | 2, 38, 102 | 1 | 8, 0 | 2, 1 | 8, 1 |
| Mount Gulug (2350-2365) | 16 | 1, 10 | 2 | 7 | nine rooms round one shaft, then a line | -37, 16, 56 | 7, 48, 112 | 0 | 3, 5 | 2, 1 | 14, 4 |
| Ipsen's Castle (2500-2513) | 11 | 2, 3 | 1 | 5 | a ring with branches; ladders to its upside-down half | -34, 15, 78 | 8, 40, 68 | 0 | 12, 1 | 1, 1 | 9, 1 |
| **Median of the 11 trails** | 12 | 2, 3 | 0 | 7 | | -20, 15, 56 | 24, 48, 89 | 1 | 8, 1 | 1, 0 | 8, 2 |
| **Black Lantern Village** | 11 | 2, 3 | 0 | 9 | a line; the inn is its one side room | 27, 28, 36 | 50, 54, 75 | 13 | 3, 0 | 2, 1 | 4, 1 |
| **Highgale Heights**, as built | 14 | 2, 4 | 0 | 10 | a line with a small hub at each end | 6, 28, 48 | 39, 59, 84 | 18 | 0, 0 | 2, 0 | 0, 1 |

Our two were counted by the same rules from their own files, people by their names there: Highgale's 22 have 18 names,
for four are called Sentry and two Child. Its other fights (only the Stormroc's is built), two shops and third save
(its `BALANCE.md`) and the bridge that makes a ring (its `zone.toml`) are still planned.

## 2. What to take from them

**Averages are not a target.** Find the place nearest in kind to yours, see where yours differs, and know why.

- **Keep a village close together, with a way round.** Five of the seven settlements let the player come back by
  another door (four of the eleven trails do), and no two of their rooms are more than six doors apart (median 4, on
  trails 7). By this table both our zones are trails: lines nine and ten doors long without a ring.
- **Let a trail be a line, and break it once**: with a hub (Gizamaluke's Grotto, Mount Gulug), a ring (four have one),
  two or three doors at different heights between the same two rooms (Mountain Path, 1550 and 1551), or doors that do
  not let the player back (Evil Forest, 258 to 260).
- **Expect one save.** Thirteen places have one, four have two, Madain Sari none. No save room can start a scripted
  fight; 9 of the 15 on trails have random ones, and on five of the eleven trails a save moogle also sells. Ours need
  one beside every boss ([fights-and-rests.md](fights-and-rests.md)).
- **People belong in the settlement**: 6 to 22 different ones, never more than seven in a room. Trails have none to
  four, but for Burmecia's twelve, ten of whom lie dying without a word.
- **Leave something to find in half of a settlement's rooms and a third of a trail's**: 135 boxes and finds, in 30 of
  the 63 rooms and in 53 of the 147. On trails 77 of 91 are boxes, in settlements only 14 of 44. Three of Burmecia's
  ten boxes start a fight. Highgale has none yet.
- **Look-at texts are more our habit than the game's.** In the 210 rooms 34 spots only show words when pressed. Of
  these 19 are in Dali and under it, as many as the rooms there; nine of the 18 places have none. Highgale has 50 in
  14 rooms. Each is written, walked, and read again against the finished picture: keep those that carry a fact of the
  story.
- **Keep random fights on the trail**: 103 of its 147 rooms have them, and in settlements only two rooms of Esto Gaza.
  One to five rooms of a trail can start a scripted fight.
- **Let floors climb.** The floor in the picture rises by a person's height or more in 137 of 208 rooms, and is flat
  to within 50 units in 27. Black Lantern Village is flat throughout; in Highgale six rooms are flat and three rise
  that far. In most of 50 pictures looked at, the floor is no open area but a path that forks, passes over itself or
  leaves at another height (a reader's judgement).
- **Do not look at a whole place from one height.** Every one of the 18 has a room seen from 8 degrees or less, and
  all but Gizamaluke's Grotto one seen from 33 or more. 23 of our 25 rooms lie between 25 and 37 degrees, where 30 of
  these 210 do. Of the game's 674 backgrounds a quarter look level or up, and 55 look down by more than 50 degrees, up
  to 90; so lint's warning outside 0 to 50 is advice only (207 of them are outside). An angle new to us still gets a
  scratch room first ([the-plan.md](the-plan.md), *The rooms*).
- **Draw people small in one room and large in another.** The median room draws a person 48 rows tall, half of all
  rooms 35 to 62; every place has a room with 38 or less, and all but Daguerreo one with 67 or more. Our cameras draw
  him 39 (`high`), 50 to 52 (`cave`), 53 to 60 (`ext`), 62 (`low`) or 73 to 84 (`int`).
- **Our wide canvas is larger than any of these rooms**: 4.8 windows of 320 x 224 (a wide screen shows 398 x 224), the
  ordinary one 2.4. Half of the 210 are 1.5 to 2.5, the largest is 4.3, and three of the 674 reach 4.8. A wide room
  need not be tall (126 of the 236 that are 480 or more wide are under 336 high), but we have painted only 384 x 448
  and 768 x 448; test rooms of 384 x 896 and 1024 x 448 scrolled correctly in the game (Highgale's `checks/`).
- **A place whose picture has changed comes back as a second set of rooms**: Cleyra as 1100 to 1110 and Madain Sari as
  1700 to 1707. If only the people change, the game keeps the rooms and lets the scripts ask how far the story is:
  Dali on every later visit, the mage village on its second and third (its last, 3050 to 3059, has new scripts on the
  old pictures). Then paint nothing and make no new ids.

## 3. What they cannot tell

- How long a place takes, what a scene does, whether a camera feels good. How often a player fights hangs on how far
  he walks inside one room: the count starts again at every door and after every fight, so the same walk through more,
  shorter rooms meets far fewer ([fights-and-rests.md](fights-and-rests.md), *Fights on the path*).
- Who stands there at one time. Of Dali's 14 people eight are there on the first visit, and never more than nine at
  once, by the story tests in its scripts.
- Cities. The same script gives Alexandria (100-117), Lindblum (550-576) and Treno (900-916) 31 to 72 people each.

## 4. Opening a room

These were looked at for this file; 455 and 456, on the mountain by Dali, are not in `rooms.tsv`.

| You plan | Open |
|---|---|
| the middle of a village | 350 (six ways out, from 50 degrees), 1055 (five), 1450 (four) |
| an inn, a shop, a house | 1056 (two floors and a stair), 1454, 1456 (the keeper's own floor behind the counter), 353 |
| a hall with one great thing in it | 2301, 2252, 704 |
| a path up a rock; a bridge | 455, 1504, 1550 (three ways on, at three heights); 1010, 2256 (from below) |
| a cave where ways meet | 1419, 2350 (ten ways out), 1012 |
| a place seen from below; from above | 2500, 1500, 2506 (a stairwell); 2303 (a shop, straight down), 1557, 1603 |
| a terrace over sea or cloud | 2304, 2300, 456 |

From `ff9mapkit/`, into an existing folder outside the repository. The pictures are the game's art: never commit one.

```
py -c "from ff9mapkit import extract; extract.compose_background('1450', '<folder>/1450.png')"  # floor drawn in blue
py -m ff9mapkit export-art 1450 --composite --out <folder>   # no floor. Without --out: into the game's own folder
py -m ff9mapkit extract-field 1450                          # camera.bgx, walkmesh.bgi in .ff9mapkit-cache/fields/1450
py -m ff9mapkit camera .ff9mapkit-cache/fields/1450/camera.bgx              # pitch, picture size, where it stands
py -m ff9mapkit walkmesh verify .ff9mapkit-cache/fields/1450/walkmesh.bgi   # its floors
py -m ff9mapkit import-chain 1450 --ids 1450-1462 --dry-run  # every door of the place, with the rooms' names
```

`walkmesh verify` starts on a file's first triangle, often the keeper's patch: it wrongly calls most of 1056 and 2303
unreachable. In the game: `~`, *Warp to field*, 1450. Only walking a room shows what its camera is like.

## 5. Measuring

`stock_zones.py --out <file>` takes 10 to 30 seconds, `--table <file>` prints the table without the game, `--cameras`
reads every background. Its first lines explain the columns; add a place to `PLACES`. For a zone of ours, from the day
its plan has rooms, `py tools/zone.py status studies/<zone>` prints rooms, ways out, rings and across by the same
rules, and how many `[[npc]]` and look-at rows each room has (rows: one person can count twice), but no boxes or
fights. Heights are stored negated, in the game's files and in our `walkmesh.obj`: forget that, and floors leave the
picture.
