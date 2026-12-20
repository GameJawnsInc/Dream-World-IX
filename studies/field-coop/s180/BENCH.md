# s180 one-PC bench -- not run yet

The design is `studies/field-coop/S180-DESIGN.md` (section 10); the item picks are `K1.md` here.

## The GMEQUIP seeder (30817)

Source: `studies/field-coop/s180/bench/gmequip.field.toml`. Route: newgame -> COOPPARTY (30604, FF9CustomMap-msgs) ->
GMBAG (30816, FF9CustomMap) -> GMEQUIP (30817) -> the bench field. For GM2-BUSY-SHOP the H-leg host stops on GMEQUIP
and the harness walks it to the Merchant (stock shop 0).

30817 was free in every live `DictionaryPatch.txt` under the install (FF9CustomMap, -world, -schema, -msgs, FF9Coop)
when this was written. Re-read them before the first deploy:

    grep -oE "FieldScene [0-9]+" "<game>"/FF9CustomMap*/DictionaryPatch.txt "<game>"/FF9Coop/DictionaryPatch.txt

Deploy (from the repo root; always pass `--id`, never pin it in `.ff9deploy.toml`):

    py tools/deploy_field.py studies/field-coop/s180/bench/gmequip.field.toml --id 30817 --mod-folder FF9CustomMap

**Its first deploy needs a game relaunch**: 30817 is a new id, and the relaunch is what registers its DictionaryPatch
line. Later content edits hot-reload.

Offline check (from `ff9mapkit/`): `py -m ff9mapkit lint ../studies/field-coop/s180/bench/gmequip.field.toml` is clean,
and an offline `build` disassembles to the eight `AddItem`s (Bronze Gloves the last) then `SetCharacterEquipment(2, 4, 229)` and
`SetCharacterEquipment(3, 4, 197)`, inside a once-gate on flag 14823.

## Notes for the runners

- **The once flag is explicit (14823).** GMBAG's hook owns the auto `[[on_entry]]` band's first bit (14784); an auto
  flag on GMEQUIP would be the same bit and the hook would never fire after GMBAG.
- **GMEQUIP is not on the s168 or s179 routes.** Their legs (GM2-REGRESS) keep the GMBAG-only route: GMEQUIP changes
  Garnet's and Steiner's accessories and adds rows 9-15 to the bag.
- **Judges never hard-code the ids** (spec 10.1): read them from the live bag / `cb.fingerprint` at run time. The
  table in `K1.md` is the expectation, not the oracle.
- After the route the accessory candidates in the bag are the Desert Boots alone (the Moonstone and the Battle Boots
  are worn and leave count-0 rows), so GM2-LOOP-E1's "boots onto an empty accessory" plan still has one candidate.

- **The S route reads its own equipment at S0, before `netsync selftest 1`.** A forced selftest role copies the ini's
  FollowHost=1 (NetSyncClient.cs:15583); its tick sets `SuppressEncounters` (:4386) and EventEngine's cold entry ORs that
  into `noSave` (EventEngine.cs:677), so after the force a warp writes no autosave and `cb.fingerprint` waits 8 s for
  nothing. The first NEW run lost every S leg that needs `before` vectors to this (loop, swap, trip, inv and their levers).
- **The re-seat witness is `sa.reseats`, not `eq.reseats`.** `eq.reseats` counts only a re-seat that CHANGED a member's
  slots (GM:7392); on an applied answer the guest's stock body already wears the host's set, so it reads +0 by design.
- **GM2-RESEAT-BAG on S reads the re-seat line's bag clause** (`; the bag already matched` / `; the bag reconciled in
  place`): the bench host never stamps `host_fp` (its one caller is the real host's section-12 build, NetSyncClient.cs:11751).
- **GM2-WAIT's presses must land inside HoldMs (3 s).** They walk fast (no census poll between keys), and a wait that came
  at or past HoldMs reads NOT REACHED, never red. The first NEW run walked back to the root between presses and came
  10.8 s late, so the leg now uses in-place hops (L1/R1 on Equip, Special Equip<->Ability) in three windows: C's hat Off
  pending, D's (Garnet's) body Off waits; C's body Off pending, C's A1 waits; C's A1 pending, C's Optimize waits. The
  first run confirms three things, each NOT REACHED (never a false green) if wrong: `BUMP_FRAMES` = 24 against the avatar
  tween (the plan's label check catches a swallowed key), the support list's opening row after a fast switch (`WAIT_LIT_C`),
  and that the seat holds across Equip<->Ability. No engine lever is owed for it.
- **The Ability-optimize piece is Bronze Gloves (102)**, given last by GMEQUIP (row 16): Steiner cannot wear the Feather
  Hat or the Leather Wrist (K1.md). GMEQUIP is registered, so this is a content-only redeploy (no relaunch), but its once
  flag 14823 means the bench needs its usual fresh New Game route.

## The runners (written, not run)

One leg per launch, each to its own log under `.harness-runs/s180-round-eq/<stamp>-<kind>/`. `ROUND_EQ_PLAN=1` prints every leg's
command and launches nothing.

1. `bash studies/field-coop/s180/round_eq_old.sh` -- on the live s179, BEFORE the s180 deploy: every GM2 leg calibrated
   (OLD), and the K reads (K2 under `[Battle] LockEquippedAbilities = 1`, written and restored by `round_eq_guard.py lockini`;
   K3 the swirl predicate). Records the s179 DLL pin and proof block.
2. The s180 deploy (the owner's go, FF9 closed), then `round_eq_new.sh`, `round_eq_lever.sh`.
3. `ROUND_EQ_S179_CLONE=<an s179 Assembly-CSharp> ROUND_EQ_S168_CLONE=<an s168 one> bash studies/field-coop/s180/round_eq_regress.sh`
   (GM2-REGRESS: the s179 and s168 sets, both sources explicit; the shared clone carries s180 now).
4. The owner's two-PC look: `TWO-PC-CHECKS-S173.md` Part D.

The scenarios: `studies/test-harness/scenarios/coop_guest_menu_eq.py` (S, H, K legs; `COOP_EQ_LEG`) and
`coop_guest_menu_eq_duo.py` (D legs; `COOP_EQD_LEG`). Their offline half: `ff9mapkit/tests/test_coop_guest_menu_eq_bench.py`,
`_eq_duo.py`, `_eq_runners.py`.
