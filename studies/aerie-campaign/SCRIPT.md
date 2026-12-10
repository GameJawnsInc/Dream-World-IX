# Highgale Heights: the script

Every scene, optional ATE, conversation along the path and changing line in the campaign: where it plays,
what starts it, who is in it, how it is staged, the lines, and the flags it sets. It covers the story in
[`README.md`](README.md) (*The story*, *The path of play*, *The epilogue*), the cast (*Cast*), and the rooms as
they are blocked out on master.

**The scenes, ATEs, path conversations and changing lines now live in [`story.toml`](story.toml)** (2026-12-10),
the script's source from here on: the Workspace's Script tab will edit it, and `ff9mapkit story lint
studies/aerie-campaign` checks it (`ff9mapkit/docs/STORY_FILES.md`). It was converted from this file by
`review/script_to_story.py`, every row checked word for word. **The tables below are that conversion's frozen
source: edit `story.toml`, not them.** They leave this file once the review page reads `story.toml` (the Script
tab's rung 3, `studies/story-editor/PLAN.md`). The kit notes, *Flags*, *What the kit needs*, the owner's decisions
and *How it gets wired* stay here as prose.

**Status: agreed with the owner (2026-12-09: the six questions, all as drafted; see *Owner decisions*), nothing
wired.** Every kit feature it needs is built (*What the kit needs*). No room's `field.toml` has been touched. The NPC lines and the 50 things you can examine already in the rooms stay as they are, except where
*Lines that change* below gives a new line for a later story state.

**The Mist below is a leftover pool** (owner, 2026-12-09; README, *Why the Mist is still here*): after Disc 2 the
Mist is gone from the continent, except where it lingers (Kuja's words at the Iifa Tree). Lines should not call it
the Mist of the whole world, and time is counted from Burmecia's fall, about a year (README, *When*), and the hunters' Mist-engine airship flies only because the pool is still there.

**Why this exists.** Black Lantern Village told its story in one cast scene (the Elder taking the stone), one
choice and three entry beats. This campaign is meant to tell more of its story on screen: **27 scenes, 3
optional ATEs (Active Time Events), 9 conversations along the path and about 35 lines that change with the story.**

---

## How scenes work in the kit (what shaped this script)

These are the kit's rules today (`ff9mapkit/docs/FORMAT.md`, *[cutscene]*), and they decide how each scene below
is started and staged.

- **A scene plays when you enter a room**, gated on flags (`requires_flag` / `requires_flag_clear`), once
  (`once = true`) or every time; **or when you talk to an NPC** (`trigger = { npc = "..." }`) **or step into or press
  in a floor zone** (`trigger = { zone = [...], on = "walk" | "press" }`), with no reload. (When this draft was
  written neither existed; both were built for it.)
- **Who stands in a room is read once, on entry.** A scene that changes who stands where (Hilde leaving her
  cabin, the knights arming) ends with `then_warp` to the same room, so the room comes back in its new state.
- **A cast scene drives NPCs and the player:** `walk`, `path`, `teleport`, `turn`, `face_player`, `animation`
  (a gesture by name, from the character's own clips), and `say` with a speaker. Freya and Steiner's own
  gestures work on the re-skinned player (*Checks before the blockout*, check 1).
- **Only the leader is on the field.** Freya and Steiner each walk as the player in their own rooms
  (`[player] model`); the other one appears in a scene as an `[[npc]]` (preset `freya` / `steiner`).
- **Every scene needs its own once-flag.** The first scene in a room may use the room's automatic slot; every
  scene after it gets an explicit flag. The table in *Flags* gives every scene one.
- **Gestures** are written by name from `ff9mapkit animations freya` / `steiner`. For the stand-in presets (Hilde,
  Corvin, Ondine, …) a gesture like *(kamae)* or *(think)* is a direction to resolve against that model's own clips
  when wiring (the Workspace's Browse… lists them).
- **Not in the kit yet** (see *What the kit needs*): hiding an actor (the other character stepping into the
  leader, or the player kept out of an away scene), screen shake, a sound effect step, and moving the camera.

### Who leads where

`[player] model` is fixed per room, so the leader cannot follow "whoever came in". The plan becomes:

| rooms | leader | why |
|---|---|---|
| M1-M4 (the Bells) | Freya | her people |
| P1-P5 (the Flag Stair to the Roost) | Freya | she leads out, and leads back home on the return |
| P6 (the Watch Steps) and G1-G4 (the Spur) | Steiner | his people. S10 is where Freya hands him the lead, and S18 is where he hands it back |
| HG_YARD_H, HG_SHRINE_E, HG_GATE_E, HG_YARD_E | as the room they replace | |

The handover in each direction happens at the same door (P5 to P6), and a scene covers it each way.

---

## The scenes at a glance

S = scene, ATE = an optional Active Time Event (press SELECT), B = a conversation along the path. "Now" means the kit can build it
today, naming the kit feature it leans on; every item in *What the kit needs* is built.

| # | Scene | Room | Starts when | Sets | Kit |
|---|---|---|---|---|---|
| **Act I** | **The Bells** | | | | |
| S01 | Up out of the Mist | M1 Lift | first entry | `arrived` | now (`hide` for Steiner's exit) |
| S02 | The outpost | M2 Cloister | entry, `arrived` | `corvin_met` | now (`hide`) |
| S03 | The Abbess | M4 Bell Loft | entry, `corvin_met` | `ondine_asked` | now (`hide`) |
| S04 | In the drip | M3 Rain Hall | entry, `ondine_asked` | `drip_talk` | now (`hide`) |
| **Act II** | **The Gale Walk** | | | | |
| S05 | The first gust | P1 Flag Stair | step on `gust` | `gust_seen` | now (`trigger` walk zone, `shake`, `sound`) |
| S06 | The grain and the wheel | P3 Shrine | first entry | `shrine_seen` | now |
| S07 | Grease on the wheel | P3 Shrine | press the pulley | `cable_found` | now (`trigger` press zone) |
| S08 | Red cloth | P5 Roost | first entry | `roost_seen` | now (`hide`) |
| S09 | The flock scatters | P5 Roost | back from the Stormroc | (`stormroc_down` is the battle's) | now (`hide`) |
| S10 | Cut from this side | P6 Watch | first entry | `lead_steiner` | now (`hide`) |
| **Act III** | **Thistle Spur** | | | | |
| S11 | There's a form | G1 Gate | first entry | `gate_met` | now (`hide`) |
| S12 | Sir Konrad | G2 Yard | first entry | `konrad_met` | now (`hide`) |
| S13 | The north gate | G3 Cabin | talk to Hilde | `hilde_confessed` | now (`trigger`) |
| S14 | We mean you no harm | G4 Tower | entry, `hilde_confessed` | `peace_signal` | now (`flash` on each pulse) |
| S15 | ATE: Nine bells, one tied | M4 then M2 | after S14, forced | `bells_armed` | now (`hide` the player; check the first frame, *What the kit needs* 1) |
| S16 | Out of the Mist | G4 Tower | back from the ATE | `hunters_landed` | now (`camera` up toward `airship_rises`) |
| S17 | The escort | HG_YARD_H | entry | (battle) | now |
| S18 | Four to a basket | HG_YARD_H | back from the battle | `evac_ordered` | now |
| **Act IV** | **The return** | | | | |
| S19 | The logbook | P6 Watch | entry, `evac_ordered` | `lead_freya`, `logbook_given` | now (`hide`) |
| S20 | The standoff | P3 Shrine | entry, `evac_ordered` | `standoff_done` | now; the biggest cast scene |
| S21 | Commander Eisenhild | P3 Shrine | continues S20 | (battle) | now |
| S22 | Down in the basket | P3 Shrine | back from the battle | `eisenhild_down`, `bridge_rebuilt` | now |
| **Act V** | **Thistlebell** | | | | |
| S23 | Ship's timber | HG_SHRINE_E | first entry | `bridge_seen` | now |
| S24 | The helmet | HG_GATE_E | first entry | `helmet_off` | now |
| S25 | The stove | G3 Cabin | entry, `bridge_rebuilt` | `orders_burned` | now |
| S26 | The yard comes apart | HG_YARD_E | entry | none (plays every visit, the player can walk) | now |
| S27 | All nine | M4 then M2 | entry, `bridge_rebuilt` | `bells_rung` | now (`sound` for the bell) |
| S28 | Thistlebell | HG_SHRINE_E | entry, `bells_rung` + `orders_burned` + `helmet_off` | `named` | now |
| | **Optional** | | | | |
| ATE-A | Mobell writes to Mothie | M2, then G2 | press SELECT | none | now (`[ate]`, text rows) |
| ATE-B | What Lotte logged | G2 | press SELECT after `konrad_met` | none | now |
| ATE-C | Sir Corvin's rack | M2 | press SELECT after `cable_found` | none | now |
| B1-B9 | Path conversations | P1-P6 | walk zones | one flag each | now |

(S26 plays with the player free, `owns_control = false`, so it is ambient and needs no once-flag. That
makes 27 scenes that hold control.)

---

## Act I. The Bells

### S01. Up out of the Mist (M1, the Lift Landing)

- **Starts:** first entry (`requires_flag_clear = "arrived"`). Sets `arrived`.
- **Cast:** Old_Pell, Sentry, Steiner (NPC, preset `steiner`), player (Freya).
- **Staging:** the party arrives on the lift platform. Pell is at the winch, the Sentry at the gate. Steiner
  stands one step behind Freya on the platform. The high camera (48 degrees) looks down past the platform
  into the Mist; the scene opens with the Mist below and the basket just landed.

| who | does / says |
|---|---|
| Pell | *(animation: cranks, then stops)* Last turn... and... there. Up you come. |
| Pell | Two of you. The basket's not carried two since the-- well. Since. |
| Sentry | *walks to Steiner*, stops short. Halt! That armour. That's Alexandrian plate. |
| Steiner | *(salute)* I am Adelbert Steiner, Captain of the Knights of Pluto, here on the orders of Her Majesty Queen Garnet-- |
| Sentry | Then you can go back down on them. |
| Freya | *walks between them* He is with me. |
| Freya | I am Freya Crescent, of the Dragon Knights of Burmecia. |
| Sentry | *(steps back)* ...Crescent? Sir Freya? |
| Sentry | Forgive me. Nobody's come up that rope since we came who wasn't one of ours. |
| Freya | Then I bring news worth the climb. Who keeps this place? |
| Sentry | Mother Ondine. Up the stair, in the Bells. |
| Sentry | *(to Steiner)* And you keep your hands where I can see them. |
| Steiner | Hmph! The hands of a knight are ALWAYS where they can be seen! |
| Freya | Steiner. Up here, let me do the talking. |
| Steiner | *(angry_1, then idle)* ...Very well. |

- **End:** Steiner walks to Freya's side and hides (`hide`). The Sentry returns to his spot.

### S02. The outpost (M2, the Cloister Terraces)

- **Starts:** entry, `arrived` set, `corvin_met` clear. Sets `corvin_met`.
- **Cast:** Corvin, Trainee, Child, Mother, Steiner (NPC), player (Freya).
- **Staging:** the hub's first view: the children's game stops, a mother calls her child away, and Corvin comes
  down off the high training ledge (a `path` down the flights) to the foot of the stair where the party enters.

| who | does / says |
|---|---|
| Child | *(stops jumping)* ...Mama, there's a Knight. A tin one. |
| Mother | *(walks to Child)* Come here. Now. |
| Corvin | *path down the terraces to the party* |
| Corvin | Freya Crescent. |
| Freya | Sir Corvin. You're alive. |
| Corvin | I taught you to jump, girl, and you come back to me walking beside an Alexandrian. |
| Freya | Burmecia is being rebuilt. Queen Garnet has opened Alexandria's stores to do it. I came to bring you home. |
| Corvin | *(no)* Rebuilt by whom? With whose stone? Theirs? |
| Steiner | Sir, Her Majesty is not her mother. |
| Corvin | Her mother was not her mother either, I hear, until the day she was. |
| Corvin | *(turns east, toward the spur)* You see the far end of the cliff? Smoke every morning. Lights every night. |
| Corvin | An Alexandrian outpost, watching this place since the day we came. Waiting for orders. |
| Corvin | Nobody goes home while it sits there. Nobody. |
| Freya | Then I'll go and look at it. |
| Corvin | Ask Mother Ondine first. She's at the top of the tower. She'll want to hear your news from you. |

- **End:** Corvin walks back up to his ledge (end at his `pos`). The Child, once the others look away, does one
  more jump (`jump_1` if the preset has it; otherwise its idle).

### S03. The Abbess (M4, the Bell Loft)

- **Starts:** entry, `corvin_met` set, `ondine_asked` clear. Sets `ondine_asked`.
- **Cast:** Ondine, Steiner (NPC), player (Freya).
- **Staging:** Ondine stands at the east arch looking at the spur (her current spot). She does not turn round
  until her second line. Steiner stays by the stair head, too big for the room.

| who | does / says |
|---|---|
| Ondine | You came up the lift with an Alexandrian. The whole cloister heard it before you reached the stair. |
| Ondine | *(turns)* Freya. Come and stand by me a moment. |
| Freya | *walks to the arch* |
| Freya | Burmecia is being rebuilt, Mother. You can all come down. |
| Ondine | I believe you. That isn't the trouble. |
| Ondine | Every few nights there is grain at the shrine on the path, and lamp oil. Nobody here leaves it. |
| Ondine | The young ones say the wind leaves it. I'm old enough to know the wind has never carried a sack of grain. |
| Ondine | And past the shrine, the bridge is cut, and past the bridge is the spur, and the spur is watching us. |
| Ondine | Corvin would strike first. I would rather know what they want. |
| Steiner | Madam, if I may-- the soldiers at the spur may well be-- |
| Freya | *(turns to him; no)* May be anything. We'll go and see. |
| Ondine | *(looks from one to the other)* Your knight knows something. |
| Freya | My knight hopes something. So do I. |
| Ondine | Then go across and find out what they want. Take the long way, round the Roost. Mind the Wind's Mother. |

- **End:** Ondine turns back to the arch.

### S04. In the drip (M3, the Rain Hall) — a quiet scene, and you can skip it

- **Starts:** entry, `ondine_asked` set, `drip_talk` clear. Sets `drip_talk`.
- **Cast:** Elder, Steiner (NPC), player (Freya).
- **Staging:** the Elder sits in the drip by the basin. Freya walks over and kneels beside him (`hiza_1`).
  Steiner stands in a puddle and does not notice until the end.

| who | does / says |
|---|---|
| Elder | Sit, sit. There's room in the drip for one more. |
| Freya | *(hiza_1)* |
| Elder | Is it true? About home? |
| Freya | The rain never stopped, Grandfather. Not for a day. Even while the city burned. |
| Elder | *(long wait)* ...Then why have I been afraid to go and see it? |
| Freya | Because it won't be the city you left. It won't be the one I left either. |
| Steiner | Lady Freya. |
| Steiner | When Burmecia fell, I was in Alexandria. I knew there was a war. I did nothing. |
| Freya | You were guarding a princess. Today you carry a pardon. Let's find out whom it's for. |
| Elder | *(to Steiner)* Young man. You're standing in my granddaughter's puddle. |
| Steiner | *(look_surprised_1)* Wh-- I beg your pardon! |

---

## Act II. The Gale Walk

### S05. The first gust (P1, the Flag Stair)

- **Starts:** a walk zone round the `gust` marker (`trigger = { zone = [...] }`; the zone's corners go in the room's
  plan file), cast Steiner (NPC) and the player, `once`. Sets `gust_seen`. Before the first line: a wind `sound` and a short
  `shake` (about 20 frames, strength 2-3). (Turning the flags' motion up for a moment is not a step yet.)

| who | says |
|---|---|
| (narration) | The wind comes up the cliff all at once, and every flag on the stair snaps straight out. |
| Steiner | Gah--! Freya! The wind-- it nearly had me off the steps! |
| Freya | Lean into it. And keep a hand on the rock. |
| Steiner | A Knight of Pluto does not *lean*! |
| Freya | Then a Knight of Pluto will be flying. |

### S06. The grain and the wheel (P3, the Offering Shrine)

- **Starts:** first entry (`shrine_seen` clear). Sets `shrine_seen`. A narration scene with speaker lines (no
  cast), so it needs no gap.
- **What it does:** it introduces the shrine. The pulley stays for the player to find.

| who | says |
|---|---|
| (narration) | A roofed cairn on a bare saddle. Sacks of grain under its little roof, and a jar of lamp oil. |
| Freya | Fresh. A few days old at most. |
| Steiner | And the bridge... cut. Clean through, both rails and the walkway. |
| Freya | But not the two big cables. Somebody wanted the bridge gone and the cables kept. |
| Steiner | That makes no sense at all. |
| Freya | Not yet. |

### S07. Grease on the wheel (P3, the pulley)

- **Starts:** a press zone on the pulley (`trigger = { zone = <the pulley event's corners>, on = "press",
  bubble = true }`), cast Steiner (NPC) and the player. Sets `cable_found`. Gate the existing `pulley` examine
  event `requires_flag = "cable_found"`, so the first press is the scene and later presses read the examine text
  (two things answering one press would both fire).

| who | says |
|---|---|
| (narration) | Under the lip of the ledge, out of sight from above: a pulley wheel on the cable, and a basket slung beneath it. |
| (narration) | The wheel is black with fresh grease. |
| Steiner | A basket. On the cable. Under the edge, where no one at the monastery could see it... |
| Freya | The wind doesn't grease wheels. |
| Steiner | Then the offerings come from-- |
| Freya | From the far side. Let's go and meet whoever turns the crank. The long way. |

### S08. Red cloth (P5, the Roost)

- **Starts:** first entry (`roost_seen` clear). Sets `roost_seen`. Gate the Stormroc's `[behavior]` wake on
  `roost_seen`, so the scene always plays before she wakes.
- **Cast:** Steiner (NPC), player (Freya).
- **Staging:** Steiner walks to the red nest on the knuckle at the back-left and stops below it.

| who | does / says |
|---|---|
| Steiner | *walks to the red nest* |
| Steiner | Freya. That cloth in the nest. That is an Alexandrian tabard. |
| Freya | And that one's a Burmecian banner. And that's the rim of a lift basket. |
| Freya | She has taken from both of them. |
| Steiner | Then they have both lost people here. To the same bird. |
| (narration) | Something huge shifts on the great nest above. The whole cliff goes quiet. |
| Freya | *(kamae_1)* Steiner. Sword. |

- **End:** control returns; the Stormroc's wake fires as the player steps into the bowl (the battle setup is
  BALANCE.md's).

### S09. The flock scatters (P5, after the battle)

- **Starts:** entry with `stormroc_down` set, `flock_gone` clear (the battle's `after` table writes
  `stormroc_down`; the field reloads on the battle's return). Sets `flock_gone`.
- **Cast:** Steiner (NPC), player (Freya).

| who | says |
|---|---|
| (narration) | The Wind's Mother beats away over the Mist, and her flock goes with her, a long black ribbon in the wind. |
| Steiner | *(power)* Ha! HA! Let the bird remember the name of Adelbert Steiner! |
| Freya | She'll remember. She'll nest somewhere else now. |
| Freya | That's one less reason for either side to stay hidden. |

### S10. Cut from this side (P6, the Watch Steps)

- **Starts:** first entry (`lead_steiner` clear). Sets `lead_steiner`.
- **Cast:** Freya (NPC, preset `freya`), Sentry, player (Steiner, from here on).
- **Staging:** Steiner enters (now the player); Freya walks in behind him and goes straight to the anchor post at
  `bridge_end`. The Sentry is at the top landing, out of earshot.

| who | does / says |
|---|---|
| Freya | *walks to `bridge_end`* |
| Freya | Look at the axe marks. They're on this side of the post. |
| Steiner | *(think: look_far_1)* Then the bridge was cut from here. By the people here. |
| Freya | Not by Corvin. Not by the Burmecians at all. |
| Freya | Somebody on this side wanted to make very sure nobody could cross. Including themselves. |
| Steiner | Freya. From here, I'll go first. |
| Steiner | If these are who I believe they are, they should see the armour before they see a spear. |
| Freya | And if they're who I fear they are? |
| Steiner | Then they should see it first all the same. |
| Freya | *(yes)* Lead on, Captain. |

- **End:** Freya walks into Steiner and hides (`hide`; the stock "falls in behind the leader" idiom).

---

## Act III. Thistle Spur

### S11. There's a form (G1, the Spur Gate)

- **Starts:** first entry (`gate_met` clear). Sets `gate_met`.
- **Cast:** Sentry, Freya (NPC), player (Steiner).
- **Staging:** the Sentry sees Steiner coming up the ramp from the watch platform and panics. Steiner marches to
  the gate (`ramp_head`, then `gate`) and announces himself.

| who | does / says |
|---|---|
| Sentry | *(shock)* Pluto plate. Pluto plate! They've sent a KNIGHT. They've sent a knight to arrest us! |
| Steiner | *walks to `gate`, salute* Soldiers of Alexandria! I come by order of Her Majesty Queen Garnet til Alexandros the Seventeenth-- |
| Sentry | *(backs off)* By order! He said BY ORDER! |
| Steiner | --bearing Her Majesty's own-- will you STAND STILL-- |
| Freya | *(walks up beside him)* He has a pardon. |
| Sentry | ...A what? |
| Freya | A pardon. A royal one. He's been trying to say it since the Mist. |
| Sentry | *(long wait)* Name, unit and business, in that order, please. I have to write it down. There's a form. |
| Steiner | *(gakkuri)* ...Adelbert Steiner. Knights of Pluto. Pardoning. |

### S12. Sir Konrad (G2, the Drill Yard)

- **Starts:** first entry (`konrad_met` clear). Sets `konrad_met`.
- **Cast:** Konrad, Corporal, Freya (NPC), player (Steiner).
- **Staging:** the drill stops as the party comes up the walk. Konrad sits polishing his helmet; Steiner sees him
  and stops dead. Konrad stands and walks to him. This is Steiner's turn: his own hero deserted.

| who | does / says |
|---|---|
| Corporal | *(turn to the party)* ...Hold. HOLD. Visitors. |
| Steiner | *(look_surprised_1)* That... that is Sir Konrad. Of the Knights of Pluto. |
| Konrad | *walks to Steiner* Adelbert. You grew into the armour after all. |
| Steiner | You-- you taught the oath to every recruit in the castle. You taught it to ME. |
| Konrad | I did. |
| Steiner | And you DESERTED! |
| Konrad | I walked away from an order. There's a difference. I've had a year on this rock to learn what it is. |
| Steiner | *(angry_2)* An order is an order! |
| Konrad | So I said, the night before we marched. Ask the captain where we marched. |
| Freya | *(turns to him)* ...Where? |
| Konrad | *(turns away)* The captain's in the stern cabin. She'll know why you've come. She's known since you set foot on the Walk. |

- **Lines that change after this** (*Lines that change*): the duty roster's examine text gains a line, the
  Corporal and DrillB lines change.

### S13. The north gate (G3, the Captain's Quarters) — the centre of the story

- **Starts:** talk to Hilde: `trigger = { npc = "Hilde" }` (built), gated `requires_flag_clear = "hilde_confessed"`.
  Before the talk, and after the scene, she says her own line. (`hilde_ready` in *Flags* is no longer needed.)
- **Sets:** `hilde_confessed`. Ends with `then_warp` to this room, so the room reloads with Hilde at her desk and her new line.
- **Cast:** Hilde, Freya (NPC), player (Steiner).
- **Staging (the plan's note):** keep Freya and Hilde close, face to face at `freya_talk` and `hilde_talk`, and
  **keep them still** for the whole conversation. Steiner stands at the table by `pardon`. All the movement is in
  the first four lines; after that, only turns and gestures.

| who | does / says |
|---|---|
| Hilde | *walks to `hilde_talk`* Sit if you like. Nobody does. The deck's level, but your eyes keep telling you it isn't. |
| Steiner | *walks to `pardon`, salute* Captain Arnholt. Her Majesty Queen Garnet grants a full pardon to every soldier of this company. It is here. |
| Hilde | *(does not look at it)* I know what's in it. Forgiveness, signed by a girl who was her own mother's prisoner the week I'd have needed it. |
| Hilde | I'm grateful. Truly. And I won't take it. |
| Steiner | WON'T-- Captain, it is a royal-- |
| Hilde | I won't go home forgiven while the people I wronged still hide on a rock. |
| Freya | *walks to `freya_talk`* Which people? |
| Hilde | *(turns to Freya)* You're Burmecian. You'll know the north gate. The one with the two stone dragons. |
| Freya | I know it. |
| Hilde | I held it. Two days, with my company, while the city burned behind it. I stood in the rain and watched. |
| (wait 60) | |
| Freya | *(still)* ...Why are you telling me this? |
| Hilde | Because you'd find out. Because they'll find out. And because I'm so tired of hiding it from the wind. |
| Freya | The people at the Bells think this camp is an outpost. Waiting for orders to finish them. |
| Hilde | We cut the bridge so no one could ever order us across. I cut it. My own axe. |
| Freya | And the grain at the shrine? |
| Hilde | Ours. |
| Freya | They think the wind leaves it. |
| Hilde | *(think)* Then it's time we stopped letting the wind speak for us. |
| Hilde | Lotte's on the tower. She can signal the Bells. Old mirror code, the long way across. |
| Steiner | Signal them WHAT, Captain? |
| Hilde | The only thing we have to say. We mean you no harm. |
| Freya | *(still)* ...Burmecians don't read mirrors. |
| Hilde | Then they'll read that somebody is trying. |

- **End:** Hilde walks to the desk; `then_warp` to this room. Her new line (*Lines that change*): "Go up to the
  tower. Lotte will need someone to tell her she's doing it right." The pardon stays on the table, unopened,
  until S25.

### S14. We mean you no harm (G4, the Signal Tower)

- **Starts:** entry, `hilde_confessed` set, `peace_signal` clear. Sets `peace_signal`; `then_warp` into S15.
- **Cast:** Lotte, Freya (NPC), player (Steiner).
- **Staging:** Lotte climbs the ladder (`ladder_bottom`, `ladder_top`, to `lotte_top`; the deck needs walkable floor
  for this, the README's open point on G4) and works the mirror at
  the crank (the `[[mechanism]]` swings the mirror between its two layers). Steiner and Freya watch from the
  floor. Three pulses: on each, the mirror's tilt layer turns on with a `{ flash = 6, back = 18 }` (a quick white
  glint that fades slower), then off, with a `wait` between.

| who | does / says |
|---|---|
| Lotte | The captain says I'm to send it? Truly? A whole year I've only ever logged their lights! |
| Lotte | *path up the ladder to `lotte_top`* |
| Lotte | Short, short, long. Long, short. In the old Alexandrian mirror code. "We mean you no harm." |
| (the mirror tilts three times, `wait 20` between) | |
| Steiner | There. Any civilised people will understand that. |
| Freya | *(turns to the monastery)* Burmecians read rain, Steiner. Not mirrors. |
| Lotte | ...Ma'am? Their lights are going on. All of them. All at once. |

### S15. ATE: Nine bells, one tied (M4 then M2) — the forced ATE

- **Starts:** S14's `then_warp` to M4, with `ate = true` (the grey "ACTIVE TIME EVENT" banner; in-game proven).
  Chain: M4 scene (`then_warp` to M2) then M2 scene (`then_warp` back to G4). Sets `bells_armed`.
- **The player is hidden for both scenes** (`{ actor = "player", hide = true }` as each scene's first step): both
  rooms make the player Freya, but the party is on the tower. Check the first frame after the fade-in when it is
  wired; if she shows for a moment, the fix is hiding before the scene takes control. **Fallback** if that cannot
  be made clean: play it in G4 as narration (Lotte calls out what she sees: torches on every terrace, the knights
  on the high ledges, the bell tower lit), with no ATE.
- **Cast (M4):** Ondine, Corvin. **(M2):** Corvin, Trainee, two knights (extra NPC rows gated on `peace_signal`),
  Mother, Child.

M4:

| who | does / says |
|---|---|
| (narration, ATE caption) | The Bells. |
| Ondine | *(at the telescope)* A light on the spur. Flashing. Again. Again. |
| Corvin | *walks up the stair* Mother, the young ones saw it from the terraces-- |
| Ondine | It's a message. I don't know the language. |
| Corvin | I know the language. Alexandrian airships flash to each other before they attack. I saw it over the city. |
| Ondine | Or before they greet. |
| Corvin | *(angry)* When has an Alexandrian ever come to greet us? |
| Corvin | *walks back to the stair* Arm the knights. |

M2:

| who | does / says |
|---|---|
| Corvin | *walks onto the training ledge* Dragon Knights! Every spear we have left! |
| Trainee | Sir, there are only five spears on the rack-- |
| Corvin | Then five of us go first! |
| Mother | *(walks to Child)* Inside. Into the hall. Now. |
| Child | Is it the outpost? Are they coming? |
| (narration) | Above the terraces, the great bell swings in the wind. Its clapper is still tied. |

### S16. Out of the Mist (G4, the Signal Tower)

- **Starts:** entry, `bells_armed` set, `hunters_landed` clear (S15's return). Sets `hunters_landed`; `then_warp` to
  HG_YARD_H (31714).
- **Cast:** Lotte (at `lotte_top`), Freya (NPC), player (Steiner).
- **Staging:** Lotte points and everyone turns to the edge of the tip, and the camera lifts toward the airship:
  `{ camera = "airship_rises", height = 1200, frames = 60 }` (the tower does not scroll sideways, but its view can
  rise: the build resolves this to a 75-px lift, the most the painting allows there). `{ camera = "player" }` before
  the hunters land. The airship rises out of the Mist pool itself: an old Mist-engine ship, which can only fly where
  Mist still lies (README, *Why the Mist is still here*).

| who | does / says |
|---|---|
| Lotte | *(turns to `airship_rises`)* Ma'am. Sir. There's a ship. Coming up out of the Mist. |
| Steiner | One of yours? |
| Lotte | We only ever had the one, sir. You're standing on it. |
| Lotte | Red and gold. The old colours. The queen's colours. The OLD queen's. |
| Steiner | *(look_surprised_1)* Brahne's colours? Brahne is dead! |
| Freya | Her soldiers aren't. |
| (narration) | The airship clears the edge of the spur, turns into the wind, and settles toward the drill yard. |

### S17. The escort (HG_YARD_H, the Drill Yard with the airship landed)

- **Starts:** entry (the room's only first-entry scene). Then the first hunter fight starts (its battle and `[behavior]`
  trigger are BALANCE.md's; the room has the after-battle handler its `[encounter]` block brings).
- **Cast:** Eisenhild (a new NPC row; stand-in preset to choose), two hunters, Hilde, Konrad, Freya (NPC),
  player (Steiner).
- **Staging:** the hunters already stand on the drill square below the ship's ramp; the deserters are backed
  against the hull. Eisenhild walks down the ramp to the middle of the square (`airship`).

| who | does / says |
|---|---|
| Eisenhild | *walks to the square* Captain Arnholt. You left a war unfinished. |
| Hilde | The war's over, Commander. It ended when the queen who started it died. |
| Eisenhild | The queen died. The law didn't. Desertion in the face of the enemy is a hanging. Every one of you. |
| Eisenhild | *(turns to Steiner)* And you. Captain of Pluto. Thank you for the escort. |
| Steiner | ...Escort? |
| Eisenhild | A year we searched for this rock. Then a knight in full plate goes clanking up a lift with a pardon in his pack. |
| Eisenhild | We had only to follow the noise. |
| Steiner | *(gakkuri)* I... led you here. |
| Freya | *(walks to him)* Steiner. Later. |
| Eisenhild | The pardon's a girl-queen's toy. Take them. |
| Steiner | *(kamae_swd_1)* You will take NO ONE. Not while I stand in this yard! |

### S18. Four to a basket (HG_YARD_H, after the battle)

- **Starts:** entry back from the battle, `evac_ordered` clear. Sets `evac_ordered`.
- **Cast:** Hilde, Konrad, Margit, Freya (NPC), player (Steiner).
- **Staging:** the hunters have pulled back to the ship (they are gone from the square in this state). Hilde
  gives orders from the middle of the yard.

| who | does / says |
|---|---|
| Hilde | They'll be back with the rest of the ship's company. We don't hold the spur. We can't. |
| Hilde | Everyone down the Steps to the winch. Four to a basket. Margit, leave the forge. |
| Margit | Leave the-- I built that forge! |
| Hilde | And you'll have another. Go. |
| Konrad | Captain. I'll take the first basket. |
| Hilde | The first? You? |
| Konrad | Somebody has to tell the Burmecians who's coming over on their cable. Best it's the oldest deserter on the rock. |
| Steiner | Captain. Lady Freya and I will go back the long way. Draw the hunters' scouts off the cable. |
| Freya | And reach the shrine before your soldiers do. Before Corvin does. |
| Hilde | *(salute; no; then yes)* ...Go. And thank you, Captain Steiner. For the escort. |
| Steiner | *(gakkuri)* ... |
| Hilde | I meant that kindly. If they hadn't followed you, they'd have found us one day with nobody to help. |

- **Note:** `evacuated` (the README's flag that ends the HG_YARD_H door state) can be set here too, or when the
  party reaches the shrine (S20). Leave the choice to the logic pass.

---

## Act IV. The return

### S19. The logbook (P6, the Watch Steps, on the return)

- **Starts:** entry, `evac_ordered` set, `logbook_given` clear. Sets `logbook_given` and `lead_freya`.
- **Cast:** Lotte, a soldier, Freya (NPC), player (Steiner). Lotte and the soldier are new NPC rows here, gated on
  `evac_ordered` / clear `standoff_done`, at the winch ledge's `basket` marker.
- **Staging:** the last soldiers are going over in the basket. Lotte waits for the last basket, and gives Steiner her
  log.

| who | does / says |
|---|---|
| Lotte | *walks to Steiner* Sir. Take this. My logbook. |
| Lotte | Every lamp the Bells lit at night since we came. Every one. |
| Lotte | Give it to their Abbess. So she knows we were watching *for* them. Not at them. |
| Steiner | *(get_ltt)* I will put it into her own hands. On my honour. |
| Lotte | *walks to `basket`* |
| Freya | Steiner. From here, I lead. I know the long way now, and my people will be at the shrine. |
| Steiner | *(salute)* Lead on, Sir Freya. |

- **End:** the handover back, as in S10: Steiner walks to `@player` and hides (falls in behind Freya).
  **The logbook is a Key Item** (owner): `[[item]]` + `[[item_text]]`, given in this scene (`logbook_given`).

### S20. The standoff (P3, the Offering Shrine)

- **Starts:** entry, `evac_ordered` set, `standoff_done` clear. Sets `standoff_done`. Runs straight on into
  S21 in the same scene (no reload between).
- **The biggest scene in the campaign.** Cast: Corvin and two knights (at `burmecians`), Hilde, Konrad and Margit
  (at `deserters`, just off the cable), Ondine (she has come down from the Bells), Steiner (NPC), player (Freya).
  All are NPC rows gated `evac_ordered` set / `standoff_done` clear.
- **Staging:** the saddle split in two: knights with spears levelled on the west side, deserters on the east
  with the cable at their backs. Freya walks into the open middle between them. Nobody else moves until
  Ondine's walk. Keep it to turns and gestures, and one walk at a time.

| who | does / says |
|---|---|
| Corvin | *(kamae)* Stand aside, Freya. |
| Freya | *walks to the middle of the saddle* No. |
| Corvin | They came over the cable in the night like thieves. The outpost has come for us at last. |
| Freya | They came over the cable in the night because that is how they have always come. |
| Freya | These are the hands that left your grain. A year of it. Every sack. |
| Corvin | Alexandrian hands. |
| Hilde | *walks one step forward* Yes. And there's more you should know, before you lower that spear or don't. |
| Hilde | I held the north gate of Burmecia. Two days. My company, with me. |
| (the knights' spears come up: `kamae` on both knights) | |
| Konrad | *(walks beside Hilde)* And I marched beside her. |
| Corvin | ...Then you'll die beside her. |
| Ondine | *walks out from behind the knights, to the middle* Corvin. |
| Ondine | *(letter_1)* This is my ledger. Every offering found at this shrine, from the first week on. |
| Ondine | Grain. Oil. Rope. And in the winter, when the little ones were cold, a child's coat. |
| Ondine | We never asked who knitted it. |
| Steiner | *(walks to Ondine, get_ltt)* Mother. From Lotte, their lookout. Every lamp your people lit at night, for a whole year. |
| Ondine | *(read_ltt)* ...They were watching over us. |
| Freya | Sir Corvin. You taught me a Dragon Knight jumps to protect. Not to strike first. |
| Corvin | *(long wait; turns to Hilde)* ...I taught you that before I'd seen my city burn. |
| Freya | So did I. |
| (wait 40; Corvin lowers his spear: `idle`) | |
| (narration) | A horn sounds from the far end of the cliff. Then another, closer. |
| Lotte | *(at the cable's end)* The hunters! On the Walk! They've come the long way after us! |
| Corvin | *(turns east)* ...Dragon Knights! The ledge! Beside the Alexandrians! |

### S21. Commander Eisenhild (P3, continues S20)

- **Cast:** Eisenhild walks in from the gorge side (teleport in off-screen, walk to `boss`), plus everyone from S20.
- **Then:** the boss battle (31721).

| who | does / says |
|---|---|
| Eisenhild | Burmecians and deserters. Standing together. How fitting. |
| Eisenhild | Stand aside, rats. It's the turncoats I came for. |
| Corvin | You'll have to come through the rats. |
| Steiner | *(walks to Freya's side)* Commander. I brought you up this cliff. I'll see you off it. |

### S22. Down in the basket (P3, after the battle)

- **Starts:** entry back from the battle (its `after` table sets `eisenhild_down`), `bridge_rebuilt` clear. Sets
  `bridge_rebuilt`, then `then_warp` to HG_SHRINE_E (31715), which shows the bridge rebuilt.
- **Cast:** Eisenhild (beaten), Corvin, Hilde, Ondine, Steiner (NPC), player (Freya).
- **Time skip:** the last lines play over a fade (stock's `dim = "blackout"` window form), since the bridge being rebuilt takes days.

| who | does / says |
|---|---|
| Eisenhild | *(on one knee)* This isn't over. The law-- |
| Steiner | The law is Her Majesty's. And Her Majesty has signed a pardon. |
| Hilde | Send them down on the lift, Old Pell's way. Slowly. |
| Corvin | *(power)* I'll turn the crank myself. |
| (blackout) | The hunters went down into the Mist the next morning, a basket at a time. |
| (blackout) | And for nine days after, nobody on the cliff did anything but build. |

---

## Act V. Thistlebell

### S23. Ship's timber (HG_SHRINE_E, the shrine with the bridge rebuilt)

- **Starts:** first entry (`bridge_seen` clear). Sets `bridge_seen`.
- **Cast:** Konrad and Corvin (on the new bridge, gated `bridge_rebuilt`), a Burmecian and a soldier carrying a
  plank, Steiner (NPC), player (Freya).

| who | does / says |
|---|---|
| (narration) | The new bridge is made of hull planks. You can still read part of a word on them: THISTLE. |
| Corvin | That knot will slip. |
| Konrad | It's a Pluto hitch. It held a drawbridge for thirty years. |
| Corvin | Then it's held for thirty years too long. |
| Konrad | ...You may be right. Show me yours. |
| Steiner | They've been at it since dawn. |
| Freya | Since the day after the fight. Those two have argued about every knot on it. |
| Freya | The ship that stranded them is the bridge that joins them. |

The bridge is a door now: HG_SHRINE_E's bridge warps straight across to P6, the short way at last (*Doors*).

### S24. The helmet (HG_GATE_E, the gate with the palisade half down)

- **Starts:** first entry (`helmet_off` clear). Sets `helmet_off`.
- **Cast:** Konrad, Sentry, Steiner (player; this room's leader is Steiner).

| who | does / says |
|---|---|
| Sentry | Sir Steiner! The palisade's half down. No more form, either. The captain says nobody needs to sign in to a town. |
| Konrad | *walks to Steiner* Adelbert. |
| Konrad | I kept this bright for a year. Every morning. I told myself it meant something. |
| Konrad | *(takes the helmet off: a gesture, his model stays (owner))* Nothing left up here to keep bright for. Only things to build. |
| Steiner | *(salute)* ...Sir Konrad. |
| Konrad | Just Konrad, lad. Just Konrad. |

### S25. The stove (G3, the Captain's Quarters, after the bridge)

- **Starts:** entry, `bridge_rebuilt` set, `orders_burned` clear. Sets `orders_burned`.
- **Cast:** Hilde, player (Steiner). (Freya is on the shrine bridge with the knights in this state.)
- **Staging:** Hilde at the stove with the dispatch box. The pardon is still on the table at `pardon`.

| who | does / says |
|---|---|
| Hilde | *(at the stove)* Captain. You came back for your scroll. |
| Hilde | *(animation: puts the orders in)* My orders for Burmecia. A year in a box on my desk. I kept them so I wouldn't forget. |
| Hilde | I won't forget. I don't need the paper. |
| Hilde | *walks to the table, picks up the pardon* I'll take this now. |
| Steiner | You will come home to Alexandria, then? |
| Hilde | No. I'll stay. But I'll stay as a free woman who chose to, not a deserter hiding from a rope. |
| Hilde | There's a difference. Sir Konrad will explain it to you. At length. |

### S26. The yard comes apart (HG_YARD_E, the hull being stripped) — ambient

- **Starts:** every entry, `owns_control = false` (the player walks freely while it plays). No once-flag.
- **Cast:** two soldiers, a Burmecian, Margit, OneArm, the Child (up from the Bells).
- **What happens:** two soldiers carry a plank from the hull to the gate path and back, in a loop; Margit and a
  Burmecian argue over the anvil; OneArm and the Child hang washing. No windows: the lines are the NPCs' own
  (*Lines that change*).

### S27. All nine (M4 then M2)

- **Starts:** entry to M4, `bridge_rebuilt` set, `bells_rung` clear. Sets `bells_rung`; `then_warp` to M2, where
  the second half plays (its own flag, `bells_seen`) with all nine bells swinging (`[[prop]] motion` turned up).
- **Cast (M4):** Ondine, Steiner (NPC), player (Freya). **(M2):** Corvin, Trainee, Mother, Child, two deserters.

M4:

| who | does / says |
|---|---|
| Ondine | We tied the clapper the first week. The bell rang by itself in the storms, and we were afraid the outpost would hear. |
| Ondine | *(walks to the bell, unties it)* There's nobody left to hide from. |
| (`{ sound = <a bell> }`: pick the id from `ff9mapkit sfx-list`) | |

M2:

| who | does / says |
|---|---|
| (narration) | One bell, then the next, then all nine, ringing down the terraces and out over the Mist. |
| Child | *(jump_1)* They're so LOUD! |
| Corvin | *walks to Freya* Freya. When you go down, I'm coming with you. Me, and a few of the young ones. |
| Corvin | Somebody has to teach the new knights of Burmecia to jump. You'll want an old man who has fallen off a few cliffs. |
| Freya | *(yes)* I'll want you. |
| Corvin | The rest will stay. Mother Ondine says this cliff has two towns on it now, and that's too many for a cliff this size. |

### S28. Thistlebell (HG_SHRINE_E) — the last scene

- **Starts:** entry, `bells_rung`, `orders_burned` and `helmet_off` all set, `named` clear. Sets `named`. (The
  kit gates on one flag per key: gate on `bells_rung` and have S24/S25 set a shared `spur_done` when both are set,
  or order the epilogue so the last of the three sets the gate. Leave to the logic pass.)
- **Cast:** everyone. Ondine, Hilde, Corvin, Konrad, Lotte, Old Pell, the Child, Steiner (NPC), player (Freya).
- **Staging:** the two towns on the two sides of the bridge, then mixing in the middle. The offerings under the
  shrine roof: grain, and now Burmecian wind chimes going the other way.

| who | does / says |
|---|---|
| Ondine | Two towns on one cliff, and the cliff has two names, and neither of them is ours together. |
| Hilde | The soldiers call it the Spur. The ship was the *Thistle*. |
| Ondine | And we call it the Bells. |
| Child | *(walks to Lotte)* Thistle... bell? |
| Lotte | Thistlebell! |
| (wait 30) | |
| Ondine | ...Then it's named. |
| Hilde | Thistlebell. |
| Steiner | *(walks to Freya)* Lady Freya. They didn't need Burmecia rebuilt after all. |
| Freya | No. They needed a bridge. |
| Steiner | ...And a ship to make it from. |
| (blackout) | Highgale Heights. Thistlebell. |

- **End:** where the campaign goes after `named` (credits card, back to the lift, a save) is the campaign
  wiring's decision, not this script's.

---

## Optional ATEs (press SELECT)

The kit's `[ate]` block is built: a "Press SELECT" prompt that opens an ATE menu whose rows show narration (`reply`)
or warp to a scene room. It is in-game proven (`ff9mapkit/docs/ATE_SYSTEM.md`, *Net-new ATE authoring*). These three use only
`reply` rows (narration with speaker names), so they need no warp and no hidden player.

**ATE-A. Mobell writes to Mothie** (M2 from `ondine_asked`; the reply in G2 from `konrad_met`). The two save
moogles have been writing to each other all along. They are the only ones in the Heights who knew.

> **Mobell:** Dear Mothie, two visitors came up the lift today, kupo! A Burmecian lady and a very loud tin
> man. Mother Ondine went quiet when she saw them. Should I tell them about you? I never know, kupo.
>
> **Mothie:** Dear Mobell, DON'T tell them about me yet, kupo! The captain isn't ready. P.S. Thank you for the
> wind chime. Lotte hung it on the tower and says it sounds like rain.

**ATE-B. What Lotte logged** (G2, after `konrad_met`):

> **Lotte's log:** Night 297. Two lamps on the Bells' tower, late. Someone up with a sick child, I think.
> Margit sent more oil to the shrine. Night 298. Three lamps. Better, I hope.

**ATE-C. Sir Corvin's rack** (M2, after `cable_found`):

> **Trainee:** Sir, why do you keep the empty spaces on the rack?
>
> **Corvin:** So I count them every morning. Seven spaces. If I stop counting, I'll stop caring who goes out on
> that path.

---

## Conversations along the path

Walk `[[event]]` rows with speaker lines: short, once each, at the places they name. They work today and need
no cast. **B1-B5 are on the way out (Freya leads), B6-B9 on the way back.**

| # | Room, where | Gate | Lines |
|---|---|---|---|
| B1 | P2, the plank walk's start | `ondine_asked` | **Steiner:** Freya. Why did you stop me telling the Abbess? **Freya:** Because if the soldiers on that spur are your deserters, some of them may have marched on Burmecia. **Freya:** I won't promise these people something before I've seen it. |
| B2 | P2, past the jump | after B1 | **Steiner:** And if some of them did march on Burmecia? **Freya:** Then I'll find out what I am, when I'm standing in front of them. |
| B3 | P4, at the frieze | `ondine_asked` | **Freya:** The monks carved the great bird over the bells. They prayed to her. **Steiner:** To the creature that eats their lift baskets? **Freya:** Maybe she didn't, then. |
| B4 | P4, after the lever | lever pulled | **Steiner:** These monks built a plank on a rope so nobody had to jump. Sensible people. **Freya:** Burmecians would have jumped. |
| B5 | P5, on the shelf east | `stormroc_down` | **Steiner:** Freya. When we meet these soldiers, let me speak first. **Freya:** You'll speak first anyway. **Steiner:** ...That is true. |
| B6 | P6, the top landing (return) | `evac_ordered` | **Steiner:** I led them here. Eisenhild. A year they were safe, and I led the hunters up the lift. **Freya:** And now they know a queen wants them home. Both of those are true. |
| B7 | P5, the bowl (return) | `evac_ordered` | **Freya:** The nests are empty. Your soldiers will go over the Walk safely now. **Steiner:** Our soldiers, Freya. Theirs and the Abbess's. |
| B8 | P2, the cairn (return) | `evac_ordered` | **Steiner:** What will you say to Sir Corvin? **Freya:** That I was wrong about one thing. I thought I'd want to strike her. |
| B9 | P1, the stair foot (return) | `evac_ordered` | **Freya:** Steiner. Torches on the terraces. They're coming down to the shrine. **Steiner:** Then so are we. Quickly! |

---

## Lines that change

NPC rows are gated per state (`requires_flag` / `requires_flag_clear`, one row per state, only one standing at a
time, Black Lantern Village's Elder pattern). Only the rows that change are listed; every line not listed stays
as it is in the room's `field.toml`.

**M2, the Cloister** (states: wary, after `peace_signal` the knights arm, after `standoff_done` deserters in
the courtyard, epilogue)

| NPC | `bells_armed` (armed) | `standoff_done` (after) | `bells_rung` (epilogue) |
|---|---|---|---|
| Corvin | (not here: at the shrine) | Seven spaces on the rack. I've stopped counting them. | (S27 is his last line) |
| Trainee | Five spears. Five of us go first. I'm the fifth. | One of them showed me a sword guard. Hers is good. Better than mine. | I'm going down with Sir Corvin! To Burmecia! To RAIN! |
| Mother | Inside, both of you. Not a word, not a lamp. | There's a soldier at the cistern. I gave her water. She said thank you like it hurt. | The little one asked if the soldiers will still leave grain. I said now we leave some back. |
| Child | Are they coming? Are they coming up the path? | The tin lady showed me how to salute! Like this! | Did you hear the bells? ALL of them! |
| Shopkeeper | Everything with a point is spoken for, sorry. | Alexandrian whetstones, traded this morning. Strange times. | Sells Alexandrian goods as well as Burmecian. Shelves are BALANCE.md's |

Two deserters stand in the courtyard from `standoff_done` (new rows): "They gave us water. I didn't know what to say."
/ "My mother made bread like that. In Treno. Before."

**G2, the Drill Yard**

| NPC | `konrad_met` | `hilde_confessed` | epilogue (HG_YARD_E) |
|---|---|---|---|
| Konrad | Go on. She's in the stern. | So now you know where we marched. Do you still want to drill me on the oath? | (at the gate, S24) |
| Corporal | ...The captain says we keep drilling. So we keep drilling. | Is it true? She told them? All of it? | Guard! Cut! Recover! Plank! ...Again! |
| DrillB | (unchanged) | That's why we put the spear dummies away. Too many of them had ears. | We burned the spear dummies last night. Nobody said a word. |
| OneArm | (unchanged) | (unchanged) | The Burmecian girl pegs washing faster than me now. I've been beaten. |
| Margit | (unchanged) | (unchanged) | Forge is coming apart for the bridge. I'll build another. I always do. |

**G3:** Hilde after S13: "Go up to the tower. Lotte will need someone to tell her she's doing it right."

**Examine text that changes:**

| Room, event | after | new text |
|---|---|---|
| G2 `roster` | `konrad_met` | (adds) Under the scratched-out name, very small: "Burmecia. North gate." |
| G2 `spear_rack` | `hilde_confessed` | (adds) The sacking ears were sewn on with care. Somebody did not want to look at them. |
| P5 `red_nest` | `roost_seen` | (adds) Steiner: "That's a Pluto squire's tabard. One of ours. Or one of theirs." |
| P6 `anchor` | `lead_steiner` | (adds) Freya: "Cut from this side. By someone who meant it." |
| M4 `ledger` | `standoff_done` | The ledger lies open at the winter: "a child's coat, blue wool, unsigned." |
| G4 `logbook` | `logbook_given` | The log is gone. Lotte has started a new one: "Night 1. Every lamp on the cliff lit. All of them." |
| P3 `offerings` | `bridge_rebuilt` | Grain, oil, and now Burmecian wind chimes, left going the other way. |

---

## Flags

Every scene's once-flag, and every flag this script adds. Rooms own 8 bits each from 10400 in member order
(campaign.toml); the README's 13 story flags sit from 10544, proposed here in the order it lists them (`arrived` 10544 …
`named` 10556). **New story flags** (read by more than one room) go after `named`, from 10557. **Room flags**
(read in their own room only) come from that room's block, from its first free bit.

| flag | where | kind | proposed index | set by |
|---|---|---|---|---|
| `corvin_met` | M2 | story (M4 reads it) | 10557 | S02 |
| `drip_talk` | M3 | room | 10416 | S04 |
| `gust_seen` | P1 | room | 10432 | S05 |
| `shrine_seen` | P3 | room | 10448 | S06 |
| `roost_seen` | P5 | room | 10464 | S08 (and gates the Stormroc's wake) |
| `flock_gone` | P5 | room | 10465 | S09 |
| `lead_steiner` | P6 | room | 10472 | S10 |
| `gate_met` | G1 | room | 10480 | S11 |
| `konrad_met` | G2 | story (ATE-A in M2 reads it, ATE-B) | 10558 | S12 |
| `hilde_ready` | G3 | room | 10496 | S13's choice |
| `evac_ordered` | HG_YARD_H | story | 10559 | S18 |
| `logbook_given` | P6 | story (G4 examine reads it) | 10560 | S19 |
| `lead_freya` | P6 | room | 10473 | S19 |
| `bridge_seen` | HG_SHRINE_E | room | 10520 | S23 |
| `helmet_off` | HG_GATE_E | story (S28 reads it) | 10561 | S24 |
| `orders_burned` | G3 | story (S28 reads it) | 10562 | S25 |
| `bells_rung` | M4 | story | 10563 | S27 |
| `bells_seen` | M2 | room | 10408 | S27, second half |

The README's own story flags (`arrived` … `named`) are set where *The scenes at a glance* says. The once-flags of
scenes gated on a story flag the scene itself sets (S01 `arrived`, S03 `ondine_asked`, S14 `peace_signal`, …)
can be that flag (`once = false`, the gate does the work, the way the Elder's hand-over is built). **Re-check every
index against `ff9mapkit/ff9mapkit/flags.py` and each room's existing `[[flag]]` rows when wiring**: the room
indices assume nothing in a room uses its block yet (true for G2 and G3 by their headers; check the rest).

---

## What the kit needs

Listed by how much of the script waits on each one. The campaign's rule (`feedback-campaign-balance-by-simulator`):
build the missing kit feature rather than work around it.

1. **BUILT: hide and show an actor in a scene** (`{ actor = "Steiner", hide = true }`, and for `"player"`;
   14/14 in the game on bench 31735, `checks/check_hide.py`). What follows is why it was first. One part is still
   open for S15: a scene's first step runs only after its lock settles, so a player hidden by the first step
   is drawn for a moment after the fade-in. Check it when S15 is wired; if it shows, the fix is hiding before the
   lock. Stock's own
   idiom: the other character walks into the leader and disappears, and an away scene runs with the player not
   drawn. **S15 (the ATE) needs it outright**; S01-S04, S08-S12, S19 use it at their ends and otherwise leave the
   other character standing in the room as a talkable NPC until you leave, which is a little odd but works.
   Biggest win for the least work.
2. **BUILT: a scene started by talking or by a zone** (`trigger = { npc = "Hilde" }`, 12/12 in the game on bench
   31736, `checks/check_talk.py`; `trigger = { zone = [...], on = "walk" | "press" }`, 11/11 on bench 31737,
   `checks/check_zone.py`). S13 starts on the talk, S05 on a walk zone and S07 on a press zone. What follows is the
   original note.
   Today S13 goes through a choice and a reload (a fade in the middle of the campaign's key moment); S05 and S07
   stay as event text.
3. **BUILT: screen shake, flash and sound-effect steps** (`{ shake = <frames>, strength = <px> }`,
   `{ flash = <frames>, back = <frames>, color = [r, g, b] }`, `{ sound = <id> }`). The shake was measured in the
   game on bench 31738 (`checks/check_shake.py`, 6/6) and the flash on bench 31739 (`checks/check_flash.py`, 6/6);
   the sound is the kit's chest op, not heard by the harness. For the gusts (S05, the wind throughout), the mirror
   (S14), the bells (S27) and the horn (S20). The sound ids still need picking from `ff9mapkit sfx-list` (by ear).
4. **BUILT: moving the camera in a scene** (`{ camera = <place>, frames = N, height = H }`, `{ camera = "player" }`;
   6/6 in the game on bench 31740, `checks/check_camera.py`). For the airship rising (S16). The long look over the
   Mist (S01) needs M1's painting to reach below the platform: the camera can only go where the room's art scrolls.

---

## Owner decisions (2026-12-09)

The six questions of the draft, each answered as drafted:

1. **The lead split:** Freya leads P1-P5 both ways, Steiner P6 and the Spur.
2. **Forms of address:** "Lady Freya" in the quieter moments, "Freya" otherwise, "Sir Freya" once (S19).
3. **Lotte's logbook:** a Key Item the player carries from P6 to the shrine (S19).
4. **Konrad's helmet** (S24): a gesture; his model stays.
5. **Eisenhild:** sent down the lift alive with her hunters (S22).
6. **How much is too much:** all 27 scenes are built; the owner decides any cuts at the playtest (the candidates were
   S04, S06, S23 and ATE-C).

## How it gets wired (later)

When the script is agreed, per room:

- Lines, scenes, choices, flags and changed rows go into `HG_<NAME>/hg_<name>.field.toml` (hand-written logic).
- **A new marker or a moved NPC spot goes into `blockout/plans/<key>.py`, never the `scene.toml`** (rewire
  regenerates it). The art-pass session rewires one room at a time: **tell it before changing a plan file.**
- Order: room by room in the order of play, harness-walked; S15 when M4 and M2 are wired (check its first frame).
- One scene, one deploy, one check in the game.
