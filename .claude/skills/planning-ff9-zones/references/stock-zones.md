# How real FF9 places are laid out

Open this while the rooms of a zone are still rows in `zone.toml`: to compare your counts with a real place of the same
kind, and to choose one real room to open as a neighbor of yours. The numbers were read on 2026-12-22 from the installed
game's own scripts, cameras and floors by `studies/zone-planning/stock/stock_zones.py`. Beside it, `rooms.tsv` has one
line for each of the 211 rooms.

Contents: 1. Eighteen places. 2. What to take from them. 3. What the numbers cannot tell. 4. Opening one real room.
5. Measuring again.

## 1. Eighteen places

The first visit to each. A trail is a road, a cave or a dungeon. Three numbers in a cell are the lowest, the middle and
the highest room.

- **Ways out**: doors to other rooms, in the middle room and in the room with the most. **Rings**: ways round that come
  back by another door. **Across**: the most doors between two rooms, by the shortest way.
- **Pitch**: degrees; 0 looks level, above 0 down, below 0 up. **Person**: how many of the window's 224 rows a person of
  530 units is tall, at the middle of the room's floor.
- **People**: characters with something to say, over every story moment of the visit. **Finds**: one-time treasures from
  neither a box nor a person. **Fights**: rooms with random fights, then rooms that can start a scripted one.

| Place (field ids) | Rooms | Ways out | Rings | Across | How it is joined | Pitch | Person | People | Boxes, finds | Saves, shops | Fights |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dali, the village (350-359) | 10 | 1.5, 7 | 2 | 3 | a hub: six rooms round the road | 3, 31, 54 | 38, 61, 83 | 18 | 5, 3 | 1, 2 | 0, 0 |
| Cleyra, the settlement (1050-1060) | 11 | 3, 5 | 4 | 6 | a web of six rooms, five more hung on it | -14, 8, 34 | 38, 62, 101 | 21 | 0, 12 | 1, 2 | 0, 1 |
| Black Mage Village (1450-1462) | 12 | 1, 4 | 1 | 5 | two hubs side by side, the houses round them | -9, 9, 38 | 35, 62, 94 | 13 | 2, 5 | 1, 3 | 0, 0 |
| Conde Petie (1500-1509) | 10 | 3, 3 | 2 | 4 | two rings that share a side; gate and inn outside them | -8, 30, 45 | 22, 42, 99 | 19 | 0, 5 | 1, 2 | 0, 0 |
| Madain Sari (1600-1610) | 11 | 2, 3 | 0 | 5 | a path that forks in two | -8, 5, 59 | 16, 44, 167 | 14 | 8, 2 | 0, 1 | 0, 1 |
| Esto Gaza (2300-2305) | 5 | 2, 3 | 0 | 3 | one middle room, three ways on | -8, 12, 78 | 7, 39, 72 | 23 | 0, 1 | 1, 1 | 2, 0 |
| Daguerreo (2800-2803) | 4 | 2.5, 3 | 2 | 2 | four rooms, nearly all joined to each other | 2, 28, 62 | 27, 43, 51 | 17 | 0, 3 | 1, 3 | 0, 0 |
| **Middle of the 7 settlements** | 10 | 2, 3 | 2 | 4 | | -8, 12, 54 | 27, 44, 94 | 18 | 0, 3 | 1, 2 | 0, 0 |
| Evil Forest (250-262) | 13 | 2, 3 | 0 | 11 | a line, one side room; four doors near its end lead one way | -13, 25, 54 | 34, 49, 99 | 0 | 0, 0 | 1, 0 | 6, 5 |
| Ice Cavern (300-312) | 12 | 2, 3 | 0 | 10 | a line, one side room (a save) | -26, 11, 62 | 29, 48, 70 | 1 | 8, 0 | 2, 0 | 7, 5 |
| Dali, the underground (400-408) | 9 | 2, 3 | 0 | 6 | a line that branches at its far end | -26, 8, 49 | 26, 51, 102 | 0 | 11, 0 | 1, 0 | 4, 1 |
| Gizamaluke's Grotto (701-707) | 7 | 1.5, 4 | 0 | 4 | a short line into a hub | 0, 9, 26 | 26, 55, 89 | 5 | 1, 3 | 1, 0 | 3, 2 |
| Burmecia (750-769) | 18 | 2, 4 | 1 | 9 | a line with side rooms; the story opens the palace at its end | -20, 1, 36 | 26, 51, 96 | 12 | 10, 2 | 1, 0 | 10, 5 |
| Cleyra, the trunk (1000-1018) | 17 | 2, 3 | 0 | 14 | a line, two short dead ends | -2, 18, 51 | 24, 52, 82 | 0 | 19, 0 | 1, 0 | 14, 3 |
| Fossil Roo (1400-1425) | 26 | 1, 5 | 0 | 12 | four junction caves, tied together by rides | -8, 6, 74 | 16, 39, 68 | 3 | 3, 2 | 2, 1 | 21, 2 |
| Mountain Path (1550-1557) | 8 | 2, 2 | 0 | 7 | a line; some rooms joined by two or three doors | 8, 22, 76 | 17, 43, 69 | 4 | 3, 1 | 1, 0 | 8, 1 |
| Oeilvert (2250-2260) | 11 | 2, 4 | 1 | 5 | a hub with branches | -21, 18, 77 | 2, 38, 102 | 1 | 8, 0 | 2, 0 | 8, 1 |
| Mount Gulug (2350-2365) | 16 | 1, 10 | 2 | 7 | nine rooms round one shaft, then a line | -37, 16, 56 | 7, 48, 112 | 0 | 3, 5 | 2, 0 | 14, 4 |
| Ipsen's Castle (2500-2513) | 11 | 2, 3 | 1 | 5 | a ring with branches; ladders to its upside-down half | -34, 15, 78 | 8, 40, 68 | 0 | 12, 1 | 1, 0 | 9, 1 |
| **Middle of the 11 trails** | 12 | 2, 3 | 0 | 7 | | -20, 15, 56 | 24, 48, 89 | 1 | 8, 1 | 1, 0 | 8, 2 |
| **Black Lantern Village** | 11 | 2, 3 | 0 | 9 | a line; the inn is its one side room | 27, 28, 36 | 50, 54, 75 | 14 | 3, 0 | 2, 1 | 4, 1 |
| **Highgale Heights**, as built | 14 | 2, 4 | 0 | 10 | a line with a small hub at each end | 6, 28, 48 | 39, 59, 84 | 22 | 0, 0 | 2, 0 | 0, 0 |

Our two were counted by the same rules from their own files, the party left out. Highgale's fights, two shops and a third
save are planned (`studies/aerie-campaign/BALANCE.md`), and its rebuilt bridge will make a ring (`zone.toml`, `shrine_e`).

## 2. What to take from them

**Averages are not a target.** Find the place nearest in kind to yours, see where yours differs, and be able to say why.

- **Give a village a middle and a way round.** One room has three to seven ways out; five of the seven settlements let the
  player come back by another door; no two of their rooms are more than six doors apart. By this table both our zones are
  trails: lines nine and ten doors long without a ring.
- **Let a trail be a line, and break it once**: with a hub (Gizamaluke's Grotto, Mount Gulug), with two or three doors at
  different heights between the same two rooms (Mountain Path, 1550 and 1551), or with doors that do not let the player back
  (Evil Forest, 257 to 261).
- **Expect one save.** Thirteen places have one, four have two, Madain Sari none. No room with a save can start a scripted
  fight, though 9 of the 15 on trails have random ones. Ours need more, one beside every boss:
  [fights-and-rests.md](fights-and-rests.md).
- **People belong in the settlement**: 13 to 23, never more than seven in a room. Trails have none to five, but for
  Burmecia's twelve.
- **Leave something to find in two rooms of five.** There are 138 boxes and finds, in 85 of the 211 rooms. On trails 78 of
  92 are boxes; in settlements 31 of 46 are not. Three of Burmecia's ten boxes start a fight. Highgale has none of either yet.
- **Write fewer look-at texts.** In the 211 rooms 63 spots only show words when pressed. Highgale has 50 in 14 rooms, and
  each is written, walked, and read again against the finished picture.
- **Keep random fights on the trail**: 104 of its 148 rooms have them, and in settlements only two rooms of Esto Gaza. One to
  five rooms of a trail can start a scripted fight.
- **Let floors climb.** The floor in the picture rises by a person's height or more in 138 of 209 rooms, and is flat to
  within 50 units in 27. All of Black Lantern Village is flat; in Highgale six rooms are flat and three rise that far. The
  floor is seldom one open area: it is a path that forks, passes over itself and leaves at another height (a reader's
  judgement, from 36 pictures).
- **Do not look at a whole place from one height.** Every one of the 18 has a room seen from 8 degrees or less, and all but
  Gizamaluke's Grotto one seen from 33 or more. 23 of our 25 rooms lie between 25 and 37 degrees, where 31 of these 211 do.
- **The kit's limit on pitch is not the game's.** Of the game's 674 backgrounds a quarter look level or up, a quarter down by
  29 degrees or more, and 55 by more than 50, up to 90. Lint warns outside 0 to 50, which is advice: 207 of the 674 are
  outside. Any angle new to us still gets a scratch room first ([the-plan.md](the-plan.md), *The rooms*).
- **Draw people small in one room and large in another.** The middle room draws a person 48 rows tall, half of all rooms 35
  to 62. Every place has a room with 38 or less, and all but Daguerreo one with 67 or more.
- **Our wide canvas is larger than any of these rooms.** It is 4.8 windows of 320 x 224, the ordinary one 2.4. Half of the 211
  are 1.5 to 2.5 and the largest is 4.3; three of the 674 reach 4.8. Of the 236 that are 480 or more wide, 126 are under 336
  high: a wide room need not be tall (only 384 x 448 and 768 x 448 have been through our tools).
- **A place that comes back is a second set of rooms here too**: Cleyra as 1100 to 1110 and Madain Sari as 1700 to 1707, mostly
  with new pictures; the mage village as 3050 to 3059 with the old pictures and new scripts. If only the people change, paint
  nothing.

## 3. What the numbers cannot tell

- How long a place takes, what a scene does, whether a camera feels good. How often a player fights: the distance walked
  decides that ([fights-and-rests.md](fights-and-rests.md)).
- Who stands there at one time. Of the 18 people in Dali at most eight are there at once, by the kit's estimate
  (`roster_by_beat` in `ff9mapkit/ff9mapkit/forkreport.py`).
- Anything about cities: Alexandria, Lindblum and Treno are not in the table, nor Terra or Memoria.

## 4. Opening one real room

These pictures were looked at for this file. 455 and 456, on the mountain by Dali, are not in `rooms.tsv`.

| You plan | Open |
|---|---|
| the middle of a village | 350 (seven ways out, from 50 degrees), 1055 (five), 1450 (four) |
| an inn, a shop, a house | 1056 (two floors and a stair), 1454, 1456 (floor behind the counter for the keeper), 353 |
| a hall with one great thing in it | 2301, 2252, 704 |
| a path up a rock | 455, 1504, 1550 (three ways on, at three heights) |
| a bridge | 1010, 2256 (from below) |
| a cave where ways meet | 1419, 2350 (ten ways out), 1012 |
| a building the player looks up at | 2500, 1500, 2506 (from inside) |
| a view from above | 2303 (a shop, straight down), 1557, 1603 |
| a terrace over sea or cloud | 2304, 2300, 456 |

From `ff9mapkit/`, with a folder outside the repository. The pictures are the game's art: never commit one.

```
py -c "from ff9mapkit import extract; extract.compose_background('1450', '<folder>/1450.png')"   # its floor drawn in blue
py -m ff9mapkit export-art 1450 --composite --out <folder>       # without the floor. Without --out: into the game's own folder
py -m ff9mapkit extract-field 1450                               # camera.bgx, walkmesh.bgi in .ff9mapkit-cache/fields/1450
py -m ff9mapkit camera .ff9mapkit-cache/fields/1450/camera.bgx               # pitch, picture size, where it stands
py -m ff9mapkit walkmesh verify .ff9mapkit-cache/fields/1450/walkmesh.bgi    # floors, and which are reached on foot
py -m ff9mapkit import-chain 1450 --ids 1450-1462 --dry-run      # every door of the place, with the rooms' names
```

In the game: `~`, *Warp to field*, 1450. Only walking a room shows what its camera is like.

## 5. Measuring again

`stock_zones.py --out <file>` takes half a minute, `--table <file>` prints the table above without the game, `--cameras`
reads all 674 backgrounds. Its first lines explain every column; a new place is one line in `PLACES`. Floor heights are stored
negated, in the game's files and in our `walkmesh.obj`: a count that forgets it puts raised floors outside the picture.
