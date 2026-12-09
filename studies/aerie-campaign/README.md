# Highgale Heights: two refugee towns on a windy cliff

A campaign of fourteen new rooms plus four later-state versions: a Burmecian monastery and an Alexandrian
deserters' camp at the two ends of a high, windy cliff, and the six-room path between them. Freya and
Steiner, on a side quest after Queen Brahne's death.

**Status: the plan, checks done.** The story, the rooms, the doors, the flags and the cast are agreed with the
owner, and the checks before the blockout passed in the game (see *Checks before the blockout*). **Blockout
done: 14 of 14 rooms** (M1 the Lift Landing, M2 the Cloister Terraces, M3 the Rain Hall, M4 the Bell Loft, P1
the Flag Stair, P2 the Long Ledge, P3 the Offering Shrine, P4 the Windpipe, P5 the Roost, P6 the Watch Steps, G1 the
Spur Gate, G2 the Drill Yard, G3 the Captain's Quarters and G4 the Signal Tower, deployed to 31700-31713 and walked in
the game). **The brief is written** (`brief/STYLE.md` and one file per room; *The brief* below). The production
order is in *How it gets made* at the end; the blockout's tools are in *The blockout*.

The rooms are made the way Black Lantern Village was ([`../village-cave-campaign/`](../village-cave-campaign/README.md)):
each one blocked out in Blender on its exact field camera, wired and walked in the game, then given an art
pass that replaces only the picture.

---

## The story

**When.** After Brahne's death. Garnet is queen; Burmecia is being rebuilt.

**Who you play.** Freya and Steiner, a party of two.
- **Steiner** comes on Garnet's orders with a royal pardon for a band of deserters: Alexandrian soldiers
  who refused an unjust war.
- **Freya** comes after a rumour of Burmecians living high in the cliffs, to tell them Burmecia is being
  rebuilt and they can go home.
- Both rumours point to the same place, so they travel together.

**The place.** Highgale Heights, a high cliff that rises above the Mist. On the Mist Continent the Mist lies
low and breeds monsters; up here the constant wind keeps it pushed down, so every outdoor screen looks out
over a sea of Mist below the terraces. The only ways up are a hand-cranked basket lift and climbs nobody
survives. Each side has its own name for the place: the Burmecians say "the Bells' Height", the soldiers
say "the Spur". "Highgale Heights" is the outsiders' name, the one Freya and Steiner use.

**The two towns.**
- **The Cloister of Nine Bells** ("the Bells"): an old monastery cut into the rock, older than either
  group, found empty by Burmecians who fled the destruction of their city. Burmecians love rain, and this
  cliff is dry and windy: being here is an exile in itself.
- **Thistle Spur**: the deserters' camp on a rock spur at the far end. They deserted in a small Alexandrian
  transport airship, the *Thistle* (Alexandria names its airships after flowers), and crash-landed on the
  spur. The ship cannot fly down, so they are stranded. Its timber is the palisade, its overturned hull the
  barracks, its stern cabin the captain's quarters. Alexandria's regular army is mostly women, so the
  deserters are too, with one old Knight of Pluto.

**The heart of it.** Each group fears the other, and only one of them knows why. Some of the deserters,
their captain among them, **marched on Burmecia before they deserted**.
- The Burmecians think the far camp is an Alexandrian outpost watching them, waiting for orders.
- The deserters know exactly who lives at the monastery. Their guilt is why they stay hidden.
- The path between, **the Gale Walk**, is a no-man's-land with one bridge cut. Each side thinks the other
  cut it. The captain cut it, so her soldiers could never be ordered across.

**The offerings.** Every few nights, grain and lamp oil appear at a little shrine on the path. The
Burmecians think the wind leaves them. It is the deserters: they cut the bridge's walkway and rails but
left the two main cables, and on them they rigged a **pulley basket** that runs low under the cliff's edge,
where the monastery cannot see it.

**The Stormroc.** A giant bird nests on the path's cliffs with her flock. The Burmecians call her "the
Wind's Mother", the soldiers "Big Hen". Her flock attacks anyone on the open ledges and has wrecked lift
baskets: she is why nobody crosses, why the offerings travel by cable at night, and why the Burmecians
cannot easily come and go. Both towns have lost people to her. **Beating her is what makes one settlement
possible at the end.**

**The hunters.** Alexandrian loyalists who never accepted Garnet, led by Commander Eisenhild. To them the
deserters lost the war, and the pardon means nothing. They find the Heights by **following Steiner**.

**The mistaken signal.** After she confesses, the captain has her lookout flash *"we mean you no harm"*
toward the monastery in old Alexandrian mirror code. The Burmecians cannot read it, take it for an attack
signal, and arm. A peace signal starts the standoff.

### The path of play

| # | Beat | Where | Flag set |
|---|---|---|---|
| 1 | **Arrival.** The basket lift brings Freya and Steiner up out of the Mist. The sentry crosses spears at Steiner's armour; Freya vouches for him. | M1 | `arrived` |
| 2 | **The monastery.** Freya brings the news of Burmecia. They do not trust it, and will not come down while "the outpost" watches the path. Sir Corvin wants to strike first. Mother Ondine asks Freya to find out what the soldiers want. | M2, M4 | `ondine_asked` |
| 3 | **The first crossing.** The shrine and its offerings, the cut bridge, the pulley under the ledge (grease on the wheel). The long way round through the Windpipe and the Roost. | P1-P5 | `cable_found` |
| 4 | **The Stormroc.** The flock scatters. | P5 | `stormroc_down` |
| 5 | **Thistle Spur.** The sentry panics at Steiner's armour. Sir Konrad. The captain turns down the pardon: she will not go home forgiven while the people she wronged still hide. She admits she marched on Burmecia, with Freya standing in front of her. | P6, G1-G3 | `hilde_confessed` |
| 6 | **The signal.** Lotte flashes the peace message. | G4 | `peace_signal` |
| 7 | **ATE (Active Time Event).** At the Bells, Mother Ondine sees the flashes; Sir Corvin arms the knights. | M2 (shown from G4) | `bells_armed` |
| 8 | **The hunters land.** Lotte spots their airship coming up out of the Mist; it lands on the drill yard. The first hunter fight. Captain Hilde orders the escape by the cable. | G4, G2 | `hunters_landed` |
| 9 | **The return crossing.** The soldiers go by cable, a few at a time; the party goes back the long way, past hunter scouts. | P6-P1 | `evacuated` |
| 10 | **The standoff.** At the shrine: armed Burmecians on one side, deserters coming off the cable on the other, the hunters behind them. Freya speaks for the soldiers; the Dragon Knights hold the shrine ledge beside them. | P3 | `standoff_done` |
| 11 | **Commander Eisenhild.** The final boss, at the cut bridge. | P3 | `eisenhild_down` |
| 12 | **Epilogue.** See below. | P3, G1-G3, M2, M4 | `bridge_rebuilt`, `named` |

### The epilogue

The deserters stay, and the two groups become one settlement, **Thistlebell**, named together.
- **Thistle Spur (G1, G2):** soldiers pry the *Thistle*'s hull planks off and carry them down the Watch
  Steps. **The ship that stranded them becomes the bridge that joins them.** The palisade is half down.
  Sir Konrad finally takes his helmet off.
- **The Captain's Quarters (G3):** the Burmecia orders are burned in the stove. Hilde accepts the pardon
  and stays anyway, as a free woman.
- **The Offering Shrine (P3):** the bridge rebuilt from ship timber. The shrine is the common ground between
  the towns; offerings go both ways now.
- **The Bells (M2, M4):** Mother Ondine rings all nine bells, the clapper untied. Most Burmecians stay;
  Sir Corvin and a few young knights go home with Freya to help rebuild Burmecia.
- **The naming:** the last scene, at the shrine.

---

## The rooms

Ids 31700-31717 for the rooms, 31720-31721 for the two boss battles: dev-scratch slots (band 30000-32767),
unregistered in every live mod folder's `DictionaryPatch.txt` when this plan was written. **Re-read the live
registrations before the first deploy** (EventDB ids are global across folders). Deploy names carry the
prefix `HG_`.

Cameras are Black Lantern Village's presets (`blockout/rooms.py` there): `ext` (pitch 28), `ext_wide`
(768 x 448, scrolls sideways; proven in the game), `int` (cut-away interior), `cave` (pitch 36).

| id | name | room | kind | camera |
|---|---|---|---|---|
| 31700 | HG_LIFT | M1 The Lift Landing | exterior | **high** (pitch 48) |
| 31701 | HG_CLOISTER | M2 The Cloister Terraces | exterior | **ext_wide** |
| 31702 | HG_RAINHALL | M3 The Rain Hall | interior, cut-away | int |
| 31703 | HG_BELLLOFT | M4 The Bell Loft | interior, open arches | int |
| 31704 | HG_FLAGSTAIR | P1 The Flag Stair | exterior | ext |
| 31705 | HG_LEDGE | P2 The Long Ledge | exterior | **ext_wide** |
| 31706 | HG_SHRINE | P3 The Offering Shrine | exterior | ext |
| 31707 | HG_WINDPIPE | P4 The Windpipe | cave | cave |
| 31708 | HG_ROOST | P5 The Roost | exterior | **ext_wide** |
| 31709 | HG_WATCH | P6 The Watch Steps | exterior | ext |
| 31710 | HG_GATE | G1 The Spur Gate | exterior | ext |
| 31711 | HG_YARD | G2 The Drill Yard | exterior | **ext_wide** |
| 31712 | HG_CABIN | G3 The Captain's Quarters | interior, cut-away | int |
| 31713 | HG_TOWER | G4 The Signal Tower | exterior | **low** (pitch 6, distance 9000, fov 22) |
| 31714 | HG_YARD_H | G2 with the hunters' airship landed | exterior | ext_wide |
| 31715 | HG_SHRINE_E | P3 in the epilogue: the bridge rebuilt | exterior | ext |
| 31716 | HG_GATE_E | G1 in the epilogue: the palisade half down | exterior | ext |
| 31717 | HG_YARD_E | G2 in the epilogue: the hull being stripped | exterior | ext_wide |
| 31720 | HG_STORMROC | battle: the Stormroc | battle | |
| 31721 | HG_EISENHILD | battle: Commander Eisenhild | battle | |

**Why separate later-state rooms.** The airship on the yard, the rebuilt bridge and the half-torn-down
palisade change the background picture. Stock FF9 does the same thing with separate fields for a place in
a different story state, and the Blender scene already exists, so a later-state room is a few pieces swapped
and a re-render. If the kit turns out to switch a background layer on a story flag, HG_YARD_H can fold back
into HG_YARD.

### Doors

```
M1 Lift Landing -- M2 Cloister Terraces -- M3 Rain Hall
                          |  \
                          |   M4 Bell Loft
                          |
                   P1 Flag Stair -- P2 Long Ledge -- P3 Offering Shrine
                                                        |   (the cut bridge: no door until the epilogue)
                                                   P4 Windpipe -- P5 Roost -- P6 Watch Steps
                                                                                   |
                                         G3 Captain's Quarters -- G2 Drill Yard -- G1 Spur Gate
                                                                     |
                                                                G4 Signal Tower
```

- The lift in M1 is not a door out: the party never goes back down.
- The Windpipe opens from the shrine's saddle, below the cut bridge, and comes out at the Roost.
- **Epilogue:** HG_SHRINE_E's bridge is a door straight across to P6, the short way at last.
- Later-state rooms replace their room in the door graph once their flag is set (HG_YARD_H from
  `hunters_landed` until `evacuated`; the `_E` rooms from `bridge_rebuilt`).

### Room by room

**M1. The Lift Landing** (high camera: looking down past the platform into the Mist)
- A stone winch house cut into the cliff; the basket lift comes up out of the Mist; a gate leads up to the
  cloister. Old Pell, the lift-keeper, turns the crank.
- First visit: the sentry crosses spears in front of Steiner; Freya vouches for him.
- Details: the winch's big wooden wheel, coils of rope and counterweight stones, the Mist churning below the
  platform's edge, a Burmecian banner faded almost white.
- Kit: the lift is a moving platform (`[[platform]]`, proven in the game).

**M2. The Cloister Terraces** (ext_wide, the hub)
- A terraced courtyard on four levels round a bell tower. The shop (Burmecian goods, spears for Freya) and
  the save moogle, Mobell.
- People: refugee families; children playing at Dragon Knight jumps; Sir Corvin drilling the young knights
  on the high ledges, an empty spear rack beside him (the Stormroc's dead).
- States: wary at first, Corvin wants to strike "the outpost" -> the ATE: the knights arming, Ondine failing
  to stop him -> after the standoff: a few deserters in the courtyard, uneasy, given water -> epilogue: all
  nine bells ringing.
- Details: fog nets on frames along every terrace edge, dripping into carved stone channels; prayer flags
  strung from the bell tower to the cliff; wind-bent pines growing out of the walls; moss only where the
  nets drip.
- Kit: the training ledges are jumps (`[[jump]]`); the bell and the flags swing (`[[prop]] motion`).

**M3. The Rain Hall** (int)
- The old monks' hall, now a dormitory, built round the rain-shrine: a stone basin under a line of drips
  fed from the fog nets. Old Burmecians sit in the drip to feel rain again. The rest point; a quiet scene
  with Freya.
- Details: bedrolls in the monks' alcoves; a carved Burmecian rain motif cut over the monks' older carvings;
  puddles kept on purpose; wind moaning through a high slot window.
- Kit: Black Lantern Village's cut-away builders (the Inn, the Elder's House).

**M4. The Bell Loft** (int, open arches)
- Mother Ondine lives at the top of the bell tower beside the great wind bell. Through the arches: the far
  spur, which she has watched for years. She gives Freya the task; later she sees the flashes first.
- Details: the bell's clapper tied off with cloth (it rings on its own in a storm); a Burmecian telescope;
  a ledger of every offering found at the shrine; wind chimes made from old armour scraps.

**P1. The Flag Stair** (ext)
- The monastery's last terraces step down onto the path. A Burmecian sentry. The first scripted gust.
- Details: prayer-flag lines across the whole picture; fog nets; wind-bent pines; steps cut into the rock.

**P2. The Long Ledge** (ext_wide)
- A shelf along the cliff face. The first battles; jumps across gaps; one stretch with no handrail.
- Details: plank walkways pegged into the rock; the Mist sea below; waxy plants in the cracks; a collapsed
  section you jump.
- Return state: hunter scouts.

**P3. The Offering Shrine** (ext)
- A roofed stone cairn on a rocky saddle. The cut bridge's near end, its ropes hanging into the gap; across
  the gap, the far anchor post. The hidden pulley under the ledge. **The standoff and the final boss are
  here.** The Windpipe opens below the saddle.
- Details: offerings stacked under the little roof; flags snapping.
- Epilogue: HG_SHRINE_E.

**P4. The Windpipe** (cave)
- The way round: a tunnel through a buttress of rock, the wind howling through it. A lever lowers a plank
  over a crack.
- Details: light through slots in the rock; old monks' carvings.
- Kit: the lever is a `[[mechanism]]` (proven in the game).

**P5. The Roost** (ext_wide)
- The nesting cliffs. Bird battles and the Stormroc. Return state: hunter scouts.
- Details: nests woven from scavenged cloth, some of it **Alexandrian red** (a clue); feathers on the
  updraft; bones.

**P6. The Watch Steps** (ext)
- The climb toward the garrison gate. The cut bridge's far anchor: the axe marks show it was cut **from this
  side**. The cable's winch, where the escape starts.
- Details: a signal-mirror post; a sentry with the insignia torn off; a neat windbreak wall.

**G1. The Spur Gate** (ext)
- A palisade of salvaged ship timber, a watch platform, a barred gate.
- First visit: the sentry sees Steiner's armour and panics, sure he has come to arrest them all; Steiner's
  dignified announcement does not help. While the hunters hold the spur: hunters at the gate.
- Details: hull planks with rivets and peeling paint; a torn-down Alexandrian crest leaning on the wall, face
  to the stone; windbreak screens of woven reeds.
- Epilogue: HG_GATE_E.

**G2. The Drill Yard** (ext_wide, the hub)
- A swept yard on the spur's back: the forge (Sergeant Margit sells weapons and armour, Alexandrian blades for
  Steiner), the save moogle Mothie, the barracks in the *Thistle*'s overturned hull.
- People: soldiers drilling; Sir Konrad polishing his helmet; a soldier with one arm (the Stormroc), or a
  name scratched off the duty roster.
- Details: vegetable terraces behind dry-stone windbreaks, neat as a parade ground; washing lines snapping in
  the wind; practice dummies, the spear dummies quietly put away; Alexandrian red faded to pink everywhere.
- Later states: HG_YARD_H (the airship on the yard, the first hunter fight), HG_YARD_E.

**G3. The Captain's Quarters** (int, the ship's stern cabin)
- The confession. Captain Hilde turns down the pardon, admits Burmecia, and orders the peace signal. Stage
  Freya and Hilde close in the small room and keep them still for the whole conversation.
- Details: slanted cabin walls; stern windows cracked from the crash; a map table still pinned with the
  Burmecia campaign map; her orders kept in a box, unburned; Steiner's pardon scroll on the table, unopened.
- Epilogue: the orders burned in the stove (NPC and prop state; no new room).

**G4. The Signal Tower** (low camera: the tower rises up the frame)
- The tip of the spur: a timber tower, a big mirror on a pivot, flag poles, Lotte the lookout. The peace
  message, then the hunters' airship coming up out of the Mist.
- Details: the mirror's cranked frame; flags in Alexandrian signal colours; a logbook of every Burmecian
  light seen at night.
- Kit: the mirror is a `[[mechanism]]`.

---

## Flags

Allocate from **`flag_base = 10400`**, 8 bits per room (18 rooms: 10400-10543), story flags from
**10544**. That is inside the campaign lane (`ff9mapkit/ff9mapkit/flags.py`: 8712 up to 14663), clear of the
other campaigns' own windows (Black Lantern Village and the click-authoring playtest from 8712, Stolen
Ember from 8800) and above the old pre-partition kit bands at 8840-9600 that some older deployed bench
fields still carry. **The campaign lane is shared by design** (the live opening campaign spans all of
it), so like Black Lantern Village this campaign is its own New Game and never shares a playthrough with
another campaign. Re-check against `flags.py` when the campaign file is written.

Story flags, in the order they are set: `arrived`, `ondine_asked`, `cable_found`, `stormroc_down`,
`hilde_confessed`, `peace_signal`, `bells_armed`, `hunters_landed`, `evacuated`, `standoff_done`,
`eisenhild_down`, `bridge_rebuilt`, `named`. The moogle letters use the kit's Mognet support.

## Battles

- **Encounters:** P2 and P5 (birds and wind creatures), P4 (cave). After `hunters_landed` until
  `eisenhild_down`: hunter scouts on P2-P6.
- **The Stormroc** (31720), on the Roost. **Commander Eisenhild** (31721), at the shrine. Stock enemies stand in
  at first, as the Root Warden used Gizamaluke; battle backgrounds chosen at the battle step (stock cliff
  maps, or an arena baked from the room's scene the way Black Lantern Village's boss arena was).

## Cast

| Who | Where | Role |
|---|---|---|
| Freya | party | Leads at the Bells end; brings the news of Burmecia |
| Steiner | party | Leads at the Spur end; carries Garnet's pardon |
| Mother Ondine | M4 | The Abbess. Cautious and patient; has watched the spur for years |
| Sir Corvin | M2 | Freya's old Dragon Knight teacher. Wants to strike first; goes home with Freya at the end |
| Old Pell | M1 | The lift-keeper. The first face you meet; comic and tired |
| Mobell | M2 | Save moogle at the Bells. Writes to Mothie |
| Captain Hilde Arnholt | G3 | Marched on Burmecia, deserted, cut the bridge |
| Lotte | G4 | The lookout. Sends the peace signal, spots the hunters |
| Sergeant Margit | G2 | Quartermaster; runs the forge |
| Sir Konrad | G2 | A Knight of Pluto from before Steiner's time. Steiner looks up to him, and is horrified to find him here |
| Mothie | G2 | Save moogle at the Spur. The two moogles are the only ones in the Heights who have been talking all along |
| Commander Eisenhild | P3 | Leader of the loyalist hunters; the final boss |

---

## Checks before the blockout

Done in the game with the test harness on three scratch rooms (`checks/`, ids 31730-31732):
`checks/check_rooms.py`, **21/21 checks** on the last run (`.harness-runs/20261208-233639-check_rooms`).

1. **Freya and Steiner, a party of two, the leader per room: WORKS.**
   - Room A (`checks/freya_room.field.toml`): `[party] remove = ["zidane"]`, `add = ["freya", "steiner"]`, and
     `[player] model = "GEO_MAIN_F0_FRJ"`. You walk as Freya, and the battle party is exactly Freya and Steiner.
   - Room B (`checks/steiner_room.field.toml`): `[player] model = "GEO_MAIN_F0_STN"` and no `[party]` block.
     You walk as Steiner, through the door from A, and the party is still Freya and Steiner.
   - **A cast scene can script the re-skinned player.** In each room the player turns, plays a gesture by name
     (`think_1_1` for Freya, `angry_1` for Steiner), speaks and walks beside the other character as an NPC.
     A sampler read the player's body and clip all through each scene: every clip came from that character's
     own rig (`ANH_MAIN_F0_FRJ_*`, `ANH_MAIN_F0_STN_*`), none from another. So the plan's worry (gestures
     glitching on a re-skinned player) does not apply to scenes the kit writes; it applies to forks of stock
     scenes, which this campaign has none of.
   - After a battle the player still wears the room's character, and walks.
   - **Rules this found for the build:**
     - Write `[player] model` as the GEO name (or the id: Freya 192, Steiner 5489). `"freya"` does not resolve;
       `lint` now refuses it and names the model to write (it used to pass it while `build` refused it).
     - **Every room where a battle can start needs the after-battle handler**, which an `[encounter]` block
       brings (FORMAT.md: "otherwise the player freezes on battle return"). Without it the player had control
       and could not move. That covers the boss rooms (P3, P5) and the hunters' yard (HG_YARD_H) as well as the
       rooms with random battles.
     - A room's scene needs its own once-flag. Two separately deployed rooms both get the automatic flag 14704,
       so the second room's scene never played. In the campaign each room gets its own window from `flag_base`,
       but only the first scene of a room gets a slot there: the hubs (M2, G2) and the shrine (P3) carry
       several scenes, so give every scene after the first an explicit flag from the story range.
2. **A room taller than the screen (G4): WORKS.** `checks/tall_room.field.toml` is 384 x 896 (twice the height
   of a screen) with numbered bands as its picture. Frames at the south end, the middle and the north end show
   canvas rows about 610-850, 200-460 and 130-370: the view follows the player up the whole canvas. Caveat:
   the test walked a long floor away from the camera; the real tower rises in height, climbed by a ladder.
   The view follows where the player is on screen either way, but a ladder up a tall room is not tried yet.
3. **A low and a high camera: WORK** (`checks/check_angles.py`, 10/10, frames read at every corner). The owner
   asked for one or two low or high shots in this campaign. FF9's own field cameras pitch about 0-50 degrees down
   (most 15-30); Black Lantern Village used 27-36. Picked: **M1 the Lift Landing HIGH** (48 degrees, looking down
   past the platform into the Mist) and **G4 the Signal Tower LOW** (6 degrees, the tower rising up the frame).
   - High, 48 degrees (`checks/high_room.field.toml`): at all four corners of the floor the feet sit on the painted
     outline, and the view scrolls with the player.
   - Low, 6 degrees (`checks/low_room.field.toml`): **the camera must stand far back with a long lens**, distance
     9000 and fov 22. At the kit's default (4500, fov 42.2) the floor's front came within about 1500 of the camera
     and the engine clipped the player out there (one frame showed only his tail). Far back, all four corners are
     on the outline. The floor is a band in the bottom quarter of the frame (canvas rows about 243-320): the low
     room is walked mostly side to side, and the upper three quarters belong to the tower.
4. **The moogles' names: CLEAR.** Neither "Mobell" nor "Mothie" appears in any of the game's 817 field
   scripts' text, nor anywhere in this repo. FF9's own moogles nearest them: Mogki, Mogmi, Moguo, Mosh, Mois,
   Monty, Moodon, Mopli.
5. **Wind:** not tested. Scripted gusts only (control locked a moment, a shake, something blowing past);
   wind that pushes the player stays out of the plan.
6. **Particles:** not tested. Nice to have; nothing in the story depends on them.

Harness notes for walking these rooms: a door into a room whose entry scene takes control needs
`route_cross(handoff=True)`; a kit room has no stock script for the harness to predict its movement axes
from, so `checks/check_rooms.py`'s `prior_of` reads them from the deployed script.

## The blockout

`blockout/` makes each room from plan to field: `py studies/aerie-campaign/blockout/run.py --room <key>` (wire,
cams, render, finish, rewire, build, lint, probe). A room is a row in `blockout/rooms.py`, a ground plan
`blockout/plans/<key>.py` and a Blender scene `blockout/scenes/<key>.py`, plus its hand-written logic in
`HG_<NAME>/hg_<name>.field.toml`.

The tools are Black Lantern Village's, unchanged: `blockout/hm.py` hands them THIS campaign's `rooms.py` (they
know a campaign only through `import rooms`), so `run.py` here runs them through it. A plan or scene of this
campaign calls `hm.use_our_rooms()` before importing `planlib` or `bl_block`.

`blockout/walk_room.py` walks one room in the game (`HG_ROOM=<key> py tools/play.py ...`): every arrival, a few
spots, the press events, a frame of each. It never takes a door to a room that is not built yet (an unregistered
id black-screens the game).

| room | state |
|---|---|
| M1 the Lift Landing (31700) | blocked out, deployed, 6/6 in the game (arrivals, spots, the winch's press event) |
| M2 the Cloister Terraces (31701) | blocked out on four terraces (0, 320, 640, 960) joined by three flights, the bell tower at the back; deployed, 25/25 in the game: all five arrivals and six spots at the plan's floor height by the engine's own reading (half-way up two flights too), the three press events |
| M3 the Rain Hall (31702) | blocked out as a cut-away hall carved in the rock (one floor), the rain-shrine in the middle, alcoves round the walls; the door west to the Cloister is the passage running off the left edge; deployed, 20/20 in the game: both arrivals and six spots at the plan's floor height, the four press events |
| M4 the Bell Loft (31703) | blocked out as the cut-away top of the bell tower, its floor at 330: the great wind bell over a round opening, open arches on three sides; through the back arches the Mist, the Gale Walk's cliffs and, in the east arch where Ondine stands, the far spur with the deserters' camp; the door to the Cloister is the tower stair, down along the front from its head in the floor; deployed, 20/20 in the game: both arrivals and six spots at the plan's floor height (half-way down the stair too), the four press events |
| P1 the Flag Stair (31704) | blocked out on three levels (700, 330, 0), deployed, 19/19 in the game: every arrival and spot stands at the plan's floor height by the engine's own reading, up and down both flights |
| P2 the Long Ledge (31705) | blocked out round a shallow bay in the cliff's south face: the west landing (200), a plank walk pegged into the face over open air (down to 0, a rope rail on the drop side), the collapsed section over a cleft at the back of the bay, crossed for now on the one surviving stringer (the jump is the logic pass's: markers `jump_west`, `jump_east`), the bare shelf with no handrail (up to 300), the east landing with a way-marker cairn (300); the first room on `Stage.ground(deck=)`; deployed, 24/24 in the game: the three arrivals and six spots at the plan's floor height (on the planks and the stringer too), the four press events, the door to the Flag Stair (and its door back, 4/4) |
| P3 the Offering Shrine (31706) | blocked out on a rocky saddle (400) at the gorge the bridge used to cross: the shrine at the back against the cliff (a roofed stone cairn, the offerings under its roof, prayer flags on a pole and off its ridge); the prow at the right with the two anchor posts (front pieces 10, 11) and a timber stub of the bridge over the gap, its walkway and rails cut off and hanging into the gorge, the pulley under the stub, the two main cables sagging across with the basket on them; across the gorge the far anchor post and the Watch Steps; below the saddle's south-east face the Windpipe shelf (0), down a flight cut in the face, and the Windpipe's cleft running north in under the saddle (`to_windpipe`); the saddle left open for the standoff and the boss (markers `burmecians`, `deserters`, `boss`); deployed, 24/24 in the game: the three arrivals and six spots at the plan's floor height (half-way down the flight too), the four press events, the door to the Long Ledge (and its door back, 4/4) |
| P4 the Windpipe (31707) | blocked out as a natural hall through the buttress on the cave camera, its roof cut away (one floor, at 0): the way in from the Shrine's cleft up the bottom edge; across the chamber on a slant the crack, falling into the dark and splitting the walls on both sides, crossed by the monks' plank (two iron-bound timbers hinged at the near lip; its rope from a ring on the far end over the pulley on a hoist post to the lever, hauled over in its socket stone, front piece 11); the plank's strip is plain floor, so the floor is one piece, and the lever and the plank are the logic pass's `[[mechanism]]` (markers `lever`, `plank_a`, `plank_b`); along the back wall the monks' frieze, hooded figures with staffs walking toward a great bird with her wings spread over nine bells; the far mouth at the back-right under a rock arch (front piece 10), daylight in it, the path and the Mist beyond; shafts of daylight from slots in the roof onto the plank, the lever and the frieze; feathers blown in before the far mouth; deployed, 24/24 in the game: the three arrivals and six spots at the plan's floor height (on the plank over the crack too), the four press events, the door to the Offering Shrine (and its door back, 4/4); the Roost not deployed, not walked |
| P5 the Roost (31708) | blocked out as a bowl of bare rock under the Stormroc's nesting cliffs (the Hen's floor, at 0), open to the drop in front: the Windpipe's mouth in the buttress on the left, its passage running back into the dark under a rock arch and the rock roofing it (front piece 10, `to_windpipe`); the cliffs rising in shelves behind, a nest on each, streaked white under them; the red nest on a knuckle at the floor's back-left, Alexandrian red woven in and hanging down its face; the Stormroc's great nest on a pillar at the back-right (timbers, the rim of a lift basket, a Burmecian blue and an Alexandrian red banner); bones and feathers on the floor, nests on knuckles under the lip, a perch spire in the gorge; a shelf climbing east to the landing (350) and the way on (`to_watch`); the floor left open for the bird battles and the Stormroc (marker `stormroc`); deployed, 24/24 in the game: the three arrivals and six spots at the plan's floor height (half-way up the shelf too), the four press events, the door to the Windpipe (and its door back, 4/4); the Watch Steps not deployed, not walked |
| P6 the Watch Steps (31709) | blocked out across the gorge from the Offering Shrine, on three levels: the rim (350) along the gorge's east lip, the bridge end, where the cut bridge's far anchor post stands on the lip (front piece 10), axe notches on its east side and the rope ends cut clean, the ropes hanging into the gorge, the floor beside it left open for the epilogue's rebuilt bridge (marker `bridge_end`), the long way round coming in along the lip from the back-left (`to_roost`); below the rim's front-left the winch ledge (0), down a flight cut from the rim: the deserters' winch braced into the rock under the rim, the bridge's two main cables wound on its drum and running west across the gorge to the pulley under the Shrine's stub, the basket on them just off the lip (marker `basket`), grain sacks and an oil jar waiting; the Watch Steps, a long dressed flight climbing east, side-on to the camera, into the top landing (800): a dry-stone windbreak in its north-west corner, the sentry (insignia torn off) by his stool in its lee, the signal-mirror post on its south side (front piece 11), the path on east to the Spur Gate (`to_gate`); across the gorge the Shrine's prow, posts, stub and hanging walkway, from the Shrine's own plan moved into this room's frame; deployed, 24/24 in the game: the three arrivals and six spots at the plan's floor height (half-way down the winch flight and up the Watch Steps too), the four press events, the door to the Roost (and its door back, 4/4); the Spur Gate not deployed, not walked |
| G1 the Spur Gate (31710) | blocked out on the neck of Thistle Spur: the path in off the left edge along the spur's south flank (0, `to_watch`), its ramp climbing north-east onto the forecourt (300), the shoulder of the Heights rising on the left, the drop to the Mist along the front and the east lip; across the back the palisade of the *Thistle*'s hull planks (front piece 10), riveted, Alexandrian red faded to pink, the cream trim stripe at odd heights, bay by bay on the ship's ribs for posts, the west bays on a dry-stone wall, the rest on a rubble footing, raking shores; the gate in it, two posts and a lintel, the leaves standing open swung in (front piece 11, so a shut gate can be a layer), the bar leaning beside the east post, the sentry's lectern and log; the watch platform inside the palisade east of the gate (in piece 10), deck, rail, pent roof, a reed screen on its windward rail; the torn-down Alexandrian crest leaning face to the stone on the dry-stone wall; the painted thistle and the end of the ship's name (STLE) on a plank west of the gate; reed windbreaks along the east lip; over the palisade the camp sketched for the Drill Yard: the hull keel up, end on, its near end stripped to the ribs; the sentry (alexandria_soldier) right of the way in; deployed, 24/24 in the game: the three arrivals and six spots at the plan's floor height (half-way up the ramp and in the gateway too), the four press events, the door to the Watch Steps (and its door back, 4/4); the Drill Yard not deployed, not walked |
| G2 the Drill Yard (31711) | blocked out on the back of Thistle Spur, the deserters' hub, on one level (0): the way in from the gate up the bottom edge (`to_gate`) through a kerb of whitewashed stones along the yard's front and east side, a flagstone walk up to the drill square, marked out in whitewashed pebbles in the middle and left open (marker `airship`); on the left under the shoulder the *Thistle*'s stern cabin, broken off in the crash and lying canted (rolled toward the shoulder, its west side sunk), its cracked stern windows toward the camera, one lit, the gilt transom and THI..., the door cut into its east side (`to_cabin`); behind it the hull keel up, end on to the gate, its bow swung a little east so its flank reads, on its gunwales with a dry-stone footing under them amidships, stones on ropes over it, hatches, a stovepipe, its near end stripped to the ribs: the barracks porch, a bulkhead with the door, the duty roster on a board at their foot (one name scratched out); along the east kerb the practice dummies and the rack where the spear dummies are put away under a tarpaulin, past it vegetable terraces climbing the spur's rim behind dry-stone walls, and the washing lines; the forge at the back right (hearth, hood and chimney, a lean-to of hull planks, the anvil, a rack of blades); the path north between two signal-flag poles (`to_tower`), the Signal Tower sketched on the spur's tip; Sergeant Margit, Sir Konrad, a corporal and two soldiers drilling, the one-armed soldier, Mothie the save moogle; no front piece; deployed, 27/27 in the game: the four arrivals and six spots at the plan's floor height, the five press events, the door to the Spur Gate (and its door back, 4/4); the Captain's Quarters and the Signal Tower not deployed, not walked |
| G3 the Captain's Quarters (31712) | blocked out as the *Thistle*'s stern cabin seen cut away from the stern, as the yard's camera sees the wreck (int): the stern windows are the sawn near wall and show by their light, five cracked panes of morning sun on the crew's level deck; the hull rolled 12 degrees west, so the walls, the beam and the bulkhead's planking lean while the deck, the stove's pipe and the lamps' chains stand true; the forward bulkhead at the back with the paler outline of the torn-down crest, her bunk (tilted, the mattress propped level, the books slid to the shelf's low end) and her writing desk with the iron-bound box of her orders; the map table in the middle with the Burmecia campaign map pinned to it (front piece 11), the open deck before it left for the confession (markers `hilde_talk`, `freya_talk`; `pardon` on the table); the stove and the sword rack on the west wall, the sea chest at the front; the door east to the yard (`to_yard`), a gap in the sawn east wall; Captain Hilde (alexandria_soldier) at the second window from the east; the inside is 1.75 times the yard's drawn cabin; deployed, 22/22 in the game: both arrivals and six spots at the plan's floor height, the four press events, the door to the Drill Yard (and its door back, 4/4) |
| G4 the Signal Tower (31713) | blocked out on the LOW camera at the tip of Thistle Spur, the room turned so the camera stands west of the tip looking east along it; the WHOLE ROOM STANDS AT -1400 (the camera does not move): the game shows a 224-row window that follows the player and stops at the canvas's edges, and with the floor low on the canvas (a broad band, rows ~382-426, one level) that window is held at the canvas's bottom (rows 224-448) wherever the player stands, so the whole tower, the mirror and the flag heads (rows ~229-370) are on screen all the time (the first build, on a floor at 0, never showed the mirror from the floor); the cost is that the horizon is never on screen from the floor: the tower stands against the Mist sea; the tip ending in air on the left (event `view`; marker `airship_rises` on its edge), the path in from the Drill Yard on the right (`to_yard`), whitewashed kerb stones along the lip; the tower at the back of the band, the yard's height (deck at 700, not walkable), of the *Thistle*'s timber: four of its frames for legs, splayed, girts and X-braces of hull planks, a fascia and a parapet of the ship's bulwark, and on the deck the big signal mirror in an iron-bound frame on trunnions in a yoke on a turntable, aimed back at the monastery (behind the camera) so its face reads (front piece 10, its own layer; the scene's `MIRROR_TILT` makes a tilted state), a toothed quadrant on its side, a flag pole with a pennant and a hoist; the ladder up the front face from the band's back edge (markers `ladder_bottom`, `ladder_top` on the deck: the climb is the logic pass's `[[ladder]]`); the crank at the foot, the ship's helm wheel on trestles with a chain drum, its two chains running up through a sheave to the quadrant (marker `mirror_crank`: the `[[mechanism]]` is the logic pass's); the signal mast at the tip with two hoists in Alexandrian signal colours and the flag locker (event `flags`); the logbook on a hooded desk with the chest of old logs (event `logbook`); the mirror seen from out on the floor (event `mirror`); Lotte's lean-to and brazier behind the path; Lotte (alexandria_soldier) between the crank and her log (marker `lotte_top` on the deck); deployed, 22/22 in the game, every frame's window at rows 224-448 with the mirror whole in it: both arrivals and six spots at the plan's floor height (-1400), the four press events, the door to the Drill Yard (and its door back, 6/6 with the yard's other two doors) |

**Floors at more than one height** are in the shared plan library (Black Lantern Village's `planlib.py`, its
*FLOOR HEIGHT*): `P.terrace(poly, h)` for each level, the lower one running up to the foot of the upper one's wall;
`P.wall_line(line)` where two levels meet; `P.stair(a, b, h0, h1, half_width)` for each flight, declared after the
floors it joins. The walkmesh carries the heights (the file's y is the height negated: the engine flips it), the plan
check names any floor that climbs a wall, and the Blender ground stands each wall in the middle of its cut. The Flag
Stair (`plans/flagstair.py`, `scenes/flagstair.py`) is the worked example. `walk_room.py` checks the engine's player
height against the plan's at every arrival and spot.

**A cliff ground.** `bl_block.Stage.ground(deck=fn)` leaves the cells `fn` marks to the drop instead of standing them on
rock (a jetty, a bridge, planks pegged to a face). The Long Ledge is the first room on it (`scenes/ledge.py`): it marks
every open-air cell, not only the walkable planks, since an unmarked cell within the margin of the floor is held at the
floor's height and would leave a lip of rock round the deck; its render shows the drop running on under the plank walk
and the stringer. `scenes/lift.py` keeps its own copy of the ground builder, written before `deck=` existed.

**Left open by the blockout**, for the brief, the art pass and the logic pass (each room's own weak points are in its
plan's and scene's docstrings):
- **Rooms that see each other disagree in places.** The Spur Gate's camp over its palisade has the Drill Yard's layout
  but not its scale (redraw it from `plans/yard.py`). The Watch Steps' cables reach the winch ledge about 300 south of
  where the Offering Shrine draws them ending, and the Shrine shows no ledge under the far rim.
- **The Signal Tower stands at -1400** so the game's 224-row window, held at the canvas's bottom edge, holds the whole
  tower and mirror from the floor; the horizon shows only from the deck. Its `[[ladder]]` needs walkable floor on the
  deck (at -700) for the climb to land on, and a tilted-mirror layer needs a plate rendered without the mirror (`finish.py`
  cuts pieces and plate from one render).
- **Mechanisms drawn in one state:** the Windpipe's plank (down) and lever, the Signal Tower's mirror, the Spur Gate's
  leaves (open). Each is its own front piece; the other state is a re-render of that piece.
- Every room's player is the default; the logic pass sets Freya or Steiner per room (*Checks* item 1).

## The brief

Written by Fable 5.2 from the fourteen blockout renders, the walk frames and this plan, before any art pass.

| File | What it is |
|---|---|
| [`brief/STYLE.md`](brief/STYLE.md) | The style guide for the whole cliff: the one sun and the three kinds of air, how the game's window sees a picture, the rock, the Mist, the wind, the colours and **the red law** (red means Alexandria and appears nowhere on the Bells' side), the plants, the Bells' kit and the Spur's kit of recurring pieces, where each of the nine bells hangs, sizes, the rooms that see each other and which one changes, the real rooms each room is graded against, and the order of work. |
| `brief/<key>.md` | One brief per room: what the room is, what its picture must say, what is fixed, its light, the changes ranked, and what to leave out. |

- **Mood rooms** are in `blockout/rooms.py` (each room's `mood`), chosen by eye from the game's own pictures.
  `py studies/field-painting/brief.py studies/aerie-campaign/HG_<NAME>/hg_<name>.field.toml --mood <ids> --out
  studies/aerie-campaign/out/<key>/paint_brief --export-targets studies/aerie-campaign/out/<key>/targets.json` makes a
  room's paint brief and the numbers the grade reads; it was run for all fourteen and each loads. The game's pictures
  stay on this PC (`out/` is not committed).
- **Decisions the brief makes that the blockout did not:** no red in any prayer flag; no pines east of the Flag
  Stair; thistles from the Shrine eastward; the camp's whitewash marks what must be found in the dark; the camp's rope
  is tarred dark and the monks' is pale; the Windpipe's monks walk with the wind behind them; the nine bells are
  placed; the later rooms change the light (the hunters' landing under flat grey cloud, the epilogue at dawn from the
  east).
- **Two pilot rooms build the shared pieces first:** the Cloister Terraces (the Bells' kit) and the Drill Yard (the
  Spur's kit). The Shrine and the Watch Steps are made together: they are one gorge.

## The art pass

Made the way Black Lantern Village's was, with its tools unchanged, run on this campaign's rooms through
`artpass/art.py` (occlusion audit, render, paint-over and cut, check). The procedure for one room is
[`artpass/ARTPASS.md`](artpass/ARTPASS.md); the shared builders and the brief's palette as data are `artpass/kit.py`.
The owner's call on 2026-12-09: the art passes run on Fable 5.2, not Opus.

- **The audit knows floor heights now.** Black Lantern's `artpass/occlusion.py` stood its test character at height 0
  everywhere; on the Cloister's terraces it called 3,989 of 5,477 spots hidden. It reads the plan's floor height
  under each spot (0 on a flat plan, so the village's rooms audit as before). On the Cloister's blockout it now
  flags what is really wrong: the prayer-flag lines and the stall's awning hang in front of walkable terraces.
- **The default grade is wrong for this cliff:** it is a warm village grade and turned the Cloister ochre with a
  heavy vignette. `ARTPASS.md` gives the starting options.

## How it gets made

The owner's split for this campaign (project memory `feedback-campaign-art-model-split`):

1. **The checks above** (Opus). Done.
2. **Blockout, room by room** (Opus): the Black Lantern Village pipeline (`../village-cave-campaign/blockout/`:
   plan -> wire -> cams -> render -> finish -> build -> lint -> probe), copied or lifted out where this
   campaign needs it; a room registry for these rooms; deploy and walk every door with the harness. Done.
3. **The brief** (Fable, one short session): from the blockout renders, one style guide for the whole
   campaign (palette, time of day, light, the Mist, the wind, the plants, which rooms see into which,
   the recurring pieces: flags, fog nets, ship timber, Alexandrian red) and a brief per room. Done: *The brief*.
4. **The art pass, room by room** (Opus), against the brief, one or two rooms rendering at a time. New
   builders this campaign needs that Black Lantern Village's do not have: cliff faces and terraces cut into
   rock, rope-and-plank bridges, fog nets, the wrecked ship.
5. **Follow-ups** (Fable), only on rooms whose in-game frames show they are weak.
6. **Logic and story**: dialogue, the ATE, the battles, the epilogue states, the playthrough.
