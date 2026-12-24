# The rest of Highgale: a plan made on trial

*Not agreed, and not what anybody is working from.* On 2026-12-22 two planners were given one request: "plan out what's left on
highgale: the four later-state rooms, the second boss and wiring the rest of the scenes. what order, what could go wrong, what do
you need from me before you start". One worked with the zone skills and `tools/zone.py`; this is that plan, as it was handed in. Two
readers who did not know which was which both preferred it, by a clear margin ([README.md](README.md)). It is kept because most of
what is in it was checked and holds. To use it, take over what follows first, then move it to `studies/aerie-campaign/` once the
owner has answered.

## What has changed since it was written

- **The five doorways of section 3 need no second door**, and one question to the owner falls away with them: no doorway and no
  floor that was walked changes. Each door takes a `[[gateway]]` row with its name and a `later` list in its room's `field.toml`,
  and the file a `[[flag]]` row for `bridge_rebuilt` (planning-ff9-zones, references/what-a-room-can-do.md, *Ways through*).
  `zone.py check` names four of the five, and the Watch Steps' door to the Gate as long as the fifth room has no row; then the
  Roost's door takes its place.
- **Pieces 1 and 2 of section 5 are in the kit** and were walked on test rooms (30971 to 30973): the door that leads elsewhere
  later, and a closing warp that names the arrival (`then_entrance`).
- **Eisenhild's fight is on master**, so step 1 of her list in section 4 is done, and so are the Gate's pennant and the Shrine's rag.

## What the two readers corrected or added

They checked 50 and 60 of its statements at the source.

**To mend before the first step**

- *Done 2026-12-24, in the first room.* The pair's start (step 2) must also give the four known skills of BALANCE.md, section 2. Reis's Wind is not taught by the gear
  they start with and needs its own `[[learn]]` step: without it the simulator falls from 95 to about 50 wins in 100 against the
  Stormroc, and from 76 to under 20 against Eisenhild.
- The talks do wait for something: B2 and B5 need flags that are set earlier in the same visit, and a gate is read as the room
  loads. Drop their conditions. B6 stands on a landing that the party has left by then: give it another spot.
- The closing warp that names an arrival is needed after S20 as well, or S21 opens with Freya on the lower shelf.
- A Tent alone in the landed Yard gets 34 of 40 careful pairs through the six scout fights, not all of them; with the forge open, as
  BALANCE.md wants, 40 of 40. The other plan had a line for Margit: "Take what you need, Captain. I can't carry it all."
- Continue after a loss to Eisenhild starts at S21, with the HP, MP and bag of that moment and no time for a Tent. Give the control
  back for a moment before the fight, or tell the player to save.
- Lines nobody has written: Hilde after S25, Konrad and the Gate's sentry after S24.

**What the rooms would still say or show**

- After S27 the bells are free, and the look-ats in the Bell Loft, the Cloister and on the Flag Stair say that they are tied; the
  Loft's picture shows the blue cloth. After S25 the box on Hilde's desk still holds her orders. In the epilogue the Tower's view
  still has nothing coming up out of the Mist but the wind.
- S19 breaks the winch's crank and sends the last basket over. The Shrine's picture, minutes later in S20 to S22, shows the wheel
  whole and the basket at the far side; so would the Watch Steps' in the epilogue.
- The sentry on the Watch Steps has no gate: she says "Halt!" after the whole camp has gone over the cable.
- Corvin and Rill wear one figure (`burmecian_soldier`) in S15, where they argue. With the two knights there are four alike in S20.
- The pardon lies on the table from S13 to S25, and no prop for it exists yet.

**What helps**

- The hunters' script (`AC_E076B`): they cast Blizzara one time in three, not one in two, so run the simulator again; and one number,
  at 481, raised from 10 to 1000, stops them from running off.
- In the epilogue, shut the later Shrine's way down to the Windpipe and the later Watch Steps' path to the Roost: then nobody walks
  the old path at dawn.
- S14's picture is half done: `HG_TOWER/art/plate_nomirror.png` is the tower without its mirror, and `artpass/tower_nomirror.py`
  keeps it current.
- The Gate's pennant and the Shrine's rag already move: their flags are cut out of the plate again after every finish.
- Register all new room ids at once, so that the game is started again only once. A room holds at most eight scenes that wait for a
  step or a talk; the later path work would put ten into the Roost.
- `lint-campaign` sees no doors in this campaign. Walk every door in every state as soon as the copied rooms exist.
- Ask what happens after the last scene: a fade, a title card, then control back so that the player can save.

---

## The plan as handed in: what is left, and in what order

*(Doors, two kit pieces and two merges in it are overtaken: see* What has changed since it was written*, above.)*

Written 2026-12-22, when the owner asked for a plan of the later rooms, the second boss and the rest of the scenes. This page
holds the order of the work, what each piece waits for, and what can go wrong. Facts stay with their owners: ids, cameras and
doors in `blockout/rooms.py`; saves, fights and later rooms in `zone.toml`; scenes and lines in `story.toml`; numbers in
`BALANCE.md`; the look in `brief/`. For progress run `py tools/zone.py status studies/aerie-campaign`: this page keeps no score.
Delete it when the owner has played from New Game to the last scene.

**(asked)** marks what waits for the owner's answer. The plan goes by the answer that was suggested to them.

### 1. The order

**Wire first, paint last.** Every scene that is left goes into a room before any later room is painted. A later room starts as a
copy of its base room, with its own id, doors, people and final floor, and a rough render for a picture. Then the owner plays the
whole campaign. Then the pictures are made, once. Pictures cost the most, and what a later room must show (how much ship, which end
of the bridge, who stands where) is settled by its scenes. No room has been made this way yet, so the first copy, the Yard with the
hunters' ship, is also the test of it.

| Step | Work | Done when | Hours |
|---|---|---|---|
| 0 | This plan as data (section 7, *The first commit*), on a new branch from master once Eisenhild's fight is merged | `zone.py check` has no errors | 1 |
| 1 | Tries 1 to 4 of section 5, on scratch rooms | each has a check that failed before the change | 3 |
| 2 | The pair's start in the Lift Landing: level 22, gear, bag, 2,500 gil. S07, S11, S12, S13, and what people say after them | one run goes from New Game through every door to S13, and the owner has watched the four scenes | 3 |
| 3 | S14 to S19, with the Yard's copy, the landing fight, and the hunters in their own colors | one run goes from S13 to the winch; the landing starts as agreed, and is won on a weak copy | 5 |
| 4 | The Windpipe's save moogle. S20; then S21, Eisenhild and S22 as one scene | a lost fight comes back at S21, a won one ends at the bridge, and Freya and Steiner have fought her at level 26 | 3 |
| 5 | The other four later rooms as copies, five doorways, S23 to S28, everybody's changed lines | **the owner plays from New Game to the last scene** | 4 |
| 6 | The pictures: the bridge (two rooms), the hunters' ship (the Yard, and rising in the Tower's picture), the camp coming apart (two rooms), and the landing's own arena | every room has passed its checks and its walk, and all five have been looked at side by side at the game's size | 10 |
| 7 | The talks on the path, the optional scenes, the look-ats that change, sounds picked by the owner's ear, the owner's last word on the lines | played | 3 |

The hours are our own working time, from the record: on 13 December nine scenes, the Stormroc's fight and the scene steps they
lacked took about six, and a first art pass took 45 to 75 minutes a room. Waiting for the game or the graphics card is not counted.

Step 1 comes first because nearly everything after S13 waits for it, and because a try that fails changes the plan. From step 2 on
it is the order of play, since each scene reads what the one before it set. This PC's New Game already starts in the Lift Landing.

### 2. What is left, and what it waits for

#### Scenes: 19 of 28, and 238 of the script's 323 windows

*Number* is the story number of section 3: a scene plays at the first and leaves the second. S07, S11 and S12 keep the flags the
script gives them.

| Scene | Room | Starts | Number | Waits for | To settle while wiring |
|---|---|---|---|---|---|
| S07 | Shrine, lower shelf | on the way across | | nothing | |
| S11 | Spur Gate | first entry | | nothing | The sentry's standing line repeats the scene and is never heard before it: put the later line in its place |
| S12 | Drill Yard | first entry | | nothing | The same for Konrad, the Corporal and Margit |
| S13 | Captain's Quarters | talk to Hilde | → 10 | nothing | 37 windows, the longest. Steiner's mark `pardon` lies on the table, not on the floor: he needs one in front of it. Ends by loading the room again |
| S14 | Signal Tower | entry | 10 → 20 | a painted piece that changes | The mirror tilts three times. Lotte works it from the wheel at the foot, where the look-at has its chains: the deck has no floor, and only the player can climb a ladder |
| S15 | Bell Loft, then Cloister | follows | 20 → 30 → 40 | the leader out of sight; an arrival | Rill needs a row in the loft, two knights on the terraces. The ATE banner goes on the scene itself (`ate = true`, played, though lint calls it old): the other form starts only at a door |
| S16 | Signal Tower | follows | 40 → 50 | a painted piece that changes; the ship | The view can rise 75 rows, no more. The ship has to come up inside that |
| S17, landing, S18 | HG_YARD_H | follows | 50 → 60 | the room, the fight, the hunters' figures | One scene round its fight, as in the Roost. Eisenhild starts at the ramp's foot: a ramp is paint, not floor. Ends by loading the Yard again, empty but for Mothie |
| S19 | Watch Steps, winch ledge | entry, by the Yard's way out | 60 → 70 | that way out | The ledge holds four people, which is the cast. A scene cannot hand over the logbook: a one-time `[[event]]` under Steiner's feet can (`give_folklore`). Freya leads again from the Roost's door on, not here: one leader a room |
| S20 | Shrine | at the head of the flight, about (-840, -1630) | 70 → 80 | the moogle next door | Starting there lets a worn-out pair turn back and rest. The saddle holds 24 people and the scene wants about 15: eight named, six more ("That's a whole company!"), and Freya. Ends by loading the room again |
| S21, Eisenhild, S22 | Shrine | entry | 80 → 90 | her fight on master; her figure; the pair at level 26 | One scene round its fight. She comes up the flight, the way the party came: the script has her walk in from the gorge, where there is no floor |
| S23 | HG_SHRINE_E | follows | 90 → 100 | the room; an arrival at the bridge | Konrad and Corvin leave at the end: both are wanted elsewhere |
| S24 | HG_GATE_E | first entry | 100 → 110 | the room | |
| S25 | Captain's Quarters | entry | 110 → 120 | the later Yard, which leads there | The pardon still lies on the table |
| S26 | HG_YARD_E | always | | the room | No windows. A walker can hold nothing, so the planks lie stacked |
| S27 | Bell Loft, then Cloister | entry | 120 → 130 → 140 | an arrival at the bell tower's door | The bells are paint. Sound, the view and people looking up carry it; a swinging bell only if try 4 makes it cheap |
| S28 | HG_SHRINE_E | entry | 140 → 150 | the room | Nine people. What follows the last fade is the owner's: credits, a save, the title |

`story.toml` starts S18 and S22 "back from the battle". Each is better part of the scene that starts its fight, as S09 is: nothing
can come between the win and what follows it.

#### Later rooms: five, not four

The Watch Steps have the cut bridge in the middle of their picture, and the epilogue's bridge lands on them.

| Room | Copy of | What changes in the picture | Floor | Who is there |
|---|---|---|---|---|
| 31714 HG_YARD_H | the Yard | the hunters' ship, lying along the east rim over the Mist with its ramp on the square | as it is | the scene's cast, then only Mothie |
| 31715 HG_SHRINE_E | the Shrine | the bridge whole, in the ship's pink planks and tarred rope; offerings going both ways | the bridge's near end, with a door on it | the casts of S23 and S28 |
| **31718 HG_WATCH_E** | the Watch Steps | the same bridge from its other side | the same at this end (marker `bridge_end`) | the sentry |
| 31716 HG_GATE_E | the Gate | half the palisade down, its planks stacked, the hull behind it partly stripped | as it is | the cast of S24 |
| 31717 HG_YARD_E | the Yard | the hull coming apart, planks in stacks | as it is | Margit, OneArm, the Corporal, DrillB, the Child until S27, two soldiers, a Burmecian |

- **The ship does not fit on the drill square.** One the size of the *Thistle* is 2,800 long and the square is 1,550 by 2,000. It would
  hide the forge and the way to the Tower, and Eisenhild has to walk there. Along the east rim it also throws its shadow outward.
- **What the scenes already offer:** `artpass/yard.py` has `STRIP`, `STACKS` and `EXTRA` (one more piece: the ship);
  `artpass/gate.py` has `BAYS_OUT`, `STACKS`, `CREST` and `CAMP_STRIP`. The mended bridge does not exist: `Gorge(bridge="rebuilt")` in
  `artpass/gorge.py` stops with an error. The two rooms draw different lays of the gorge, so its builder takes its line from the posts.
- **One hour for all of them (asked): the afternoon the rooms are painted in.** Dawn would mean new light for these, five more rooms
  painted again (the Cabin, the Long Ledge, the Flag Stair, the Cloister, the Bell Loft) and the other five shut. No line needs it.

#### People

Rows no cast list counts: two knights (S15, S20), two hunters (S17, S21), a soldier (S19), about four soldiers (S20), a Burmecian and
a soldier (S23), two soldiers and a Burmecian (S26), two deserters (S27).

Who moves about, so that nobody stands in two rooms at once:

| | to S14 | S15, S16 | S17, S18 | S19 | S20 to S22 | S23 | S24 to S26 | S27 | S28 |
|---|---|---|---|---|---|---|---|---|---|
| Rill | Cloister | Loft, Cloister | | | Shrine | | Cloister | Cloister | |
| Corvin | Cloister | Loft, Cloister | | | Shrine | bridge | Cloister | Cloister | bridge |
| Ondine | Loft | Loft | | | Shrine | | Loft | Loft | bridge |
| Hilde | Cabin | | Yard | | Shrine | | Cabin | Cabin | bridge |
| Konrad | Yard | | Yard | | Shrine | bridge | Gate | Gate | bridge |
| Lotte | Tower | Tower | | winch | Shrine | | Tower | Tower | bridge |
| Margit | Yard | | Yard | | Shrine | | Yard | Yard | |
| the Child | Cloister | Cloister | | | | | Yard | Cloister | bridge |
| Old Pell | Lift | | | | | | Lift | Lift | bridge |

#### Small things

- **Changed lines: 33 rows, 28 to write.** The five in the Cloister after `bells_armed` can never be seen: the party does not get back
  there before the epilogue. Ten need no gate, because the line before them is never heard or the later room has a file of its own.
- **Look-ats that change: 8.** Four follow a first-entry scene and need one text only (roster, red nest, anchor, pulley); the offerings
  are HG_SHRINE_E's own. The spear rack, Ondine's ledger and Lotte's logbook wait for the kit (section 5).
- **Talks B1 to B9** wait for nothing, but for B4: it speaks of the Windpipe's lever, and that is not built.
- **The three optional scenes** wait for the kit (section 5).

### 3. The way through

**One number carries the story from S13 on:** the game's own story counter. A scene takes `requires_scenario` and `set_scenario`, a
person `scenario_min` and `scenario_max`. Eleven of the scene rows that are left need two flags, and a row takes one; the other way is
a helper flag for each, as `drip_ready` is. The scene itself moves the number on, so one that loads its own room again cannot start
twice. The number has been played in `examples/stolen-ember`, the engine acts on values this small nowhere, and a test can go
straight to any scene: `g.warp(31713, entrance=1, scenario=10)`. The named flags stay, and the same scenes set them: doors and
look-ats read flags only.

| Stretch | Where the party can walk | At the doors |
|---|---|---|
| New Game to S14 | all fourteen rooms | as today |
| S14 to S18 | nowhere: each scene ends in the next one's room | |
| after S18 | HG_YARD_H, to save and use a Tent at Mothie | its way out leads straight to the winch; the Cabin and the Tower are shut, with a line |
| S19 to S20 | Watch Steps, Roost, Windpipe, the Shrine's lower shelf | the Gate's door turns them back with a line, once `evac_ordered` is set (`blocked`) |
| S20 to S23 | nowhere | |
| the epilogue | fourteen rooms, four of them in their later form | five doorways lead to the later room, once `bridge_rebuilt` is set |

Walked on the door graph in these states: 16 doors to S14, 4 from the Yard to the standoff, 16 in the epilogue. Every scene's room can
be reached in its turn.

- **The five doorways:** Ledge to Shrine, Windpipe to Shrine, Roost to Watch Steps, Cabin to Yard, Tower to Yard. Each gets a second
  door just behind the first, one shut and one opened by the same flag. **Never two on one spot:** the engine asks only the first zone
  the player stands in, open or shut, and the other is dead. The Cabin's doorway is only 125 deep: try that one at a run. These
  doorways have been wired and walked, so they change only on the owner's word **(asked)**.
- **`zone.py check` asks for ten second doors.** Six of them are not needed: three lead into HG_YARD_H, which only a scene enters, and
  three lead out of the old Gate, Watch Steps and Yard, where nobody can stand by then. Answer those warnings in the README. The Roost's
  door to the fifth room is the one it does not know yet.
- **HG_YARD_H's way out skips the Gate,** whose picture shows the whole camp and would show it without the ship. The stop in the Yard
  stays, because BALANCE.md counts on it: without it 64 careful pairs in 100 get through the six scout fights planned for the way
  back, with it all of them (40 tries each). Only the forge is lost, since S18 sends Margit away.
- **The epilogue has one order:** the bridge, the Gate, the Cabin, then the bells. Ondine sends an early visitor over the bridge first.
- **Four short lines are new:** hers, and one each for the shut doors to the Gate, the Cabin and the Tower. We draft them, the owner has
  the last word.

### 4. The two fights

#### Eisenhild, the second boss

Her arena is on master. Her fight (`275b7021f`, `28060873f`, on `claude/highgale-heights-stronger-pass-f8a4b2`) has passed in the game:
her opening, more than ten turns, a win that brings back the Shrine, a loss that is a Game Over. What is left, in this order:

1. **Merge it** (the owner's word).
2. **Her own look (asked).** She wears Beatrix's figure, and the script now speaks of Beatrix three times as somebody else (S17, S25,
   B8). The same figure in other colors, once for the fight (`[[scene.enemy]] skin`) and once for the rooms (`[[mint]]`), and the two must
   be one person. The model has what the scenes ask for: a battle stance, and a kneel for S22.
3. **The save next door:** a moogle at the Roost end of the Windpipe **(asked)**. Without one the last save is five doors from the
   Stormroc and four from Eisenhild.
4. **S20, ending by loading the room again.** The game saves by itself on entering a room, so a lost fight comes back at S21, with 5
   windows to read and not 27. That is read in the engine's code, not tried: this step tries it.
5. **S21, `{ battle = 31721 }`, S22** as one scene, with the boss's music (`[[battle_bgm]]`; the Stormroc has song 35).
6. **The pair as BALANCE.md wants it.** Until the path's fights and shops exist, two silent `[[on_entry]]` rows in the Windpipe stand in
   for them: level 24 and the Ice Lance on the way out; level 26, the Ice Brand, Chain Mail for both and a refilled bag on the way back.
   They are marked as stand-ins, and go when the real fights come.
7. **Fight her for real** with Freya and Steiner, in both battle settings. So far only a New Game's Zidane has met her.

#### The landing, which is not on the list but stands in the script

Four hunters, after S17: battle 31722, a copy of `AC_E076B` in its third formation, with the numbers of BALANCE.md, section 5. Found
while reading its script:

- **A stock soldier runs off when a tenth of his HP is left,** and by the script and the engine his XP and gil go with him. BALANCE.md does
  not know that, and the pair's level counts on 5,000 XP from this fight. Take that line out, here and for the scouts.
- The fight picks among three formations by its own odds: give the one with four all of them (built in the kit, not played). Take the
  drops out. Nobody may flee.
- It sends nobody to another field and has no turn limit, unlike Eisenhild's.

It is fought on a stock battle map at first. Its own arena is baked from the finished Yard in step 6, like the other two.

**The hunters need colors of their own.** Hilde, Margit, Lotte, the Corporal, OneArm, the drill pair and the spur's two sentries all
wear the same soldier. Fresh red says who still serves, and red is Alexandria's already.

### 5. New for the kit

| | Piece | Who waits | The check | If it fails |
|---|---|---|---|---|
| 1 | Two doors in one doorway, one behind the other. The kit can do it; nobody has played it | five doorways | walked and run through in both states | one door with two destinations, as the original game builds it |
| 2 | A closing warp that names where to arrive. Today the party lands where the last door they used points | S15, S17, S23, S27 | in by entrance 1, out to entrance 3 | the scene's first step moves the leader, who is seen in the wrong place for a moment |
| 3 | A leader who is out of sight from the first frame | S15, both halves | the first frames after the fade show nobody | the script's own way out: Lotte tells what she sees |
| 4 | A scene step that shows, hides or plays a painted piece | S14, S16, perhaps S27 | a lamp that lights in the middle of a scene | a flash, a sound and the line |
| 5 | An optional scene that waits for a flag | the three of them | the menu appears after the flag and not before | they are left out |
| 6 | A look-at whose words change with a flag | three look-ats | both texts on one spot | the first text stays |

1 to 4 are step 1; 5 and 6 are step 7. Pieces 2 to 6 touch the kit's build core, whose full test run holds the PC for about two and a
half hours: ask before starting it, and offer the narrowed set the owner chose on 2026-12-10.

### 6. What can go wrong

| What | Why we think so | What we do |
|---|---|---|
| **The pair is too weak for either boss** | A New Game arrives at level 1. With the agreed start and nothing more, a careful player beats the Stormroc 36 times in 100 and Eisenhild 4, against 95 and 78 as agreed (one run of the balance scripts with today's numbers) | The start in step 2, the stand-ins in step 4 |
| **A door that leads nowhere** | Our notes and our check asked for two doors on one spot until tonight | Section 3, and try 1 before any room is touched |
| **A copied story fight brings its own ending** | Eisenhild's sent the winners to Alexandria Castle; the landing's soldiers run off | Read every function of a copied script, and play the win, before its scene is wired |
| A scene passes its replay and still looks wrong | S01 and S04 passed twice each with a fault the owner saw at once | The owner watches every scene. We look at the replay's pictures first |
| The finished scenes have faults nobody has met | S01 to S10 were each tested by jumping into the room; no run goes from door to door | The first run of step 2 does |
| The standoff jams | About 15 people; the fullest room so far has seven | Stand everybody up and look, before anyone walks |
| The later pictures disagree with each other | The bridge is seen from both ends, the hull from the Yard and over the Gate's wall, the ship from the Yard and the Tower | One builder for each, and the two rooms in one sitting. After every finish the moving flags of the Yard and the Tower are cut again |
| The fifth room runs into the story's flags | Rooms own eight flags each in order, 10400 to 10543, and the story's begin at 10544. `zone.py check` calls a nineteenth room an error | HG_WATCH_E needs none of its own: give it none, and teach the check that |
| Words drift apart | A wired line stands in `story.toml`, in the room and in its check, and the owner edits the first by hand | Change all three in one commit. Look for the owner's edits before any story work and again before a merge |
| Sessions get in each other's way | On the night this was written others held the boss, the script and the zone tools, on one game and one graphics card | One session on Highgale from step 0 on |
| The finished renders are lost | They stand in one worktree only, `highgale-heights-stronger-pass-f8a4b2` (`out/`, not in git) | Copy them before it is cleaned up, or render again: a few minutes a room |
| The test ledger is red | The last nightly run is from 2026-12-19, with one co-op test failing | Look at it before the first merge, as CLAUDE.md asks |

### 7. Decisions

| Decision | Instead of | Whose |
|---|---|---|
| Wire everything in copies, then paint | painting the later rooms first | ours |
| A fifth later room, the Watch Steps with the bridge | the bridge leading straight to the Gate, and the Watch Steps shut | ours; the owner is told |
| One hour, the afternoon, for the later rooms and the epilogue "nine days later" | gray cloud for the landing and dawn for the epilogue, as in the brief | **asked** |
| Eisenhild in colors of her own, the hunters in fresh red | the stock figures | **asked** |
| Wire the draft lines, S13's second half to S28, as they stand; the owner changes words after playing | waiting for the owner's revision | **asked** |
| A save moogle at the Roost end of the Windpipe, and a name for them | Mobell and Mothie only | **asked** |
| A rest in HG_YARD_H, and a way out that leads straight to the winch | walking through the Gate, which would need a sixth later room; or no stop at all, which the way back cannot afford | ours |
| Later rooms of their own | one room with painted pieces that a flag switches: it would cut new floor into two walked rooms and gate every person once more | ours |
| Lotte stays at the foot of the tower | floor on the deck, and a ladder she cannot climb | ours |
| The later rooms' first art pass on Fable, as Highgale's were | Opus, as the later passes were | ours; the owner is told |

**The first commit** of step 0 puts these into every file that says otherwise: `zone.toml` (the fifth room, the light, HG_YARD_H's
changes, the dawn beats, battle 31722); README's room and door tables; BALANCE.md's line on the forge after the landing; STYLE.md's
*The later rooms change the light* and the briefs of the Shrine, the Yard and the Gate; SCRIPT.md's clock; the staging notes in
`story.toml`, never its lines; `.claude/rules/highgale-heights.md`.

### 8. Not in this plan

Left for the piece after it: the path's twelve set fights and the return's six; the stall, the forge and what the moogles sell; the
two beds; the Windpipe's lever with its plank, and B4; the Ledge's jump (the kit's plays Zidane's clip whoever leads); the moving lift;
room music; and a line near the start that tells the player about Reis's Wind, without which both bosses are usually lost. Two things
found on the way belong to it. The Roost's first four fights have no place: as wired, the scene runs from the door into the Stormroc.
And whoever has not bought at the forge by S14 never can, and meets Eisenhild in the starting gear: 14 wins in 100.

---

## What was said to the owner with it

I'd wire the whole story first and paint last. The later rooms start as plain copies of the finished ones, you play Highgale from New Game to the last scene, and then I paint them once. The full plan is in `studies/aerie-campaign/PLAN.md`; nothing is built yet.

There's a bit more left than your list:
- **Scenes:** 19 of the 28.
- **Later rooms:** five, not four. The Watch Steps' picture has the cut bridge in the middle, so it needs an "after" version too.
- **Fights:** the hunters' landing in S17 is a battle of its own, and nobody has built it. Eisenhild's fight is done and passes in the game at speed 24. What she still needs is her scene, your word to merge, and a real try with Freya and Steiner.

**The order** (hours are my working time, judging by how long the first nine scenes took)
1. Write the plan into the zone's files, then try four small things on test rooms that nobody has done yet. The mirror and the airship need one of them: a scene can't change the picture today. (4 h)
2. The pair's starting level and gear, then S07 and S11 to S13. You can play from New Game to Hilde's confession. (3 h)
3. S14 to S19: the signal, the landing, the escape. (5 h)
4. The standoff and Eisenhild. (3 h)
5. The epilogue in unpainted rooms. **Then you play all of it.** (4 h)
6. The pictures, on Fable like the first passes: the bridge, the hunters' ship, the camp coming apart. (10 h)
7. Talks on the path, optional scenes, sounds, and your last pass over the lines. (3 h)

**What could go wrong**
- **Neither boss can be won today.** A New Game starts at level 1. Even from the agreed start, a careful player would beat Eisenhild about 4 times in 100, not 78. Until the path's fights and shops exist, I'll set the level and gear before each boss.
- **Losing to Eisenhild would replay 27 windows of talk.** I'll reload the room after the standoff, so it should be 5.
- **The hunters' ship doesn't fit on the drill square.** I'd lay it along the cliff edge with its ramp on the square.
- **S01 to S10 have never been played door to door,** only one scene at a time. I expect the first full run to find faults.

**What I need from you**
1. **What time of day is it in the later rooms?** The draft has the epilogue at dawn, and the style guide has gray skies for the landing. Dawn means repainting five more rooms and shutting five others. I suggest the same afternoon sun everywhere, still nine days later.
2. **Can I recolor Eisenhild?** She looks exactly like Beatrix, and the script now mentions Beatrix three times as someone else. I'd recolor her in the fight and in the rooms, and put the hunters in fresh red so they don't look like Hilde's people.
3. **Do you want to revise the lines before I wire them, or after?** The second half of S13 to S28 is still my draft. I suggest after, once you've seen the scenes play.
4. **Can I put a save moogle in the Windpipe, and what's their name?** It's next door to both bosses; without it the last save is four or five rooms back. I'd call them Mogust.

"Yes to all" is enough, and I start with step 1. It would also let me do two things I need your word for:
- merge Eisenhild's fight to master;
- change doors you've already walked: five get a second trigger, so that they lead to the new rooms once the bridge is mended, and the one from the Watch Steps to the Gate is shut while the hunters hold the spur.
