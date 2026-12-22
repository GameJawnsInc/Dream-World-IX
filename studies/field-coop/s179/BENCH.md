# s179 bench: the guest's main menu, rung 1 (support abilities)

What ran on one PC, on what engine, and what each red turned out to be. The design is
`studies/field-coop/S168-DESIGN.md`; the runners are `round_sa_*.sh` here.

## Engine

- Deployed DLL (x64 Assembly-CSharp) sha16 **`9ba76e34d8cc951f`**, stamp "DWIX dev (s179) on Memoria 2026.11.09".
- Two deploys. The first was the reviewed build (backup set `20261218-214036`, = s178). The second added the GM1-CUT
  line fix (backup `20261218-224426`).
- Frozen patch: `memoria-patches/s179-netsync-guest-menu-sa.patch`. The stack replay is byte-exact except
  HarnessAgent.cs, whose difference is line endings only, as it was before s179.
- Offline proof: guest menu 520/319, seat bracket 19/7, world walk 534/198, gm1 bench 3/3.

## Runs (logs under `.harness-runs/s179-round-sa/`)

| Run | Folder | Result |
|---|---|---|
| OLD on s178 | `20261218-212735-old` | 14/14 legs: CAL green (every leg row red as predicted; the s178 proof block recorded) |
| NEW, first | `20261218-214107-new` | duo apply/stale/slot/redraw green. Red: one engine bug (GM1-CUT) and three kit bugs (below) |
| NEW, after the fixes | `20261218-224444-new` | every reachable row green. The duo legs (apply, stale, slot, redraw, cut) are all green, and so are S proof, loop, hold+late and linkdown, and H apply |
| LEVER | `20261218-230141-lever` | applyoff (S, H, D), nodrop, nostale, closeold and CR-1 refuse are CAL green. check:* and trip read red only on unset knobs (fixed in the kit, below) |
| REGRESS (s168 legs on s179) | `20261218-231832-regress` | 31/35 green. The 4 reds were all kit or config (below). The proof block matches s178's: 0 RED of 16 |
| Reruns | worktree `.harness-runs/2026121[89]-*` | deep and key sort green; stall green; door at fade 800 green; key and leave at fade 300 23/23 and 16/16; key at 40 22/23 twice after the ghost fix (KEY-DOUBLE needs fade 300) |

## What each red was

- **GM1-CUT, engine (fixed).** A battle refusal that arrived before the guest's own cut close line showed under it. A
  live support-ability line now waits until the close line ends, and an expired one never comes back
  (`SaLineParkOnCloseRule`).
- **The H legs, kit (fixed).** `coop_peer` took the control frame by its position in the frame list, so on a tick with
  only the ring frame it crashed and the crafted intent never left.
- **GM1-HOLD and GM1-LATE, kit (fixed).** The leg timed its window from before the menu navigation, so it stopped
  watching before the 3 s hold could expire.
- **GM1-VIEWONLY on S, by design.** The bench frame copies this install's own sets, so nothing can be view only. The
  leg was dropped from the one-PC run; the proof rows, the duo and the stand-in cover the positive case.
- **CAL vs unset knobs, kit (fixed).** A row whose operator knob is unset is now "not run (configuration)" and named
  in the CAL evidence. It still reads "not reached", never a pass. A lever whose rows are all unset reads "nothing
  calibrated".
- **GM0-LOCAL / -LOCAL-D, kit (fixed).** The sort pressed Up within NGUI's 0.175 s real-time direction lockout. On
  s168 it passed only because the game ran at 30 fps; now there is a 0.25 s wall-time wait.
- **GM0-RAMP-FIELD-D (stall), kit (fixed).** The poll read the HUD before the close record's `end` was stamped. The
  world leg's guard is now copied here.
- **GM0-GHOST (key at fade 40), kit (fixed).** The guest's same-field kick makes the host despawn its ghost for about
  0.5 s, and the D0 gate watches only the guest. The key leg now waits for both ghosts first.
- **GM0-DOOR-D and GM0-KEY-DOUBLE: configuration.** They need fade 800 and 300 respectively. Run that way, both are
  green.

## Not reachable with this data (rows read "not reached", covered offline)

- GM1-INV-STONES, GM1-TRIP: no New-Game member has learned more stones' worth than its capacity. Reaching them needs
  a seeder that masters support abilities; the kit has no AP op.
- GM1-INV-FORCED, GM1-INV-HIDDEN: this install's AbilityFeatures has no ActivateFreeSA, HiddenSA or BanishSA.
  Reaching them needs a lab-only feature seed, which is the owner's call.
- GMBAG key item (GM0-LOCAL's key-item half): s168's known gap. The bench bag holds no key item.

Knobs the runners use: `COOP_SA_CASE_LEARNED=+24:-`, `COOP_SA_H_ADD=+46:-`, `COOP_SA_CASE_SHAPE` = `+38,46:-` (H)
and `3@+13,14:-` (S, Steiner).

## Seen by eye

GM1-REDRAW. The host's own Ability screen, before and after the guest's apply: Bird Killer lit, Steiner's stones went
from 17/17 to 14/17, and the line read "FF9 co-op: Your partner equipped Bird Killer on Steiner."

## Next

The two-PC look in `studies/field-coop/TWO-PC-CHECKS-S173.md` covers the GM1 rows and C3 RESTART, which the duo
cannot do.
