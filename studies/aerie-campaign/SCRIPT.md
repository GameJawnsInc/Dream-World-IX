# Highgale Heights: the script

Every scene, optional ATE, conversation along the path and changing line in the campaign: where it plays,
what starts it, who is in it, how it is staged, the lines, and the flags it sets. It covers the story in
[`README.md`](README.md) (*The story*, *The path of play*, *The epilogue*), the cast (*Cast*), and the rooms as
they are blocked out on master.

**The scenes, ATEs, path conversations and changing lines live in [`story.toml`](story.toml)** (since 2026-12-10),
the script's source: the Workspace's Script tab will edit it, `ff9mapkit story lint studies/aerie-campaign` checks
it (`ff9mapkit/docs/STORY_FILES.md`), and `review/index.html` shows it. This file keeps the prose around it: how
scenes work in the kit, who leads where, the flags, what the kit needed, the owner's decisions and how it gets
wired.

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

These are the kit's rules today (`ff9mapkit/docs/FORMAT.md`, *[cutscene]*), and they decide how each scene in
`story.toml` is started and staged.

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

## The scenes

The scenes, the optional ATEs, the conversations along the path and the lines that change are in
[`story.toml`](story.toml), the script's source: 28 scenes in five acts, each with where it plays, what starts
it, the flags it reads and sets, its cast, its staging and every line. Read them on the review page,
`review/index.html` (rebuilt by `py studies/aerie-campaign/review/build_review.py`, which runs the kit's
`ff9mapkit story review` with the README's story first), and check them with
`py -m ff9mapkit story lint ../studies/aerie-campaign` (from `ff9mapkit/`). The tables that stood here until 2026-12-10 are in git
history (and were converted word for word by `review/script_to_story.py`).

---

## Flags

Every scene's once-flag, and every flag this script adds. Rooms own 8 bits each from 10400 in member order
(campaign.toml); the README's 13 story flags sit from 10544, proposed here in the order it lists them (`arrived` 10544 …
`named` 10556). **New story flags** (read by more than one room) go after `named`, from 10557. **Room flags**
(read in their own room only) come from that room's block, from its first free bit.

| flag | where | kind | proposed index | set by |
|---|---|---|---|---|
| (no name) | M1 | room | 10400 | the pair's start (BALANCE.md, section 2) |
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
   `checks/check_zone.py`). S13 starts on the talk, S05 and S07 on walk zones. What follows is the
   original note.
   Today S13 goes through a choice and a reload (a fade in the middle of the campaign's key moment); S05
   stays as event text.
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

**The Spur Gate (2026-12-22).** Shut when the party first comes up the Walk; it opens at the end of S11, after the form, and
stays open. One flag, `gate_met`, holds the scene and the gate, so the two can never disagree and lock somebody out.

**The double agent (2026-12-21).** The owner asked why the spur would send a coded signal nobody can read when Freya
could walk back and tell them. The answer, the owner's idea: one Burmecian can read it. Corvin's trainee, named Rill
in the draft, is his spy on the spur and the spur's friend at the Bells. New NPC rows it needs: Rill in M4 (S15) and
at the shrine (S20).

**Whose lines are whose (2026-12-22).** The owner wrote S01 to S12 (S07 aside: cut, then brought
back in a new draft), S13 up to "Then it's time we stopped letting the wind
speak for us", and three lines of S14. Everything after that, with the ATEs, the talks B1 to B9 and the lines that
change, is **a draft for the owner to revise**, written to the owner's style as their own rewrites show it: people say
what they mean, short windows, no clever comebacks, no narrator (stage directions and fades instead), American
spelling as in the game. S13 to S22 are one afternoon in daylight, as the rooms are painted; the epilogue is nine days
later at dawn. The pointers on the owner's own scenes are notes in `story.review.toml` (the Screenplay tab shows them).

## How it gets wired (later)

When the script is agreed, per room:

- Lines, scenes, choices, flags and changed rows go into `HG_<NAME>/hg_<name>.field.toml` (hand-written logic).
- **A new marker or a moved NPC spot goes into `blockout/plans/<key>.py`, never the `scene.toml`** (rewire
  regenerates it). The art-pass session rewires one room at a time: **tell it before changing a plan file.**
- Order: room by room in the order of play, harness-walked; S15 when M4 and M2 are wired (check its first frame).
- One scene, one deploy, one check in the game.
