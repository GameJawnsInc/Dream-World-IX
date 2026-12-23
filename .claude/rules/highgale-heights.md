---
paths:
  - "studies/aerie-campaign/**"
---

# Highgale Heights: settled, open, and out of date

**Settled with the owner. Do not reopen; ask if one stands in your way.**
- After the war, about a year since Burmecia fell; time is counted from that. The Mist below is the last pool of it.
- Freya leads from the Lift Landing to the Roost, Steiner from the Watch Steps on. One leader a room.
- One sun, `(0.55, 0.30, -0.78)`. Red is Alexandria's: west of the Roost it is seen once, on the far pennant.
- The gorge and the crack are more than two persons wide. The Shrine and the Watch Steps each keep their own lay of the gorge.
- The lift stays still for now; a moving one is a later pass. Door runways are parked. A lost boss fight is a plain Game Over.
- The Spur Gate is shut until S11 is over and open from then on. `gate_met` is both; never give the gate a flag of its own.
- S07 plays by itself on the shrine's lower shelf. The Bells' signal reader is a double agent.
- Set fights on the path, random ones only on top. The two bosses' size.
- S12: "It sounds like you doubted ever encountering me here." stays as it is (asked twice).

**Planned, not settled** (put to the owner and not answered): a third save moogle at the Roost end of the Windpipe, and who it
is; the return's six scout fights, two on the Watch Steps and four in the Roost; every figure BALANCE.md calls a working number.

**In the draft the owner is still revising** (S13's second half to S28): S13 to S22 are one afternoon in daylight, as the rooms
are painted; the epilogue is nine days later, at dawn. The brief gives the later rooms gray cloud for the hunters, then dawn.

**What is left.** `py tools/zone.py status studies/aerie-campaign` and `check`. An order of work, made on trial and not agreed with
the owner, with what its readers corrected: `studies/zone-planning/trials/highgale-rest.md`.

**Who owns what.** Ids, cameras, doors: `blockout/rooms.py`. Saves, fights, leaders, later states: `zone.toml`. Scenes and
lines: `story.toml`. Numbers: `BALANCE.md`. The look: `brief/`. The owner's answers: SCRIPT.md, *Owner decisions*, and here.
Reasons: `README.md`.

**How a picture is finished today.** `py studies/aerie-campaign/artpass/final.py --list` (README, *The finish and the weather*);
`--room <key>` makes one again. The render and finish lines in README's room sections are older and give the old look.

**Out of date.** README's status paragraph, its camera for the Watch Steps (it is `ext_wide`) and its random encounters;
SCRIPT.md's "nothing wired"; 560 for a person in STYLE.md, ARTPASS.md and `kit.py`; ARTPASS.md knows nothing of the six passes
after it (square rock beds, the Mist's calm ring, `people.py`, `ringstones.py`): building-ff9-zone-rooms,
references/looks-wrong.md does.
