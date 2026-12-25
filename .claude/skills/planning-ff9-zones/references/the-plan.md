# Making a zone's plan

How to get from a sentence about a place to a table of rooms a program can check. The plan is two files that
`py tools/zone.py new <folder> --title "..." --prefix XX` writes for you: `README.md` for the prose and `zone.toml` for
everything that can be a row. Do the steps in this order; each one is where the next step's mistakes are cheapest.

Contents: 1. What to ask first. 2. The fact the place rests on. 3. What the original game says. 4. Beats. 5. Laws.
6. The rooms. 7. What each picture must show. 8. Gaps, views, later states. 9. Before you show it.

The worked example throughout is Highgale Heights (`studies/aerie-campaign/README.md`). It began as the owner's paragraph:
two towns on a windy cliff with a path between, Burmecian refugees in a monastery at one end, Alexandrian deserters at the
other, isolated but not barren.

## 1. What to ask first

One round, four questions at most, each with your own suggestion. Leave out what the request already says. The candidates, the
two that never carry over from another zone first: how hard the fights should be; which model makes the art
([running-the-work.md](running-the-work.md)); when in the game's story it is set; who the player walks as; what the threat is;
how many rooms and which of them wide. Everything else, propose.

## 2. The fact the place rests on

Take the hardest physical fact in the setting and make every group's life an answer to it. Do this before thinking of
rooms. In Highgale it is wind and dryness, among people from a city of rain. From that one sentence come the fog nets, the
carved channels, the cistern, the moss that grows only where water drips, a hall that lets saved water fall a drop at a time,
and flags that never hang still. In Black Lantern Village it is light: one stone lit every lantern, and it is gone.

- **For each group, write what the fact made them build, wear and do.** If a room has no such thing in it, it could stand
  anywhere: change it or drop it.
- **Give the materials a reason in the story.** The deserters' airship cannot fly down, so its planks are the palisade, its
  hull the barracks, its stern the captain's cabin. One sentence gave four rooms one material, one color and one shape, and
  gave the ending its picture: the ship that stranded them becomes the bridge.
- **Make two sides differ in every small thing**: rope, cloth, wall, lamp, plant, mark, habit. Then one object can say who was
  there. Dark tarred rope on the old pale posts tells the player that the soldiers rigged the pulley, with nobody speaking.
  A zone with one people needs another contrast, such as warm and cold, or before and after.
- **Put the secret in things.** List its facts. Beside each, name an object in a room where the player sees it before being
  told. A fact with no object will need a speech.

## 3. What the original game says

If the zone stands in the game's own world, look up each thing it leans on at the chosen moment: who is alive, who rules, what
has been destroyed, whether there is Mist, what flies, where each borrowed character is, who knows what. Use the game's text on
disk, not memory (the command: `writing-ff9-zone-stories`, *Looking a thing up*), and write the field id beside the answer (the
README has a table for it). Choose one event that everybody counts time from, and the most time that can have passed. When the
game contradicts the premise, look first for a reading that makes the contradiction part of the place: the Mist should have been
gone, so Highgale stands over the last pool of it, and that pool is why the hunters' old ship can still come up there.

## 4. Beats

One row a beat, in the order of play, as `[[beat]]`: where, who leads, what hour, what happens, which flags it needs and
sets. No lines yet. Twelve rows carried Highgale, and the rooms were built with floor kept free for them.

- **For every plan a character makes, write the simplest thing they could do instead, and why they do not.** The owner
  found two holes this way, offerings that crossed a cut bridge and a signal nobody could read while the way back stood open.
  Asking the same of the scenes after those found a third: a cable that could have carried the party.
- **Choose the hour of every beat now.** A painted room has one hour. Two hours in one room is a later state, which is
  another picture.
- **A fact the plot needs plays by itself**, where the player cannot walk round it: `needed = true` in that beat's row. The check
  takes every beat as played, needed or not.
- **A beat in a room that has come back changed** has that state's flag in its `needs`; then the check sees that it is set
  before.
- **Say who leads in each room, once.** Only the leader is on the field, and a room has one leader on every visit.

**Is it a place to play?** A plan can hold in every point and be one to look at. Two readers judged two plans for one glassworks
town, made on trial (`studies/zone-planning/trials/`). Both would have built from the one made with these pages, *Glasswick*,
and both would rather have played the other, *Embertide*. What that one had:

- **The fact changes the walk.** One street is crossed on its floor at low tide and on the boards over it at high tide, and the
  sea climbs the stair behind the party. In Glasswick the drowned half is only looked at from above.
- **Somebody alive to lose.** The mage the story turns on stands in front of the player and talks. In Glasswick he is found dead
  and read about.
- **The boss grows out of the fact, and is seen before it is known**: an old building on the horizon of the first room that
  stands up in the last. (Its body did not exist and nobody had priced it: [fights-and-rests.md](fights-and-rests.md), *Choosing
  the boss*.)
- **The play is spread.** Nine fights over the rooms; Glasswick had its first that cannot be missed in the eighth of ten, and
  eight of its eighteen beats after the boss.

So write into each beat what the player *does* in it (`does = "finds the log and asks it for the right night"`): walk, find,
choose, press, fight. Three beats in a row with nothing there are a film, and the check says so.

## 5. Laws

Three or four sentences that hold in every room, can be checked by looking, and are broken once on purpose. They belong in the
plan because they reach dialogue, props and enemies as well as paint; Highgale's came with the art brief, after all fourteen
rooms were blocked out, and red had to come out of seven of them. Write for each, under the README's *Laws*: the sentence; its
reason in the story; where it starts and stops; the one place it breaks; how somebody checks it. Highgale's best: red means
Alexandria, and on the monks' side of the cliff none is seen but one far pennant, from the bell loft; the player first meets it
close in the nests, woven out of what the bird has stolen. Others: there are nine bells, and a player who counts must find nine;
whitewash marks every edge that must be found in the dark.

Order them along the path. The player meets a law, learns it, then uses it. Let something else change steadily from the first
room to the last too: air, plants, how much is broken.

## 6. The rooms

First the sizes: `py tools/zone.py sizes <everybody who leads or stands about>`. Highgale's numbers are for Freya and Steiner,
530 tall; Vivi is about 350, and Quina wider than a door of 300. Put the tallest leader's height in `person`, and the doors,
rails and ways that follow in the README's *Sizes*.

One `[[room]]` row each, later states included, before any is built. The template explains the keys; these are the decisions.

| Column | Decide |
|---|---|
| order | the order of play. It gives each room its place in the block of ids, and its story flags: `zone.py rooms` writes those into the row (`flags`) with the room's files, and from then on a room added in the middle moves nobody's |
| `subject` | the one thing this picture must show, in a line. A room with two is two rooms, or a wide one |
| `exits` | a door and the entrance it arrives by, both ways; entrances count from 1 (one that no door uses, only the end of a scene or a menu row that warps: `scene_entrances`). A settlement in the original game is a hub, a ring or a web; a trail is mostly a line, broken once by a hub, a ring or a door with no way back. Both our zones came out as lines, Highgale with a small hub at each end: [stock-zones.md](stock-zones.md) |
| `camera` | `ext`, its wide form `ext_wide`, `int` and `cave` are the ones our tools know best, and 23 of our 25 rooms use them; the original game varies its angles far more inside one place, and the owner asked for one or two from high (48 degrees) or low (6). A low one shows a horizon and hardly any floor: 1,000 of depth are 8 to 12 rows of the picture (55 on `ext`, 71 on `int`, 75 on `cave`, 84 on `high`), so its walk has to run across. Any other angle, walk on a scratch room first |
| `wide_because` | a wide canvas is two screenfuls to draw, and each needs a subject. Good reasons: a hub crossed often; a view across a gap; a walk that is the point of the room |
| `leader`, `light` | see *Beats* |
| `save`, `fights` | a save next door to every boss; set fights at named spots, not random ones: [fights-and-rests.md](fights-and-rests.md) |
| `[[flag]]`, `[[battle]]` | the numbers of the flags the whole zone shares, and the ids its battles will have. The check holds both against the rooms' files and the other zones, and the ids against the game too |

Then write one paragraph a room in the README: what the room is for in a sentence that says how it should feel ("walking in
should feel like trespass"), what the player does there, and what floor must stay open for a scene or a fight. Give each room
one job. Check every mechanic it wants against [what-a-room-can-do.md](what-a-room-can-do.md), and list those that no painted
room has used yet, even if a test room has (the README's table *Not yet played anywhere*): each gets a scratch room before the
blockout, a sentence that says by what one sees that it has worked, and what the plan does if it has not.

## 7. What each picture must show

For every clue, sign, landmark, carving and way on, write a `[[show]]` row: where it stands, how tall it is, the places it must
be seen from, which side has to be read, and whether sunlight must fall on it. The check then puts it through the room's camera.
It needs no drawing, only numbers you choose; `py tools/zone.py sketch studies/<zone>` then draws them, each room through its
own camera with the leader in it and the game's window marked. Look at the sheet: a subject that passes the check can still be a
speck, or stand behind the player. With one function a room in `studies/<zone>/sketch.py` the posts become walls, stairs, water
and light (the shapes: `tools/zonekit/sketch.py`), which is the cheapest look at size and mood there is. Until a room has a
plan, take its floor to lie from 800 west to 800 east (1,600 each way on a wide canvas) and from 1,500 south to 300 north of the
middle (`cave` to 400; `high` from 1,400 south to 700 north): `zone.py rooms` starts every room there, narrower where its camera
cannot hold that much, and at the height most of its `[[show]]` rows are looked at from (0 without one). What it catches cost
the most afterwards:

- **The game shows 224 of a picture's 448 rows**, centred on the walker. On an interior's back wall, from 1,200 away, the check
  passes nothing above about 550 to 650, and less the nearer the wall stands to the camera. In its warnings rows count down from
  the top of the picture: a thing cut off at the top must hang lower, stand further south, or be looked at from further north.
- **There is no sky** on the usual cameras. At 28 degrees down, the horizon is 88 rows above the top of the canvas. Only the low
  camera can show any, 35 to 50 rows with its floor at height 0; Highgale's low room had to be sunk to fit its tower and shows
  none.
- **Only faces that look south can be read**, and tops (on the low camera a top is a line too). East and west faces are lines,
  north faces are never seen.
- **Under about 10 game pixels nothing reads as itself.** A clue that small has to be told by its text.
- **One sun gives each side its own light**: with Highgale's, floors take 0.78 of it, west faces 0.55, south faces 0.30, east
  and north faces none. Choose the sun (`sun` in `[zone]`) after you know which way the subjects face. The wind should blow 45
  degrees or more off the way its light travels, to the side that turns a flag's lit face to the camera; a new zone's
  `artpass/kit.py` sets it so by itself.

## 8. Gaps, views, later states

- **`[[gap]]`, every drop a walker stands beside.** One the party is not supposed to cross, or only by its bridge, is at least
  two persons wide (1,060), and wider than anything they jump elsewhere in the zone. A ditch anybody could step over needs no
  row.
- **`[[pair]]`, every two rooms that show each other.** Name what is seen and which is drawn first. An ordinary outdoor canvas
  is about 3,000 units across at the middle of the floor: a floor of 1,600, a gap of 1,060, and 300 of the far side. If more of
  the far side must show, as at Highgale's gorge, make one room wide, or say which gives up the view. When one of the two comes
  back changed, the other has to change with it: the check asks (`unseen` in the row answers that the change cannot be seen from
  there).
- **A room that comes back in another light, or with much of it changed, is a room**: a row with `state_of`, its own id, its own
  picture and people, and a `save` of its own if it still has one. Its doors are the old room's, and each leads to what the room
  behind it has become by then. Write `exits` only when its doors differ, and then list all of them (`{}` for a room that only
  one scene uses). One gate or one lamp can be a painted piece that a flag switches instead:
  [what-a-room-can-do.md](what-a-room-can-do.md), *State*. Decide early how many later rooms the story can afford, and paint
  each in the same sitting as its base room. A new hour of the day changes every room the party can still enter: shutting doors
  for that stretch, with a line that says why, is cheaper than painting them all again (all but the one by which the story goes
  on). The check lists the open doors that lead from the new light into the old, and says until which flag.
- **Every door that leads to the old room turns to the new one** once the flag in `from` is set, by the same entrance. The plan
  needs no second door and the ground plan no second zone: in the game it is one `[[gateway]]` with a `later` row
  ([what-a-room-can-do.md](what-a-room-can-do.md), *Ways through*). `zone.py rooms` writes the rows into new rooms' files; in
  rooms that have theirs you add them by hand, and the check names the doors.
- **The check finds them by walking your story**: where can the player stand after each beat, and does every open door lead to
  what the room behind it is by then? So give each beat its room and the flags it sets. When a room changes twice, they also say
  which change comes last. A flag that no beat and no scene sets is taken to come last of all, and the check tells you.
- **Beats and scenes of one story carry the same ids.** What the scene of a beat's id sets counts in that beat; a scene in two
  rooms may have a beat for each (`S27`, and `S27, second half`). A scene without a beat stands where the script has it. When the
  ids of the two files have nothing in common, nobody can say which change comes first: the check says that it guesses.
- **Once every room has its file, the check also asks whether the party gets there**: from where one beat leaves it to the room of
  the next, by the doors that are open and the scenes that carry it. A door shut for a time and never opened again shows here.
- **Two things do not follow by themselves**, and the check reports both. A gate: the row that shuts a door until some flag is set
  stands in the old room's file, and the later room needs its own. And a warp leads to the very room it names. A scene plays
  once: name the room as it is by then. A menu can have a row for each time, shown and hidden by flags; a row takes one flag, so a
  room between two changes needs a flag of its own, which the beats set with the first and clear with the next. A ladder and a
  lift have no flag, so let one end in another room only if that room never changes.
- **A doorway that is not there before.** If it leads to a changed room, name that room itself: `over = ["shrine_e", 3]`. If it
  leads to a new room, say in that room's row from which flag on one gets in: `from = "flood"`, without `state_of`. Either way
  `zone.py rooms` writes every doorway into it shut until then, and the check watches them. A room that only the changed room
  has a door to needs nothing. One doorway that opens later, into a room that has another way in, has no place in the plan: give
  it a `[[gateway]]` row with `requires_flag` in the `field.toml` of the room it stands in, for nothing asks for it.
- **A later room that only a scene enters** says `by_scene = true`, and no door turns to it. If the player can walk out of it,
  the doors back lead into the room as it was: shut them for that time. Where such a door is a room's only way out, shut the later
  room's own door into it instead, or the party is locked in. The check names both.
- **A scene that takes the party to another room says where they come in** (`then_entrance`:
  [what-a-room-can-do.md](what-a-room-can-do.md), section 9, 2). An entrance that no door uses goes into that room's
  `scene_entrances`, or its ground plan has no spot for it.

## 9. Before you show it

1. `py tools/zone.py check studies/<zone>`: no errors, and every warning either mended or answered in the README (*Warnings left
   standing*). It cannot see everything: read its notes too.
2. Read it as a stranger: can you say from the beats alone what the player wants at each step, and what they learn?
3. Walk the door table in the order of the beats. Is every room used? Does the player cross the same hub too often with
   nothing new in it?
4. Compare the counts with a real place of the same kind ([stock-zones.md](stock-zones.md)). A difference is fine; know why.
5. Show the owner a page, not a list of files: the place in a paragraph, the beats, a table of rooms, the sheet of sketches,
   what is new to build, how many hours until they can play it and until it is painted
   ([running-the-work.md](running-the-work.md), section 1), and at most four questions with your suggested answers. What they
   change goes into the README's table of decisions, with what they turned down.
