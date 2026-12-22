"""s180 -- THE GUEST'S MAIN MENU, RUNG 2 (equipment): THE SOLO (S), HOST-CRAFTED (H) and CALIBRATION (K) GM2 ROWS.
[ff9mapkit netsync s180] studies/field-coop/S180-DESIGN.md sections 8 and 10 (10.1 the GMEQUIP seeder, 10.2 the rows, 10.3 the runner
hygiene, 10.4 the K reads): every GM2 row the table marks S (the forced selftest role: the bench host is a RETAINED COPY of the frame's
party and bag; the press reaches it through `guestmenu intent duplicate`) or H (this machine the HOST, coop_peer serve-guest its crafted
guest: `--intent-at S --intent-eq C:FLAGS:before>after | --intent-hex`), one launch per leg (COOP_EQ_LEG), each row naming its OLD (the
live s179 DLL: no `eq` block, the s180 ops unknown), its NEW judge and its LEVER or stand-in fault, so every row can fail. The D rows are
coop_guest_menu_eq_duo.py's; the two-PC rows are studies/field-coop/TWO-PC-CHECKS-S173.md's (Part D).

THE STAGE, read off the probe (coop_guest_menu.stage_of): `netsync.guestmenu.eq` published = s180 (NEW, LEVER); without it = OLD (s179 --
`host` and `sa` but no `eq` -- or older). On OLD NO s180 op (`apply ... eq`, `check off owned..conserve`, `shift`, `frame policy`, a kind-2
`intent`) is EVER sent from S (the s179 agent would answer kind 2 OLDER anyway, but the bench gates its ops on the probe itself), every S
leg row reads "not reached", and each leg MEASURES OLD's shape: the probe's `guestmenu` with `host` but no `eq` (GM2-PROOF: the s179 tallies,
520 / 319). The H legs DO send on OLD -- through the kit's own peer, never an engine op -- because GM2-OLDHOST's OLD column IS the
measurement: every crafted kind 2 against the live s179 host answers `older` and the host's players fingerprint stays put.

THE ROUTE (S, 10.1): New Game -> COOPPARTY (30604: Zidane, Vivi, Garnet, Steiner in DefaultEquipment) -> GMBAG (30816: Desert Boots, Gysahl
Greens) -> GMEQUIP (COOP_GM_EQ_FIELD, default 30817: Feather Hat, Leather Wrist, Iron Sword, Straw Hat, Leather Shirt x99, Moonstone worn by
Garnet, Battle Boots worn by Steiner, Bronze Gloves -- Steiner's Ability-optimize target; its once flag 14823) -> EQ_FIELD (30801) ->
encounters off -> the forced selftest role; P1 `netsync bench 1`. Every seat is `guestmenu frame <marker>` then the REAL Menu key
(coop_guest_menu._seat). THE BENCH PARTY: slot 0 the impostor
(the first CharacterId not in my party: Freya on COOPPARTY), slots 1-3 my own members -- Vivi (the main member M, COOP_EQ_SLOT), Garnet
(the Moonstone, COOP_EQ_MOON_SLOT), Steiner (C of the wait leg, with lit support abilities: COOP_EQ_C_SLOT). JUDGES NEVER HARD-CODE AN ITEM
ID (BENCH.md): `before` vectors are read off my own save at the leg's start (own_equip: cb.fingerprint's `equip`, each seat a copy of
mine), conservation off the host's own record (`host.conserve`), and the bag order-free (`*.bag_unordered`); K1.md's table is the
expectation, never the oracle. The knob cases' ids are the operator's (COOP_EQ_CASE_<NAME>=C@slot:id, the runners default them from K1).
THE ROUTE (H): this machine the HOST on COOP_EQ_PORT (default 49265: never 49201 / 49231 / 49257 / 49263), coop_peer serve-guest the guest
(one peer per case: a new transport, a fresh ledger), `before` from the host's section 1 unless the case crafts it. The busy leg PARKS
the host on GMEQUIP (its route stops there) and walks it to the Merchant (stock shop 0).
THE ROUTE (K): New Game -> COOPPARTY -> GMBAG -> GMEQUIP -> EQ_FIELD, no selftest role (stock behaviour, read on any stage).
THE LAWS: coop_guest_menu's (THE PRE-INIT SAMPLE, THE ORDER SKEW, LIVE VERDICT vs LAST DRAWN, NEVER JUDGED WHILE SEATED); coop_guest_menu_
sa's (THE BENCH HOST IS A COPY: the guest's own fp is judged equal at the close; ONE CASE PER FRAME); ONE AT A TIME (decision 12: every
press is answered before the next equip press, or it waits); THE CAL RULE; NOT RUN (CONFIGURATION) for an UNSET knob (its row still
reads "not reached", out of the CAL's verdict, named in it).

  setup  S180-INI the ini, READ-ONLY ([Netsync] Enabled 0 or absent + FollowHost 1, written BEFORE launch) -> S180-S0 (the route above,
         the seeders' notes: a seeder not registered is named, and the rows that need it read "not reached") -> S180-P0 (`netsync.
         guestmenu` LAST at BW.GUEST_MENU_SENTINELS_S180's keys, `eq` its last, the seventeen levers at their defaults) -> S180-P1
         (`netsync bench 1`; the levers at rest, or the CALIBRATION lever pulled and read back). Final: S180-R (`reset`: the levers at
         their defaults, the bench frame dropped, the release line once when one was held). Every launch: S180-CAL.

THE S LEGS (OLD = the live s179; LEVER = what restores OLD or the row's mutant -- each pulled at P1 under COOP_CALIBRATE=1; FAULT = the
stand-in's GUEST_MENU_EQ_FAULTS, offline):
  proof     GM2-PROOF the proof block's last three lines: world walk 534 / 198 and seat bracket 19 / 7 UNCHANGED, the guest menu line at
            the s180 source's tallies (613 / 395: FG.guest_menu_proof_tallies_s180). GM2-CODEC the proof OK and its codec.eq_* rows in
            the s180 source. OLD: 520 / 319. LEVER none in game (the proof's own mutants; offline guest_menu_proof_fail).
  headolder GM2-HEAD-OLDER `guestmenu frame policy 02` (an s179-shaped section 12) BEFORE the seat, then E1: refused OLDER at HEAD
            (eq.local_refusals +1, sent +0, the OLDER words). FAULT head_mask_only.
  loop      GM2-LOOP-E1 M's accessory <- the Desert Boots (E1): ONE entry (eq.sent +1, eq.pending 1, captures +1, refused +0, one
            'equipment for ... sent to the host ... at E1' line); `intent duplicate`: 1 evaluated, 1 write pass, host.eq intents_rx /
            applied / apply_count +1, host.last_kind 2, host.conserve.ok, the host line 'Your partner put ...'; answered {seq, kind 2,
            applied}, eq.pending 0, sa.reseats +1; impactful +0 across the intent; the guest's fp equal at the close. LEVER `applyoffeq`
            (`apply off eq`: the press refused LEVER at HEAD). GM2-ONCE a second `intent duplicate`: 0 evaluated, 0 write passes, ONE
            host decision line for the seq. GM2-LOOP-OFF M's hat Off (E2): applied, the conserve record names the hat bag +1 and worn -1.
            GM2-HOLE that Off's hat had no live row (its record's bag_before 0) and the bench bag holds the boots' count-0 hole: answered
            applied, never engine (TWE4 over LIVE rows). GM2-RESEAT-BAG after the E1 answer the seated bag equals the host's ORDER-FREE
            (on S, where the bench host stamps no host_fp: ONE re-seat line from the press to the answer carrying the reconcile's bag
            clause; eq.bag_reseats counts only a reconcile that CHANGED the bag: +0 or +1).
  swap      GM2-LOOP-SWAP M's hat <- the list's first candidate (E1 on the head): applied; the record: the old hat bag +1 / worn -1,
            the new hat bag -1 / worn +1, ok.
  opt       GM2-OPT M's Optimize (E3): ONE entry changing at least two slots (its 'sent' line), applied, the record ok, the host's
            'optimized' line. GM2-OPT-NOOP a second Optimize: sent +0, captures +1 at most, no refusal, no snap-back.
  ability   GM2-OPT-ABILITY `guestmenu shift on`, A's (ABIL_SLOT, Steiner) Optimize: ONE entry with flags 3 (', flags 3' on its line), applied, the host's
            'for learning abilities' line. IN-GAME UNKNOWN: whether A's Ability optimize changes a slot (nothing changed: "not reached").
  paths     GM2-PATHS E1, E2 and E3-strongest on M, E3-ability on A, each answered before the next: one 'sent' line at E1, one at E2, two at E3,
            each answered applied.
  off       GM2-OFF-EMPTY M's empty wrist Off: E2's HEAD arms (it sits above stock's empty-slot check), stock buzzes, the TAIL reads equal
            (captures +1, refused +0, sent +0). GM2-OFF-WEAPON (S half) M's weapon Off: never reaches the HEAD (captures +0, refused +0,
            sent +0). FAULT off_empty_forwards (GM2-OFF-EMPTY only).
  samerow   GM2-SAMEROW-99 M's worn shirt from its own x99 stack (E1 on the body): sent +0, eq.snapbacks +1 (C and the bag snap back).
  hold      GM2-HOLD an E1 forward, `intent drop`, `intent duplicate`, then nothing: eq.pending 1 and eq.reseats +0 while held; past HoldMs
            eq.pending 0 with the didn't-reach line. GM2-LATE a second `intent duplicate` inside AnsLiveMs: the late APPLIED re-seats
            (sa.reseats +1) with 'Your earlier change to ...'s equipment reached ... after all.' LEVER `nodrop`.
  linkdown  GM2-LINKDOWN `netsync stale 1`, an E1: refused locally (eq.local_refusals +1), sent +0, the link words. LEVER `nostale`.
  wait      GM2-WAIT in three windows, walked in place (L1/R1 on Equip, Special Equip<->Ability) so each wait lands inside HoldMs: C's
            hat Off pending: D's (Garnet's) body Off waits (EqLocalWait: the wait words, sent +0); answered; C's body Off pending: C's A1
            waits (SA-after-EQ); answered; C's A1 pending: C's Optimize waits (EQ-after-SA); answered (S180-DESIGN.md:176-186, :998).
  lever     GM2-LEVER three seats: `apply off eq` -- E1 refused LEVER, C's A1 forwarded and applied; `apply off sa` -- E1 forwarded and
            applied, C's A1 refused LEVER; bare `apply off` -- both refused. FAULT mask_ignored.
  inv       GM2-INV-x crafted on the bench host, ONE CASE PER FRAME (`before` my own save's): UNKNOWN (an id no table holds), PARTY (the
            highest CharacterId not in my party), MALFORMED (flags b1 without b0), STALE (a `before` the host's slots are not), ALREADY
            (after == the host's slots), WEAPON (slot 0 Off: not_allowed), and the knob cases SLOTTYPE / UNWEARABLE / POTION
            (not_equippable), GONE (gone), BAGFULL (bag_full) -- each its own code on the ack and host.eq.last_why, applied +0, apply_count
            +0. LEVER `check:<word>` (owned, wearable, weapon, room): that case's code no longer the answer.
  trip      GM2-TRIP `check off owned`, a crafted not-owned equip (COOP_EQ_TRIP=C@slot:id): the remove twin returns 0 and the apply aborts
            to ENGINE (ack engine, one write pass, applied +0), the snapshot rolled back: a probe `before == after == the host's slots`
            answers `already`. GM2-ROLLBACK-BAG the bench bag after the trip equals the bag before it, in order and order-free
            (host_fp.components / bag_unordered). LEVER `nocheck` (no `check off owned`: answered gone, nothing written). Its falsifier is
            the pair bare_change + tripwire_off (offline); the row-reference identity half is the proof's (gm2 bench) and the twins'.
  moon      GM2-MOON Garnet's Moonstone Off, then back on (E2 then E1 on her accessory): each applied (TWE5 never tripped), and at the close
            fp.outside_equal. The rollback-in-the-path case (the bench's achievement Throw) is offline (the twins' gm2_moon).

THE STAND-IN LEGS (LEGS_STANDIN: never an in-game launch -- refused at the route unless COOP_EQ_STANDIN=1, which only the offline tests
set): staterow GM2-STALEROW (no S route re-seats the bag under an open list without a pending entry), wide GM2-WIDE (no bench PLAYER wears
an id above 65535), capa GM2-ROLLBACK-CAPA (no bench PLAYER's cur.capa differs from its basis), viewonly GM2-VIEWONLY-EQ (the bench frame
copies this install's own slots). Each is the stand-in's seeded case and the proof's row.

THE H LEGS (COOP_EQ_LEG=oldhost|invh|busy; --instance; COOP_EQ_PORT):
  oldhost   GM2-OLDHOST the peer's crafted E1 (`--intent-eq C:0:>after`): on NEW routed (the verdict anything but `older`, host.eq.intents_rx
            +1, host.last_kind 2); on OLD the measurement -- answered `older`, the host's players fingerprint unchanged.
  invh      GM2-INV-x-H the S cases through the wire (WEAPON is GM2-OFF-WEAPON's H half): each answered its code, applied +0.
  busy      GM2-BUSY-SCENE the host talking to the Merchant (its window open): a crafted equip answered `busy`. GM2-BUSY-SHOP the host in
            the shop list: answered `busy`; after the shop closes, the same entry (a new peer) answered `applied`.

THE K LEGS (calibration, 10.4; COOP_EQ_LEG=k2|k3; engine-independent: they read stock):
  k2        K2-INI [Battle] LockEquippedAbilities = 1, READ-ONLY (written before launch: round_eq_guard.py lockini). K2-LOCK1 the route's
            save (GMEQUIP equipped the Moonstone and the Battle Boots through PLAYER_EQUIP under lock 1), decoded: for each of the four,
            the passives on its learn list that are on == exactly the set its gear teaches. GREEN adopts TWE6's lock-1/3 half; RED drops it
            (S180-DESIGN 4.5) -- an unpredicted red the CAL names, never hidden. K2-INSTRUMENT the same judge over a perturbed taught set
            (one taught SA removed) reads red: the instrument can fail. The load-time half (a save LOADED under lock 1) is not driven here.
  k3        K3-SWIRL `battle <scene> <group>` from the HUD, every state read until gMode 2: some sample reads the swirl predicate BUSY (no
            control on FieldHUD at gMode 1). K3-MENU the own menu open: no sample reads BUSY (the menu removes control but is not a HUD).
            K3-INSTRUMENT the mutant predicate (no control in ANY state) reads the menu BUSY: the calibration can fail.

WHAT NO LEG HERE REACHES (named): every D row (the duo); GM2-CASCADE (S: Zidane, the SA-46 wearer, is not on the bench frame -- D);
GM2-BUSY-SCENE's no-control half before a line (K3 decides the predicate); true version skew (two PCs); the PartySetting BUSY (offline).
IN-GAME UNKNOWNS each row reports rather than assumes: the Equip screen's lists (each plan's expect names its labels: a list that opens
elsewhere is named), whether M's Optimize / Ability optimize change slots, the knob ids, the H walk to the Merchant; GM2-WAIT's hops
(BUMP_FRAMES against the avatar tween, the support list's opening row after a fast switch, the seat kept across Equip<->Ability).
OFFLINE: tests/test_coop_guest_menu_eq_bench.py runs every S leg and the stand-in legs through the REAL Session on the s180 stand-in
(fakegame's opt-in `guestmenu_eq` rung; the presses through its gm_eq_press seam, `before` through own_equip's): green, OLD on the s179
stand-in, each lever exactly LEVER_PREDICTED, each GUEST_MENU_EQ_FAULTS fault exactly FAULT_REDS; the pure judges red on each wrong shape.

PRECONDITIONS (THE OPERATOR'S): the s180 DLL deployed for NEW / LEVER, the live s179 for OLD (nothing here deploys); GMEQUIP (30817)
registered (its first deploy needs a relaunch: BENCH.md); controllers OFF, nobody at the keyboard; [Netsync] Enabled 0 + FollowHost 1
written BEFORE an S launch (solo_ini.py); an H launch through --instance; never under a running test suite; close the game after a lab.

    py studies/world-coop/s166-handoff/solo_ini.py s180-eq -- env COOP_EQ_LEG=loop py tools/play.py studies/test-harness/scenarios/coop_guest_menu_eq.py --field 30801
    COOP_CALIBRATE=1 COOP_EQ_LEG=<leg> [COOP_EQ_LEVER=<lever>]   (the same command: OLD on s179, LEVER on s180)
    COOP_EQ_LEG=invh py tools/play.py --instance <root> studies/test-harness/scenarios/coop_guest_menu_eq.py   (an H leg)
"""
from __future__ import annotations

import os
import random
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _coop_battle as cb                                  # noqa: E402 - the shared bench helpers beside this file
import coop_guest_menu as GM                               # noqa: E402 - rung 0's route, seat, moves and judges (imported, never copied)
import coop_guest_menu_sa as SA                            # noqa: E402 - rung 1's intent ack reader, A1 press and peer bench

HarnessError = cb.HarnessError
BW = GM.BW
REPO = Path(__file__).resolve().parents[3]


def _env_int(name: str, default: int, lo: int = 0, hi: int = 65535) -> int:
    raw = str(os.environ.get(name, "") or "").strip()
    return int(raw) if raw.isdigit() and lo <= int(raw) <= hi else default


# ------------------------------------------------------------------------------------------------ the bench's facts
PROBE = GM.PROBE
EQ_FIELD = _env_int("COOP_EQ_FIELD", GM.GM_FIELD, 1)
EQUIP_FIELD = _env_int("COOP_GM_EQ_FIELD", 30817, 1)            # GMEQUIP (10.1)
EQUIP_TOML = "studies/field-coop/s180/bench/gmequip.field.toml"
EQUIP_FRAMES = 60                                               # GMEQUIP's [[on_entry]] gives and equips run
MARKER = _env_int("COOP_EQ_MARKER", 11, 1, 9998)
PORT_ENV = "COOP_EQ_PORT"
DEFAULT_PORT = 49265                                            # never 49201 (owner) / 49231 (world) / 49257 (climb) / 49263 (s179)
EXCLUDED_PORTS = (49201, 49231, 49257, 49263)
CODE = "ff9-EQ180BEN"                                           # a bench SessionCode (GenerateSessionCode's shape: "ff9-" + 8)
CHAR_MAX = 11
NO = BW.EQ_NO_ITEM                                              # 255: an empty slot on the wire
UNKNOWN_ITEM = 60000                                            # an id no install's item table holds (gate 5)
M_SLOT = _env_int("COOP_EQ_SLOT", 1, 1, 3)                      # the main member M's bench slot (Vivi on COOPPARTY)
MOON_SLOT = _env_int("COOP_EQ_MOON_SLOT", 2, 1, 3)              # the Moonstone wearer's slot (Garnet, GMEQUIP)
C_SLOT = _env_int("COOP_EQ_C_SLOT", 3, 1, 3)                    # the wait leg's C, with lit support abilities (Steiner)
#: the Ability optimize's member A (review bench-2): Steiner, NOT M. On Vivi, EquipForAbilityLearning (EquipUI.cs:1083-1092) strips every
#: worn piece that teaches her nothing once any slot can learn (the Leather Wrist's AA 29 Blizzard), so her Leather Shirt (SA 38, not on
#: her list) goes back onto GMEQUIP's x99 stack and the host refuses the whole entry bag_full. Steiner's worn pieces all teach him
#: something (ability_strips proves it from K1's tables). [ff9mapkit netsync s180] CORRECTED (bench re-run 20261219-224515): the Feather
#: Hat and the Leather Wrist are NOT his to learn from -- Items.csv's CharacterMask has Steiner's bit 0 on both (Z/V/G), and stock keeps
#: only wearable candidates (EquipUI.cs:893-898, :1158), so his Ability optimize changed no slot. GMEQUIP now also gives Bronze Gloves
#: (102: wrist, eq_lv 21, Steiner/Freya/Beatrix, SA 49 Antibody on his list, unlearned): ability_optimize predicts his empty wrist takes it.
ABIL_SLOT = _env_int("COOP_EQ_ABIL_SLOT", 3, 1, 3)
#: [ff9mapkit netsync s180] GM2-WAIT's in-place hops: the frames a shoulder key's avatar tween holds UIScene's Loading (Confirm / Cancel /
#: Special / the bumpers dropped meanwhile; HonoAvatarTweenPosition's length is the prefab's, unpublished): a GUESS the plan's label
#: check catches (a swallowed key reads NOT REACHED with its trail). WAIT_LIT_C: C's (Steiner's) lit support rows once his helm and
#: armour are off -- the Broadsword's Beast Killer, the Battle Boots' MP Attack and HP+20% (K1.md) -- never GM._LIT_SAS (s168/s179's)
BUMP_FRAMES = 24
WAIT_LIT_C = ("Beast Killer", "MP Attack", "HP+20%")
RESEAT_SETTLE_S = 0.4                                           # an answer's re-seat may defer a frame (ReseatWait, GM:5772): settle first
SHOP_AT = (0.0, -1420.0)                                        # in front of GMEQUIP's Merchant at (0, -1300), facing +z
INTENT_AT_S = 3.0
ANSWER_S = 4.0
HOLD_PAST_S = (BW.GM_HOLD_MS + 800) / 1000.0
SAMPLE_S = 0.4
ACK_S = 3.0
LINE_PAST_S = (BW.GM_HOST_LINE_MS + 800) / 1000.0
PEER_ANSWER_S = 25.0
SCENE_S, SHOP_S = 6.0, 8.0
K3_BATTLE = (67, -1)                                            # the s168 duo's cut battle (`battle 67 -1`)
K3_WATCH_S = 15.0
DETAIL_W = 1400
STANDIN_ENV = "COOP_EQ_STANDIN"

LEGS_S = ("proof", "headolder", "loop", "swap", "opt", "ability", "paths", "off", "samerow", "hold", "linkdown", "wait", "lever", "inv",
          "trip", "moon")
#: never an in-game launch (refused unless COOP_EQ_STANDIN=1): no S route reaches their condition -- the stand-in seeds it
LEGS_STANDIN = ("staterow", "wide", "capa", "viewonly")
LEGS_H = ("oldhost", "invh", "busy")
LEGS_K = ("k2", "k3")
LEGS = LEGS_S + LEGS_STANDIN + LEGS_H + LEGS_K

#: THE PRESSES: name -> (the EquipUI site, the bench slot, what the stock body does). The in-game plans are PLANS; offline the stand-in's
#: gm_eq_press seam stands for them (it draws no screens)
PRESSES = {
    "E1": ("E1", M_SLOT, "M's accessory <- the Desert Boots"),
    "OFF": ("E2", M_SLOT, "M's hat Off"),
    "SWAP": ("E1", M_SLOT, "M's hat <- the list's first candidate"),
    "OPT": ("E3", M_SLOT, "M's Optimize (the strongest)"),
    "ABIL": ("E3", ABIL_SLOT, "A's (Steiner's) Optimize under `shift on` (the Ability optimize)"),
    "OFF_EMPTY": ("E2", M_SLOT, "M's empty wrist Off"),
    "OFF_WEAPON": ("E2", M_SLOT, "M's weapon Off"),
    "SAMEROW": ("E1", M_SLOT, "M's worn shirt from its own x99 stack"),
    "WAIT_C": ("E2", C_SLOT, "C's hat Off"),
    # [ff9mapkit netsync s180] GM2-WAIT's in-place hops (S180-DESIGN.md:176-186 decision 12, :998): D is any OTHER member and the
    # cross-kind presses any EQ press on C -- so the presses are the ones a shoulder key or Special reaches inside HoldMs
    "WAIT_D": ("E2", MOON_SLOT, "D's (Garnet's) body Off, in place: L1 from C"),
    "WAIT_CB": ("E2", C_SLOT, "C's body Off, in place: R1 back from D"),
    "WAIT_C2": ("E3", C_SLOT, "C's Optimize, in place: Special from the Ability screen"),
    "MOON_OFF": ("E2", MOON_SLOT, "the Moonstone Off"),
    "MOON_ON": ("E1", MOON_SLOT, "the Moonstone back on"),
    "STALEROW": ("E1", M_SLOT, "an E1 on a row the seated bag no longer holds (the stand-in leg's seeded case; never driven in game)"),
}
#: the presses whose stock body refuses before the bracket (no census at all is the outcome)
STOCK_REFUSALS = ("OFF_EMPTY", "OFF_WEAPON")
SWAP_HATS = ("Feather Hat", "Straw Hat")                        # K1: M's head candidates in the bag (GMEQUIP)

#: K1's tables for the Ability optimize (this install's Items.csv / DefaultEquipment.csv / Abilities/*.csv, read by k1_triage.py): what each
#: bench slot wears after GMEQUIP, what each piece teaches, each member's learn list (only the entries these pieces touch), who may wear
#: each piece (Items.csv CharacterMask, as BENCH SLOTS: 1 Vivi, 2 Garnet, 3 Steiner), each piece's eq_lv (Quality), the bag's LIVE
#: equipment rows (count > 0: the worn Moonstone / Battle Boots rows are count 0 and never candidates, EquipUI.cs:1049) and the x99 row.
K1_WORN = {1: (70, 112, NO, 149, NO), 2: (57, NO, NO, 150, 229), 3: (16, 137, NO, 177, 197)}
K1_TEACHES = {70: ("AA:25",), 112: ("AA:25",), 149: ("SA:38",), 57: ("AA:1", "AA:8", "AA:12"), 150: ("AA:1", "AA:33"), 229: ("AA:11", "SA:19"),
              16: ("SA:19",), 137: ("SA:14",), 177: ("SA:13",), 197: ("SA:12", "SA:42", "SA:6"), 114: ("SA:50", "SA:25"),
              89: ("SA:19", "AA:29"), 192: ("SA:46", "AA:12", "AA:7"), 113: (), 102: ("SA:49",), 17: ("AA:142",)}
K1_LEARNS = {1: {"AA:25", "AA:29", "AA:33", "SA:25"}, 2: {"AA:1", "AA:7", "AA:8", "AA:11", "AA:12"},
             3: {"SA:6", "SA:12", "SA:13", "SA:14", "SA:19", "SA:25", "SA:49", "SA:50", "AA:142"}}
#: [ff9mapkit netsync s180] the wearers (bench slots) of every piece the model reads -- the check the first model lacked: it let Steiner
#: "learn" from the Feather Hat and the Leather Wrist, which his CharacterMask bit forbids (Items.csv rows 114 / 89: Z/V/G)
K1_WEARS = {70: {1}, 112: {1, 2}, 149: {1, 2}, 57: {2}, 150: {1, 2}, 229: {1, 2, 3}, 16: {3}, 17: {3}, 137: {3}, 177: {3}, 197: {1, 2, 3},
            114: {1, 2}, 89: {1, 2}, 192: {1, 2, 3}, 113: {1, 2, 3}, 102: {3}}
K1_EQLV = {70: 1, 112: 51, 149: 102, 57: 1, 150: 103, 229: 0, 16: 1, 17: 2, 137: 56, 177: 106, 197: 161, 114: 53, 89: 22, 192: 153, 113: 0,
           102: 21}
#: id -> EquipUI slots: Feather Hat, Leather Wrist, Desert Boots, Straw Hat, Bronze Gloves (GMEQUIP's last give: bag row 16), the Iron
#: Sword and the Leather Shirt x99
K1_BAG = {114: (1,), 89: (2,), 192: (4,), 113: (1,), 102: (2,), 17: (0,), 149: (3,)}
K1_X99 = 149                                                         # GMEQUIP's Leather Shirt x99


def ability_optimize(slot: int, bag=None) -> list:
    """(PURE) stock's Ability optimize on bench ``slot`` (EquipForAbilityLearning, EquipUI.cs:993-1100) over K1's tables, nothing mastered
    at New Game (every taught ability's AP left is Int32.MaxValue, :1142-1147 / :1208, so the AP tie-break never decides): per slot the
    worn piece seeds the learn pick when it is learnable (:1034), a bag piece the member can WEAR in that slot (CanEquip :893-898: the
    CharacterMask and the slot) replaces it only with a STRICTLY lower eq_lv (:1064) -- and only such a bag pick sets canLearn; then each
    learn pick is worn (:1084), and with canLearn every other non-weapon worn piece that teaches nothing is taken off (:1088-1092).
    Without canLearn, stock falls back to the strongest (canEquip): not modelled -- the bench never meets it on A (its worn gear all
    teaches). Stock's duplicate collapse (:1181) never bites here: no two candidates share wearers and learnable set. ``bag`` an
    override of K1_BAG's keys (ids with a live row). -> the five ids after the press."""
    slot = int(slot)
    learn, worn = K1_LEARNS[slot], list(K1_WORN[slot])
    rows = K1_BAG if bag is None else {i: K1_BAG[i] for i in bag}

    def learnable(i):
        return i != NO and slot in K1_WEARS.get(i, ()) and any(a in learn for a in K1_TEACHES.get(i, ()))
    picks, can_learn = [NO] * 5, False
    for s in range(5):
        pick, lv = NO, float("inf")
        if worn[s] != NO and learnable(worn[s]):
            pick, lv = worn[s], K1_EQLV[worn[s]]
        for i, slots in rows.items():
            if s in slots and slot in K1_WEARS.get(i, ()) and K1_EQLV[i] < lv and learnable(i):
                pick, lv, can_learn = i, K1_EQLV[i], True
        picks[s] = pick
    after = list(worn)
    for s in range(5):
        if picks[s] != NO:
            after[s] = picks[s]
        elif can_learn and s != 0 and worn[s] != NO:
            after[s] = NO
    return after


def ability_strips(slot: int) -> list:
    """EquipForAbilityLearning's strip on bench ``slot`` (ability_optimize): the worn non-weapon pieces taken off and NOT replaced, in slot
    order (each goes back to the bag: onto the x99 stack for a Leather Shirt)."""
    worn, after = K1_WORN[int(slot)], ability_optimize(slot)
    return [w for s, w in enumerate(worn) if s != 0 and w != NO and after[s] == NO]


def _equip_steps(down: int, labels) -> tuple:
    """The bar's Equip, ``down`` rows to the slot, its Confirm, the Inventory list opened on ``labels`` (else sought), its Confirm (E1)."""
    return ((("bar", ("Equip",)),) + tuple(("key", "down") for _ in range(down)) + (("key", "confirm"),
            ("expect", "Equip.Inventory", tuple(labels)), ("key", "confirm")))


def _off_steps(down: int) -> tuple:
    """The bar's Off, ``down`` rows to the slot, its Confirm (E2)."""
    return (("bar", ("Off", "Remove")),) + tuple(("key", "down") for _ in range(down)) + (("key", "confirm"),)


#: THE PLANS (coop_guest_menu.SITE_PLANS' vocabulary): press -> its tries (screen, bench slot, steps). Slots on EquipUI: 0 weapon, 1 head,
#: 2 wrist, 3 body, 4 accessory
PLANS = {
    "E1": [("Equip", M_SLOT, _equip_steps(4, ("Desert Boots",)))],
    "OFF": [("Equip", M_SLOT, _off_steps(1))],
    "SWAP": [("Equip", M_SLOT, _equip_steps(1, SWAP_HATS))],
    "OPT": [("Equip", M_SLOT, (("bar", ("Optimize",)),))],
    # [ff9mapkit netsync s180] under `shift on` the middle button READS 'Ability' (EquipUI.cs:24-25 latch, :51 the relabel): sought first
    "ABIL": [("Equip", ABIL_SLOT, (("bar", ("Ability", "Optimize")),))],
    "OFF_EMPTY": [("Equip", M_SLOT, _off_steps(2))],
    "OFF_WEAPON": [("Equip", M_SLOT, _off_steps(0))],
    "SAMEROW": [("Equip", M_SLOT, _equip_steps(3, ("Leather Shirt",)))],
    "WAIT_C": [("Equip", C_SLOT, _off_steps(1))],
    # [ff9mapkit netsync s180] a screen written "@<ui>" is IN PLACE: no root, no goto (drive_plan). The shoulder keys switch the shown
    # member on Equip.SubMenu / Equip.Equipment keeping the group, the Off menu and the slot (EquipUI.cs:458-509, SwitchCharacter :973 never
    # moves currentEquipPart); the label check after the tween proves the switch landed (an empty slot reads ':', so the rows checked are
    # FULL ones that differ per member: Garnet's Silk Shirt, Steiner's Bronze Armor). From C's hat (slot 1): L1 -> Garnet (MOON_SLOT,
    # FF9Play_GetPrev), down x2 -> her body
    "WAIT_D": [("@Equip", MOON_SLOT, (("key", "l1"), ("settle", BUMP_FRAMES), ("key", "down"), ("key", "down"), ("label", ("Silk Shirt",)),
                                      ("key", "confirm")))],
    "WAIT_CB": [("@Equip", C_SLOT, (("key", "r1"), ("settle", BUMP_FRAMES), ("label", ("Bronze Armor",)), ("key", "confirm")))],
    # from the support list: Cancel -> Ability.SubMenu, Special there is stock's fast switch to Equip, same member (AbilityUI.cs:625-637);
    # the Optimize's HEAD runs the wait rule before stock's body (EqPressHead, EquipUI.cs:348), so an E3 waits like an E2
    "WAIT_C2": [("@Ability", C_SLOT, (("key", "cancel"), ("group", "Ability.SubMenu"), ("key", "special"), ("group", "Equip.SubMenu"),
                                      ("bar", ("Optimize",))))],
    "MOON_OFF": [("Equip", MOON_SLOT, _off_steps(4))],
    "MOON_ON": [("Equip", MOON_SLOT, _equip_steps(4, ("Moonstone",)))],
    "STALEROW": [("Equip", M_SLOT, _equip_steps(4, ("Desert Boots",)))],
}

#: THE CASES (GM2-INV-x): name -> (the code it answers, the `check off` word that skips its gate or None, how it is crafted). "knob" cases
#: read COOP_EQ_CASE_<NAME>=C@slot:id (an id of this install; the runners default them from K1.md)
CASES = {
    "UNKNOWN": (BW.SA_UNKNOWN, None, "unknown"),
    "PARTY": (BW.SA_NOT_IN_PARTY, None, "party"),
    "MALFORMED": (BW.SA_MALFORMED, None, "malformed"),
    "STALE": (BW.SA_STALE, None, "stale"),
    "ALREADY": (BW.SA_ALREADY, None, "already"),
    "WEAPON": (BW.SA_NOT_ALLOWED, "weapon", "weapon"),
    "SLOTTYPE": (BW.EQ_NOT_EQUIPPABLE, "wearable", "knob"),
    "UNWEARABLE": (BW.EQ_NOT_EQUIPPABLE, "wearable", "knob"),
    "POTION": (BW.EQ_NOT_EQUIPPABLE, "wearable", "knob"),
    "GONE": (BW.EQ_GONE, "owned", "knob"),
    "BAGFULL": (BW.EQ_BAG_FULL, "room", "knob"),
}
CASE_ENV = "COOP_EQ_CASE_{}"
TRIP_ENV = "COOP_EQ_TRIP"
#: the K1 defaults (studies/field-coop/s180/K1.md) the runners put on the command line -- the judges never read them
K1_KNOBS = {"SLOTTYPE": "1@2:114", "UNWEARABLE": "3@0:70", "POTION": "1@4:236", "GONE": "2@2:88", "BAGFULL": "1@3:255"}
K1_TRIP = "2@2:88"

#: the proof rows each family row stands on (the s180 source's Rows; the fallback when no s180 source is reachable)
PROOF_ROWS = {"GM2-CODEC": ("codec.eq_roundtrip", "codec.eq_refusals", "codec.eq_ring_cap", "codec.s179_reader_keeps_kind2_raw",
                            "codec.result_16_18_s179_reader")}
PROOF_FAMILY = {"GM2-CODEC": ("codec.eq", "codec.s179_reader_keeps", "codec.result_16")}

LEG_ROWS = {
    "proof": ("GM2-PROOF", "GM2-CODEC"),
    "headolder": ("GM2-HEAD-OLDER",),
    "loop": ("GM2-LOOP-E1", "GM2-ONCE", "GM2-LOOP-OFF", "GM2-HOLE", "GM2-RESEAT-BAG"),
    "swap": ("GM2-LOOP-SWAP",),
    "opt": ("GM2-OPT", "GM2-OPT-NOOP"),
    "ability": ("GM2-OPT-ABILITY",),
    "paths": ("GM2-PATHS",),
    "off": ("GM2-OFF-EMPTY", "GM2-OFF-WEAPON"),
    "samerow": ("GM2-SAMEROW-99",),
    "hold": ("GM2-HOLD", "GM2-LATE"),
    "linkdown": ("GM2-LINKDOWN",),
    "wait": ("GM2-WAIT",),
    "lever": ("GM2-LEVER",),
    "inv": tuple(f"GM2-INV-{c}" for c in CASES),
    "trip": ("GM2-TRIP", "GM2-ROLLBACK-BAG"),
    "moon": ("GM2-MOON",),
    "staterow": ("GM2-STALEROW",),
    "wide": ("GM2-WIDE",),
    "capa": ("GM2-ROLLBACK-CAPA",),
    "viewonly": ("GM2-VIEWONLY-EQ",),
    "oldhost": ("GM2-OLDHOST",),
    "invh": tuple(f"GM2-INV-{c}-H" for c in CASES),
    "busy": ("GM2-BUSY-SCENE", "GM2-BUSY-SHOP"),
    "k2": ("K2-INI", "K2-LOCK1", "K2-INSTRUMENT"),
    "k3": ("K3-SWIRL", "K3-MENU", "K3-INSTRUMENT"),
}
SETUP_S = {
    "S180-INI": "the install's Memoria.ini, READ-ONLY: [Netsync] Enabled 0 or absent and FollowHost 1 (solo_ini.py, written BEFORE launch)",
    "S180-S0": "newgame, COOPPARTY, GMBAG, GMEQUIP, the bench field, encounters off, `netsync selftest 1` forced",
    "S180-P0": "`netsync.guestmenu` netsync's LAST key at BW.GUEST_MENU_SENTINELS_S180's keys in order (`eq` last, every nested block too), "
               "the seventeen levers at their defaults, caps.own the stage's word",
}
SETUP_H = {
    "S180-H0": "--instance, a free bench port, the peer FIRST, the instance ini [Netsync] Role=host on it, the same-field re-warp: the peer's "
               "'HOST game connected' on the bench code",
    "S180-P0": SETUP_S["S180-P0"],
}
SETUP_K = {"S180-K0": "newgame, COOPPARTY, GMBAG, GMEQUIP, the bench field (no selftest role: stock behaviour)"}
P1_TEXT = "`netsync bench 1` accepted, the seventeen guestmenu levers at their defaults"
ROWS = {
    "GM2-PROOF": "the proof block's last three lines in order -- world walk (534 / 198), seat bracket (19 / 7), guest menu (the s180 "
                 "source's, 613 / 395) -- none FAIL",
    "GM2-CODEC": "the proof OK and its kind-2 codec rows (round trip, refusals, the ring cap, the s179 reader keeping kind 2 raw, codes "
                 "16-18) in the s180 source",
    "GM2-HEAD-OLDER": "under `frame policy 02` (an s179 section 12) an E1 is refused OLDER at HEAD: eq.local_refusals +1, sent +0, the OLDER "
                      "words",
    "GM2-LOOP-E1": "M's accessory <- the boots: one entry (eq.sent +1, pending 1, captures +1, refused +0, one 'sent ... at E1' line); the "
                   "duplicate: 1 evaluated, 1 write pass, host.eq intents_rx / applied / apply_count +1, last_kind 2, conserve ok, the "
                   "host line; answered applied (kind 2), pending 0, sa.reseats +1; impactful +0 across the intent; fp equal at the close",
    "GM2-ONCE": "a second `intent duplicate`: 0 evaluated, 0 write passes, host.eq apply_count / intents_rx +0, ONE decision line per seq",
    "GM2-LOOP-OFF": "M's hat Off: applied; the record names the hat bag +1, worn -1; conserve ok",
    "GM2-HOLE": "that Off's hat had no live row (bag_before 0) while the boots left a count-0 hole: applied, never engine (TWE4 over live "
                "rows)",
    "GM2-RESEAT-BAG": "after the E1 answer the seated bag equals the host's order-free (S: one re-seat line with the reconcile's bag "
                      "clause; bag_reseats +0 or +1: only a changed bag counts); fp equal at the close",
    "GM2-LOOP-SWAP": "M's hat swapped from the list: applied; the old hat bag +1 / worn -1, the new hat bag -1 / worn +1; conserve ok",
    "GM2-OPT": "M's Optimize: ONE entry changing at least two slots, applied, conserve ok, the host's 'optimized' line",
    "GM2-OPT-NOOP": "a second Optimize that changes nothing: sent +0, no refusal, no snap-back",
    "GM2-OPT-ABILITY": "`shift on`, A's (Steiner's) Optimize: one entry with flags 3, applied, the host's 'for learning abilities' line",
    "GM2-PATHS": "E1, E2, E3-ability and E3-strongest each forward exactly one entry (one 'sent' line at E1, one at E2, two at E3), each "
                 "answered applied",
    "GM2-OFF-EMPTY": "M's empty wrist Off: the HEAD arms, stock buzzes, the TAIL reads equal -- captures +1, refused +0, sent +0",
    "GM2-OFF-WEAPON": "M's weapon Off (the S half): stock's own refusal -- captures +0, refused +0, sent +0",
    "GM2-SAMEROW-99": "M's worn shirt from its own x99 stack: sent +0, eq.snapbacks +1, no refusal",
    "GM2-HOLD": "an E1, `intent drop`, `intent duplicate`: eq.pending 1 and reseats +0 while held; past HoldMs pending 0 with the didn't-reach "
                "line",
    "GM2-LATE": "after the drop, a second `intent duplicate` inside AnsLiveMs: sa.reseats +1 with the reached-after-all line",
    "GM2-LINKDOWN": "under `netsync stale 1` an E1 is refused locally (eq.local_refusals +1), sent +0, the link words",
    "GM2-WAIT": "C's equip pending: D's equip waits; answered; C's equip pending: C's A1 waits; answered; C's A1 pending: C's equip waits; "
                "answered -- the wait words, sent +0 on each wait",
    "GM2-LEVER": "`apply off eq`: E1 LEVER, A1 applied; `apply off sa`: E1 applied, A1 LEVER; bare `apply off`: both LEVER",
    "GM2-TRIP": "`check off owned` + a crafted not-owned equip: answered engine with one write pass, applied +0; a probe at the host's slots "
                "answers already",
    "GM2-ROLLBACK-BAG": "after the trip the bench bag equals the bag before it, in order and order-free",
    "GM2-MOON": "the Moonstone Off then back on: each applied (TWE5 never tripped); fp.outside_equal at the close",
    "GM2-STALEROW": "an E1 on a row the seated bag no longer holds: refused stale_row locally, sent +0, the list's words, no duplicate",
    "GM2-WIDE": "a host slot above 65535 with a guest `before` of its low 16 bits: answered stale, the bag untouched",
    "GM2-ROLLBACK-CAPA": "a forced ENGINE on a PLAYER whose cur.capa differs from its basis: the rollback restores cur / max capa",
    "GM2-VIEWONLY-EQ": "a member whose seated slots differ from section 1: eq.view_only names it, its press refused view_only, sent +0",
    "GM2-OLDHOST": "a crafted kind 2 through the wire: routed on s180 (not older; host.eq.intents_rx +1, last_kind 2); OLD answers older",
    "GM2-BUSY-SCENE": "the host in a talk (the Merchant's window): a crafted equip answered busy, applied +0",
    "GM2-BUSY-SHOP": "the host in the shop list: answered busy; after the shop closes the same entry answered applied",
    "K2-INI": "[Battle] LockEquippedAbilities = 1 (written before launch), READ-ONLY",
    "K2-LOCK1": "the route's save under lock 1: for each of the four, its learn list's passives that are on == the set its gear teaches",
    "K2-INSTRUMENT": "the K2 judge over a perturbed taught set (one taught SA removed) reads red",
    "K3-SWIRL": "from the `battle` send to gMode 2, some sample reads the predicate BUSY (no control on FieldHUD at gMode 1)",
    "K3-MENU": "the own menu open (control off): no sample reads the predicate BUSY",
    "K3-INSTRUMENT": "the mutant predicate (no control in any state) reads the menu samples BUSY",
}
for _c, (_code, _word, _kind) in CASES.items():
    ROWS[f"GM2-INV-{_c}"] = (f"crafted {_c.lower()} case on the bench host: answered {BW.sa_result_name_s180(_code)} (the ack and "
                             "host.eq.last_why), applied +0, apply_count +0")
    ROWS[f"GM2-INV-{_c}-H"] = (f"the peer's {_c.lower()} case through the wire: answered {BW.sa_result_name_s180(_code)}, the host's applied "
                               "+0, apply_count +0")
FINAL_S = {"S180-R": "`reset` releases the role and every guestmenu lever (the release line once when one was held); the seventeen levers at "
                     "their defaults, the bench frame dropped"}
FINAL_H = {"S180-HR": "the peers stopped, the instance ini put back, the host's levers released (`guestmenu clear`): the seventeen at their "
                      "defaults"}
CAL_TEXT = ("THE CAL RULE: exactly the predicted reds (OLD on s179: the setup's and every S leg row, every H row measured `older`; a lever "
            "on s180: LEVER_PREDICTED; NEW: none), each predicted row MEASURING its shape")

#: [calibration] the levers per leg (COOP_EQ_LEVER; unset = the leg's first), their ops (None = a leg-internal skip), what each predicts red
CHECK_WORDS = ("owned", "wearable", "weapon", "room")
CHECK_LEVERS = tuple(f"check:{w}" for w in CHECK_WORDS)
LEG_LEVERS = {leg: () for leg in LEGS}
LEG_LEVERS.update({"loop": ("applyoffeq",), "hold": ("nodrop",), "linkdown": ("nostale",), "inv": CHECK_LEVERS, "trip": ("nocheck",),
                   "invh": CHECK_LEVERS, "oldhost": ("applyoffeq",)})
LEVER_OPS = {"applyoffeq": ("apply", "off", "eq"), "nodrop": None, "nostale": None, "nocheck": None,
             **{lv: ("check", "off", lv.split(":")[1]) for lv in CHECK_LEVERS}}
LEVER_READ = {"applyoffeq": ("apply_mask", BW.GM_APPLY_MASK_SA_SET), **{lv: ("check", lv.split(":")[1]) for lv in CHECK_LEVERS}}
_BY_CHECK = {w: tuple(c for c, (_code, word, _k) in CASES.items() if word == w) for w in CHECK_WORDS}
LEVER_PREDICTED = {
    ("loop", "applyoffeq"): LEG_ROWS["loop"],
    ("hold", "nodrop"): ("GM2-HOLD", "GM2-LATE"), ("linkdown", "nostale"): ("GM2-LINKDOWN",), ("trip", "nocheck"): ("GM2-TRIP", "GM2-ROLLBACK-BAG"),
    ("oldhost", "applyoffeq"): ("GM2-OLDHOST",),
    **{("inv", f"check:{w}"): tuple(f"GM2-INV-{c}" for c in cs) for w, cs in _BY_CHECK.items()},
    **{("invh", f"check:{w}"): tuple(f"GM2-INV-{c}-H" for c in cs) for w, cs in _BY_CHECK.items()},
}
OLD_SETUP_RED_S = ("S180-P0", "S180-P1")
OLD_SETUP_RED_H = ("S180-P0",)
MEASURE = {
    "old": "the probe's `guestmenu` with `host` but no `eq` (s179): no s180 op sent; on H the peer's kind 2 answered `older`",
    "applyoffeq": "the E1 refused LEVER at HEAD (eq.local_refusals +1, eq.sent +0) -- on H the peer's answer `lever`",
    "check": "the case answered something other than its own code (its gate skipped)",
    "nodrop": "the first answer resolved the entry (applied), no hold drop",
    "nostale": "the E1 forwarded (eq.sent +1)",
    "nocheck": "the not-owned equip answered gone, nothing written (apply_count +0): no trip, so no rollback to judge either",
}
#: the stand-in's GUEST_MENU_EQ_FAULTS -> exactly the rows each turns red, by leg: MEASURED on the stand-in, one leg per launch (the
#: tests pin it). A fault mapped to {} reddens no S / stand-in row: its row is a D / H / proof row or a PAIR -- slot_index_decoder ->
#: GM2-SLOT (D); shop_passes -> GM2-BUSY-SHOP (H); object_swap_rollback / moon_not_restored -> the reference identity and the Moonstone
#: rollback (the proof's eq.* rows and the twins' gm2_moon); replace_list -> the list identity (the twins'); fresh_decides_eq ->
#: GM2-ONCE's restart half (the twins'; C3 / D8 on the two-PC sheet); bare_change / tripwire_off -> GM2-TRIP only as a PAIR, below
FAULT_REDS = {
    "eq_to_sa": {"ability": ("GM2-OPT-ABILITY",), "capa": ("GM2-ROLLBACK-CAPA",), "hold": ("GM2-LATE",),
        "inv": ("GM2-INV-ALREADY", "GM2-INV-BAGFULL", "GM2-INV-GONE", "GM2-INV-POTION", "GM2-INV-SLOTTYPE", "GM2-INV-STALE",
        "GM2-INV-UNWEARABLE", "GM2-INV-WEAPON",), "lever": ("GM2-LEVER",),
        "loop": ("GM2-HOLE", "GM2-LOOP-E1", "GM2-LOOP-OFF", "GM2-ONCE", "GM2-RESEAT-BAG",), "moon": ("GM2-MOON",),
        "opt": ("GM2-OPT", "GM2-OPT-NOOP",), "paths": ("GM2-PATHS",), "swap": ("GM2-LOOP-SWAP",),
        "trip": ("GM2-ROLLBACK-BAG", "GM2-TRIP",), "wait": ("GM2-WAIT",), "wide": ("GM2-WIDE",)},
    "cas_deleted": {"inv": ("GM2-INV-ALREADY", "GM2-INV-STALE",), "trip": ("GM2-TRIP",), "wide": ("GM2-WIDE",)},
    "u16_cas": {"wide": ("GM2-WIDE",)},
    "weapon_deleted": {"inv": ("GM2-INV-WEAPON",)},
    "wearable_deleted": {"inv": ("GM2-INV-POTION", "GM2-INV-SLOTTYPE", "GM2-INV-UNWEARABLE",)},
    "owned_deleted": {"inv": ("GM2-INV-GONE",)},
    "room_deleted": {"inv": ("GM2-INV-BAGFULL",)},
    "shop_passes": {},
    "slot_index_decoder": {},
    "impactful_on_apply": {"loop": ("GM2-LOOP-E1",)},
    "tripwire_off": {},
    "bare_change": {},
    "object_swap_rollback": {},
    "moon_not_restored": {},
    "capa_not_restored": {"capa": ("GM2-ROLLBACK-CAPA",)},
    "twe4_every_row": {"loop": ("GM2-HOLE", "GM2-LOOP-OFF",), "paths": ("GM2-PATHS",)},
    "slot_before_moves": {"ability": ("GM2-OPT-ABILITY",), "loop": ("GM2-HOLE", "GM2-LOOP-OFF",), "moon": ("GM2-MOON",),
        "opt": ("GM2-OPT", "GM2-OPT-NOOP",), "paths": ("GM2-PATHS",), "swap": ("GM2-LOOP-SWAP",), "wait": ("GM2-WAIT",)},
    "off_no_bag_add": {"ability": ("GM2-OPT-ABILITY",), "loop": ("GM2-HOLE", "GM2-LOOP-OFF",), "moon": ("GM2-MOON",),
        "opt": ("GM2-OPT", "GM2-OPT-NOOP",), "paths": ("GM2-PATHS",), "swap": ("GM2-LOOP-SWAP",), "wait": ("GM2-WAIT",)},
    "fresh_decides_eq": {},
    "once_ledger_off": {"loop": ("GM2-ONCE",)},
    "mask_ignored": {"lever": ("GM2-LEVER",)},
    "head_mask_only": {"headolder": ("GM2-HEAD-OLDER",)},
    "send_while_down": {"linkdown": ("GM2-LINKDOWN",)},
    "cross_kind_chain": {"wait": ("GM2-WAIT",)},
    "no_row_check": {"staterow": ("GM2-STALEROW",)},
    "batch_partial": {"ability": ("GM2-OPT-ABILITY",), "opt": ("GM2-OPT", "GM2-OPT-NOOP",)},
    "equal_tail_enqueues": {"opt": ("GM2-OPT-NOOP",), "samerow": ("GM2-SAMEROW-99",)},
    "capture_one_optimizer": {"ability": ("GM2-OPT-ABILITY",), "paths": ("GM2-PATHS",)},
    "off_empty_forwards": {"off": ("GM2-OFF-EMPTY",)},                   # the weapon Off never reaches the HEAD (review bench-3)
    "tail_ignores_bag": {"samerow": ("GM2-SAMEROW-99",)},
    "replace_list": {},
    "no_eq_member_check": {"viewonly": ("GM2-VIEWONLY-EQ",)},
    "no_hold_expiry": {"hold": ("GM2-HOLD", "GM2-LATE",)},
}
#: GM2-TRIP's falsifier is a PAIR (S180-DESIGN 10.2): each alone keeps every row green; together they redden the trip and the capa rollback
PAIRED_FAULTS = {("bare_change", "tripwire_off"): {"capa": ("GM2-ROLLBACK-CAPA",), "trip": ("GM2-ROLLBACK-BAG", "GM2-TRIP",)}}


def _legs(raw) -> tuple | None:
    names = [p.strip() for p in str(raw or "").lower().split(",") if p.strip()]
    picked = tuple(x for x in LEGS if x in names)
    return picked or None


_RAW_LEG = os.environ.get("COOP_EQ_LEG", "loop")
SOLO_LEGS = _legs(_RAW_LEG)
LEVER_RAW = (os.environ.get("COOP_EQ_LEVER") or "").strip().lower() or None


def lever_of(leg: str, raw):
    levers = LEG_LEVERS.get(leg, ())
    if raw is None:
        return levers[0] if levers else None
    return raw if raw in levers else None


def route_of(legs) -> str | None:
    """'S' (LEGS_S and the stand-in legs), 'H', 'K' -- one route per launch; None when ``legs`` mixes routes."""
    kinds = {("H" if x in LEGS_H else "K" if x in LEGS_K else "S") for x in legs or ()}
    return kinds.pop() if len(kinds) == 1 else None


def leg_rows(legs) -> tuple:
    return tuple(r for leg in LEGS if leg in legs for r in LEG_ROWS[leg])


def catalog(legs, lever=None, *, calibrate: bool = False) -> dict:
    route = route_of(legs) or "S"
    c = dict(SETUP_H if route == "H" else SETUP_K if route == "K" else SETUP_S)
    if route == "S":
        c["S180-P1"] = P1_TEXT + (f" -- and the CALIBRATION lever `{lever}` pulled and read back (held through the run)"
                                  if calibrate and lever else "")
    c.update({r: ROWS[r] for r in leg_rows(legs)})
    if route == "S":
        c.update(FINAL_S)
    elif route == "H":
        c.update(FINAL_H)
    c["S180-CAL"] = CAL_TEXT
    return c


def old_predicted(legs) -> tuple:
    """OLD (PURE): s179 -- the setup's and every leg row (the H rows MEASURE `older`); the K rows read stock alike on every stage."""
    route = route_of(legs)
    if route == "K":
        return ()
    return (OLD_SETUP_RED_H if route == "H" else OLD_SETUP_RED_S) + leg_rows(legs)


def lever_predicted(leg: str, lever) -> tuple:
    return tuple(LEVER_PREDICTED.get((leg, lever), ())) if lever else ()


ROLLBACK_BAG_UNREAD = "the bench host's bag is unpublished (host_fp is the real host's stamp only; proof gm2 carries GM2-ROLLBACK-BAG)"


def config_skip(legs, env=None) -> dict:
    """NOT RUN (CONFIGURATION) (PURE): {row: the unset knob} for ``legs``' rows whose operator knob is UNSET -- a knob case's
    COOP_EQ_CASE_<NAME> (inv / invh), COOP_EQ_TRIP (trip). A malformed knob is NOT unset."""
    env = os.environ if env is None else env

    def unset(k):
        return not str(env.get(k) or "").strip()
    out = {}
    for name, (_code, _word, kind) in CASES.items():
        k = CASE_ENV.format(name)
        if kind == "knob" and unset(k):
            if "inv" in legs:
                out[f"GM2-INV-{name}"] = k
            if "invh" in legs:
                out[f"GM2-INV-{name}-H"] = k
    if "trip" in legs and unset(TRIP_ENV):
        out["GM2-TRIP"] = TRIP_ENV
    return out


def judge_cal_eq(failed, predicted, measured: dict, needs, skip: dict, pulled=None) -> tuple:
    """S180-CAL (PURE): coop_guest_menu_sa.judge_cal_sa's rule (NOT RUN (CONFIGURATION) out of both sides, named)."""
    return SA.judge_cal_sa(failed, predicted, measured, needs, skip, pulled)


def stage_s180(st) -> bool:
    """THE STAGE (PURE): `'eq' in netsync.guestmenu` -- every s180 op is gated on it."""
    return GM.stage_of(st) >= 180


# ------------------------------------------------------------------------------------------------ the pure readers
_n, _d, snap = GM._n, GM._d, GM.snap


def _eq(s: dict) -> dict:
    return _n(s, "eq", default={}) or {}


def _sa(s: dict) -> dict:
    return _n(s, "sa", default={}) or {}


def _host(s: dict) -> dict:
    return _n(s, "host", default={}) or {}


def _heq(s: dict) -> dict:
    return _host(s).get("eq") or {}


def _last(s: dict) -> dict:
    return _eq(s).get("last_answer") or {}


def _line(s: dict):
    return (_n(s, "line", default={}) or {}).get("text")


def _conserve(s: dict) -> dict:
    return _host(s).get("conserve") or {}


def _bag_word(s: dict, which: str):
    """``which`` 'seat' / 'host': seat_fp / host_fp `bag_unordered`; 'before' / 'after': fp.bag_unordered's halves."""
    if which in ("seat", "host"):
        return (_n(s, f"{which}_fp", default={}) or {}).get("bag_unordered")
    return ((_n(s, "fp", default={}) or {}).get("bag_unordered") or {}).get(which)


def _host_comps(s: dict):
    return (_n(s, "host_fp", default={}) or {}).get("components")


intent_acks = SA.intent_acks


def eq_sent_lines(lines, site: str) -> list:
    return GM.eq_sent_lines(lines, site)


_RX_SENT_DIFF = re.compile(re.escape(GM.LOG_EQ) + r".* sent to the host \((.*?)(?:, flags (\d+))?\) seq (\d+) at (E\d) -- ")


def sent_records(lines) -> list:
    """Each equipment 'sent to the host' line: {diff, slots (the changed slot count), flags, seq, site}."""
    out = []
    for ln in lines:
        m = _RX_SENT_DIFF.search(ln)
        if m:
            out.append({"diff": m.group(1), "slots": len(re.findall(r"slot \d+: ", m.group(1))), "flags": int(m.group(2) or 0),
                        "seq": int(m.group(3)), "site": m.group(4)})
    return out


def decision_lines(lines, seq: int) -> list:
    """The host's kind-2 decision lines for ``seq`` (HostEqDecide: applied / already matches / refused) -- ONE per seq is GM2-ONCE's law."""
    n = str(int(seq))
    rx = re.compile(r"guest menu: (?:applied equipment for .* seq " + n + r"$|equipment for .* (?:already matches \(seq " + n
                    + r"\)|refused \(\w+\) seq " + n + r"$))")
    return [ln for ln in lines if rx.search(ln.rstrip()) or rx.search(ln.split(" -- ")[0].rstrip())]


_RX_CASE = re.compile(r"(\d+)@(\d):(\d+)")


def parse_case(text):
    """`C@slot:id` -> (char, slot, id) (char 0..CHAR_MAX, slot 0..4, id 0..65535; 255 = Off), else None."""
    m = _RX_CASE.fullmatch(str(text or "").strip())
    if not m:
        return None
    c, s, i = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return (c, s, i) if c <= CHAR_MAX and s < BW.GM_EQ_SLOTS and i <= 0xFFFF else None


def party_chars(st) -> list:
    p = cb.path(st, "netsync.dress.party")
    return [int(x) for x in p] if isinstance(p, list) else []


def out_of_party_char(chars):
    mine = {int(c) for c in chars if c is not None and int(c) >= 0}
    free = [c for c in range(CHAR_MAX + 1) if c not in mine]
    return free[-1] if len(free) >= 2 else None


def case_entry(name: str, chars, equip: dict, env=None, *, pool=None, ewhy: str = ""):
    """A case's crafted (char, flags, before, after) off ``equip`` ({char: five ids}, my own save's), else (None, why). ``pool`` the chars
    an entry may name (S: bench slots 1-3; H: the host's party)."""
    env = os.environ if env is None else env
    _code, _word, kind = CASES[name]
    pool = [int(c) for c in (pool if pool is not None else list(chars)[1:4]) if c is not None and int(c) >= 0]
    if kind == "party":
        c = out_of_party_char(chars)
        if c is None:
            return None, f"no CharacterId outside my party {list(chars)}"
        return (c, 0, [NO] * 5, [NO] * 5), None
    if kind == "knob":
        k = parse_case(env.get(CASE_ENV.format(name), ""))
        if k is None:
            return None, f"no case ids: {CASE_ENV.format(name)}=C@slot:id unset or malformed (this install's ids are the operator's)"
        c, slot, item = k
    else:
        c, slot, item = (pool[0] if pool else None), 0, NO
    if c is None or c not in pool:
        return None, f"the member {c} is not in the seats {pool}"
    cur = [int(v) for v in (equip or {}).get(c) or []]
    if len(cur) != BW.GM_EQ_SLOTS:
        return None, f"no equipment read for character {c} (own_equip: {sorted((equip or {}))}{(' ' + ewhy) if ewhy else ''})"
    before, after = list(cur), list(cur)
    flags = 0
    if kind == "knob":
        after[slot] = item
    elif kind == "unknown":
        after[4] = UNKNOWN_ITEM
    elif kind == "malformed":
        flags = BW.GM_EQ_FLAG_ABILITY                           # b1 without b0: EqFlagsRule refuses the body
        after[4] = cur[1] if cur[1] != NO else cur[0]
    elif kind == "stale":
        other = next((v for v in cur if v != NO and v != cur[0]), None)
        if other is None:
            return None, f"character {c} wears nothing but its weapon {cur}: no known id to make a stale `before`"
        before[0] = other
        after = list(before)
    elif kind == "weapon":
        if cur[0] == NO:
            return None, f"character {c} wears no weapon {cur}"
        after[0] = NO
    return (c, flags, before, after), None


def craft_hex(epoch: int, seq: int, char: int, flags: int, before, after) -> str:
    """One kind-2 EQ_SET entry in a type-8 ring (the s180 writer; a MALFORMED case's flags written through the `no_flags` mutant)."""
    e = {"seq": int(seq) & 0xFFFF, "kind": BW.GM_KIND_EQ_SET, "char": int(char), "flags": int(flags), "before": list(before),
         "after": list(after)}
    data = BW.gm_write_ring_s180(int(epoch) & 0xFFFF, [e], mut=() if BW.eq_flags_rule(flags) else ("no_flags",))
    return data.hex() if data is not None else ""


# ------------------------------------------------------------------------------------------------ the pure judges
def judge_probe(st) -> tuple:
    """S180-P0 (PURE): coop_guest_menu.judge_probe at s180 -- OLD (no `eq` block) is red, named."""
    if not stage_s180(st):
        gm = GM._gm(st)
        return False, (f"absent: `netsync.guestmenu` {'has no `eq` block (s179)' if 'host' in gm else 'has no `host` block' if gm else 'absent'}"
                       " -- the s180 ops unknown: nothing sent")
    return GM.judge_probe(st, 180)


def judge_proof_codec(lines, want_gm, source_rows) -> tuple:
    """GM2-CODEC (PURE): the guest menu line OK at ``want_gm`` and every PROOF_ROWS row in ``source_rows`` (None = the fallback list)."""
    ok_line = BW.guest_menu_proof_line(*want_gm)
    have = any(ok_line in ln for ln in lines)
    fails = [ln for ln in lines if BW.PROOF_GUEST_MENU + "FAIL" in ln]
    named = [ln for ln in fails if any(f"row {p}" in ln for p in PROOF_FAMILY["GM2-CODEC"])]
    rows = PROOF_ROWS["GM2-CODEC"]
    missing = [r for r in rows if source_rows is not None and r not in source_rows]
    ok = have and not fails and not missing
    return ok, (f"the guest menu line OK at {tuple(want_gm)} {have}; FAIL lines {len(fails)}"
                + (f" (naming the family: {named[0][:200]!r})" if named else "")
                + f"; its rows {list(rows)} " + ("in the s180 source" if source_rows is not None else "(the fallback list: no s180 source)")
                + (f" -- MISSING {missing}" if missing else ""))


def judge_forward(rec: dict, site: str, lines) -> tuple:
    """(PURE) The press FORWARDED one kind-2 entry: eq.sent +1, eq.pending 1, captures +1, refused +0, one 'sent ... at <site>' line."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    a, b = rec.get("before") or {}, rec.get("after") or {}
    n = len(eq_sent_lines(lines, site))
    ok = (_d(a, b, "eq", "sent") == 1 and int(_eq(b).get("pending", 0)) == 1 and _d(a, b, "captures") == 1
          and _d(a, b, "refused", "count") == 0 and n == 1)
    return ok, (f"eq.sent +{_d(a, b, 'eq', 'sent')} pending {_eq(b).get('pending')} captures +{_d(a, b, 'captures')} refused "
                f"+{_d(a, b, 'refused', 'count')}; 'sent ... at {site}' lines {n}")


def judge_answered(before: dict, after: dict, seq: int, word: str = "applied") -> tuple:
    """(PURE) The kind-2 answer {seq, kind 2, word}, nothing pending, C re-seated (applied: sa.reseats +1). [ff9mapkit netsync s180] The
    re-seat witness is `guestmenu.sa.reseats` (every successful re-seat, GM:6980), NOT `eq.reseats`: that one counts only a re-seat that
    CHANGED a member's slots (EqReseatRedrawStep's `(CEquipChanged ? 1 : 0) + Coherent.Count`, GM:7392), and on an applied answer the
    guest's stock body already wears the host's set, so it is +0 by design (S180-DESIGN "As built", kit deviations)."""
    la = _last(after)
    ok = la == {"seq": int(seq), "kind": BW.GM_KIND_EQ_SET, "result": word} and int(_eq(after).get("pending", -1)) == 0
    if word == "applied":
        ok = ok and _d(before, after, "sa", "reseats") >= 1
    return ok, (f"answered {la} (want seq {seq} kind 2 {word}), pending {_eq(after).get('pending')}, sa.reseats +{_d(before, after, 'sa', 'reseats')}"
                f" (eq.reseats +{_d(before, after, 'eq', 'reseats')}: changed slots only)")


def conserve_rows(s: dict) -> dict:
    """host.conserve's per-id rows: {id: (bag_before, worn_before, bag_after, worn_after)} (the 'ok' key dropped)."""
    out = {}
    for k, v in _conserve(s).items():
        if k != "ok" and isinstance(v, list) and len(v) == 4 and str(k).lstrip("-").isdigit():
            out[int(k)] = tuple(int(x) for x in v)
    return out


def judge_loop_e1(rec: dict, pressed: dict, answered: dict, ack, lines, closed: dict, seq: int) -> tuple:
    """GM2-LOOP-E1 (PURE)."""
    fwd, fwhy = judge_forward(rec, "E1", lines)
    if not rec.get("reached"):
        return False, fwhy
    hl = _host(answered).get("line")
    host_ok = (_d(pressed, answered, "host", "eq", "intents_rx") == 1 and _d(pressed, answered, "host", "eq", "applied") == 1
               and _d(pressed, answered, "host", "eq", "apply_count") == 1 and _host(answered).get("last_kind") == BW.GM_KIND_EQ_SET
               and bool(_conserve(answered).get("ok")) and isinstance(hl, str) and hl.startswith(BW.GM_LINE_PREFIX + "Your partner put "))
    ack_ok = bool(ack) and ack["dup"] and ack["evaluated"] == 1 and ack["writes"] == 1 and ack["last"] == "applied"
    aok, awhy = judge_answered(pressed, answered, seq)
    impact = _d(pressed, answered, "impactful")
    fp_ok = bool((_n(closed, "fp", default={}) or {}).get("equal"))
    ok = fwd and host_ok and ack_ok and aok and impact == 0 and fp_ok
    return ok, (f"the press: {fwhy}; the duplicate's ack {ack}; host.eq intents_rx +{_d(pressed, answered, 'host', 'eq', 'intents_rx')} applied "
                f"+{_d(pressed, answered, 'host', 'eq', 'applied')} apply_count +{_d(pressed, answered, 'host', 'eq', 'apply_count')}, last_kind "
                f"{_host(answered).get('last_kind')}, conserve {_conserve(answered)}, line {hl!r}; {awhy}; impactful +{impact} across the "
                f"intent (want 0); at the close fp equal {fp_ok}")


def judge_once(answered: dict, again: dict, ack, lines, seq: int) -> tuple:
    """GM2-ONCE (PURE): the second duplicate decides nothing, and ONE host decision line for the seq across the leg."""
    dec = decision_lines(lines, seq)
    ok = (bool(ack) and ack["dup"] and ack["evaluated"] == 0 and ack["writes"] == 0 and _d(answered, again, "host", "eq", "apply_count") == 0
          and _d(answered, again, "host", "eq", "intents_rx") == 0 and _last(again) == _last(answered) and len(dec) == 1)
    return ok, (f"the second duplicate's ack {ack}; host.eq apply_count +{_d(answered, again, 'host', 'eq', 'apply_count')} intents_rx "
                f"+{_d(answered, again, 'host', 'eq', 'intents_rx')}; the answer {_last(again)}; decision lines for seq {seq}: {len(dec)} (want 1)")


def judge_off(rec: dict, before: dict, after: dict, lines, seq: int, worn_before) -> tuple:
    """GM2-LOOP-OFF (PURE): ``worn_before`` M's slots before the Off (the hat = its slot 1)."""
    fwd, fwhy = judge_forward(rec, "E2", lines)
    if not rec.get("reached"):
        return False, fwhy
    hat = int((worn_before or [NO, NO])[1])
    rows = conserve_rows(after)
    r = rows.get(hat)
    moved = r is not None and r[2] == r[0] + 1 and r[3] == r[1] - 1
    aok, awhy = judge_answered(rec.get("after") or before, after, seq)
    ok = fwd and aok and moved and bool(_conserve(after).get("ok")) and hat != NO
    return ok, f"the press: {fwhy}; {awhy}; the hat {hat}'s record {r} (want bag +1, worn -1), conserve ok {_conserve(after).get('ok')}"


def judge_hole(off_ok: bool, after: dict, hat, hole_seen: bool) -> tuple:
    """GM2-HOLE (PURE): the Off applied (never engine) with the hat holding no live row before it (record bag_before 0) while a count-0
    hole existed (``hole_seen``: the boots' row emptied by the E1 apply). A hat that had a live row reads NOT REACHED (no hole needed)."""
    r = conserve_rows(after).get(int(hat)) if hat is not None else None
    if r is None:
        return False, f"not reached: no conserve record for the hat {hat}"
    if r[0] != 0:
        return False, f"not reached: the hat {hat} had a live row before the Off (bag_before {r[0]}): no hole reuse was needed"
    if not hole_seen:
        return False, "not reached: no count-0 hole was made before the Off (the E1 apply did not run)"
    ok = off_ok and _heq(after).get("last_why") == "applied"
    return ok, f"the hat {hat}: bag {r[0]} -> {r[2]}; host.eq.last_why {_heq(after).get('last_why')!r} (want applied, never engine)"


RESEAT_LINE = "guest menu: re-seated "
RESEAT_BAG_WORDS = ("; the bag already matched", "; the bag reconciled in place")


def judge_reseat_bag(pressed: dict, answered: dict, closed: dict, lines=None) -> tuple:
    """GM2-RESEAT-BAG (PURE): after the APPLIED answer C's re-seat restamps seat_fp, and the seated bag equals the host's ORDER-FREE (the
    stock body already moved the same pieces, so the in-place reconcile may change nothing: eq.bag_reseats counts only a CHANGED bag, at
    most one per answer); `rec.Item` untouched = fp equal at the close.
    [ff9mapkit netsync s180] ``lines`` (the engine lines from the press to the answer) selects the S-bench form: there `host_fp` is never
    stamped (StampHostFp's one caller is the REAL host's section-12 build, NetSyncClient.cs:11751; the bench host applies to its retained
    copy), so the comparator is the re-seat's own bag clause instead -- printed only when the reconcile ran over section 3 (o.BagTried,
    GM:6989), which makes the seated bag equal the host's by construction: exactly ONE re-seat line carrying it. D keeps host_fp."""
    seat, host = _bag_word(answered, "seat"), _bag_word(answered, "host")
    fp_ok = bool((_n(closed, "fp", default={}) or {}).get("equal"))
    n = _d(pressed, answered, "eq", "bag_reseats")
    base = _last(answered).get("result") == "applied" and n in (0, 1) and seat is not None and fp_ok
    if lines is not None:
        rs = [ln for ln in lines if RESEAT_LINE in ln]
        bagged = [ln for ln in rs if any(w in ln for w in RESEAT_BAG_WORDS)]
        ok = base and len(rs) == 1 and len(bagged) == 1
        return ok, (f"answered {_last(answered)}; eq.bag_reseats +{n}; seat bag {str(seat)[:160]!r}; re-seat lines {len(rs)} (want 1), with "
                    f"the bag clause {len(bagged)} (want 1: {cb.grep(rs, RESEAT_LINE, limit=240)!r}); at the close fp equal {fp_ok}")
    ok = base and seat == host
    return ok, (f"answered {_last(answered)}; eq.bag_reseats +{n}; seat bag {str(seat)[:160]!r} vs host bag {str(host)[:160]!r}; "
                f"at the close fp equal {fp_ok}")


def judge_swap(rec: dict, after: dict, lines, seq: int, worn_before) -> tuple:
    """GM2-LOOP-SWAP (PURE): ``worn_before`` M's slots before the swap; the new piece is the record's id that went bag -1 / worn +1."""
    fwd, fwhy = judge_forward(rec, "E1", lines)
    if not rec.get("reached"):
        return False, fwhy
    old = int((worn_before or [NO, NO])[1])
    rows = conserve_rows(after)
    new = next((i for i, r in rows.items() if i != old and r[3] == r[1] + 1 and r[2] == r[0] - 1), None)
    ro = rows.get(old)
    aok, awhy = judge_answered(rec.get("after") or {}, after, seq)
    ok = (fwd and aok and old != NO and ro is not None and ro[2] == ro[0] + 1 and ro[3] == ro[1] - 1 and new is not None
          and bool(_conserve(after).get("ok")))
    return ok, f"the press: {fwhy}; {awhy}; the old hat {old}: {ro}; the new piece {new}: {rows.get(new) if new else None}; ok {_conserve(after).get('ok')}"


def judge_opt(rec: dict, after: dict, lines, seq: int) -> tuple:
    """GM2-OPT (PURE)."""
    fwd, fwhy = judge_forward(rec, "E3", lines)
    if not rec.get("reached"):
        return False, fwhy
    sent = [x for x in sent_records(lines) if x["site"] == "E3"]
    slots = sent[-1]["slots"] if sent else 0
    hl = _host(after).get("line")
    aok, awhy = judge_answered(rec.get("after") or {}, after, seq)
    ok = (fwd and aok and slots >= 2 and bool(_conserve(after).get("ok")) and isinstance(hl, str) and hl.endswith("equipment.")
          and "optimized" in hl)
    return ok, f"the press: {fwhy}; slots changed {slots} (want >= 2); {awhy}; conserve ok {_conserve(after).get('ok')}; the line {hl!r}"


def judge_noop(rec: dict) -> tuple:
    """GM2-OPT-NOOP (PURE)."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    a, b = rec.get("before") or {}, rec.get("after") or {}
    ok = (_d(a, b, "eq", "sent") == 0 and _d(a, b, "refused", "count") == 0 and _d(a, b, "eq", "snapbacks") == 0
          and _d(a, b, "eq", "local_refusals") == 0 and _d(a, b, "captures") <= 1)
    return ok, (f"sent +{_d(a, b, 'eq', 'sent')} refused +{_d(a, b, 'refused', 'count')} snapbacks +{_d(a, b, 'eq', 'snapbacks')} "
                f"local_refusals +{_d(a, b, 'eq', 'local_refusals')} captures +{_d(a, b, 'captures')}")


def judge_ability(rec: dict, after: dict, lines, seq: int) -> tuple:
    """GM2-OPT-ABILITY (PURE)."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    a, b = rec.get("before") or {}, rec.get("after") or {}
    if _d(a, b, "eq", "sent") == 0 and _d(a, b, "refused", "count") == 0 and _d(a, b, "captures") == 1 and not eq_sent_lines(lines, "E3"):
        return False, "not reached: A's Ability optimize changed no slot (IN-GAME UNKNOWN: nothing on A to learn from this bag)"
    fwd, fwhy = judge_forward(rec, "E3", lines)
    sent = [x for x in sent_records(lines) if x["site"] == "E3"]
    flags = sent[-1]["flags"] if sent else None
    hl = _host(after).get("line")
    aok, awhy = judge_answered(b, after, seq)
    ok = fwd and flags == (BW.GM_EQ_FLAG_OPTIMIZE | BW.GM_EQ_FLAG_ABILITY) and aok and isinstance(hl, str) and hl.endswith("learning abilities.")
    return ok, f"the press: {fwhy}; flags {flags} (want 3); {awhy}; the line {hl!r}"


def judge_paths(recs: dict, answers: dict, lines) -> tuple:
    """GM2-PATHS (PURE): ``recs`` {press: rec}, ``answers`` {press: (ok, why)}."""
    miss = [p for p in ("E1", "OFF", "ABIL", "OPT") if not (recs.get(p) or {}).get("reached")]
    if miss:
        return False, f"not reached: {miss[0]} -- {(recs.get(miss[0]) or {}).get('why')}"
    n = {s: len(eq_sent_lines(lines, s)) for s in ("E1", "E2", "E3")}
    bad = [p for p, (ok, _w) in answers.items() if not ok]
    ok = n == {"E1": 1, "E2": 1, "E3": 2} and not bad
    return ok, f"'sent' lines {n} (want E1 1, E2 1, E3 2); answers not applied: {bad or 'none'} ({[answers[p][1][:120] for p in bad]})"


def judge_stock_refusal(rec: dict, captures: int = 0) -> tuple:
    """GM2-OFF-EMPTY / GM2-OFF-WEAPON (PURE): the walk reached the press, and nothing was refused or sent. ``captures`` the census count the
    press makes (review bench-3, the engine's own `eqpress.off_empty` row): 1 for an Off on an EMPTY slot 1-4 (E2's HEAD sits above stock's
    empty-slot check, EquipUI.cs:248 vs :258: it arms and counts, stock buzzes, the TAIL reads equal), 0 for the weapon slot (it never
    reaches the HEAD, EquipUI.cs:246)."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    a, b = rec.get("before") or {}, rec.get("after") or {}
    ok = (_d(a, b, "captures") == captures and _d(a, b, "refused", "count") == 0 and _d(a, b, "eq", "sent") == 0
          and _d(a, b, "eq", "local_refusals") == 0)
    return ok, (f"captures +{_d(a, b, 'captures')} (want +{captures}) refused +{_d(a, b, 'refused', 'count')} eq.sent +{_d(a, b, 'eq', 'sent')} "
                f"local_refusals +{_d(a, b, 'eq', 'local_refusals')} (want +0 each: stock's own refusal)")


def judge_samerow(rec: dict) -> tuple:
    """GM2-SAMEROW-99 (PURE)."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    a, b = rec.get("before") or {}, rec.get("after") or {}
    ok = (_d(a, b, "eq", "sent") == 0 and _d(a, b, "eq", "snapbacks") == 1 and _d(a, b, "refused", "count") == 0
          and int(_eq(b).get("pending", -1)) == 0)
    return ok, (f"eq.sent +{_d(a, b, 'eq', 'sent')} snapbacks +{_d(a, b, 'eq', 'snapbacks')} refused +{_d(a, b, 'refused', 'count')} pending "
                f"{_eq(b).get('pending')}")


def judge_local(rec: dict, code: int, name=None, *, words=None) -> tuple:
    """(PURE) A press refused LOCALLY at HEAD with ``code``'s words: eq.local_refusals +1, refused +1, sent +0."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    a, b = rec.get("before") or {}, rec.get("after") or {}
    want = words if words is not None else BW.eq_line_rule(code, name)
    ln = rec.get("line") if rec.get("line") is not None else _line(b)
    ok = (_d(a, b, "eq", "local_refusals") == 1 and _d(a, b, "refused", "count") == 1 and _d(a, b, "eq", "sent") == 0
          and _d(a, b, "sa", "sent") == 0 and ln == want)
    return ok, (f"local_refusals +{_d(a, b, 'eq', 'local_refusals')} refused +{_d(a, b, 'refused', 'count')} eq.sent +{_d(a, b, 'eq', 'sent')}"
                f" sa.sent +{_d(a, b, 'sa', 'sent')}; line {ln!r} (want {want!r})")


def judge_hold(pressed: dict, held: list, dropped: dict, rec: dict) -> tuple:
    """GM2-HOLD (PURE)."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    keep = bool(held) and all(int(_eq(s).get("pending", 0)) == 1 and _d(pressed, s, "eq", "reseats") == 0 for s in held)
    words = BW.kind_answer_line_rule(BW.GM_KIND_EQ_SET, BW.SA_LOCAL_HOLD, False, None)
    ok = keep and int(_eq(dropped).get("pending", -1)) == 0 and _line(dropped) == words
    return ok, (f"held {len(held)} sample(s): pending 1 and reseats +0 on every one {keep}; past HoldMs pending {_eq(dropped).get('pending')}, "
                f"line {_line(dropped)!r} (want {words!r})")


def judge_late(dropped: dict, late: dict, ack, pressed=None) -> tuple:
    """GM2-LATE (PURE). The hold never dropped (pending still 1 at ``dropped``): NOT REACHED."""
    if pressed is not None and int(_eq(dropped).get("pending", 0)) != 0:
        return False, f"not reached: the hold never dropped (pending {_eq(dropped).get('pending')})"
    ln = _line(late)
    ok = (bool(ack) and _d(dropped, late, "sa", "reseats") == 1 and isinstance(ln, str) and ln.startswith(BW.GM_LINE_PREFIX + "Your earlier change to ")
          and ln.endswith("'s equipment reached your partner's game after all."))         # the KIND's words (KindAnswerLineRule)
    return ok, (f"the second duplicate's ack {ack}; sa.reseats +{_d(dropped, late, 'sa', 'reseats')} (the late APPLIED's re-seat: GM:6980; "
                f"eq.reseats +{_d(dropped, late, 'eq', 'reseats')} counts changed slots only); line {ln!r}")


def judge_wait(steps: list) -> tuple:
    """GM2-WAIT (PURE): ``steps`` [(what, rec, kind 'wait' | 'fwd' | 'ans', extra)] in order; every wait refused with the wait words and
    nothing sent, every forward sent, every answer applied. [ff9mapkit netsync s180] A 'wait' step's ``extra`` is the seconds from its
    pending forward to the press's return: a wait that did not refuse and came at or past HoldMs (less a 0.3 s margin) is NOT REACHED
    (the entry had already expired, GM:6230 -- the press was an ordinary forward), never red and never green."""
    if not steps:
        return False, "not reached: no step ran"
    out, ok = [], True
    words = BW.sa_line_rule_s180(BW.EQ_LOCAL_WAIT)
    for what, rec, kind, extra in steps:
        if not rec.get("reached"):
            return False, f"not reached at {what}: {rec.get('why')}"
        a, b = rec.get("before") or {}, rec.get("after") or {}
        if kind == "wait":
            ln = rec.get("line") if rec.get("line") is not None else _line(b)
            good = (_d(a, b, "sa", "sent") == 0 and _d(a, b, "refused", "count") == 1 and isinstance(ln, str)
                    and ln.endswith("is still on its way. Try again in a moment."))
            late = extra is not None and float(extra) >= BW.GM_HOLD_MS / 1000.0 - 0.3
            if not good and late:
                return False, (f"not reached at {what}: the hold expired before the press ({float(extra):.1f} s after its forward, HoldMs "
                               f"{BW.GM_HOLD_MS} ms); so far: {'; '.join(out) or 'none'}")
            out.append(f"{what}: waited {good} (line {ln!r}" + (f", {float(extra):.1f} s after the forward)" if extra is not None else ")"))
        elif kind == "fwd":
            good = _d(a, b, "sa", "sent") == 1 and _d(a, b, "refused", "count") == 0
            out.append(f"{what}: forwarded {good}")
        else:
            good = bool(extra)
            out.append(f"{what}: answered applied {good}")
        ok = ok and good
    return ok, "; ".join(out) + f" (the wait words end like {words[-40:]!r})"


def judge_lever(phases: dict) -> tuple:
    """GM2-LEVER (PURE): ``phases`` {lever: {'eq': 'lever' | 'applied' | other, 'sa': ...}} -- eq: E1's outcome, sa: C's A1's."""
    want = {"eq": {"eq": "lever", "sa": "applied"}, "sa": {"eq": "applied", "sa": "lever"}, "all": {"eq": "lever", "sa": "lever"}}
    got = {k: phases.get(k) for k in want}
    ok = got == want
    return ok, f"outcomes {got} (want {want})"


def judge_case(name: str, made, before: dict, after: dict, ack) -> tuple:
    """GM2-INV-<name> (PURE)."""
    if made is None or made[0] is None:
        return False, f"not reached: {made[1] if made else 'no entry'}"
    want = BW.sa_result_name_s180(CASES[name][0])
    last = _heq(after).get("last_why")
    refused_d = 0 if want == "already" else 1
    ok = (bool(ack) and ack["evaluated"] == 1 and ack["writes"] == 0 and ack["last"] == want and last == want
          and _d(before, after, "host", "eq", "refused") == refused_d and _d(before, after, "host", "eq", "applied") == 0
          and _d(before, after, "host", "eq", "apply_count") == 0)
    c, flags, b, a = made[0]
    return ok, (f"char {c} flags {flags} {BW.eq_diff_text(b, a) or 'no change'}: the ack {ack}; host.eq.last_why {last!r} (want {want}); "
                f"refused +{_d(before, after, 'host', 'eq', 'refused')} applied +{_d(before, after, 'host', 'eq', 'applied')} apply_count "
                f"+{_d(before, after, 'host', 'eq', 'apply_count')}")


def check_measured(name: str, after: dict, ack) -> bool:
    want = BW.sa_result_name_s180(CASES[name][0])
    return bool(ack) and ack["evaluated"] == 1 and ack["last"] != want and _heq(after).get("last_why") != want


def judge_trip(made, before: dict, after: dict, ack, probe_ack) -> tuple:
    """GM2-TRIP (PURE)."""
    if made is None or made[0] is None:
        return False, f"not reached: {made[1] if made else 'no entry'}"
    ok = (bool(ack) and ack["last"] == "engine" and ack["writes"] == 1 and _d(before, after, "host", "eq", "applied") == 0
          and _d(before, after, "host", "eq", "apply_count") == 1 and bool(probe_ack) and probe_ack["last"] == "already")
    return ok, (f"the crafted not-owned equip's ack {ack}; host.eq applied +{_d(before, after, 'host', 'eq', 'applied')} apply_count "
                f"+{_d(before, after, 'host', 'eq', 'apply_count')}; the rollback probe's ack {probe_ack} (want already)")


def judge_rollback_bag(before: dict, after: dict, tripped: bool) -> tuple:
    """GM2-ROLLBACK-BAG (PURE): the bench bag after the trip equals the one before it (order-free and the in-order components)."""
    if not tripped:
        return False, "not reached: the apply never tripped"
    hb, ha = _bag_word(before, "host"), _bag_word(after, "host")
    cb_, ca = _host_comps(before), _host_comps(after)
    ok = hb is not None and hb == ha and ca == cb_
    return ok, f"host bag {str(hb)[:120]!r} -> {str(ha)[:120]!r}; host_fp components equal {ca == cb_}"


def judge_moon(off: tuple, on: tuple, closed: dict) -> tuple:
    """GM2-MOON (PURE): ``off`` / ``on`` the two answers' (ok, why)."""
    oe = bool((_n(closed, "fp", default={}) or {}).get("outside_equal"))
    ok = off[0] and on[0] and oe
    return ok, f"Off: {off[1][:200]}; back on: {on[1][:200]}; at the close fp.outside_equal {oe}"


def judge_staterow(rec: dict, name=None) -> tuple:
    return judge_local(rec, BW.EQ_LOCAL_STALE_ROW, name, words=BW.sa_line_rule_s180(BW.EQ_LOCAL_STALE_ROW))


def judge_wide(before: dict, after: dict, ack) -> tuple:
    """GM2-WIDE (PURE)."""
    ok = bool(ack) and ack["last"] == "stale" and _heq(after).get("last_why") == "stale" and _bag_word(before, "host") == _bag_word(after, "host")
    return ok, f"the ack {ack}; host.eq.last_why {_heq(after).get('last_why')!r}; the bag untouched {_bag_word(before, 'host') == _bag_word(after, 'host')}"


def judge_capa(ack, capa_before, capa_after) -> tuple:
    """GM2-ROLLBACK-CAPA (PURE): ``capa_*`` (cur, max) of the bench PLAYER (the stand-in's witness)."""
    ok = bool(ack) and ack["last"] == "engine" and capa_before is not None and tuple(capa_before) == tuple(capa_after or ())
    return ok, f"the ack {ack}; cur/max capa {capa_before} -> {capa_after}"


def judge_viewonly(seated: dict, rec: dict, char) -> tuple:
    """GM2-VIEWONLY-EQ (PURE)."""
    vo = list(_eq(seated).get("view_only") or [])
    if not vo:
        return False, "not reached: no seated member's equip lane is view only (the bench frame copies this install's own slots)"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    a, b = rec.get("before") or {}, rec.get("after") or {}
    ok = char in vo and _d(a, b, "eq", "sent") == 0 and _d(a, b, "eq", "local_refusals") == 1
    return ok, f"eq.view_only {vo} (want {char} in it); the press: sent +{_d(a, b, 'eq', 'sent')} local_refusals +{_d(a, b, 'eq', 'local_refusals')}"


def judge_release_s180(st) -> tuple:
    """S180-R's extra (PURE): the seventeen levers at their defaults, the bench frame dropped."""
    gm = GM._gm(st)
    lev_ok = (gm.get("lever") or {}) == BW.GUEST_MENU_LEVER_DEFAULTS_S180
    bench_ok = (gm.get("bench") or {}).get("marker") == -1
    return lev_ok and bench_ok, f"levers {gm.get('lever')}; bench {gm.get('bench')}"


# ---- THE H JUDGES (the peer's log; the host's own `host` block)
peer_verdict = SA.peer_verdict


def judge_oldhost(msgs, before: dict, after: dict, stage: int) -> tuple:
    """GM2-OLDHOST (PURE): on s180 kind 2 is ROUTED -- the verdict anything but `older`, host.eq.intents_rx +1, last_kind 2."""
    v = peer_verdict(msgs)
    if v is None:
        return False, "not reached: the peer's intent was never answered"
    ok = (int(stage) >= 180 and v[1] != "older" and _d(before, after, "host", "eq", "intents_rx") == 1
          and _host(after).get("last_kind") == BW.GM_KIND_EQ_SET)
    return ok, (f"the verdict {v}; host.eq.intents_rx +{_d(before, after, 'host', 'eq', 'intents_rx')}, last_kind "
                f"{_host(after).get('last_kind')!r} (s{stage})")


def oldhost_measured(msgs, before: dict, after: dict) -> bool:
    """OLD's shape on H (PURE): answered `older`, the host's players fingerprint unchanged."""
    v = peer_verdict(msgs)
    fp0 = ((_n(before, "host_fp", default={}) or {}).get("components") or {}).get("players")
    fp1 = ((_n(after, "host_fp", default={}) or {}).get("components") or {}).get("players")
    return v is not None and v[1] == "older" and fp0 == fp1


def judge_case_h(name: str, made, msgs, before: dict, after: dict) -> tuple:
    """GM2-INV-<name>-H (PURE)."""
    if made is None or made[0] is None:
        return False, f"not reached: {made[1] if made else 'no entry'}"
    want = BW.sa_result_name_s180(CASES[name][0])
    v = peer_verdict(msgs)
    ok = (v is not None and v[1] == want and _heq(after).get("last_why") == want and _d(before, after, "host", "eq", "applied") == 0
          and _d(before, after, "host", "eq", "apply_count") == 0)
    return ok, (f"the peer's verdict {v} (want {want}); host.eq.last_why {_heq(after).get('last_why')!r}; applied "
                f"+{_d(before, after, 'host', 'eq', 'applied')} apply_count +{_d(before, after, 'host', 'eq', 'apply_count')}")


def judge_busy(where: dict, msgs, before: dict, after: dict, word: str = "busy") -> tuple:
    """GM2-BUSY-SCENE / -SHOP (PURE): ``where`` {reached, why, ui} the host's own state at the intent."""
    if not where.get("reached"):
        return False, f"not reached: {where.get('why')}"
    v = peer_verdict(msgs)
    ok = v is not None and v[1] == word and _d(before, after, "host", "eq", "applied") == (1 if word == "applied" else 0)
    return ok, f"the host on {where.get('ui')!r}: the verdict {v} (want {word}); host.eq.applied +{_d(before, after, 'host', 'eq', 'applied')}"


def h_intent_args(name: str, chars, equip: dict, env=None) -> tuple:
    """A case's serve-guest knobs (PURE): (args, made) -- `--intent-eq C:FLAGS:before>after`, or for PARTY / MALFORMED `--intent-hex` (the
    peer never sends for a character the host's section 1 lacks, nor encodes a bad flags byte)."""
    made, why = case_entry(name, chars, equip, env, pool=[c for c in chars if c is not None and int(c) >= 0])
    if made is None:
        return [], (None, why)
    c, flags, before, after = made
    at = ["--intent-at", f"{INTENT_AT_S:g}"]
    if CASES[name][2] in ("party", "malformed"):
        return at + ["--intent-hex", craft_hex(random.randint(1, 0xFFFF), 1, c, flags, before, after)], (made, None)
    return at + ["--intent-eq", f"{c}:{flags}:{','.join(map(str, before))}>{','.join(map(str, after))}"], (made, None)


# ---- THE K JUDGES (stock: a save under lock 1; the swirl predicate)
PARTY_NAMES = ("Zidane", "Vivi", "Garnet", "Steiner")


def _sa_ids(p: dict) -> set:
    if isinstance(p.get("sa_extended"), list):
        return {int(x) for x in p["sa_extended"]}
    words = p.get("sa")
    if isinstance(words, list):
        out = set()
        for j in range(64):
            if j // 32 < len(words) and (int(words[j // 32]) >> (j % 32)) & 1:
                out.add(j)
        return out
    return set()


def taught_of(equip, items: dict) -> set:
    """The SA ids a five-slot vector's gear teaches (Items.csv's abilities column: 'SA:n')."""
    out = set()
    for v in equip or ():
        it = items.get(int(v)) if int(v) != NO else None
        for a in (it or {}).get("abilities", ()):
            if str(a).startswith("SA:"):
                out.add(int(str(a)[3:]))
    return out


def judge_k2(tree: dict, items: dict, learn: dict, drop=None) -> tuple:
    """K2-LOCK1 (PURE): for each of the four (by info.slot_no = CharacterId 0..3), the passives on its learn list that are ON equal the set
    its gear teaches (FF9FEqp_UpdateSA's lock-1/3 branch). ``drop`` (the instrument): remove one taught SA from each member's taught set."""
    players = ((tree or {}).get("40000_Common") or {}).get("players") or []
    seen, bad = [], []
    for p in players:
        c = (p.get("info") or {}).get("slot_no")
        if not isinstance(c, int) or not 0 <= c < len(PARTY_NAMES):
            continue
        who = PARTY_NAMES[c]
        lst = {int(k[3:]) for k in (learn.get(who) or {}) if str(k).startswith("SA:")}
        taught = taught_of(p.get("equip") or (), items) & lst
        if drop and taught:
            taught = taught - {min(taught)}
        on = _sa_ids(p) & lst
        seen.append(who)
        if on != taught:
            bad.append(f"{who}: on {sorted(on)} vs taught {sorted(taught)}")
    if len(seen) < len(PARTY_NAMES):
        return False, f"not reached: the save holds {seen} of the four"
    return not bad, ("every member's passives equal its gear's" if not bad else "; ".join(bad))


def k3_busy(sample: dict, mutant: bool = False) -> bool:
    """The swirl predicate on one sample {control, ui, gmode} (BW.eq_no_control_hud_rule); ``mutant`` counts every state."""
    if mutant:
        return not sample.get("control")
    return BW.eq_no_control_hud_rule(bool(sample.get("control")), sample.get("ui")) and sample.get("gmode") in (1, 3)


def judge_k3_swirl(samples: list) -> tuple:
    hits = [s for s in samples if k3_busy(s)]
    reached = any(s.get("gmode") in (2, 4) for s in samples)
    ok = bool(hits) and reached
    return ok, f"{len(samples)} samples to gMode 2 ({reached}); BUSY on {len(hits)} (the first {hits[0] if hits else None})"


def judge_k3_menu(samples: list) -> tuple:
    off = [s for s in samples if not s.get("control")]
    hits = [s for s in samples if k3_busy(s)]
    ok = bool(off) and not hits and all(s.get("ui") not in ("FieldHUD", "WorldHUD") for s in off)
    return ok, f"{len(samples)} menu samples, control off on {len(off)}; BUSY on {len(hits)} (want 0)"


def judge_k3_instrument(samples: list) -> tuple:
    hits = [s for s in samples if k3_busy(s, mutant=True)]
    return bool(hits), f"the mutant predicate reads {len(hits)} of {len(samples)} menu samples BUSY (want > 0)"


# ------------------------------------------------------------------------------------------------ the moves (S)
def _op(g, ctx: dict, *args) -> tuple:
    """`netsync guestmenu <args>` for an s180 op: NEVER sent to an engine without `netsync.guestmenu.eq`."""
    if not ctx.get("s180"):
        return False, f"`guestmenu {' '.join(map(str, args))}` not sent (no `netsync.guestmenu.eq`: an engine before s180)"
    ok, why = cb.try_ns(g, "guestmenu", *[str(a) for a in args])
    GM._skew(g)
    if ok:
        ctx["held_lever"] = True
    return ok, why


def crafted_seq(s: dict, k: int = 0) -> int:
    """(PURE) A crafted entry's seq on the guest's OWN epoch: past every seq this ring has sent (sa.next_seq), so the host's ledger -- which
    has already answered those -- evaluates it (a seq at or below its `through` is a duplicate: evaluated 0)."""
    n = int(_sa(s).get("next_seq", -1))
    return BW.gm_next_seq((max(n, 1) - 1 + int(k)) & 0xFFFF)


def _intent(g, ctx: dict, what: str) -> tuple:
    """`guestmenu intent <what>` -> (ok, why, its ack or None)."""
    at = cb.mark(g)
    ok, why = _op(g, ctx, "intent", what)
    acks, deadline = [], time.time() + ACK_S
    while ok:
        acks = intent_acks(cb.new(g, at))
        if acks or time.time() >= deadline:
            break
        time.sleep(0.05)
    return ok, why, (acks[-1] if acks else None)


def read_own_equip(g, ctx: dict) -> tuple:
    """My own save's equipment ({CharacterId: five ids}, why) -- cb.fingerprint's `equip` (an autosave by a same-field warp). THE STAND-IN'S
    SEAM: offline replaced by the fake's party. [ff9mapkit netsync s180] It must run BEFORE the S route forces the selftest role: a forced
    selftest copies the ini's FollowHost=1 (NetSyncClient.cs:15583), its tick sets SuppressEncounters (:4386), and EventEngine's cold
    entry ORs that into noSave (EventEngine.cs:677) -- the warp then writes NO autosave and this read waits out its 8 s for nothing."""
    fp, why = cb.fingerprint(g, field=ctx.get("field") or EQ_FIELD)
    if fp is None:
        return {}, f"own_equip: {why}"
    return {int(c): list(v) for c, v in fp.get("equip") or [] if c is not None and v is not None}, ""


def own_equip(g, ctx: dict) -> tuple:
    """My own save's equipment ({CharacterId: five ids}, why). Each bench seat 1-3 is a copy of my own member, so this is the bench host's
    `before`. [ff9mapkit netsync s180] The S route reads it ONCE at S0, before the selftest role is forced (`ctx["own_equip"]`, one leg per
    launch: the leg-start state); the H route (no forced role) reads it here through the autosave warp."""
    if "own_equip" in ctx:
        eq, why = ctx["own_equip"]
        return {int(c): list(v) for c, v in (eq or {}).items()}, why
    return read_own_equip(g, ctx)


def _census(before: dict):
    r0, p0 = int(_n(before, "refused", "count")), int(_n(before, "passes"))
    c0, s0 = int(_n(before, "captures", default=0) or 0), int(_n(before, "sa", "sent", default=0) or 0)
    k0, l0 = int(_n(before, "eq", "snapbacks", default=0) or 0), int(_n(before, "eq", "local_refusals", default=0) or 0)

    def hit(s):
        gm = GM._gm(s)
        e = gm.get("eq") or {}
        return (int((gm.get("refused") or {}).get("count", 0)) > r0 or int(gm.get("passes", 0)) > p0 or int(gm.get("captures", 0) or 0) > c0
                or int((gm.get("sa") or {}).get("sent", 0) or 0) > s0 or int(e.get("snapbacks", 0) or 0) > k0
                or int(e.get("local_refusals", 0) or 0) > l0)
    return hit


def drive_plan(g, ctx: dict, tries, *, none_ok: bool = False, fast: bool = False) -> dict:
    """One plan's tries from the root until the census counts the press (refused / passes / captures / sent / snapbacks / local refusals);
    ``none_ok``: a walk that reached its last key with NO census is the outcome (stock's own refusal before the bracket). Never Cancels
    back after the press (a forward's HoldMs runs from it). ``fast`` ([ff9mapkit netsync s180], GM2-WAIT's presses, which must land inside
    the pending entry's 3 s HoldMs): an intermediate 'key' step settles menu_pick's own pace (10 frames) instead of polling the census for
    STEP_S -- the census cannot count before the last step, and the last step still polls; an intermediate 'bar' highlights its label and
    presses Confirm bare (10 frames, not menu_pick's 25, and no census poll: the next step's group / expect poll is the wait).
    IN PLACE ([ff9mapkit netsync s180], GM2-WAIT's hops): a try whose screen is "@<ui>" starts where the menu already is -- no
    _back_to_root, no goto_screen -- and is refused ("not in place on <ui>") unless ui_state is <ui>. Two more step kinds: ("settle", n)
    waits n frames (a shoulder key's tween); ("label", (labels...)) polls menu_label into ``labels`` for SEL_S, else the try stops with the
    trail (a swallowed key is NOT REACHED, never a press on the wrong member). -> {reached, forwarded, why, before, after, line, trail}."""
    rec = {"reached": False, "forwarded": False, "why": "no try ran", "before": None, "after": None, "line": None, "trail": []}
    trail = rec["trail"]
    for screen, char, steps in tries:
        if screen.startswith("@"):
            screen = screen[1:]
            if g.state.ui_state != screen:
                rec["why"] = f"not in place on {screen} (ui {g.state.ui_state!r}; read {GM._where(g)})" + GM._trail_text(trail)
                continue
            before = snap(g.state)
            trail.append(f"@{screen} c{char}")
            state = screen
        else:
            if not GM._back_to_root(g):
                rec["why"] = f"not on the root ({g.state.ui_state!r})" + GM._trail_text(trail)
                return rec
            before = snap(g.state)
            trail.append(f"{screen} c{char}")
            state, why = GM.goto_screen(g, screen, char=char)
            if state is None:
                rec["why"] = why + GM._trail_text(trail)
                continue
        census = _census(before)
        hit, stop, whys, walked = None, None, [], False
        for i, step in enumerate(steps):
            kind = step[0]
            if kind == "settle":
                g.wait_frames(int(step[1]))
                continue
            if kind == "label":
                want = tuple(step[1])
                if cb.poll(g, lambda s, w=want: getattr(s, "menu_label", None) in w, GM.SEL_S, f"{screen}: the label {want}") is None:
                    stop = f"{screen}: the label read {GM._where(g)}, not one of {want}"
                    break
                trail.append(GM._where(g))
                continue
            if kind == "expect":
                stop = GM._expect_step(g, screen, "E", step, trail, whys)
                if stop:
                    break
                walked = i == len(steps) - 1        # [ff9mapkit netsync s180] an aim that ENDS on the list (GM2-CUT, host_aim) walked all of it
                continue
            if kind == "group":
                if GM._group(g, step[1], f"{screen}: {step[1]}") is None:
                    stop = f"{screen}: never reached {step[1]} (read {GM._where(g)})"
                    break
                walked = i == len(steps) - 1        # [ff9mapkit netsync s180] the same for a plan ending on its group
                continue
            if kind == "bar":
                # [ff9mapkit netsync s180] all four directions: a later label walks BACK from the end an earlier one's walk stopped on
                # (menu_pick raises on a stall or a wrap and never confirms the wrong button)
                bare = fast and i < len(steps) - 1          # [ff9mapkit netsync s180] a hop's bar: highlight, then a bare Confirm
                if not any(GM._pick(g, lb, confirm=not bare, directions=("right", "down", "left", "up"), why=whys) for lb in step[1]):
                    stop = f"{screen}: no {step[1]} on the bar ({'; '.join(whys)})"
                    break
                if bare:
                    g.press("confirm")
                    g.wait_frames(10)                       # menu_pick's own key pace (its 25-frame confirm wait dropped)
                    trail.append(GM._where(g))
                    continue
            elif kind == "key":
                g.press(step[1])
            else:
                continue
            walked = i == len(steps) - 1
            if fast and kind == "key" and not walked:
                g.wait_frames(10)
                trail.append(GM._where(g))
                continue
            hit = cb.poll(g, census, GM.STEP_S, f"{screen}'s census")
            trail.append(GM._where(g))
            if hit is not None:
                break
        if hit is None and not (none_ok and walked and stop is None):
            rec["why"] = (stop or f"{screen}: no census counted (refused, passes, captures, sent, snapbacks +0)") + GM._trail_text(trail)
            continue
        GM._skew(g)
        after = snap(g.state)
        rec.update(reached=True, forwarded=_d(before, after, "eq", "sent") == 1 or _d(before, after, "sa", "sent") == 1, why="",
                   before=before, after=after, line=_line(after), screen=state)
        return rec
    return rec


#: [ff9mapkit netsync s180] the presses that must land inside a pending entry's HoldMs (GM2-WAIT): drive_plan's fast walk
FAST_PRESSES = frozenset({"WAIT_D", "WAIT_CB", "WAIT_C2"})


def eq_press(g, ctx: dict, name: str) -> dict:
    """An equipment press (PRESSES / PLANS). THE STAND-IN'S SEAM: offline replaced by one that drives fakegame's gm_eq_press."""
    return drive_plan(g, ctx, PLANS[name], none_ok=name in STOCK_REFUSALS, fast=name in FAST_PRESSES)


def sa_press_at(g, ctx: dict, slot: int) -> dict:
    """A support-ability A1 on bench ``slot``'s first lit row (coop_guest_menu's _LIT_SAS for that slot). THE STAND-IN'S SEAM likewise."""
    lit = dict(GM._LIT_SAS).get(int(slot))
    if not lit:
        return {"reached": False, "forwarded": False, "why": f"no lit support abilities known for bench slot {slot}", "before": None,
                "after": None, "line": None, "trail": []}
    return drive_plan(g, ctx, [("Ability", int(slot), (("bar", ("Equip",)), ("expect", "Ability.SupportAbility", lit), ("key", "confirm")))])


def sa_press_here(g, ctx, slot):
    """[ff9mapkit netsync s180] GM2-WAIT's A1 on C WITHOUT the root (positional only: the stand-in's seam replaces it): from the Equip
    screen the hop -- Cancel to Equip.SubMenu, Special (stock's fast switch to the Ability screen, same member: EquipUI.cs:436-455), the
    bar's Equip -- then the support list on one of WAIT_LIT_C and its Confirm; already on the Ability screen (the support list), the
    Confirm in place. The group poll before Special is load-bearing: Special ON a support row is A2, a write (AbilityUI.cs:665)."""
    if g.state.ui_state == "Equip":
        steps = (("key", "cancel"), ("group", "Equip.SubMenu"), ("key", "special"), ("group", "Ability.SubMenu"), ("bar", ("Equip",)),
                 ("expect", "Ability.SupportAbility", WAIT_LIT_C), ("key", "confirm"))
        return drive_plan(g, ctx, [("@Equip", int(slot), steps)], fast=True)
    return drive_plan(g, ctx, [("@Ability", int(slot), (("expect", "Ability.SupportAbility", WAIT_LIT_C), ("key", "confirm")))], fast=True)


def _settle(g, seconds: float = 0.5) -> dict:
    g.wait_frames(GM.SKEW_FRAMES)
    t = time.time() + seconds
    while time.time() < t:
        time.sleep(0.05)
    return snap(g.state)


def _answered(g, seq: int, timeout: float = ANSWER_S) -> dict:
    st = cb.poll(g, lambda s: ((GM._gm(s).get("eq") or {}).get("last_answer") or {}).get("seq") == seq
                 and (GM._gm(s).get("eq") or {}).get("pending") == 0, timeout, f"the kind-2 answer for seq {seq}")
    return snap(st or g.state)


def _sa_answered(g, seq: int, timeout: float = ANSWER_S) -> dict:
    st = cb.poll(g, lambda s: ((GM._gm(s).get("sa") or {}).get("last_answer") or {}).get("seq") == seq
                 and (GM._gm(s).get("sa") or {}).get("pending") == 0, timeout, f"the support answer for seq {seq}")
    return snap(st or g.state)


def _seq(s: dict) -> int:
    return int(_sa(s).get("next_seq", -1))


def _seat(g, ctx: dict) -> tuple:
    return GM._seat(g, ctx, marker=ctx["marker"])


def _measure(ctx: dict, rows, shape: bool) -> None:
    GM._measure(ctx, rows, shape)


def _press_dup(g, ctx: dict, name: str) -> tuple:
    """A press, then (when it forwarded) `intent duplicate` and its answer: (rec, pressed snap, ack, answered snap, seq)."""
    base = snap(g.state)
    seq = _seq(base)
    rec = eq_press(g, ctx, name)
    pressed = _settle(g, 0.2)
    if not rec.get("forwarded"):
        return rec, pressed, None, pressed, seq
    _ok, _w, ack = _intent(g, ctx, "duplicate")
    return rec, pressed, ack, _answered(g, seq), seq


# ------------------------------------------------------------------------------------------------ the legs (S)
def _leg_proof(g, led: cb.Ledger, ctx: dict) -> None:
    lines = cb.log_lines(g)
    ww, sb, gmw, where = GM.proof_wants(180)
    g.note(f"GM2-PROOF's wants: world walk {ww}, seat bracket {sb}, guest menu {gmw} ({where})")
    led.check("GM2-PROOF", *GM.judge_proof(lines, ww, sb, gmw))
    led.check("GM2-CODEC", *judge_proof_codec(lines, gmw, proof_source_rows()))


def proof_source_rows():
    """The s180 proof's row names off its source (FG.s180_engine_source), or None (the fallback list)."""
    try:
        from harness import fakegame as FG
        text = FG.s180_engine_source("NetSyncGuestMenu.cs")
    except Exception:                                        # noqa: BLE001 - an unreadable source is the named fallback
        return None
    if not text:
        return None
    return set(re.findall(r'"((?:codec|lane|apply|ledger|ring|answer|press|view|reseat|redraw|release|gates|block|drain|frame|line|eq|eqgate|'
                          r'eqring|eqpress|eqreseat|eqhost|eqgui|lever|census|fp)\.[a-z0-9_]+)"', text))


def _leg_headolder(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why = _op(g, ctx, "frame", "policy", "02")
    if not ok:
        led.unreached(("GM2-HEAD-OLDER",), f"`guestmenu frame policy 02` refused: {why}")
        return
    oks, whys, _s = _seat(g, ctx)
    if not oks:
        led.unreached(("GM2-HEAD-OLDER",), whys)
        return
    rec = eq_press(g, ctx, "E1")
    GM.cancel_out(g, ctx)
    _op(g, ctx, "frame", "policy", "off")
    led.check("GM2-HEAD-OLDER", *judge_local(rec, BW.SA_OLDER))


def _leg_loop(g, led: cb.Ledger, ctx: dict) -> None:
    rows = LEG_ROWS["loop"]
    equip, ewhy = own_equip(g, ctx)
    at = cb.mark(g)
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(rows, why)
        return
    m_char = (party_chars(g.state) + [-1] * 4)[M_SLOT]
    worn = (equip or {}).get(m_char)
    base = snap(g.state)
    seq = _seq(base)
    at_p = cb.mark(g)
    rec = eq_press(g, ctx, "E1")
    pressed = _settle(g, 0.2)
    if ctx["pulled"] == "applyoffeq":
        # [ff9mapkit netsync s180] the Off and the hole need M's slots (own_equip): unread, their shape is NOT measured by the E1's refusal
        _measure(ctx, rows if worn else tuple(r for r in rows if r not in ("GM2-LOOP-OFF", "GM2-HOLE")),
                 rec.get("reached") and _d(base, pressed, "eq", "local_refusals") == 1 and _d(base, pressed, "eq", "sent") == 0)
    okd, whyd, ack = _intent(g, ctx, "duplicate") if rec.get("forwarded") else (False, "no entry forwarded", None)
    answered = _answered(g, seq) if okd else snap(g.state)
    ans_lines = cb.new(g, at_p)                                  # [ff9mapkit netsync s180] the press .. its answer: GM2-RESEAT-BAG's S form
    hole_seen = okd and _last(answered).get("result") == "applied"
    okd2, _w2, ack2 = _intent(g, ctx, "duplicate") if okd else (False, "", None)
    again = _settle(g) if okd2 else snap(g.state)
    rec2, _p2, _ack3, off_after, seq2 = _press_dup(g, ctx, "OFF") if okd else ({"reached": False, "why": "the E1 never answered"}, {}, None,
                                                                              snap(g.state), -1)
    lines = cb.new(g, at)
    closed = GM.cancel_out(g, ctx)
    if not okd and rec.get("forwarded"):
        g.note(f"`intent duplicate` refused: {whyd}")
    if ewhy:
        g.note(ewhy)
    led.check("GM2-LOOP-E1", *judge_loop_e1(rec, pressed, answered, ack, lines, closed, seq))
    led.check("GM2-ONCE", *(judge_once(answered, again, ack2, lines, seq) if okd else (False, "not reached: no first answer")))
    off = judge_off(rec2, again, off_after, lines, seq2, worn) if worn else (False, f"not reached: M's slots unread ({ewhy})")
    led.check("GM2-LOOP-OFF", *off)
    hat = int(worn[1]) if worn else None
    led.check("GM2-HOLE", *(judge_hole(off[0], off_after, hat, hole_seen) if rec2.get("reached") else (False, f"not reached: {rec2.get('why')}")))
    led.check("GM2-RESEAT-BAG", *(judge_reseat_bag(pressed, answered, closed, ans_lines) if okd else (False, "not reached: no first answer")))


def _leg_swap(g, led: cb.Ledger, ctx: dict) -> None:
    equip, ewhy = own_equip(g, ctx)
    at = cb.mark(g)
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-LOOP-SWAP",), why)
        return
    worn = (equip or {}).get((party_chars(g.state) + [-1] * 4)[M_SLOT])
    rec, _pressed, _ack, answered, seq = _press_dup(g, ctx, "SWAP")
    lines = cb.new(g, at)
    GM.cancel_out(g, ctx)
    led.check("GM2-LOOP-SWAP", *(judge_swap(rec, answered, lines, seq, worn) if worn else (False, f"not reached: M's slots unread ({ewhy})")))


def _leg_opt(g, led: cb.Ledger, ctx: dict) -> None:
    at = cb.mark(g)
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(LEG_ROWS["opt"], why)
        return
    rec, _pressed, _ack, answered, seq = _press_dup(g, ctx, "OPT")
    lines = cb.new(g, at)
    rec2 = eq_press(g, ctx, "OPT") if rec.get("forwarded") else {"reached": False, "why": "the first Optimize forwarded nothing"}
    GM.cancel_out(g, ctx)
    led.check("GM2-OPT", *judge_opt(rec, answered, lines, seq))
    led.check("GM2-OPT-NOOP", *judge_noop(rec2))


def _leg_ability(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why = _op(g, ctx, "shift", "on")
    if not ok:
        led.unreached(("GM2-OPT-ABILITY",), f"`guestmenu shift on` refused: {why}")
        return
    at = cb.mark(g)
    oks, whys, _s = _seat(g, ctx)
    if not oks:
        _op(g, ctx, "shift", "off")
        led.unreached(("GM2-OPT-ABILITY",), whys)
        return
    rec, _pressed, _ack, answered, seq = _press_dup(g, ctx, "ABIL")
    lines = cb.new(g, at)
    GM.cancel_out(g, ctx)
    _op(g, ctx, "shift", "off")
    led.check("GM2-OPT-ABILITY", *judge_ability(rec, answered, lines, seq))


def _leg_paths(g, led: cb.Ledger, ctx: dict) -> None:
    at = cb.mark(g)
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-PATHS",), why)
        return
    recs, answers = {}, {}
    for name in ("E1", "OFF", "ABIL", "OPT"):
        if name == "ABIL":
            _op(g, ctx, "shift", "on")
        rec, pressed, _ack, answered, seq = _press_dup(g, ctx, name)
        if name == "ABIL":
            _op(g, ctx, "shift", "off")
        recs[name] = rec
        answers[name] = judge_answered(pressed, answered, seq) if rec.get("forwarded") else (False, f"{name} forwarded nothing")
        if not rec.get("reached"):
            break
    lines = cb.new(g, at)
    GM.cancel_out(g, ctx)
    led.check("GM2-PATHS", *judge_paths(recs, answers, lines))


def _leg_off(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(LEG_ROWS["off"], why)
        return
    r1 = eq_press(g, ctx, "OFF_EMPTY")
    r2 = eq_press(g, ctx, "OFF_WEAPON")
    GM.cancel_out(g, ctx)
    led.check("GM2-OFF-EMPTY", *judge_stock_refusal(r1, captures=1))
    led.check("GM2-OFF-WEAPON", *judge_stock_refusal(r2))


def _leg_samerow(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-SAMEROW-99",), why)
        return
    rec = eq_press(g, ctx, "SAMEROW")
    GM.cancel_out(g, ctx)
    led.check("GM2-SAMEROW-99", *judge_samerow(rec))


def _leg_hold(g, led: cb.Ledger, ctx: dict) -> None:
    rows = LEG_ROWS["hold"]
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(rows, why)
        return
    rec = eq_press(g, ctx, "E1")
    t_press = time.time()                                 # THE HOLD'S CLOCK: the forward has happened when the press returns
    pressed = _settle(g, 0.1)
    if not rec.get("forwarded"):
        led.unreached(rows, f"the E1 forwarded nothing ({rec.get('why') or 'refused'})")
        GM.cancel_out(g, ctx)
        return
    if ctx["pulled"] != "nodrop":
        _op(g, ctx, "intent", "drop")
    _intent(g, ctx, "duplicate")
    held, dropped = [], None
    deadline = t_press + HOLD_PAST_S + 3.0
    while time.time() < deadline:
        s = snap(g.state)
        if int(_eq(s).get("pending", 0)) == 0:
            dropped = s
            break
        held.append(s)
        time.sleep(SAMPLE_S)
    dropped = dropped or snap(g.state)
    if ctx["pulled"] == "nodrop":
        _measure(ctx, rows, _last(dropped).get("result") == "applied")
    _ok, _w, ack = _intent(g, ctx, "duplicate")
    late = _settle(g, 0.6)
    GM.cancel_out(g, ctx)
    led.check("GM2-HOLD", *judge_hold(pressed, held, dropped, rec))
    led.check("GM2-LATE", *judge_late(dropped, late, ack, pressed=pressed))


def _leg_linkdown(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-LINKDOWN",), why)
        return
    if ctx["pulled"] != "nostale":
        GM._ns(g, "stale", 1)
    rec = eq_press(g, ctx, "E1")
    GM._ns(g, "stale", 0)
    if ctx["pulled"] == "nostale":
        _measure(ctx, "GM2-LINKDOWN", _d(rec.get("before") or {}, rec.get("after") or {}, "eq", "sent") == 1)
    GM.cancel_out(g, ctx)
    led.check("GM2-LINKDOWN", *judge_local(rec, BW.SA_LOCAL_LINK, None, words=BW.eq_line_rule(BW.SA_LOCAL_LINK)))


def _leg_wait(g, led: cb.Ledger, ctx: dict) -> None:
    """GM2-WAIT in THREE WINDOWS, each one pending entry and the press that must wait on it, walked IN PLACE so each wait lands inside
    HoldMs ([ff9mapkit netsync s180]: the first bench walked root -> another member's Equip between them and came 10.8 s after the
    forward, past the 3 s hold). Decision 12 (S180-DESIGN.md:176-186) and the row (:998) fix neither the order nor one shared window:
      W1 C's hat Off pending (from the root) -> D's body Off (L1 to Garnet) waits; the duplicate answers C;
      W2 C's body Off (R1 back) pending -> C's A1 (Cancel, Special to the Ability screen) waits (SA-after-EQ); the duplicate answers C;
      W3 C's A1 (in place on the support list) pending -> C's Optimize (Cancel, Special back to Equip) waits (EQ-after-SA); answered.
    Each wait's clock is its OWN window's forward; no cancel_out between windows; a short settle after each answer lets a deferred
    re-seat land (a press while C's re-seat waits is refused SaLocalFull, GM:5772 -- not the wait words)."""
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-WAIT",), why)
        return
    steps = []
    seq = _seq(snap(g.state))
    r = eq_press(g, ctx, "WAIT_C")
    t1 = time.time()                                        # [ff9mapkit netsync s180] each wait press is timed from its window's forward
    steps.append(("C's hat Off", r, "fwd", None))
    if r.get("forwarded"):
        rd = eq_press(g, ctx, "WAIT_D")
        steps.append(("D's body Off (L1, in place)", rd, "wait", time.time() - t1))
        _intent(g, ctx, "duplicate")
        ans = _answered(g, seq)
        steps.append(("the duplicate (C's hat)", {"reached": True}, "ans",                # the AWAITED seq, not any applied answer
                      _last(ans) == {"seq": int(seq), "kind": BW.GM_KIND_EQ_SET, "result": "applied"}))
        _settle(g, RESEAT_SETTLE_S)
        seq2 = _seq(snap(g.state))
        rb = eq_press(g, ctx, "WAIT_CB")
        t2 = time.time()
        steps.append(("C's body Off (R1, in place)", rb, "fwd", None))
        if rb.get("forwarded"):
            ra = sa_press_here(g, ctx, C_SLOT)
            steps.append(("C's A1 (Special to the Ability screen)", ra, "wait", time.time() - t2))
            _intent(g, ctx, "duplicate")
            ans2 = _answered(g, seq2)
            steps.append(("the duplicate (C's body)", {"reached": True}, "ans",
                          _last(ans2) == {"seq": int(seq2), "kind": BW.GM_KIND_EQ_SET, "result": "applied"}))
            _settle(g, RESEAT_SETTLE_S)
            if ra.get("reached"):
                seq3 = _seq(snap(g.state))
                r3 = sa_press_here(g, ctx, C_SLOT)
                t3 = time.time()
                steps.append(("C's A1 (now free, in place)", r3, "fwd", None))
                if r3.get("forwarded"):
                    rc = eq_press(g, ctx, "WAIT_C2")
                    steps.append(("C's Optimize (Special back to Equip)", rc, "wait", time.time() - t3))
                    _intent(g, ctx, "duplicate")
                    ans3 = _sa_answered(g, seq3)
                    la3 = _sa(ans3).get("last_answer") or {}
                    steps.append(("the duplicate (C's support ability)", {"reached": True}, "ans",
                                  la3.get("seq") == int(seq3) and la3.get("result") == "applied"))
    GM.cancel_out(g, ctx)
    led.check("GM2-WAIT", *judge_wait(steps))


def _leg_lever(g, led: cb.Ledger, ctx: dict) -> None:
    phases, notes = {}, []
    for kind in ("eq", "sa", "all"):
        _op(g, ctx, "apply", "on")
        okl, whyl = _op(g, ctx, *(("apply", "off") if kind == "all" else ("apply", "off", kind)))
        if not okl:
            notes.append(f"`apply off {kind}` refused: {whyl}")
            break
        ok, why, _s = _seat(g, ctx)
        if not ok:
            notes.append(f"{kind}: {why}")
            break
        out = {}
        seq = _seq(snap(g.state))
        r = eq_press(g, ctx, "E1")
        if r.get("forwarded"):
            _intent(g, ctx, "duplicate")
            out["eq"] = _last(_answered(g, seq)).get("result")
        else:
            out["eq"] = "lever" if (r.get("reached") and _d(r["before"], r["after"], "eq", "local_refusals") == 1
                                    and (r.get("line") or "") == BW.eq_line_rule(BW.SA_LEVER)) else f"other ({r.get('why') or r.get('line')})"
        seq = _seq(snap(g.state))
        a = sa_press_at(g, ctx, C_SLOT)
        if a.get("forwarded"):
            _intent(g, ctx, "duplicate")
            out["sa"] = (_sa(_sa_answered(g, seq)).get("last_answer") or {}).get("result")
        else:
            out["sa"] = "lever" if (a.get("reached") and _d(a["before"], a["after"], "refused", "count") == 1
                                    and (a.get("line") or "") == BW.sa_line_rule(BW.SA_LEVER)) else f"other ({a.get('why') or a.get('line')})"
        GM.cancel_out(g, ctx)
        phases[kind] = out
    _op(g, ctx, "apply", "on")
    ok, why = judge_lever(phases)
    led.check("GM2-LEVER", ok, why + (f"; {'; '.join(notes)}" if notes else ""))


def _leg_inv(g, led: cb.Ledger, ctx: dict) -> None:
    rows = LEG_ROWS["inv"]
    if GM._ready(g, ctx) is None:
        led.unreached(rows, f"no FieldHUD with control (ui {g.state.ui_state!r})")
        return
    equip, ewhy = own_equip(g, ctx)
    chars = party_chars(g.state)
    g.note(f"my party {chars}, my own equipment {equip} {ewhy}")
    k = 0
    for name in CASES:
        row = f"GM2-INV-{name}"
        made, mwhy = case_entry(name, chars, equip, ewhy=ewhy)
        if made is None:
            led.check(row, False, f"not reached: {mwhy}")
            continue
        okf, whyf = GM._frame(g, ctx, ctx["marker"])          # ONE CASE PER FRAME
        epoch = _sa(snap(g.state)).get("epoch", -1)
        if not okf or epoch in (None, -1):
            led.check(row, False, f"not reached: the bench frame ({whyf or 'no ring epoch drawn'})")
            continue
        before = snap(g.state)
        seq = crafted_seq(before, k)
        k += 1
        ok, why, ack = _intent(g, ctx, craft_hex(epoch, seq, *made))
        after = _settle(g)
        if not ok:
            led.check(row, False, f"not reached: `intent <hex>` refused: {why}")
            continue
        led.check(row, *judge_case(name, (made, None), before, after, ack))
        lv = ctx["pulled"] or ""
        if lv.startswith("check:") and name in _BY_CHECK.get(lv.split(":")[1], ()):
            _measure(ctx, row, check_measured(name, after, ack))


def _leg_trip(g, led: cb.Ledger, ctx: dict) -> None:
    rows = LEG_ROWS["trip"]
    if GM._ready(g, ctx) is None:
        led.unreached(rows, f"no FieldHUD with control (ui {g.state.ui_state!r})")
        return
    equip, ewhy = own_equip(g, ctx)
    k = parse_case(os.environ.get(TRIP_ENV, ""))
    if k is None:
        led.check("GM2-TRIP", False, f"not reached: no trip ids: {TRIP_ENV}=C@slot:id unset (an id this member can wear that the bag lacks)")
        led.check("GM2-ROLLBACK-BAG", False, "not reached: the trip never ran")
        return
    c, slot, item = k
    cur = (equip or {}).get(c)
    if cur is None or c not in party_chars(g.state)[1:4]:
        why = f"character {c} is not in bench slots 1-3 {party_chars(g.state)} or its slots are unread ({ewhy})"
        led.check("GM2-TRIP", False, f"not reached: {why}")
        led.check("GM2-ROLLBACK-BAG", False, f"not reached: {why}")
        return
    after = list(cur)
    after[slot] = item
    made = (c, 0, list(cur), after)
    if ctx["pulled"] != "nocheck":
        _op(g, ctx, "check", "off", "owned")
    okf, whyf = GM._frame(g, ctx, ctx["marker"])
    epoch = _sa(snap(g.state)).get("epoch", -1)
    if not okf or epoch in (None, -1):
        led.unreached(rows, f"the bench frame ({whyf or 'no ring epoch'})")
        return
    before = snap(g.state)
    ok, why, ack = _intent(g, ctx, craft_hex(epoch, crafted_seq(before), *made))
    after_s = _settle(g)
    _ok2, _w, probe = _intent(g, ctx, craft_hex(epoch, crafted_seq(before, 1), c, 0, cur, cur))
    if ctx["pulled"] == "nocheck":
        _measure(ctx, ("GM2-TRIP", "GM2-ROLLBACK-BAG"), bool(ack) and ack["last"] == "gone" and ack["writes"] == 0)
    else:
        _op(g, ctx, "check", "on")
    led.check("GM2-TRIP", *(judge_trip((made, None), before, after_s, ack, probe) if ok else (False, f"not reached: {why}")))
    if _bag_word(before, "host") is None and _bag_word(after_s, "host") is None:
        # [ff9mapkit netsync s180] the live s180 engine stamps host_fp only on the REAL host's section-12 build (NetSyncClient's
        # StampHostFp), never from the bench host's retained world, so on the S route the bag is unreadable: NOT RUN (CONFIGURATION),
        # out of both CAL sides (proof.exe gm2 carries the row's object-identity check; the stand-in, which publishes it, still judges)
        ctx.setdefault("skip_dyn", {})["GM2-ROLLBACK-BAG"] = ROLLBACK_BAG_UNREAD
        led.check("GM2-ROLLBACK-BAG", False, f"not run (configuration): {ROLLBACK_BAG_UNREAD} (the trip answered {(ack or {}).get('last')!r})")
    else:
        led.check("GM2-ROLLBACK-BAG", *judge_rollback_bag(before, after_s, bool(ack) and ack["last"] == "engine"))


def _leg_moon(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-MOON",), why)
        return
    r1, p1, _a1, a1, s1 = _press_dup(g, ctx, "MOON_OFF")
    off = judge_answered(p1, a1, s1) if r1.get("forwarded") else (False, f"the Off forwarded nothing ({r1.get('why')})")
    if off[0]:
        r2, p2, _a2, a2, s2 = _press_dup(g, ctx, "MOON_ON")
        on = judge_answered(p2, a2, s2) if r2.get("forwarded") else (False, f"the re-equip forwarded nothing ({r2.get('why')})")
    else:                                                   # [ff9mapkit netsync s180] the re-equip was never pressed: say so, not 'None'
        on = (False, "not reached: the Off did not judge applied, so the re-equip was never pressed")
    closed = GM.cancel_out(g, ctx)
    led.check("GM2-MOON", *judge_moon(off, on, closed))


# ---- the stand-in legs (COOP_EQ_STANDIN=1: the tests seed each one's condition on the fake through the seams below)
def standin_wide(g, ctx: dict) -> dict:
    """THE STAND-IN'S SEAM: put a slot above 65535 on the bench host -> {char, before (the guest's low 16 bits), after}; in game: None."""
    return None


def standin_capa(g, ctx: dict) -> dict:
    """THE STAND-IN'S SEAM: a bench PLAYER whose cur.capa differs from its basis -> {char, before, after (not owned), capa: () -> (cur, max)}."""
    return None


def _leg_staterow(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-STALEROW",), why)
        return
    rec = eq_press(g, ctx, "STALEROW")
    GM.cancel_out(g, ctx)
    led.check("GM2-STALEROW", *judge_staterow(rec))


def _leg_wide(g, led: cb.Ledger, ctx: dict) -> None:
    GM._frame(g, ctx, ctx["marker"])                      # the bench host first: the seam seeds ITS slot
    w = standin_wide(g, ctx)
    if w is None:
        led.check("GM2-WIDE", False, "not reached: no bench PLAYER wears an id above 65535 in game (the stand-in's seeded case)")
        return
    epoch = _sa(snap(g.state)).get("epoch", -1)
    before = snap(g.state)
    _ok, _w, ack = _intent(g, ctx, craft_hex(epoch, crafted_seq(before), w["char"], 0, w["before"], w["after"]))
    led.check("GM2-WIDE", *judge_wide(before, _settle(g), ack))


def _leg_capa(g, led: cb.Ledger, ctx: dict) -> None:
    GM._frame(g, ctx, ctx["marker"])                      # the bench host first: the seam seeds ITS capa
    w = standin_capa(g, ctx)
    if w is None:
        led.check("GM2-ROLLBACK-CAPA", False, "not reached: no bench PLAYER's cur.capa differs from its basis in game (the stand-in's case)")
        return
    _op(g, ctx, "check", "off", "owned")
    epoch = _sa(snap(g.state)).get("epoch", -1)
    capa0 = w["capa"]()
    _ok, _w, ack = _intent(g, ctx, craft_hex(epoch, crafted_seq(snap(g.state)), w["char"], 0, w["before"], w["after"]))
    _settle(g)
    _op(g, ctx, "check", "on")
    led.check("GM2-ROLLBACK-CAPA", *judge_capa(ack, capa0, w["capa"]()))


def _leg_viewonly(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, seated = _seat(g, ctx)
    if not ok:
        led.unreached(("GM2-VIEWONLY-EQ",), why)
        return
    seated = snap(g.state)
    char = (party_chars(g.state) + [-1] * 4)[M_SLOT]
    rec = eq_press(g, ctx, "E1") if _eq(seated).get("view_only") else {"reached": False, "why": "no view-only member"}
    GM.cancel_out(g, ctx)
    led.check("GM2-VIEWONLY-EQ", *judge_viewonly(seated, rec, char))


FNS_S = {"proof": _leg_proof, "headolder": _leg_headolder, "loop": _leg_loop, "swap": _leg_swap, "opt": _leg_opt, "ability": _leg_ability,
         "paths": _leg_paths, "off": _leg_off, "samerow": _leg_samerow, "hold": _leg_hold, "linkdown": _leg_linkdown, "wait": _leg_wait,
         "lever": _leg_lever, "inv": _leg_inv, "trip": _leg_trip, "moon": _leg_moon, "staterow": _leg_staterow, "wide": _leg_wide,
         "capa": _leg_capa, "viewonly": _leg_viewonly}


# ------------------------------------------------------------------------------------------------ the route
_EQUIP_SEEDED = "equip seeder: warped"


def _registered(g, field: int):
    try:
        return field in g.registered_fields()[0]
    except (HarnessError, AttributeError, OSError):
        return None


def equip_unregistered_why() -> str:
    return (f"the equip seeder {EQUIP_FIELD} is not registered (GMEQUIP -- deploy: py tools/deploy_field.py {EQUIP_TOML} --id {EQUIP_FIELD} "
            "--mod-folder FF9CustomMap, then relaunch)")


def seed_equip(g, *, back_to: int | None) -> str:
    """Through GMEQUIP (EQUIP_FIELD) when it is registered -- its entry gives the swap stock, the x99 shirts, the race piece, the Moonstone
    (worn by Garnet) and the Battle Boots (worn by Steiner) into my OWN bag and party, which the bench frame copies -- then to ``back_to``
    (None: stay PARKED on GMEQUIP: the busy leg's host). A one-line note, starting "equip seeder: warped" only when it ran."""
    reg = _registered(g, EQUIP_FIELD)
    if reg is None:
        return "equip seeder: the registrations could not be read -- the bag is not known seeded"
    if not reg:
        return f"equip seeder: {equip_unregistered_why()}"
    try:
        if g.state.field_id != EQUIP_FIELD:
            g.warp(EQUIP_FIELD)
        g.wait_frames(EQUIP_FRAMES)
        GM._close_window(g)
        if back_to is not None and back_to != EQUIP_FIELD:
            g.warp(back_to)
    except HarnessError as err:
        return f"equip seeder: the warp through {EQUIP_FIELD} failed ({str(err)[:160]}) -- the bag is not known seeded"
    return (f"{_EQUIP_SEEDED} through {EQUIP_FIELD} (GMEQUIP: swap stock, Leather Shirt x99, Straw Hat, Moonstone on Garnet, Battle Boots on "
            "Steiner)" + ("" if back_to is not None else "; PARKED there"))


def _route(g, field: int, *, label: str, park: bool = False) -> tuple:
    """newgame -> COOPPARTY -> GMBAG -> GMEQUIP -> ``field`` (or PARKED on GMEQUIP) -> encounters off. (ok, notes, equip_why)."""
    cb.provenance(g)
    g.note(label)
    g.newgame()
    g.note(cb.seed_party(g, back_to=GM.BAG_FIELD if _registered(g, GM.BAG_FIELD) else field))
    bag = GM.seed_bag(g, back_to=EQUIP_FIELD if _registered(g, EQUIP_FIELD) else field)
    g.note(bag)
    note = seed_equip(g, back_to=None if park else field)
    g.note(note)
    dest = EQUIP_FIELD if park and note.startswith(_EQUIP_SEEDED) else field
    if g.state.field_id != dest:
        g.warp(dest)
    try:
        g.no_encounters(True)
    except (HarnessError, AttributeError) as err:
        g.note(f"noencounter refused ({str(err)[:120]})")
    g.wait_frames(45)
    why = None if note.startswith(_EQUIP_SEEDED) else note.split("equip seeder: ", 1)[-1]
    return True, f"{bag}; {note}", why


def run(g, field: int | None = None):
    calibrate = cb.CALIBRATE
    legs = SOLO_LEGS or ()
    lever = lever_of(legs[0], LEVER_RAW) if calibrate and len(legs) == 1 else None
    route = route_of(legs)
    led = cb.Ledger(g, catalog(legs, lever, calibrate=calibrate), finals=("S180-R", "S180-HR", "S180-CAL"), width=DETAIL_W)
    ctx = {"calibrate": calibrate, "legs": legs, "lever": lever, "pulled": None, "new": False, "s180": False, "measured": {}, "marker": MARKER,
           "field": EQ_FIELD, "fade_ms": None, "stage": None, "own_seen": False, "bag_why": None, "equip_why": None, "held_lever": False,
           "peer": None, "peers": [], "ini_edited": False, "port": _env_int(PORT_ENV, DEFAULT_PORT, 1024, 65535)}
    first = "S180-H0" if route == "H" else "S180-K0" if route == "K" else "S180-INI"
    if not legs:
        led.check(first, False, f"COOP_EQ_LEG={_RAW_LEG!r} names no leg: one of {LEGS}")
        led.close("not launched: no leg named", final=True)
        return
    if route is None:
        led.check(first, False, f"COOP_EQ_LEG={_RAW_LEG!r} mixes routes (S, H, K): one route per launch")
        led.close("not launched: one route per launch", final=True)
        return
    if any(x in LEGS_STANDIN for x in legs) and os.environ.get(STANDIN_ENV) != "1":
        led.check(first, False, f"COOP_EQ_LEG={_RAW_LEG!r} names a stand-in leg ({list(LEGS_STANDIN)}): never an in-game launch "
                                f"({STANDIN_ENV}=1 is the offline tests' alone)")
        led.close("not launched: a stand-in leg", final=True)
        return
    if calibrate and len(legs) != 1:
        led.check("S180-CAL", False, f"EACH LEG NEEDS ITS OWN LAUNCH: COOP_CALIBRATE=1 needs COOP_EQ_LEG naming exactly one of {LEGS} "
                                     f"(got {_RAW_LEG!r}) -- nothing was launched")
        led.close("not launched: a calibration names exactly one leg", final=True)
        return
    if calibrate and LEVER_RAW is not None and lever is None:
        led.check("S180-CAL", False, f"COOP_EQ_LEVER={LEVER_RAW!r} is not leg {legs[0]!r}'s: one of {LEG_LEVERS[legs[0]] or '(none)'} -- "
                                     "nothing was launched")
        led.close("not launched: the lever is not this leg's", final=True)
        return
    try:
        {"H": _round_h, "K": _round_k}.get(route, _round_s)(g, led, ctx)
    except HarnessError as err:
        g.note(f"the leg raised: {str(err)[:400]}")
        led.close(f"the leg raised ({str(err)[:200]})")
    finally:
        try:
            _finish(g, led, ctx, legs, route)
        except HarnessError as err:
            print(f"[coop_guest_menu_eq] the finish raised: {str(err)[:300]}")
        led.close(final=True)


def _finish(g, led: cb.Ledger, ctx: dict, legs, route) -> None:
    g.note(f"Memoria.log archived: {cb.archive_log(g, 'guest-menu-eq')}")
    led.close()
    if route == "H":
        _release_h(g, led, ctx)
    elif route == "S":
        _release_s(g, led, ctx)
    if ctx.get("stage") is None:
        led.check("S180-CAL", False, "no engine stage was read (the run died before P0)")
        return
    pred = old_predicted(legs) if not ctx["s180"] else lever_predicted(legs[0], ctx["pulled"]) if ctx["pulled"] else ()
    pred = tuple(r for r in pred if r in led.catalog)
    needs = tuple(r for r in pred if r not in SETUP_S and r not in SETUP_H and r != "S180-P1")
    skip = {r: k for r, k in {**config_skip(legs), **(ctx.get("skip_dyn") or {})}.items() if r in led.catalog} if ctx["s180"] else {}
    eng = "s180" if ctx["s180"] else f"OLD (s{ctx.get('stage')})"
    g.note(f"S180-CAL: {eng}, legs {list(legs)}, lever {ctx['pulled']!r}: predicted reds {sorted(pred)}; not run (configuration) "
           f"{sorted(skip) or 'none'}")
    led.check("S180-CAL", *judge_cal_eq(led.failed() - {"S180-CAL"}, pred, ctx["measured"], needs, skip, ctx["pulled"]))


def _old_shape(st) -> bool:
    """OLD's shape (PURE): `guestmenu` with `host` but no `eq` (s179)."""
    gm = GM._gm(st)
    return "host" in gm and "eq" not in gm


def _stage_read(g, ctx: dict, st) -> None:
    ctx["new"] = cb.has(st, PROBE)
    ctx["stage"] = GM.stage_of(st)
    ctx["s180"] = ctx["stage"] >= 180


def _round_s(g, led: cb.Ledger, ctx: dict) -> None:
    en, fh = cb.ini_value(g, "Netsync", "Enabled"), cb.ini_value(g, "Netsync", "FollowHost")
    ini_ok = (en is None or str(en).strip() in ("0", "")) and fh is not None and str(fh).strip() == "1"
    led.check("S180-INI", ini_ok, f"[Netsync] Enabled {en!r}, FollowHost {fh!r}" + ("" if ini_ok else " -- write them BEFORE launch "
                                                                                      "(solo_ini.py): nothing was sent"))
    if not ini_ok:
        led.close("the install's ini refuses the bench (S180-INI)")
        return
    fade = cb.ini_value(g, "Interface", "FadeDuration")
    ctx["fade_ms"] = int(fade) if fade is not None and str(fade).strip().isdigit() else None
    _ok, notes, ctx["equip_why"] = _route(g, ctx["field"], label="s180: the guest's main menu, rung 2 (equipment) -- the solo bench"
                                          + (" -- CALIBRATION" if ctx["calibrate"] else ""))
    # [ff9mapkit netsync s180] my own equipment BEFORE the force: once the selftest role is up, a field entry writes no autosave
    ctx["own_equip"] = read_own_equip(g, ctx)
    if ctx["own_equip"][1]:
        g.note(ctx["own_equip"][1])
    okst, whyst = cb.try_ns(g, "selftest", 1)
    ns = g.state.netsync or {}
    ok = okst and bool(ns.get("selftest")) and bool(ns.get("forced"))
    led.check("S180-S0", ok and g.state.field_id == ctx["field"], (whyst or f"selftest={ns.get('selftest')!r} forced={ns.get('forced')!r}")
              + f"; on field {g.state.field_id}; {notes}")
    if not ok:
        led.close(f"the selftest role never came up -- {whyst}")
        return
    st = g.state
    _stage_read(g, ctx, st)
    g.note(f"engine stage: s{ctx['stage']} ({cb.stage_note(st)}); FadeDuration {ctx['fade_ms']!r} ms; marker {ctx['marker']}")
    led.check("S180-P0", *judge_probe(st))
    _p1(g, led, ctx)
    legs = ctx["legs"]
    if not ctx["s180"]:
        shape = _old_shape(st)
        rows = leg_rows(legs)
        _measure(ctx, rows, shape)
        if "proof" in legs:
            ww, sb, gmw, _where = GM.proof_wants(ctx["stage"])
            led.check("GM2-PROOF", *GM.judge_proof(cb.log_lines(g), ww, sb, BW.GUEST_MENU_PROOF_S180))
        led.unreached(rows, "OLD: no `netsync.guestmenu.eq` -- an engine before s180 (the s180 ops unknown: nothing sent); OLD's shape "
                            f"{'measured' if shape else 'NOT measured'}")
        return
    for leg in LEGS_S + LEGS_STANDIN:
        if leg in legs:
            g.note(f"== leg {leg}")
            if ctx["equip_why"] and leg not in ("proof", "headolder", "linkdown", "staterow", "wide", "capa", "viewonly"):
                led.unreached(LEG_ROWS[leg], f"the equip seeder: {ctx['equip_why']}")
                continue
            FNS_S[leg](g, led, ctx)
            GM._home(g, ctx)
            GM._ns(g, "bench", 1)


def _p1(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why = cb.try_ns(g, "bench", 1)
    st = cb.poll(g, lambda s: (s.netsync or {}).get("bench") is True, 3.0, "the field-gate bench") or g.state
    if not ok:
        led.check("S180-P1", False, f"`netsync bench 1` refused: {why}")
        return
    if not ctx["s180"]:
        okr, whyr = GM.judge_rest(st, GM.lever_defaults(180)) if ctx["new"] else (False, "OLD: no guestmenu block")
        led.check("S180-P1", okr, whyr + " -- OLD: the s180 levers `apply_mask` / `shift` / `frame_policy` are not published")
        return
    want = dict(BW.GUEST_MENU_LEVER_DEFAULTS_S180)
    note = ""
    lever = ctx["lever"]
    if ctx["calibrate"] and lever is not None:
        op = LEVER_OPS.get(lever)
        if op is None:
            ctx["pulled"] = lever
            note = f"; CALIBRATION `{lever}` (a leg-internal skip: nothing to read back)"
        else:
            okl, whyl = _op(g, ctx, *op)
            field_, word = LEVER_READ[lever]
            want[field_] = word
            want.update(GM.s180_lever_also(180, op))
            ctx["pulled"] = lever if okl else None
            note = f"; CALIBRATION `guestmenu {' '.join(op)}` {'pulled (held through the run)' if okl else 'REFUSED: ' + whyl}"
    st = cb.poll(g, lambda s: GM.judge_rest(s, want)[0], 3.0, "the guestmenu levers read back") or g.state
    ok, why = GM.judge_rest(st, want)
    led.check("S180-P1", ok, why + note)


def _release_s(g, led: cb.Ledger, ctx: dict) -> None:
    if "S180-R" not in led.catalog:
        return
    if ctx.get("s180"):
        GM._ns(g, "bench", 1)
        GM._gmop(g, ctx, "chip", "off")
    at = cb.mark(g)

    def extra(st):
        if not ctx.get("s180"):
            return True, "OLD: no s180 lever to read"
        return judge_release_s180(st)
    cb.release(g, led, "S180-R", expect_lines=(BW.LOG_GUESTMENU_RELEASED,) if ctx.get("s180") else (), at=at, extra=extra)
    if ctx.get("s180"):
        n = cb.count(cb.new(g, at), BW.LOG_GUESTMENU_RELEASED)
        if n != 1:
            led.check("S180-R", False, f"the release line {n} times (want once)")


# ------------------------------------------------------------------------------------------------ the H route
def host_values(port: int) -> dict:
    return {"Enabled": "1", "Role": "host", "RelayUrl": f"ws://127.0.0.1:{port}", "SessionCode": CODE, "GhostAs": "", "GuestSlots": "0"}


def peer_args(port: int, extra=()) -> list:
    return ["--port", str(port), "--status", "5", *[str(a) for a in extra]]


def start_peer(g, ctx: dict, name: str, extra=()) -> tuple:
    """SA.start_peer's recipe with this bench's code (one change: the old peer stopped, the port free again, the new one listening and
    dialled by the host)."""
    saved = SA.CODE
    SA.CODE = CODE
    try:
        return SA.start_peer(g, ctx, name, extra)
    finally:
        SA.CODE = saved


def _h_setup(g, led: cb.Ledger, ctx: dict, *, park: bool) -> bool:
    pb = SA._pb()
    if getattr(g, "instance", None) is None:
        led.check("S180-H0", False, "refused: no --instance root (the H legs write Role=host into an instance ROOT's Memoria.ini, never the "
                                    "shared install's)")
        return False
    if ctx["port"] in EXCLUDED_PORTS or ctx["port"] in (pb.OWNER_PORT, pb.WORLD_PORT):
        led.check("S180-H0", False, f"refused: {PORT_ENV}={ctx['port']} is another bench's port")
        return False
    free, why = pb.port_free(ctx["port"])
    if not free:
        led.check("S180-H0", False, f"refused: {why} -- nothing was edited")
        return False
    _ok, notes, ctx["equip_why"] = _route(g, ctx["field"], label="s180: the guest's main menu, rung 2 -- the host-crafted bench", park=park)
    g.note(notes)
    if park:
        ctx["field"] = g.state.field_id
    rd = SA._run_dir(g)
    p = pb.PeerProc("serve-guest", peer_args(ctx["port"]), log_path=rd / "coop_peer-idle.log", out_path=rd / "coop_peer-idle.out")
    p.start()
    ctx["peer"] = p
    ctx["peers"].append(p)
    if p.wait_for(pb.PEER["listening"], SA.LISTEN_S) is None:
        led.check("S180-H0", False, f"the idle peer never listened ({p.tail()}) -- nothing was edited")
        return False
    ctx["ini_edited"] = True
    try:
        bak = g.instance.netsync(host_values(ctx["port"]), backup_to=rd / "ini")
        g.note(f"the instance ini: [Netsync] {host_values(ctx['port'])} (backup {bak})")
    except Exception as err:                             # noqa: BLE001 - an ini write never kills the run
        led.check("S180-H0", False, f"the instance ini edit failed: {err!r}"[:400])
        return False
    g.warp(ctx["field"])
    conn = p.wait_for(pb.PEER["host_connected"], SA.CONNECT_S)
    ok = conn is not None and conn[2].group(1) == CODE
    led.check("S180-H0", ok, f"peer: {conn[1] if conn else 'no HOST connection: ' + p.tail(3)}")
    return ok


def _round_h(g, led: cb.Ledger, ctx: dict) -> None:
    legs = ctx["legs"]
    if not _h_setup(g, led, ctx, park="busy" in legs):
        led.close("not reached: S180-H0 (the host route) refused")
        return
    st = g.state
    _stage_read(g, ctx, st)
    led.check("S180-P0", *judge_probe(st))
    lever = ctx["lever"]
    if ctx["s180"] and ctx["calibrate"] and lever is not None and LEVER_OPS.get(lever):
        okl, whyl = _op(g, ctx, *LEVER_OPS[lever])
        ctx["pulled"] = lever if okl else None
        g.note(f"CALIBRATION `guestmenu {' '.join(LEVER_OPS[lever])}` on the HOST: {'pulled' if okl else 'REFUSED: ' + whyl}")
    if ctx["equip_why"]:
        led.unreached(leg_rows(legs), f"the equip seeder: {ctx['equip_why']}")
        return
    equip, ewhy = own_equip(g, ctx)
    if ewhy:
        g.note(ewhy)
    chars = party_chars(g.state)
    if "oldhost" in legs:
        _leg_oldhost(g, led, ctx, chars, equip)
    if "invh" in legs:
        _leg_invh(g, led, ctx, chars, equip)
    if "busy" in legs:
        _leg_busy(g, led, ctx, chars, equip)


def _peer_msgs(ctx: dict) -> list:
    p = ctx.get("peer")
    return [m for _t, m in p.lines()] if p is not None else []


def _e1_spec(chars, equip) -> tuple:
    """The crafted equip the H legs send: (char, before, after) -- COOP_EQ_H_E1=C@slot:id when set (e.g. 0@4:192, Zidane's accessory <- the
    Desert Boots: K1), else the host's first member re-sent as worn (an ALREADY: kind 2 still ROUTED, which is all GM2-OLDHOST asks; the
    busy leg then takes the hat Off instead, a change the host can apply)."""
    k = parse_case(os.environ.get("COOP_EQ_H_E1", ""))
    c = k[0] if k else next((x for x in chars if x is not None and int(x) >= 0), None)
    cur = (equip or {}).get(c)
    if c is None or cur is None:
        return None, f"no member / slots read ({chars}, {sorted(equip or {})})"
    after = list(cur)
    if k:
        after[k[1]] = k[2]
    return (c, cur, after), None


def _leg_oldhost(g, led: cb.Ledger, ctx: dict, chars, equip) -> None:
    made, why = _e1_spec(chars, equip)
    if made is None:
        led.check("GM2-OLDHOST", False, f"not reached: {why}")
        return
    c, cur, after = made
    before = snap(g.state)
    ok, whyp = start_peer(g, ctx, "oldhost", ["--intent-at", f"{INTENT_AT_S:g}", "--intent-eq",
                                              f"{c}:0:{','.join(map(str, cur))}>{','.join(map(str, after))}"])
    if not ok:
        led.check("GM2-OLDHOST", False, f"not reached: {whyp}")
        return
    ctx["peer"].wait_for(SA._RX_VERDICT, PEER_ANSWER_S)
    after_s = _settle(g, 0.3)
    msgs = _peer_msgs(ctx)
    if not ctx["s180"]:
        _measure(ctx, "GM2-OLDHOST", oldhost_measured(msgs, before, after_s))
    if ctx["pulled"] == "applyoffeq":
        v = peer_verdict(msgs)
        _measure(ctx, "GM2-OLDHOST", v is not None and v[1] == "lever")
        led.check("GM2-OLDHOST", False, f"LEVER `apply off eq`: the verdict {v}")
        return
    led.check("GM2-OLDHOST", *judge_oldhost(msgs, before, after_s, ctx["stage"]))


def _leg_invh(g, led: cb.Ledger, ctx: dict, chars, equip) -> None:
    for name in CASES:
        row = f"GM2-INV-{name}-H"
        args, (made, why) = h_intent_args(name, chars, equip)
        if made is None:
            led.check(row, False, f"not reached: {why}")
            continue
        before = snap(g.state)
        ok, whyp = start_peer(g, ctx, f"inv-{name.lower()}", args)
        if not ok:
            led.check(row, False, f"not reached: {whyp}")
            continue
        ctx["peer"].wait_for(SA._RX_VERDICT, PEER_ANSWER_S)
        after = _settle(g, 0.3)
        msgs = _peer_msgs(ctx)
        if not ctx["s180"]:
            _measure(ctx, row, oldhost_measured(msgs, before, after))
        led.check(row, *judge_case_h(name, (made, None), msgs, before, after))
        v = peer_verdict(msgs)
        if v is not None and v[1] == "applied":
            # [ff9mapkit netsync s180] a lever let this case APPLY on the live host (one host for all 11 cases, unlike S's one case per
            # frame): later cases on the same member must craft their `before` from the host's live slots, else the CAS (gate 7, GM:3343-3359,
            # ahead of the wearable and room gates) answers them `stale` -- the check:wearable cascade that reddened BAGFULL-H
            equip = {**(equip or {}), int(made[0]): [int(x) for x in made[3]]}
        lv = ctx["pulled"] or ""
        if lv.startswith("check:") and name in _BY_CHECK.get(lv.split(":")[1], ()):
            # a CAS answer (stale / already) is never 'the gate was skipped': only a verdict past the CAS that is not the gate's own code
            _measure(ctx, row, v is not None and v[1] not in (BW.sa_result_name_s180(CASES[name][0]), "stale", "already"))


def talk_merchant(g, ctx: dict) -> dict:
    """The host walks to GMEQUIP's Merchant and talks: -> {reached, why, ui} once its window is open (a talk scene). THE STAND-IN'S SEAM."""
    try:
        g.walk_to(*SHOP_AT, tolerance=60.0)
    except HarnessError as err:
        return {"reached": False, "why": f"the walk to the Merchant failed: {str(err)[:160]}", "ui": g.state.ui_state}
    g.walk("up", frames=6)
    g.press("confirm")
    st = cb.poll(g, lambda s: getattr(s, "dialog_open", False) or s.ui_state == "Shop", SCENE_S, "the Merchant's window")
    return {"reached": st is not None, "why": "" if st is not None else f"no window opened (ui {g.state.ui_state!r})",
            "ui": (st or g.state).ui_state}


def enter_shop(g, ctx: dict) -> dict:
    """Confirm through the Merchant's window into the shop list: -> {reached, why, ui}. THE STAND-IN'S SEAM."""
    for _ in range(4):
        if g.state.ui_state == "Shop":
            break
        g.press("confirm")
        cb.poll(g, lambda s: s.ui_state == "Shop", 1.5, "the shop list")
    st = g.state
    return {"reached": st.ui_state == "Shop", "why": "" if st.ui_state == "Shop" else f"no shop (ui {st.ui_state!r})", "ui": st.ui_state}


def leave_shop(g, ctx: dict) -> dict:
    """Cancel out of the shop to the HUD with control: -> {reached, why, ui}. THE STAND-IN'S SEAM."""
    for _ in range(6):
        st = g.state
        if st.ui_state == "FieldHUD" and st.control and not getattr(st, "dialog_open", False):
            break
        g.press("cancel")
        g.wait_frames(10)
    st = cb.poll(g, lambda s: s.ui_state == "FieldHUD" and s.control and not getattr(s, "dialog_open", False), SHOP_S, "the HUD again") \
        or g.state
    ok = st.ui_state == "FieldHUD" and bool(st.control)
    return {"reached": ok, "why": "" if ok else f"never back on the HUD (ui {st.ui_state!r})", "ui": st.ui_state}


def _busy_case(g, ctx: dict, name: str, spec: str) -> tuple:
    before = snap(g.state)
    ok, whyp = start_peer(g, ctx, name, ["--intent-at", "1", "--intent-eq", spec])
    if not ok:
        return None, before, before, whyp
    ctx["peer"].wait_for(SA._RX_VERDICT, PEER_ANSWER_S)
    after = _settle(g, 0.3)
    msgs = _peer_msgs(ctx)
    if not ctx["s180"]:                                    # OLD's shape on H: the live s179 host answers kind 2 `older`
        _measure(ctx, LEG_ROWS["busy"], oldhost_measured(msgs, before, after))
    return msgs, before, after, ""


def _leg_busy(g, led: cb.Ledger, ctx: dict, chars, equip) -> None:
    rows = LEG_ROWS["busy"]
    made, why = _e1_spec(chars, equip)
    if made is None:
        led.unreached(rows, why)
        return
    c, cur, after = made
    if after == cur:
        after = list(cur)
        after[1] = NO                                      # the hat Off: a change the host can apply after the shop closes
    spec = f"{c}:0:{','.join(map(str, cur))}>{','.join(map(str, after))}"
    if GM._ready(g, ctx) is None:
        led.unreached(rows, f"the host never had control on its HUD ({g.state.ui_state!r})")
        return
    talk = talk_merchant(g, ctx)
    msgs, b1, a1, w1 = _busy_case(g, ctx, "busy-scene", spec) if talk["reached"] else (None, {}, {}, talk["why"])
    led.check("GM2-BUSY-SCENE", *(judge_busy(talk, msgs, b1, a1) if msgs is not None else (False, f"not reached: {w1}")))
    shop = enter_shop(g, ctx)
    msgs2, b2, a2, w2 = _busy_case(g, ctx, "busy-shop", spec) if shop["reached"] else (None, {}, {}, shop["why"])
    shop_ok = judge_busy(shop, msgs2, b2, a2) if msgs2 is not None else (False, f"not reached: {w2}")
    back = leave_shop(g, ctx)
    msgs3, b3, a3, w3 = _busy_case(g, ctx, "busy-after", spec) if back["reached"] else (None, {}, {}, back["why"])
    after_ok = judge_busy(back, msgs3, b3, a3, "applied") if msgs3 is not None else (False, f"not reached: {w3}")
    led.check("GM2-BUSY-SHOP", shop_ok[0] and after_ok[0], f"in the shop: {shop_ok[1]}; after it closed: {after_ok[1]}")


def _release_h(g, led: cb.Ledger, ctx: dict) -> None:
    if "S180-HR" not in led.catalog:
        return
    for p in ctx.get("peers", ()):
        if p.how_ended is None:
            g.note(f"coop_peer ({p.log_path.name}): {p.stop()}")
    restored = None
    if ctx.get("ini_edited") and getattr(g, "instance", None) is not None:
        try:
            restored = g.instance.restore_ini()
        except Exception as err:                         # noqa: BLE001
            g.note(f"the ini restore failed: {err!r}"[:300])
    lev_ok, lev = True, "OLD: no s180 lever"
    if ctx.get("s180"):
        _op(g, ctx, "clear")
        st = cb.poll(g, lambda s: (GM._gm(s).get("lever") or {}) == BW.GUEST_MENU_LEVER_DEFAULTS_S180, 3.0, "the levers released") or g.state
        lev = GM._gm(st).get("lever")
        lev_ok = lev == BW.GUEST_MENU_LEVER_DEFAULTS_S180
    stopped = all(p.how_ended is not None for p in ctx.get("peers", ()))
    led.check("S180-HR", stopped and (not ctx.get("ini_edited") or restored is not None) and lev_ok,
              f"peers stopped {stopped}; ini restored {restored!r}; levers {lev}")


# ------------------------------------------------------------------------------------------------ the K route (calibration reads)
def k1_tables(g):
    """K1's tables off THIS install, read only (studies/field-coop/s180/k1_triage.load): (items, gems, learn, default) or None. THE
    STAND-IN'S SEAM."""
    try:
        sys.path.insert(0, str(REPO / "studies" / "field-coop" / "s180"))
        import k1_triage                                    # noqa: PLC0415
        return k1_triage.load(Path(g.game_path))
    except Exception as err:                                # noqa: BLE001 - a missing table is a named not-reached
        g.note(f"K1's tables unreadable: {err!r}"[:300])
        return None


def _round_k(g, led: cb.Ledger, ctx: dict) -> None:
    legs = ctx["legs"]
    _ok, notes, ctx["equip_why"] = _route(g, ctx["field"], label="s180: the K calibration reads (stock)")
    ok = g.state.field_id == ctx["field"] and not ctx["equip_why"]
    led.check("S180-K0", ok, f"on field {g.state.field_id}; {notes}")
    _stage_read(g, ctx, g.state)
    if not ok:
        led.unreached(leg_rows(legs), f"the route: {ctx['equip_why'] or 'not on the bench field'}")
        return
    if "k2" in legs:
        _leg_k2(g, led, ctx)
    if "k3" in legs:
        _leg_k3(g, led, ctx)


def _leg_k2(g, led: cb.Ledger, ctx: dict) -> None:
    lock = cb.ini_value(g, "Battle", "LockEquippedAbilities")
    ini_ok = lock is not None and str(lock).strip() == "1"
    led.check("K2-INI", ini_ok, f"[Battle] LockEquippedAbilities {lock!r} (want 1, written before launch: round_eq_guard.py lockini)")
    if not ini_ok:
        led.unreached(("K2-LOCK1", "K2-INSTRUMENT"), "the lock is not 1: nothing to read")
        return
    tables = k1_tables(g)
    tree, why = cb.extra_tree(g, field=ctx["field"])
    if tables is None or tree is None:
        led.unreached(("K2-LOCK1", "K2-INSTRUMENT"), why or "K1's tables unreadable")
        return
    items, _gems, learn, _default = tables
    led.check("K2-LOCK1", *judge_k2(tree, items, learn))
    bad, bwhy = judge_k2(tree, items, learn, drop=True)
    led.check("K2-INSTRUMENT", not bad, f"the perturbed judge reads {'GREEN (the instrument cannot fail)' if bad else 'red'}: {bwhy[:300]}")


def _k3_sample(st) -> dict:
    return {"control": bool(getattr(st, "control", False)), "ui": getattr(st, "ui_state", None), "gmode": getattr(st, "gmode", None),
            "t": time.time()}


def _leg_k3(g, led: cb.Ledger, ctx: dict) -> None:
    if GM._ready(g, ctx) is None:
        led.unreached(LEG_ROWS["k3"], f"no FieldHUD with control (ui {g.state.ui_state!r})")
        return
    g.press("menu")
    cb.poll(g, lambda s: s.ui_state == "MainMenu", GM.OPEN_S, "the own menu")
    menu = [_k3_sample(st) for st in cb.hold_for(g, 1.0)]
    GM.cancel_out(g, ctx)
    led.check("K3-MENU", *judge_k3_menu(menu))
    led.check("K3-INSTRUMENT", *judge_k3_instrument(menu))
    swirl = []
    try:
        g.send(f"battle {K3_BATTLE[0]} {K3_BATTLE[1]}", wait=False)
    except HarnessError as err:
        led.check("K3-SWIRL", False, f"not reached: the battle never started ({str(err)[:160]})")
        return
    t_end = time.time() + K3_WATCH_S
    while time.time() < t_end:
        s = _k3_sample(g.state)
        swirl.append(s)
        if s["gmode"] in (2, 4):
            break
        time.sleep(0.02)
    led.check("K3-SWIRL", *judge_k3_swirl(swirl))
    try:
        g.fight(policy=lambda s, slot: {"command": "Attack"}, timeout=120.0, max_turns=240)
    except (HarnessError, AttributeError):
        pass
