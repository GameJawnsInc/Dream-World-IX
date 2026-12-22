# The s180 offline proof (copied from s179)

Run it as below with `studies/field-coop/s180/proof/build.py` (the s179 paths in the commands are the template's).

The three netsync selftests (world walk, seat bracket, guest menu) and the GM1 bench, compiled and run OFF the game, over the
live clone `C:\gd\FFIX\Memoria\Assembly-CSharp` as it is now. It is how every s179 step proves its rows and mutants before the
in-game harness ever sees the DLL. It never constructs the netsync HOST role (`NetSyncSocket(true, ...)`) and never listens.

## Run it

```
py studies/field-coop/s179/proof/build.py <scratch dir>          # the three proof lines
py studies/field-coop/s179/proof/build.py <scratch dir> gm1      # ... plus the GM1 bench
py studies/field-coop/s179/proof/build.py <scratch dir> rows     # ... plus every failing row by name
```

`<scratch dir>` is a build folder OUTSIDE the repo (a temp folder). It needs csc.exe from the VS 18 Build Tools and reads
`Memoria.Prime.dll` from the clone's `Output\` (the install's copy only as a read-only fallback). A green run ends
`failures=0`; each proof line prints its exact row and mutant counts.

The baseline on the new base (Memoria v2026.11.09 + the stack through s178, before any s179 edit):

```
world walk selftest: OK (534 rows, 198 mutants)
seat bracket selftest: OK (19 rows, 7 mutants caught)
guest menu selftest: OK (420 rows, 249 mutants caught)
gm1 bench apply +a: OK / apply a->b: OK / over-stones trips TW1: OK
failures=0
```

After each s179 step (the step's own rows and mutants are listed in its report):

| Step | world walk | seat bracket | guest menu |
|---|---|---|---|
| baseline (s178) | 534 / 198 | 19 / 7 | 420 / 249 |
| W1b (codecs) | 534 / 198 | 19 / 7 | 430 / 252 |
| W1c (type-8 lane) | 534 / 198 | 19 / 7 | 436 / 255 |
| W1d-W1f (seam, gates, apply) | 534 / 198 | 19 / 7 | 465 / 273 |
| W1g (ledger, intake, section 13, drain) | 534 / 198 | 19 / 7 | 476 / 281 |
| W1k (BuildSeatMember extract, byte-neutral) | 534 / 198 | 19 / 7 | 476 / 281 |
| W1h-W1i (guest ring owner, member data check) | 534 / 198 | 19 / 7 | 485 / 288 |
| W1j+W1l (press bracket; answer reader, hold, re-seat) | 534 / 198 | 19 / 7 | 503 / 301 |
| W1m+W1n (host line, redraw hook; harness levers, release, keys) | 534 / 198 | 19 / 7 | 508 / 303 |
| review fixes (ledger gap skip + fresh adopt, CAS-chain check, checked rollback, late answer, section-12 wait, refusal buzz, bench ring release) | 534 / 198 | 19 / 7 | 516 / 313 |
| review round 2 (press refused while a re-seat waits, host-epoch void keeps the late window, the late-APPLIED line) | 534 / 198 | 19 / 7 | 519 / 316 |
| GM1-CUT fix (the close line parks a live support-ability line: G-33's order line-then-close) | 534 / 198 | 19 / 7 | 520 / 319 |

W1j edits Global/AbilityUI.cs, which the proof does not compile: the press rows drive the handler's SHAPE instead (`PressThrough` in
NetSyncGuestMenu.cs: HEAD where the census hook stood, the stock write path as a stand-in, TAIL at the end of the activeSelf block), and
the four AbilityUI hunks are checked by the engine compile.

W1k moved code the proof does not compile (NetSyncDiorama.cs), so its neutrality has its own check: a line-by-line
comparison of `BuildSeatMembers` / `BuildSeatMember` against the s178 snapshot of the clone (only the intended edits, every moved
line the old one dedented by four spaces):

```
py studies/field-coop/s179/proof/w1k_neutral.py <s178 snapshot of Assembly-CSharp>
```

## s180 (rung 2, equipment)

The s180 baseline is s179's final line (534/198, 19/7, 520/319, gm1 3/3). After each s180 step:

| Step | world walk | seat bracket | guest menu | gm1 |
|---|---|---|---|---|
| s179 final | 534 / 198 | 19 / 7 | 520 / 319 | 3/3 |
| W1a-W1c (kind-2 codec, per-kind intake, bag and serial seam) | 534 / 198 | 19 / 7 | 532 / 324 | 3/3 |
| W1d-W1e (kind-2 gates, dry run, apply, TWE1-TWE7, rollback; `gm2` bench added) | 534 / 198 | 19 / 7 | 562 / 349 | 3/3, gm2 9/9 |
| W1f-W1g (host live wiring: policy 0x06 / applyMask 0x03, decision 11 facts, the kind-2 drain and fresh-ledger rule, HostEqGen, the host line; EquipUI and AbilityUI guards) | 534 / 198 | 19 / 7 | 576 / 363 | 3/3, gm2 9/9 |
| W1h-W1i (guest kind-2 ring: CAS chain per member, decision 12's waits, decision 13's whole bag hold; EquipUI E1-E3 press bracket, CensusRule re-keyed, the leaked-arm tick) | 534 / 198 | 19 / 7 | 595 / 378 | 3/3, gm2 9/9 |
| W1j-W1l (the re-seat with the bag: witness, reconcile in place, rec.Item guard, coherence, party set, GuestEqGen; fp.bag_unordered; per-kind words; the harness levers and keys) | 534 / 198 | 19 / 7 | 609 / 390 | 3/3, gm2 9/9 |
| build review fixes (save-1 arm kept across two transport starts, save-2 add-first order for a moved id, stock-1 bag-only taught restamp, guest-1 `check off conserve` bench-only, guest-2 snap-back deferred over its own pending entry) | 534 / 198 | 19 / 7 | 613 / 395 | 3/3, gm2 9/9 |

W1a-W1c changed the proof itself in three places, all for `eq.bag_twin_matches_stock` and `eq.serial_twin_matches_stock`:

- `shell.json`: `ff9item`'s `FF9Item_Add`, `FF9Item_GetPtr` and `FF9Item_Remove` come in VERBATIM (the row runs stock against the twin on scratch
  lists), every other wanted ff9item member stays a throwing shell.
- `manual.json` + `stubs/manual_eq.cs`: `ff9item.FF9Item_Achievement` is a hand stub (the real one reaches the platform's AchievementManager): a
  no-op for every id outside the real switch, a throw for an id inside it. `check_stubs.py` (check 4) pins its case list to the clone's.
- `gen_stubs.py`: `CharacterParameter` joins SPEC (the serial twin reads `Id` and `SerialNumberFormula`). The serial twin's NCalc evaluator lives
  in NetSyncClient (`CoopSerialEval`), which the proof never runs: the offline row passes its own evaluator.

W1d-W1e changed the proof in these places:

- `gm2bench.cs` (new) and `proof.exe gm2` (`py build.py <dir> gm1 gm2`): the GM2 bench, the host half of rung 2 on bench PLAYERs through the
  clone's own `HostEqGatesImpl` / `HostApplyEqImpl` (called quietly through reflection), each apply in its own `GmEqWorld`. Its nine lines:
  apply +E1, swap, Off, a multi-slot Optimize, the BAG_FULL and GONE gates, the bare-Change mint tripping TWE1, the rollback in place, and the
  bag twin against stock (on ids outside stock's achievement switch: 14 is The Tower there). `main.cs` now takes `gm1`, `gm2` and `rows` in any
  order; `build.py` passes `gm2` through.
- `gen_stubs.py`: `ff9feqp` joins SPEC and FORCE (the apply's `FF9FEqp_UpdateSA`, gate 9's character mask; it is named through `global::`, whose
  CS0400 the fixpoint does not read), and `sources()` compiles `gm2bench.cs`.
- `shell.json`: `ff9item.HasItemArmor` comes in VERBATIM (`FF9Play_Update` reads it once a bench PLAYER wears a piece; bench items carry
  `armor_id = -1`).
- `types.json`: `ItemType` (Memoria/Data/Items/ItemInfo.cs) copied whole.
- `check_stubs.py` check 5: `NetSyncGuestMenu.EqPartMask` equals `EquipUI.partMask` slot for slot.

W1f-W1g changed the proof only through `wanted.json` (the fixpoint's remembered member list, refreshed from the build dir). EquipUI.cs and
AbilityUI.cs are not compiled by the proof (as s179's AbilityUI hunks were not): their decisions live in pure NetSyncGuestMenu rules the rows drive
(`EqListStaleRule`, `AbilTaughtStaleRule`, `EqRedrawActRule`, `AbilRedrawActRule`, `EqInventoryRedrawStep`), and the screen hunks are checked by the
engine compile. One s179 row is re-keyed: `block.apply_mask_live` (an s180 host stamps policy 0x06 and applyMask 0x03).

W1h-W1i changed the proof only through its rows (`wanted.json` unchanged). EquipUI.cs is still not compiled here: the press rows drive the
SHAPE of its three write paths instead (`EqE1` / `EqE2` / `EqE3` in NetSyncGuestMenu.cs: HEAD where the census hook stood, the stock body over the
probe's seated copy and bag through the `EqBagOps` twins, TAIL at its anchor), as s179's `PressThrough` did for AbilityUI. One mutant,
`tail_before_failed_remove`, bends that shape (`Rules.EqShapeMut`: the E1 TAIL inside the successful-Remove block), since the anchor it
falsifies lives in EquipUI. Three s168 rows are re-keyed because rung 2 changes what they pin: `census.e1`, `census.e2`, `census.e3` (and
`census.capture_off_passes`) now expect E1-E3 to forward while seated (`CensusForwardsRule`).

## How it works

- `src.txt`: the three selftest files, compiled WHOLE, copied from the clone at build time.
- `real.txt`: small leaf files (enums, plain data) compiled whole, copied from the clone at build time.
- `gen_stubs.py`: for every other class they touch, extracts ONLY the members the compiler asks for, byte for byte from the
  clone, into `stubs/gen_*.cs`, compiling to a fixpoint. `wanted.json` is the remembered member list (it only speeds the
  fixpoint up); `shell.json` names classes whose members come in as signatures with throwing bodies (live sockets, Unity);
  `types.json` names whole types copied verbatim; `placeholders.json` lists empty placeholder types.
- `stubs/*.cs` (hand): the minimum Unity/game surface (`game.cs`, `manual_game.cs`) and the GM1 bench's empty-feature
  `SupportingAbilityFeature` (`manual_gm1.cs`: no NCalc, so forced, banished and hidden sets are NOT exercised offline).
- `check_stubs.py`: refuses a build whose copies or extractions drifted from the clone, or whose hand constants
  (EventInput, AbilityUI.AbilityType, FF9Define) differ from it.
- `main.cs`: the driver; `gm1bench.cs`: the GM1 bench (decision 27's apply on a bench PLAYER through the clone's own
  `FF9Abil_SetEnableSA` / `FF9Play_Update` / `CalculateGemsPlayer`, with seeded tables and no ff9abil static ctor).

No clone source and no binary is kept here: everything copied or extracted lands in the scratch dir only.

W1j-W1l changed the proof only through its rows (`EqReseatRows`, 14 rows and 12 mutants). The re-seat rows seat the probe state with the s168
`SeatProbe`, dress the seated copies to section 1 (`EqDressSeated`) and re-seat through `ReseatEqImpl` with a per-member builder that also wears
section 1's slots (`ProbeBuildOneEq`). One s179 row is re-keyed because s180 changes what it pins: `release.every_lever` now sets 23 levers alone
(20 + `apply off eq`, `shift`, `frame policy`). The live pieces the proof does not compile (`NetSyncClient.GuestMenuReseatNow`'s bag overload,
`UIKeyTrigger`'s Shift read, `HarnessAgent`'s keys) are checked by the engine compile; their decisions live in the pure rules the rows drive.

The build review fixes changed the proof only through its rows (`wanted.json` unchanged): four new rows (`ledger.fresh_kind2_two_starts`, `eqreseat.bag_only_restamps_taught`, `lever.check_conserve_bench_only`, `eqpress.snap_back_defers_own_pending`) and one extended (`eq.apply_order_counterexamples` gains a bag with an earlier hole), five mutants (`ledger_transport_disarms`, `eq_order_have_rule`, `reseat_taught_on_equip_only`, `check_conserve_any_role`, `snap_back_over_own_pending`), each caught by its own row. Two rows are re-keyed: `eqreseat.redraw_gen` (a bag-only re-seat now also redraws C's Ability cache) and `eq.plan_order_rule` (adds the live-row-of-one case, add first). Decision 21 as built differs from its text in two deliberate ways (review stock-2), to be folded into S180-DESIGN.md's as-built section: the generation guard also covers A2 (OnKeySpecial, the second support write path, the same stale CheckSAType), and the taught redraw keeps no `c`: it rebuilds whichever member is shown and a character switch does not clear the flag, because the stamp is one generation for every member (filtering on `c` would bring back a spurious buzz).
