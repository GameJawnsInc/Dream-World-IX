"""s179 -- THE GUEST'S MAIN MENU, RUNG 1 (support abilities): THE SOLO (S) and HOST-CRAFTED (H) GM1 ROWS, and the OFFLINE (O) rows' tables.
[ff9mapkit netsync s179] studies/field-coop/S168-DESIGN.md decisions 22-30, the GM1 bench rows, "Grounding on the new base (s179)" (d) and
"As built (s179 W1 + review)": every GM1 row the table marks S (the forced selftest role: the bench host is a RETAINED COPY of the frame's
party -- G-29: no loopback transport, so the press reaches it through `guestmenu intent duplicate`) or H (this machine the HOST, coop_peer
serve-guest its crafted guest: `--intent-at S --intent C:+ids:-ids | --intent-hex`), one launch per leg (COOP_SA_LEG), each row naming its
OLD (the live s178 DLL: the `host` block absent, the s179 ops unknown), its NEW judge and its LEVER, so every row can fail. The D legs
(APPLY's guest half, STALE, PATHS-D, SLOT, IMPACT, REDRAW, CUT) are the duo's; GM1-RESTART is the two-PC sheet's.

[ff9mapkit netsync s180] GM2-REGRESS (S180-DESIGN.md 10.2): on an s180 engine (`guestmenu` carries `eq`, LAST) every GM1 row runs BY STAGE,
never weakened -- S179-P0 at the s180 sentinels and seventeen levers, S179-P1 / S179-R / S179-HR at the s180 defaults (a pulled `apply off`
reads apply_mask 0 too), GM1-PROOF at the s180 source's guest menu tallies. The s180 runner (round_eq_regress.sh) keeps the GMBAG-only route.

THE STAGE, read off the probe (coop_guest_menu.stage_of): `netsync.guestmenu.host` published = s179 (NEW, LEVER); absent = OLD (s178 -- the
s168 rung, its `guestmenu` with no `host` / `sa` block -- or older). On OLD NO s179 op (`apply`, `check`, `intent`) is EVER sent (the
s178 agent answers them with its usage line, so the bench gates them on the probe itself, `'host' in netsync.guestmenu`), every leg row
reads "not reached", and each leg MEASURES OLD's shape: the probe's `guestmenu` without `host` and `sa` (and, on s178, the guest menu
proof line at s168's tallies, never s179's).

THE ROUTE (S): coop_guest_menu's own (cb.setup: New Game -> the COOPPARTY seeder -> GM_FIELD 30801 -> encounters off -> the forced
selftest role; P1 `netsync bench 1`). Every seat is `guestmenu frame <marker>` then the REAL Menu key (coop_guest_menu._seat). THE BENCH
PARTY: slot 0 is the impostor (the first CharacterId NOT in my party, NetSyncClient.HarnessGuestMenuFrame), slots 1-3 my own members
(`netsync.dress.party`): a crafted entry names an in-party member by my slot-1 CharacterId and an out-of-party one by the HIGHEST id
not in my party (the impostor is the lowest). THE NEW-GAME LAW: a New-Game party has no support ability equipped, so a crafted entry's
`before` is [] -- MEASURED, never assumed: an answer `stale` names the law broken (the member's set was not empty).
THE ROUTE (H): the instance root's Memoria.ini [Netsync] Role=host on COOP_SA_PORT (coop_climb_anim_peer's recipe: --instance required,
the peer FIRST, the ini, a same-field re-warp, the peer's 'HOST game connected'); one serve-guest per case (a new connection is a new
transport: the host ledger starts over, G-20), `before` read by the peer off the host's section 1 by CharacterId (my `netsync.dress.party`
slot 0), the PARTY case through `--intent-hex` (the peer never sends for a character the host's section 1 lacks).
THE LAWS: coop_guest_menu's (THE PRE-INIT SAMPLE, THE ORDER SKEW, LIVE VERDICT vs LAST DRAWN, NEVER JUDGED WHILE SEATED); THE BENCH HOST
IS A COPY (every S apply lands on the retained copy, never the guest's own party -- the guest's fp is judged equal at the close);
ONE CASE PER FRAME (each crafted case re-arms the bench host with its own `guestmenu frame`, so a case a lever let apply never stales the
next); THE CAL RULE; NOT RUN (CONFIGURATION) -- on s179 (NEW and LEVER alike) a row whose operator knob is UNSET (COOP_SA_CASE_<NAME>
for a knob case, COOP_SA_TRIP, COOP_SA_H_ADD) still reads "not reached" (never a pass) but is out of the CAL's verdict -- neither an
unpredicted red nor a predicted one -- and named in its evidence; a lever whose every predicted row that class took calibrated nothing
(red, named). A malformed knob is not unset: its row is judged as before.

  setup  S179-INI the ini, READ-ONLY ([Netsync] Enabled 0 or absent + FollowHost 1, written BEFORE launch by solo_ini.py) -> S179-S0
         (newgame, the seeder, the bench field, encounters off, `netsync selftest 1` forced) -> S179-P0 (`netsync.guestmenu` LAST at
         BW.GUEST_MENU_SENTINELS_S179' keys, `host` and `sa` its last two, the fourteen levers at their defaults) -> S179-P1 (`netsync bench
         1`; the levers at rest -- or the CALIBRATION lever pulled and read back, held through the run). Final: S179-R (`reset`: the role
         released, 'guestmenu levers released (with the harness)' ONCE when a lever or a bench host was held, the fourteen levers at their
         defaults, the bench frame dropped, and -- G-42 -- the bench guest ring restarted: `sa.epoch` -1, `pending` 0). Every launch:
         S179-CAL (THE CAL RULE: exactly the predicted reds, each MEASURED).

THE S LEGS (OLD = the live s178; LEVER = what restores OLD or the row's mutant -- each pulled at P1 under COOP_CALIBRATE=1):
  proof   GM1-PROOF the proof block's last three lines IN ORDER: world walk (534 / 198) and the seat bracket (19 / 7) UNCHANGED, 'guest
          menu selftest: OK (520 rows, 319 mutants caught)' (DERIVED from the s179 source: $FF9_S179_CLONE carrying the s179 tag, else an
          s179 patch; else BW.GUEST_MENU_PROOF_S179), none FAIL. GM1-CODEC / GM1-LANE / GM1-WIPE the proof rows that carry them (the codec.*
          ring / section-13 rows; the lane.* rows on a bare NetSyncFrames, G-29; apply.wipe_survives_validate, G-33): each named in the
          source's Rows (else PROOF_ROWS' fallback) and the proof OK -- a FAIL naming a row of the family reddens that family. OLD: the
          s178 line reads 420 / 249. LEVER: none in game (a red proof is its own falsifier); offline the stand-in's guest_menu_proof_fail.
  loop    GM1-LOOP a seated A1 Confirm on the support list (coop_guest_menu's SITE_PLANS["A1"]: the bar's Equip, the first lit SA) FORWARDS
          one entry (sa.sent +1, pending 1, captures +1, refused +0, one 'sent to the host ... at A1' line); `guestmenu intent duplicate`
          ships the ring's bytes to the bench host: its ack '1 entry evaluated, 1 write pass', host.intents_rx / applied / apply_count +1,
          host.line 'Your partner ...' live; the reader resolves it: sa.last_answer {that seq, applied}, pending 0, reseats +1, buzzes +0;
          `impactful` +0 across the intent (GM1-IMPACT's S half: a remote apply never raises ImpactfulActionCount); at the close the GUEST's
          fp equal (the copy moved, never the guest). GM1-ONCE a second `intent duplicate`: '0 entries evaluated, 0 write passes', apply_count
          and intents_rx +0, the answer unchanged. GM1-PATHS an A2 Special on a lit row forwards exactly one more entry (sent +1, one 'at A2'
          line), answered by one more duplicate. LEVER `applyoff` (`guestmenu apply off`: applyMask b0 clear on the next bench frame -- the
          press refused LEVER at HEAD: refused +1, sent +0, the lever words).
  inv     GM1-INV-x crafted on the bench host (`guestmenu intent <hex>`, ONE CASE PER FRAME, before [] by THE NEW-GAME LAW): UNKNOWN (my
          slot-1 member + SA 200: `unknown`), PARTY (the highest CharacterId not in my party: `not_in_party`), and the operator's cases
          LEARNED (`not_learned`), STONES (`stones`), FORCED and HIDDEN (`not_allowed`), SHAPE (a two-hierarchy set: `shape`) -- each from
          COOP_SA_CASE_<NAME>=[C@]+ids:-ids (the ids are this party's: unset reads "not reached: no case ids"; THE MEMBER KNOB: an optional
          `C@` prefix names the CharacterId the case is crafted on instead of my slot-1 member -- it must sit in slots 1-3 on S, in the
          host's party on H, else "not reached" names it; e.g. SHAPE=3@+13,14:- crafts on Steiner in bench slot 3, since a New-Game Vivi
          has learned no SA. COOP_SA_TRIP and COOP_SA_H_ADD take the same prefix). Each: its own code on the ack and
          host.last_why, host.refused +1, applied +0, apply_count +0 (the host copy unchanged). GM1-GAP two crafted ALREADY entries at seq
          n and n+2: both evaluated (intents_rx +2), the gap line once (G-35). LEVER `check:<gate>` (`guestmenu check off <gate>`, ONE gate):
          that case's code is no longer the answer (known -> UNKNOWN, learned -> LEARNED, capacity -> STONES, allowed -> FORCED + HIDDEN,
          shape -> SHAPE). PARTY has no lever (gate 5's check-off skips the one-member term only, never a member that is not there).
  trip    GM1-TRIP `guestmenu check off capacity`, then a crafted over-capacity set (COOP_SA_TRIP=+ids, learned ids past max.capa):
          TW1/TW2 fire -- the TRIPPED line, answered `engine`, apply_count +1 (the write pass ran), applied +0 -- and THE WHOLE-SNAPSHOT
          ROLLBACK: a probe entry `before [] after []` answers `already` (the set is [] again). LEVER `nocheck` (the leg skips `check
          off capacity`: answered `stones`, nothing written).
  hold    GM1-HOLD an A1 forward, `intent drop`, `intent duplicate` (the host applies; its answer swallowed at the reader), then nothing:
          while pending every sample keeps pending 1 and reseats +0 (C keeps the toggled view, no frame re-seats it); past HoldMs (3 s)
          pending 0, hold_drops +1, buzzes +1 (G-40), the line 'Your change didn't reach your partner's game.', last_answer unresolved.
          GM1-LATE a second `intent duplicate` (the bench host's last intake again: answered from the ledger) within AnsLiveMs: the late
          APPLIED re-seats C (reseats +1), the line 'Your earlier change ... reached your partner's game after all.' (G-37, GUEST2-2).
          LEVER `nodrop` (no `intent drop`: the first answer resolves, no hold drop: both rows red). THE HOLD'S CLOCK is the PRESS (the
          moment sa_press returns: its forward has happened), never the leg's start -- the seat-to-list navigation alone takes ~5 s, and a
          deadline timed from before it ran out under HoldMs (the s179 bench's GM1-HOLD red). GM1-LATE reads "not reached: the hold never
          dropped" when hold_drops stayed +0 (no LateDrops record: the second answer is an on-time APPLIED, silent by the line rule).
  linkdown GM1-LINKDOWN seated, `netsync stale 1` (the bench's DebugLinkDead, G-33), an A1 confirm: refused locally (refused +1 at A1,
          last_site A1), sent +0, the link line's words; `stale 0` after. LEVER `nostale` (the press forwards: sent +1).
  viewonly GM1-VIEWONLY seated: every member `sa.view_only` names is view only -- its A1 press refused view_only (sent +0) with the
          view-only line. NOT AN S LEG (LEGS_S, round_sa_lib.sh S_LEGS): the bench frame copies this install's own sets, so no member's
          derivation differs on S and the leg could only read "not reached" -- an unpredicted red under THE CAL RULE. The positive case
          is the proof's view.* rows, the duo's, and the stand-in's: the leg and its judge stay (LEGS_STANDIN), run by name offline on
          the stand-in with a seeded view_only (an in-game launch that names it still reads "not reached", named).
          LEVER none in game (offline: no_member_check).

THE H LEGS (COOP_SA_LEG=apply|invh; --instance; COOP_SA_PORT, default 49263 -- never 49201 / 49231 / 49257):
  apply   GM1-APPLY-H the peer's `--intent-at 3 --intent <slot-0 char>:+<COOP_SA_H_ADD>:-`: the peer's 'INTENT sent' then 'INTENT
          answered: seq 1 -> applied'; the host: host.intents_rx / applied / apply_count +1, last_char the char, host.line live, and gone
          past HostLineMs (4 s). LEVER `applyoff` (the host's `guestmenu apply off`: answered `lever`, applied +0).
  invh    GM1-INV-<NAME>-H the S cases through the wire (the peer per case; `before` the host's own set): each answered its code, applied
          +0. LEVER `check:<gate>` as on S.

WHAT NO LEG HERE REACHES (named, not hidden): every D row (APPLY's guest half and its later presses refused locally, STALE, PATHS-D, SLOT,
IMPACT's host-role half, REDRAW, CUT) -- the duo extension; GM1-RESTART (the two-PC sheet; its offline halves are the proof's ledger rows);
GM1-CHAIN (proposed; a reopen inside the hold -- the stand-in's own row); GM1-LANE's 'across a bench battle' half (no transport on S).
IN-GAME UNKNOWNS each row reports rather than assumes: the case ids (COOP_SA_CASE_*, COOP_SA_TRIP, COOP_SA_H_ADD -- this party's
learned / forced / hidden ids and its max.capa: a wrong id reads its actual answer, named), THE NEW-GAME LAW, whether A1's first lit row
toggles ON or OFF (either is one forwarded entry), and VIEWONLY's positive case.
OFFLINE: tests/test_coop_guest_menu_sa_bench.py runs every S leg through the REAL Session on the s179 stand-in (fakegame's opt-in
`guestmenu_sa` rung; the support list's press through the stand-in's gm_sa_press seam, since it draws no screens): green, OLD on the s168
stand-in (no s179 op sent), each lever exactly LEVER_PREDICTED, each GUEST_MENU_SA_FAULTS fault exactly FAULT_REDS; the pure judges red
on each wrong shape (the H judges included).

PRECONDITIONS (THE OPERATOR'S): the s179 DLL deployed (nothing here deploys); controllers OFF, nobody at the keyboard; GM_FIELD
registered; [Netsync] Enabled 0 + FollowHost 1 written BEFORE an S launch (solo_ini.py); an H launch through --instance; never under a
running test suite; close the game after a lab.

    py <scratchpad>/solo_ini.py s179-sa -- COOP_SA_LEG=loop py tools/play.py studies/test-harness/scenarios/coop_guest_menu_sa.py --field 30801
    COOP_CALIBRATE=1 COOP_SA_LEG=<leg> [COOP_SA_LEVER=<lever>]   (the same command: OLD on s178, LEVER on s179)
    COOP_SA_LEG=apply py tools/play.py --instance <root> studies/test-harness/scenarios/coop_guest_menu_sa.py   (an H leg)
"""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _coop_battle as cb                                  # noqa: E402 - the shared bench helpers beside this file
import coop_guest_menu as GM                               # noqa: E402 - rung 0's route, seat, press and judges (never copied)

HarnessError = cb.HarnessError
BW = GM.BW


def _env_int(name: str, default: int, lo: int = 1, hi: int = 65535) -> int:
    raw = str(os.environ.get(name, "") or "").strip()
    return int(raw) if raw.isdigit() and lo <= int(raw) <= hi else default


# ------------------------------------------------------------------------------------------------ the bench's facts
PROBE = GM.PROBE
SA_FIELD = _env_int("COOP_SA_FIELD", GM.GM_FIELD)
MARKER = _env_int("COOP_SA_MARKER", 9, 1, 9998)
PORT_ENV = "COOP_SA_PORT"
DEFAULT_PORT = 49263                                  # never pb.OWNER_PORT (49201), WORLD_PORT (49231) nor climb's 49257
CODE = "ff9-SA179BEN"                                 # a bench SessionCode (GenerateSessionCode's shape: "ff9-" + 8)
UNKNOWN_SA = 200                                      # an id no install's ff9abil tables hold (gate 6: both tables; SA ids are 0..63)
CHAR_MAX = 11                                         # CharacterId's twelve stock characters
INTENT_AT_S = 3.0                                     # the peer's `--intent-at`: after the host's first frames
ANSWER_S = 4.0                                        # an `intent` -> its answer read (the next frame's reader)
HOLD_PAST_S = (BW.GM_HOLD_MS + 800) / 1000.0          # past HoldMs: the hold has dropped
SAMPLE_S = 0.4
ACK_S = 3.0                                           # an `intent` op's answer -> its ack line read back off Memoria.log
LINE_PAST_S = (BW.GM_HOST_LINE_MS + 800) / 1000.0     # past HostLineMs: the host line is gone
PEER_ANSWER_S = 25.0
LISTEN_S, CONNECT_S, REBIND_S = 10.0, 45.0, 30.0
DETAIL_W = 1400

LEGS_S = ("proof", "loop", "inv", "trip", "hold", "linkdown")
#: not an S leg: on S the bench frame copies this install's sets, so no member is view only and the leg can only read "not reached" -- its
#: positive case is the proof's view.* rows, the duo's and the stand-in's (this leg, by name, on the stand-in with a seeded view_only)
LEGS_STANDIN = ("viewonly",)
LEGS_H = ("apply", "invh")
LEGS = LEGS_S + LEGS_STANDIN + LEGS_H

#: THE CASES (GM1-INV-x): name -> (the code it answers, the `check off` word that skips its gate or None, how its entry is crafted). "unknown"
#: and "party" are built here; "knob" cases read COOP_SA_CASE_<NAME> (+ids:-ids: this party's ids, unknowable to the bench)
CASES = {
    "UNKNOWN": (BW.SA_UNKNOWN, "known", "unknown"),
    "PARTY": (BW.SA_NOT_IN_PARTY, None, "party"),
    "LEARNED": (BW.SA_NOT_LEARNED, "learned", "knob"),
    "STONES": (BW.SA_STONES, "capacity", "knob"),
    "FORCED": (BW.SA_NOT_ALLOWED, "allowed", "knob"),
    "HIDDEN": (BW.SA_NOT_ALLOWED, "allowed", "knob"),
    "SHAPE": (BW.SA_SHAPE, "shape", "knob"),
}
CASE_ENV = "COOP_SA_CASE_{}"
TRIP_ENV = "COOP_SA_TRIP"
H_ADD_ENV = "COOP_SA_H_ADD"

#: the proof rows each family row stands on (the s179 source's Rows -- PROOF_ROWS is the fallback when no s179 source is reachable;
#: tests pin it to the source)
PROOF_ROWS = {
    "GM1-CODEC": ("codec.s179_constants", "codec.ring_roundtrip", "codec.ring_refusals", "codec.ring_cap_boundary", "codec.answers_roundtrip",
                  "codec.s168_reader_skips_13", "codec.s168_policy_b1_ignored", "codec.order_13_before_7"),
    "GM1-LANE": ("lane.collect_after_state", "lane.accept_then_get", "lane.stale_null", "lane.clear_keeps_out_nulls_in", "lane.type9_dropped",
                 "lane.unused_is_s178"),
    "GM1-WIPE": ("apply.wipe_survives_validate",),
}
PROOF_FAMILY = {"GM1-CODEC": ("codec.",), "GM1-LANE": ("lane.",), "GM1-WIPE": ("apply.wipe",)}

LEG_ROWS = {
    "proof": ("GM1-PROOF", "GM1-CODEC", "GM1-LANE", "GM1-WIPE"),
    "loop": ("GM1-LOOP", "GM1-ONCE", "GM1-PATHS"),
    "inv": tuple(f"GM1-INV-{c}" for c in CASES) + ("GM1-GAP",),
    "trip": ("GM1-TRIP",),
    "hold": ("GM1-HOLD", "GM1-LATE"),
    "linkdown": ("GM1-LINKDOWN",),
    "viewonly": ("GM1-VIEWONLY",),
    "apply": ("GM1-APPLY-H",),
    "invh": tuple(f"GM1-INV-{c}-H" for c in CASES),
}
SETUP_S = {
    "S179-INI": "the install's Memoria.ini, READ-ONLY: [Netsync] Enabled 0 or absent and FollowHost 1 (solo_ini.py, written BEFORE launch)",
    "S179-S0": "newgame, the COOPPARTY seeder, the bench field, encounters off, `netsync selftest 1` forced",
    "S179-P0": "`netsync.guestmenu` netsync's LAST key at BW.GUEST_MENU_SENTINELS_S179' keys in order (`host` and `sa` last, every nested "
               "block too), the fourteen levers at their defaults, caps.own the stage's word",
}
SETUP_H = {
    "S179-H0": "--instance, a free bench port, the peer FIRST, the instance ini [Netsync] Role=host on it, the same-field re-warp: the peer's "
               "'HOST game connected' on the bench code",
    "S179-P0": SETUP_S["S179-P0"],
}
P1_TEXT = "`netsync bench 1` accepted, the fourteen guestmenu levers at their defaults"
ROWS = {
    "GM1-PROOF": "the proof block's last three lines in order -- world walk (534 / 198), seat bracket (19 / 7), guest menu (520 / 319, the "
                 "s179 source's) -- none FAIL",
    "GM1-CODEC": "the proof OK and its codec rows (the ring, section 13, the s168 reader skipping 13, the order law) in the s179 source",
    "GM1-LANE": "the proof OK and its lane rows (the type-8 lane on a bare NetSyncFrames, G-29) in the s179 source",
    "GM1-WIPE": "the proof OK and apply.wipe_survives_validate (G-33: ValidateSupportAbility keeps the applied set) in the s179 source",
    "GM1-LOOP": "a seated A1 confirm forwards one entry (sent +1, pending 1, captures +1, refused +0, one 'sent ... at A1' line); `intent "
                "duplicate`: 1 evaluated, 1 write pass, host intents_rx / applied / apply_count +1, the host line; answered applied (pending "
                "0, reseats +1, buzzes +0); impactful +0 across the intent; the guest's fp equal at the close",
    "GM1-ONCE": "a second `intent duplicate`: 0 evaluated, 0 write passes, apply_count and intents_rx +0, the answer unchanged",
    "GM1-PATHS": "an A2 Special forwards exactly one more entry (sent +1, one 'sent ... at A2' line), answered applied by one duplicate",
    "GM1-GAP": "two crafted ALREADY entries at seq n and n+2: both evaluated (intents_rx +2), the gap line once",
    "GM1-TRIP": "`check off capacity` + a crafted over-capacity set: the TRIPPED line, answered engine, apply_count +1, applied +0; the "
                "whole-snapshot rollback: a probe `before [] after []` answers already",
    "GM1-HOLD": "an A1 forward, `intent drop`, `intent duplicate`: pending 1 and reseats +0 while held; past HoldMs pending 0, hold_drops +1, "
                "buzzes +1, the didn't-reach line, last_answer unresolved",
    "GM1-LATE": "after the hold's drop, a second `intent duplicate` inside AnsLiveMs: the late APPLIED re-seats (reseats +1) with the "
                "reached-after-all line",
    "GM1-LINKDOWN": "under `netsync stale 1` an A1 confirm is refused locally (refused +1 at A1), sent +0, the link line's words",
    "GM1-VIEWONLY": "every member sa.view_only names: its A1 press refused view_only, sent +0, the view-only line",
    "GM1-APPLY-H": "the peer's intent answered applied; the host's intents_rx / applied / apply_count +1, last_char the char, host.line live "
                   "then gone past HostLineMs",
}
for _c, (_code, _word, _kind) in CASES.items():
    ROWS[f"GM1-INV-{_c}"] = (f"crafted {_c.lower()} case on the bench host: answered {BW.sa_result_name(_code)} (the ack and host.last_why), "
                             "host.refused +1, applied +0, apply_count +0")
    ROWS[f"GM1-INV-{_c}-H"] = (f"the peer's {_c.lower()} case through the wire: answered {BW.sa_result_name(_code)}, the host's refused +1, "
                               "applied +0, apply_count +0")
FINAL_S = {"S179-R": "`reset` releases the role and every guestmenu lever (the release line once when one was held); the fourteen levers at "
                     "their defaults, the bench frame dropped, the bench guest ring restarted (sa.epoch -1, pending 0)"}
FINAL_H = {"S179-HR": "the peer stopped, the instance ini put back, the host's levers released (`guestmenu clear`): the fourteen at their "
                      "defaults"}
CAL_TEXT = ("THE CAL RULE: exactly the predicted reds (OLD on s178: the setup's and every leg row; a lever on s179: LEVER_PREDICTED; NEW: "
            "none), each predicted row MEASURING its shape")

#: [calibration] the levers per leg (COOP_SA_LEVER; unset = the leg's first), their ops (None = a leg-internal skip), what each predicts red
CHECK_LEVERS = tuple(f"check:{w}" for w in ("known", "learned", "capacity", "allowed", "shape"))
LEG_LEVERS = {"proof": (), "loop": ("applyoff",), "inv": CHECK_LEVERS, "trip": ("nocheck",), "hold": ("nodrop",), "linkdown": ("nostale",),
              "viewonly": (), "apply": ("applyoff",), "invh": CHECK_LEVERS}
LEVER_OPS = {"applyoff": ("apply", "off"), "nocheck": None, "nodrop": None, "nostale": None,
             **{lv: ("check", "off", lv.split(":")[1]) for lv in CHECK_LEVERS}}
LEVER_READ = {"applyoff": ("apply", "off"), **{lv: ("check", lv.split(":")[1]) for lv in CHECK_LEVERS}}
_BY_CHECK = {w: tuple(c for c, (_code, word, _k) in CASES.items() if word == w) for w in ("known", "learned", "capacity", "allowed", "shape")}
LEVER_PREDICTED = {
    ("loop", "applyoff"): ("GM1-LOOP", "GM1-ONCE", "GM1-PATHS"),
    ("trip", "nocheck"): ("GM1-TRIP",), ("hold", "nodrop"): ("GM1-HOLD", "GM1-LATE"), ("linkdown", "nostale"): ("GM1-LINKDOWN",),
    ("apply", "applyoff"): ("GM1-APPLY-H",),
    **{("inv", f"check:{w}"): tuple(f"GM1-INV-{c}" for c in cs) for w, cs in _BY_CHECK.items()},
    **{("invh", f"check:{w}"): tuple(f"GM1-INV-{c}-H" for c in cs) for w, cs in _BY_CHECK.items()},
}
#: [calibration] OLD on s178: the setup rows that read red there
OLD_SETUP_RED_S = ("S179-P0", "S179-P1")
OLD_SETUP_RED_H = ("S179-P0",)
MEASURE = {
    "old": "the probe's `guestmenu` without the `host` and `sa` blocks (s178 or older): no s179 op sent",
    "applyoff": "the press refused LEVER at HEAD (refused +1, sa.sent +0) -- on H the peer's answer `lever`",
    "check": "the case answered something other than its own code (its gate skipped)",
    "nocheck": "the over-capacity set answered stones, nothing written (apply_count +0)",
    "nodrop": "the first answer resolved the entry (last_answer applied), no hold drop",
    "nostale": "the press forwarded (sa.sent +1)",
}
#: the stand-in's GUEST_MENU_SA_FAULTS -> exactly the S rows each turns red, by leg (tests pin it). A fault whose row is a D / two-PC row
#: reddens no S row (cas_skipped: STALE; no_epoch_reset / fresh_unseeded: RESTART -- the bench's first crafted seq is 1 either way;
#: redraw_off: REDRAW;
#: reseat_any_frame / no_reseat_wait_check / void_not_late: no S route frames without section 12 or restarts the bench host; no_chain_check:
#: CHAIN; rollback_keeps_forced / _category: no SA feature fires on a stones trip)
FAULT_REDS = {
    "cas_skipped": {}, "no_epoch_reset": {}, "redraw_off": {}, "fresh_unseeded": {}, "reseat_any_frame": {},
    "no_chain_check": {}, "rollback_keeps_forced": {}, "rollback_keeps_category": {}, "no_reseat_wait_check": {}, "void_not_late": {},
    "impactful_on_apply": {"loop": ("GM1-LOOP",)},                       # GM1-IMPACT's S half rides LOOP: impactful +1 across the intent
    # the impostor's CharacterId (the first not in my party: past the four seats in practice) indexes no seat by slot: not_in_party, and
    # ONCE (no first applied answer) and PATHS (A2's entry for the same member) follow it
    "slot_index_decoder": {"loop": ("GM1-LOOP", "GM1-ONCE", "GM1-PATHS")},
    "no_hold_expiry": {"hold": ("GM1-HOLD", "GM1-LATE")},                # no drop: no late window either
    "send_while_down": {"linkdown": ("GM1-LINKDOWN",)},
    "no_member_check": {"viewonly": ("GM1-VIEWONLY",)},
    "once_ledger_off": {"loop": ("GM1-ONCE",)},
    "tripwire_off": {"trip": ("GM1-TRIP",)},
    "capture_one_path": {"loop": ("GM1-PATHS",)},
    "gap_waits": {"inv": ("GM1-GAP",)},
    "late_ignored": {"hold": ("GM1-LATE",)},
    "refusal_silent": {"hold": ("GM1-HOLD",)},                           # the hold's drop is a refusal: its 102 (G-40)
    "late_line_silent": {"hold": ("GM1-LATE",)},
    "close_leaves_sa_line": {},                                          # GM1-CUT is the duo's cut leg: no S leg closes on a cut
    "release_keeps_ring": {leg: ("S179-R",) for leg in ("loop", "inv", "trip", "hold", "linkdown", "viewonly")},   # a frame retained
}


def _legs(raw) -> tuple | None:
    names = [p.strip() for p in str(raw or "").lower().split(",") if p.strip()]
    picked = tuple(x for x in LEGS if x in names)
    return picked or None


_RAW_LEG = os.environ.get("COOP_SA_LEG", "loop")
SOLO_LEGS = _legs(_RAW_LEG)
LEVER_RAW = (os.environ.get("COOP_SA_LEVER") or "").strip().lower() or None


def lever_of(leg: str, raw):
    levers = LEG_LEVERS.get(leg, ())
    if raw is None:
        return levers[0] if levers else None
    return raw if raw in levers else None


def is_h(legs) -> bool:
    return bool(legs) and all(x in LEGS_H for x in legs)


def leg_rows(legs) -> tuple:
    return tuple(r for leg in LEGS if leg in legs for r in LEG_ROWS[leg])


def catalog(legs, lever=None, *, calibrate: bool = False) -> dict:
    h = is_h(legs)
    c = dict(SETUP_H if h else SETUP_S)
    if not h:
        c["S179-P1"] = P1_TEXT + (f" -- and the CALIBRATION lever `{lever}` pulled and read back (held through the run)"
                                  if calibrate and lever else "")
    c.update({r: ROWS[r] for r in leg_rows(legs)})
    c.update(FINAL_H if h else FINAL_S)
    c["S179-CAL"] = CAL_TEXT
    return c


def old_predicted(legs) -> tuple:
    """OLD (PURE): s178 -- the setup's and every leg row."""
    return (OLD_SETUP_RED_H if is_h(legs) else OLD_SETUP_RED_S) + leg_rows(legs)


def lever_predicted(leg: str, lever) -> tuple:
    return tuple(LEVER_PREDICTED.get((leg, lever), ())) if lever else ()


def config_skip(legs, env=None) -> dict:
    """NOT RUN (CONFIGURATION) (PURE): {row: the unset knob} for each of ``legs``' rows whose operator knob is UNSET (missing or blank) --
    a knob case's COOP_SA_CASE_<NAME> (inv / invh), COOP_SA_TRIP (trip), COOP_SA_H_ADD (apply). A malformed knob is NOT unset (its row
    reads its own "not reached" and stays in the verdict); the built cases (UNKNOWN, PARTY) have no knob."""
    env = os.environ if env is None else env

    def unset(k):
        return not str(env.get(k) or "").strip()
    out = {}
    for name, (_code, _word, kind) in CASES.items():
        k = CASE_ENV.format(name)
        if kind == "knob" and unset(k):
            if "inv" in legs:
                out[f"GM1-INV-{name}"] = k
            if "invh" in legs:
                out[f"GM1-INV-{name}-H"] = k
    if "trip" in legs and unset(TRIP_ENV):
        out["GM1-TRIP"] = TRIP_ENV
    if "apply" in legs and unset(H_ADD_ENV):
        out["GM1-APPLY-H"] = H_ADD_ENV
    return out


def judge_cal_sa(failed, predicted, measured: dict, needs, skip: dict, pulled=None) -> tuple:
    """S179-CAL (PURE): coop_guest_menu.judge_cal with NOT RUN (CONFIGURATION) -- ``skip``'s rows are out of both the reds and the
    predicted set (and ``needs``), named in the evidence; a pulled lever whose every predicted row ``skip`` took calibrated nothing (red)."""
    skip = dict(skip or {})
    named = ", ".join(f"{r} ({k} unset)" for r, k in sorted(skip.items())) or "none"
    pred_all = tuple(predicted)
    pred = tuple(r for r in pred_all if r not in skip)
    if pulled and pred_all and not pred:
        return False, f"nothing calibrated: every predicted row {sorted(pred_all)} not run (configuration: {named})"
    ok, why = GM.judge_cal(set(failed) - set(skip), pred, measured, tuple(r for r in needs if r not in skip))
    return ok, f"{why}; not run (configuration): {named}"


def stage_s179(st) -> bool:
    """THE STAGE (PURE): `'host' in netsync.guestmenu` -- every s179 op is gated on it."""
    return GM.stage_of(st) >= 179


# ------------------------------------------------------------------------------------------------ the pure readers
_n, _d, snap = GM._n, GM._d, GM.snap


def _sa(s: dict) -> dict:
    return _n(s, "sa", default={}) or {}


def _host(s: dict) -> dict:
    return _n(s, "host", default={}) or {}


def _last(s: dict) -> dict:
    return _sa(s).get("last_answer") or {}


def _line(s: dict):
    return (_n(s, "line", default={}) or {}).get("text")


_RX_ACK = re.compile(r"guestmenu intent (duplicate|<hex>) -- (\d+) B through the real decoder into the bench host's copy: (\d+) "
                     r"entr(?:y|ies) evaluated, (\d+) write pass(?:es)? \(guest epoch (\d+), through (\d+), last (\w+)\)")


def intent_acks(lines) -> list:
    """The `guestmenu intent` acks in ``lines``: [{dup, bytes, evaluated, writes, epoch, through, last}]."""
    out = []
    for ln in lines:
        m = _RX_ACK.search(ln)
        if m:
            out.append({"dup": m.group(1) == "duplicate", "bytes": int(m.group(2)), "evaluated": int(m.group(3)),
                        "writes": int(m.group(4)), "epoch": int(m.group(5)), "through": int(m.group(6)), "last": m.group(7)})
    return out


def sent_lines(lines, site: str) -> list:
    return GM.sa_sent_lines(lines, site)


_RX_IDS = re.compile(r"(?:(\d+)@)?\+([\d,]*):-([\d,]*)")


def parse_ids(text):
    """`[C@]+ids:-ids` (each list comma-separated, either may be empty) -> (add, remove), else None. The optional `C@` prefix names the
    member (a CharacterId) the entry is crafted on -- read by ids_member; absent, the leg's own default member."""
    m = _RX_IDS.fullmatch(str(text or "").strip())
    if not m or (m.group(1) is not None and int(m.group(1)) > CHAR_MAX):
        return None
    return tuple(int(x) for x in m.group(2).split(",") if x), tuple(int(x) for x in m.group(3).split(",") if x)


def ids_member(text):
    """The `C@` prefix of a well-formed `[C@]+ids:-ids` knob (a CharacterId 0..CHAR_MAX), else None (no prefix, or malformed)."""
    m = _RX_IDS.fullmatch(str(text or "").strip())
    if not m or m.group(1) is None:
        return None
    c = int(m.group(1))
    return c if 0 <= c <= CHAR_MAX else None


def case_ids(name: str, env=None):
    """A knob case's (add, remove) from COOP_SA_CASE_<NAME>, else None (unset or malformed)."""
    env = os.environ if env is None else env
    return parse_ids(env.get(CASE_ENV.format(name), ""))


def case_member(name: str, env=None):
    """A knob case's named member (the `C@` prefix of COOP_SA_CASE_<NAME>), else None."""
    env = os.environ if env is None else env
    return ids_member(env.get(CASE_ENV.format(name), ""))


def pick_member(named, pool, default):
    """(the member a crafted entry names, why-not): ``named`` (a knob's `C@`) when it is in ``pool`` (the seats that may hold it), else
    (None, why); no ``named``: ``default``."""
    if named is None:
        return default, None
    if named in [int(x) for x in pool if x is not None]:
        return named, None
    return None, f"the named member {named}@ is not in the seats {list(pool)}"


def party_chars(st) -> list:
    """My own party's CharacterIds (`netsync.dress.party`; -1 = an empty slot)."""
    p = cb.path(st, "netsync.dress.party")
    return [int(x) for x in p] if isinstance(p, list) else []


def in_party_char(chars):
    """THE BENCH PARTY's in-party member a crafted case names: my slot-1 member (slots 1-3 ride the bench frame as they are; slot 0 is the
    impostor's), else the next present one; None when slots 1-3 are empty."""
    return next((c for c in list(chars)[1:4] if c is not None and int(c) >= 0), None)


def out_of_party_char(chars):
    """A CharacterId the bench frame cannot hold: the highest not in my party (the impostor is the LOWEST such id)."""
    mine = {int(c) for c in chars if c is not None and int(c) >= 0}
    free = [c for c in range(CHAR_MAX + 1) if c not in mine]
    return free[-1] if len(free) >= 2 else None


def craft_hex(epoch: int, seq: int, char: int, before, after) -> str:
    """One kind-1 SA_SET entry in a type-8 ring (BW.gm_write_ring): the `guestmenu intent <hex>` / `--intent-hex` payload."""
    return BW.gm_write_ring(int(epoch) & 0xFFFF, [BW.gm_ring_entry(int(seq) & 0xFFFF, int(char), list(before), list(after))]).hex()


def case_entry(name: str, chars, env=None):
    """A case's crafted (char, before, after) by THE NEW-GAME LAW (before []), else (None, why)."""
    _code, _word, kind = CASES[name]
    if kind == "party":
        c = out_of_party_char(chars)
        return (c, [], [0]) if c is not None else (None, f"no CharacterId outside my party {list(chars)} (the impostor takes the lowest)")
    named = case_member(name, env) if kind == "knob" else None
    c, why = pick_member(named, list(chars)[1:4], in_party_char(chars))
    if why is not None:
        return None, f"{why} (slots 1-3 of my party {list(chars)}: the bench frame's slot 0 is the impostor)"
    if c is None:
        return None, f"my party {list(chars)} has no member in slots 1-3 (the bench frame's slot 0 is the impostor)"
    if kind == "unknown":
        return c, [], [UNKNOWN_SA]
    ids = case_ids(name, env)
    if ids is None:
        return None, (f"no case ids: {CASE_ENV.format(name)}=+ids:-ids unset (this party's {name.lower()} ids are the operator's -- a wrong id "
                      "reads its actual answer)")
    add, remove = ids
    return c, sorted(remove), sorted(add)


# ------------------------------------------------------------------------------------------------ the pure judges
def judge_probe(st) -> tuple:
    """S179-P0 (PURE): coop_guest_menu.judge_probe at s179 -- OLD (no `host` block) is red, named."""
    if not stage_s179(st):
        return False, (f"absent: `netsync.guestmenu` {'has no `host` block (s178 / s168)' if GM._gm(st) else 'absent (older than s168)'} "
                       "-- the s179 ops unknown: nothing sent")
    return GM.judge_probe(st)                                # [ff9mapkit netsync s180] by stage: 179, or 180 (GM2-REGRESS)


def judge_proof_family(row: str, lines, want_gm, source_rows) -> tuple:
    """GM1-CODEC / -LANE / -WIPE (PURE): the guest menu line OK at ``want_gm`` and every PROOF_ROWS[row] name in ``source_rows`` (the s179
    source's row names, or None = the fallback list itself); a FAIL line naming a row of the family is red with its name."""
    ok_line = BW.guest_menu_proof_line(*want_gm)
    have = any(ok_line in ln for ln in lines)
    fails = [ln for ln in lines if BW.PROOF_GUEST_MENU + "FAIL" in ln]
    named = [ln for ln in fails if any(f"row {p}" in ln or f"its row {p}" in ln for p in PROOF_FAMILY[row])]
    rows = PROOF_ROWS[row]
    missing = [r for r in rows if source_rows is not None and r not in source_rows]
    ok = have and not fails and not missing
    return ok, (f"the guest menu line OK at {tuple(want_gm)} {have}; FAIL lines {len(fails)}"
                + (f" (naming the family: {named[0][:200]!r})" if named else "")
                + f"; its rows {list(rows)} " + ("in the s179 source" if source_rows is not None else "(the fallback list: no s179 source)")
                + (f" -- MISSING {missing}" if missing else ""))


def judge_loop(base: dict, pressed: dict, rec: dict, answered: dict, ack, lines, closed: dict) -> tuple:
    """GM1-LOOP (PURE). ``base`` before the press, ``pressed`` after it, ``answered`` after the duplicate's answer, ``ack`` the
    duplicate's parsed ack, ``closed`` the settled snap after the close."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    sent_n = len(sent_lines(lines, "A1"))
    fwd = (_d(base, pressed, "sa", "sent") == 1 and int(_sa(pressed).get("pending", 0)) == 1 and _d(base, pressed, "captures") == 1
           and _d(base, pressed, "refused", "count") == 0 and sent_n == 1)
    seq = int(_sa(base).get("next_seq", -1))
    hl = _host(answered).get("line")
    host_ok = (_d(pressed, answered, "host", "intents_rx") == 1 and _d(pressed, answered, "host", "applied") == 1
               and _d(pressed, answered, "host", "apply_count") == 1 and isinstance(hl, str) and hl.startswith(BW.GM_LINE_PREFIX + "Your partner "))
    ack_ok = bool(ack) and ack["dup"] and ack["evaluated"] == 1 and ack["writes"] == 1 and ack["last"] == "applied"
    ans_ok = (_last(answered) == {"seq": seq, "result": "applied"} and int(_sa(answered).get("pending", -1)) == 0
              and _d(pressed, answered, "sa", "reseats") == 1 and _d(pressed, answered, "sa", "buzzes") == 0)
    impact = _d(pressed, answered, "impactful")
    fp_ok = bool((_n(closed, "fp", default={}) or {}).get("equal"))
    ok = fwd and host_ok and ack_ok and ans_ok and impact == 0 and fp_ok
    return ok, (f"the press: sent +{_d(base, pressed, 'sa', 'sent')} pending {_sa(pressed).get('pending')} captures "
                f"+{_d(base, pressed, 'captures')} refused +{_d(base, pressed, 'refused', 'count')} 'at A1' lines {sent_n}; the duplicate's "
                f"ack {ack}; host intents_rx +{_d(pressed, answered, 'host', 'intents_rx')} applied +{_d(pressed, answered, 'host', 'applied')} "
                f"apply_count +{_d(pressed, answered, 'host', 'apply_count')} line {hl!r}; the answer {_last(answered)} (want seq {seq} "
                f"applied), pending {_sa(answered).get('pending')}, reseats +{_d(pressed, answered, 'sa', 'reseats')}, buzzes "
                f"+{_d(pressed, answered, 'sa', 'buzzes')}; impactful +{impact} across the intent (want 0: GM1-IMPACT's S half); at the "
                f"close the guest's fp equal {fp_ok}")


def decision_lines(lines, seq: int) -> list:
    """The host's decision lines for ``seq`` (HostSaDecide: applied / already match / refused) -- ONE per seq is GM1-ONCE's law."""
    n = str(int(seq))
    rx = re.compile(r"guest menu: (?:applied support abilities for .* seq " + n + r"|support abilities for .* (?:already match \(seq " + n
                    + r"\)|refused \(\w+\) seq " + n + r"))$")
    return [ln for ln in lines if rx.search(ln.rstrip()) or rx.search(ln.split(" -- ")[0].rstrip())]


def judge_once(answered: dict, again: dict, ack, lines=None, seq: int | None = None) -> tuple:
    """GM1-ONCE (PURE): the second duplicate decides nothing -- 0 evaluated, 0 write passes, the counters still, the answer unchanged, and
    (``lines`` / ``seq`` given) ONE host decision line for the seq across the leg (a ledger that re-evaluates a repeat decides it again
    though the state looks the same: its ALREADY writes nothing, so only the decision line tells)."""
    dec = decision_lines(lines, seq) if lines is not None and seq is not None else None
    ok = (bool(ack) and ack["dup"] and ack["evaluated"] == 0 and ack["writes"] == 0 and _d(answered, again, "host", "apply_count") == 0
          and _d(answered, again, "host", "intents_rx") == 0 and _last(again) == _last(answered) and _last(again).get("result") == "applied"
          and (dec is None or len(dec) == 1))
    return ok, (f"the second duplicate's ack {ack}; apply_count +{_d(answered, again, 'host', 'apply_count')} intents_rx "
                f"+{_d(answered, again, 'host', 'intents_rx')}; the answer {_last(again)} (was {_last(answered)})"
                + (f"; host decision lines for seq {seq}: {len(dec)} (want 1)" if dec is not None else ""))


def judge_paths(rec2: dict, before2: dict, pressed2: dict, answered2: dict, lines) -> tuple:
    """GM1-PATHS (PURE): A1 already forwarded one (LOOP); A2 forwards exactly one more, answered applied."""
    if not rec2.get("reached"):
        return False, f"not reached (A2): {rec2.get('why')}"
    a1, a2 = len(sent_lines(lines, "A1")), len(sent_lines(lines, "A2"))
    seq2 = int(_sa(before2).get("next_seq", -1))
    ok = (_d(before2, pressed2, "sa", "sent") == 1 and a1 == 1 and a2 == 1 and _last(answered2) == {"seq": seq2, "result": "applied"}
          and int(_sa(answered2).get("pending", -1)) == 0)
    return ok, (f"A2: sent +{_d(before2, pressed2, 'sa', 'sent')}; 'sent' lines at A1 {a1}, at A2 {a2} (want 1 each); its answer "
                f"{_last(answered2)} (want seq {seq2} applied), pending {_sa(answered2).get('pending')}")


def judge_case(name: str, made, before: dict, after: dict, ack) -> tuple:
    """GM1-INV-<name> (PURE): ``made`` the crafted entry (or (None, why)); answered its code on the ack and host.last_why, refused +1,
    applied +0, apply_count +0."""
    if made is None or made[0] is None:
        return False, f"not reached: {made[1] if made else 'no entry'}"
    want = BW.sa_result_name(CASES[name][0])
    last = _host(after).get("last_why")
    ok = (bool(ack) and ack["evaluated"] == 1 and ack["writes"] == 0 and ack["last"] == want and last == want
          and _d(before, after, "host", "refused") == 1 and _d(before, after, "host", "applied") == 0
          and _d(before, after, "host", "apply_count") == 0)
    law = " (THE NEW-GAME LAW broken: the member's set was not [])" if last == "stale" else ""
    return ok, (f"char {made[0]} {BW.sa_diff_text(made[1], made[2])}: the ack {ack}; host.last_why {last!r} (want {want}){law}; refused "
                f"+{_d(before, after, 'host', 'refused')} applied +{_d(before, after, 'host', 'applied')} apply_count "
                f"+{_d(before, after, 'host', 'apply_count')}")


def check_measured(name: str, after: dict, ack) -> bool:
    """The `check:<gate>` lever's shape on case ``name``: evaluated, answered something other than its code."""
    want = BW.sa_result_name(CASES[name][0])
    return bool(ack) and ack["evaluated"] == 1 and ack["last"] != want and _host(after).get("last_why") != want


def judge_gap(before: dict, after: dict, acks, lines, seqs) -> tuple:
    """GM1-GAP (PURE): seq n then n+2, both evaluated (intents_rx +2), each answered already, the gap line once."""
    gap = cb.count(lines, BW.log_sa_gap_skip(seqs[0], seqs[1]))
    ok = (len(acks) == 2 and all(a["evaluated"] == 1 and a["last"] == "already" for a in acks)
          and _d(before, after, "host", "intents_rx") == 2 and gap == 1)
    return ok, (f"seqs {list(seqs)}: acks {acks}; intents_rx +{_d(before, after, 'host', 'intents_rx')}; the gap line "
                f"({BW.log_sa_gap_skip(seqs[0], seqs[1])[:60]!r}...) {gap}")


def judge_trip(made, before: dict, after: dict, ack, probe_ack, lines) -> tuple:
    """GM1-TRIP (PURE)."""
    if made is None or made[0] is None:
        return False, f"not reached: {made[1] if made else 'no entry'}"
    tripped = [ln for ln in lines if BW.LOG_SA in ln and " TRIPPED " in ln and "rolled back, answered engine" in ln]
    ok = (bool(ack) and ack["last"] == "engine" and ack["writes"] == 1 and _host(after).get("last_why") in ("engine", "already")
          and _d(before, after, "host", "applied") == 0 and len(tripped) == 1 and bool(probe_ack) and probe_ack["last"] == "already")
    return ok, (f"char {made[0]} {BW.sa_diff_text(made[1], made[2])}: the ack {ack}; TRIPPED lines {len(tripped)}"
                + (f" ({tripped[0][-120:]!r})" if tripped else "") + f"; applied +{_d(before, after, 'host', 'applied')}; the rollback "
                f"probe's ack {probe_ack} (want already: the set is [] again)")


def judge_hold(pressed: dict, held: list, dropped: dict, rec: dict) -> tuple:
    """GM1-HOLD (PURE): ``held`` the samples while pending (before HoldMs), ``dropped`` the snap past it."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    keep = bool(held) and all(int(_sa(s).get("pending", 0)) == 1 and _d(pressed, s, "sa", "reseats") == 0 for s in held)
    words = BW.sa_line_rule(BW.SA_LOCAL_HOLD)
    ok = (keep and int(_sa(dropped).get("pending", -1)) == 0 and _d(pressed, dropped, "sa", "hold_drops") == 1
          and _d(pressed, dropped, "sa", "buzzes") == 1 and _line(dropped) == words and _last(dropped) == _last(pressed))
    return ok, (f"held {len(held)} sample(s): pending 1 and reseats +0 on every one {keep}; past HoldMs pending "
                f"{_sa(dropped).get('pending')}, hold_drops +{_d(pressed, dropped, 'sa', 'hold_drops')}, buzzes "
                f"+{_d(pressed, dropped, 'sa', 'buzzes')}, line {_line(dropped)!r} (want {words!r}), last_answer {_last(dropped)} (unresolved: "
                f"want {_last(pressed)})")


def judge_late(dropped: dict, late: dict, ack, name=None, pressed=None) -> tuple:
    """GM1-LATE (PURE). ``pressed`` (the snap right after the press): when the hold never dropped (hold_drops +0 by ``dropped``) the row
    reads NOT REACHED -- no LateDrops record, so a second answer is an ordinary on-time APPLIED (silent by the line rule), not a late one."""
    if pressed is not None and _d(pressed, dropped, "sa", "hold_drops") == 0:
        return False, (f"not reached: the hold never dropped (hold_drops +0; the second duplicate's ack {ack}; "
                       f"reseats +{_d(dropped, late, 'sa', 'reseats')}; line {_line(late)!r})")
    words_any = BW.GM_LINE_PREFIX + "Your earlier change to "
    ln = _line(late)
    ok = (bool(ack) and _d(dropped, late, "sa", "reseats") == 1 and isinstance(ln, str) and ln.startswith(words_any)
          and ln.endswith("reached your partner's game after all."))
    return ok, f"the second duplicate's ack {ack}; reseats +{_d(dropped, late, 'sa', 'reseats')}; line {ln!r}"


def judge_linkdown(rec: dict, before: dict, after: dict) -> tuple:
    """GM1-LINKDOWN (PURE)."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    words = BW.sa_line_rule(BW.SA_LOCAL_LINK)
    ref = _n(after, "refused", default={}) or {}
    ok = (_d(before, after, "refused", "count") == 1 and ref.get("last_site") == "A1" and _d(before, after, "sa", "sent") == 0
          and int(_sa(after).get("pending", -1)) == 0 and _line(after) == words)
    return ok, (f"refused +{_d(before, after, 'refused', 'count')} at {ref.get('last_site')!r}, sent +{_d(before, after, 'sa', 'sent')}, "
                f"pending {_sa(after).get('pending')}, line {_line(after)!r} (want {words!r})")


def judge_viewonly(seated: dict, rec: dict, before: dict, after: dict) -> tuple:
    """GM1-VIEWONLY (PURE)."""
    vo = list(_sa(seated).get("view_only") or [])
    if not vo:
        return False, ("not reached: no seated member is view only (the bench frame copies this install's own sets: no derivation differs "
                       "on S) -- the positive case is the proof's view.* rows, the duo's and the stand-in's")
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    ln = _line(after)
    ok = (_d(before, after, "sa", "sent") == 0 and _d(before, after, "refused", "count") == 1 and isinstance(ln, str)
          and ln.endswith("data differs from your partner's: view only."))
    return ok, (f"view_only {vo}; the A1 press: refused +{_d(before, after, 'refused', 'count')} sent +{_d(before, after, 'sa', 'sent')}, "
                f"line {ln!r}")


def judge_release_s179(st, had_bench: bool) -> tuple:
    """S179-R's extra (PURE): the fourteen levers at their defaults, the bench frame dropped, and (a bench host held) the ring restarted."""
    gm = GM._gm(st)
    sa = gm.get("sa") or {}
    lev_ok = (gm.get("lever") or {}) == GM.lever_defaults(max(179, GM.stage_of(st)))      # [ff9mapkit netsync s180] by stage
    bench_ok = (gm.get("bench") or {}).get("marker") == -1
    ring_ok = not had_bench or (sa.get("epoch") == -1 and sa.get("pending") == 0)
    return lev_ok and bench_ok and ring_ok, (f"levers {gm.get('lever')}; bench {gm.get('bench')}; the bench ring (a bench host held "
                                             f"{had_bench}): epoch {sa.get('epoch')}, pending {sa.get('pending')}")


# ---- THE H JUDGES (the peer's log; the host's own `host` block)
_RX_VERDICT = re.compile(r"INTENT answered: seq (\d+) -> (\w+)")
_RX_SENT = re.compile(r"INTENT sent from session second ")


def peer_verdict(msgs):
    """The peer's verdict off its log messages: (seq, verdict) or None."""
    for m in msgs:
        hit = _RX_VERDICT.search(m)
        if hit:
            return int(hit.group(1)), hit.group(2)
    return None


def judge_apply_h(msgs, before: dict, live: dict, gone: dict, char: int) -> tuple:
    """GM1-APPLY-H (PURE): ``msgs`` the peer's messages, ``live`` the host right after the verdict, ``gone`` past HostLineMs."""
    v = peer_verdict(msgs)
    sent = any(_RX_SENT.search(m) for m in msgs)
    hl = _host(live).get("line")
    ok = (sent and v is not None and v[1] == "applied" and _d(before, live, "host", "intents_rx") == 1
          and _d(before, live, "host", "applied") == 1 and _d(before, live, "host", "apply_count") == 1
          and _host(live).get("last_char") == char and isinstance(hl, str) and _host(gone).get("line") is None)
    return ok, (f"the peer sent {sent}, verdict {v}; the host: intents_rx +{_d(before, live, 'host', 'intents_rx')} applied "
                f"+{_d(before, live, 'host', 'applied')} apply_count +{_d(before, live, 'host', 'apply_count')} last_char "
                f"{_host(live).get('last_char')} (want {char}), line {hl!r} then {_host(gone).get('line')!r} past HostLineMs")


def judge_case_h(name: str, made, msgs, before: dict, after: dict) -> tuple:
    """GM1-INV-<name>-H (PURE)."""
    if made is None or made[0] is None:
        return False, f"not reached: {made[1] if made else 'no entry'}"
    want = BW.sa_result_name(CASES[name][0])
    v = peer_verdict(msgs)
    ok = (v is not None and v[1] == want and _host(after).get("last_why") == want and _d(before, after, "host", "refused") == 1
          and _d(before, after, "host", "applied") == 0 and _d(before, after, "host", "apply_count") == 0)
    return ok, (f"the peer's verdict {v} (want {want}); host.last_why {_host(after).get('last_why')!r}; refused "
                f"+{_d(before, after, 'host', 'refused')} applied +{_d(before, after, 'host', 'applied')} apply_count "
                f"+{_d(before, after, 'host', 'apply_count')}")


def h_intent_args(name: str, chars, epoch: int | None = None, env=None) -> tuple:
    """A case's serve-guest knobs (PURE): (args, made) -- `--intent C:+ids:-ids` (before from the host's section 1) or, for PARTY,
    `--intent-hex` (a character the host's section 1 lacks: the peer never sends for it by `--intent`)."""
    _code, _word, kind = CASES[name]
    at = ["--intent-at", f"{INTENT_AT_S:g}"]
    if kind == "party":
        c = out_of_party_char(chars)
        if c is None:
            return [], (None, f"no CharacterId outside the host's party {list(chars)}")
        ep = int(epoch) if epoch is not None else 0x5A79
        return at + ["--intent-hex", craft_hex(ep, 1, c, [], [0])], (c, [], [0])
    named = case_member(name, env) if kind == "knob" else None
    c, why = pick_member(named, [x for x in chars if x is not None and int(x) >= 0],
                         next((x for x in chars if x is not None and int(x) >= 0), None))
    if why is not None:
        return [], (None, f"{why} (the host's party)")
    if c is None:
        return [], (None, "the host's party is empty")
    if kind == "unknown":
        add, remove = (UNKNOWN_SA,), ()
    else:
        ids = case_ids(name, env)
        if ids is None:
            return [], (None, f"no case ids: {CASE_ENV.format(name)}=+ids:-ids unset")
        add, remove = ids
    spec = f"{c}:+{','.join(map(str, add))}:-{','.join(map(str, remove))}"
    return at + ["--intent", spec], (c, list(remove), list(add))


# ------------------------------------------------------------------------------------------------ the moves (S)
def _saop(g, ctx: dict, *args) -> tuple:
    """`netsync guestmenu <args>` for an s179 op: NEVER sent to an engine without `netsync.guestmenu.host` (OLD answers its usage)."""
    if not ctx.get("s179"):
        return False, f"`guestmenu {' '.join(map(str, args))}` not sent (no `netsync.guestmenu.host`: an engine before s179)"
    ok, why = cb.try_ns(g, "guestmenu", *[str(a) for a in args])
    GM._skew(g)
    return ok, why


def _intent(g, ctx: dict, what: str) -> tuple:
    """`guestmenu intent <what>` -> (ok, why, its ack or None)."""
    at = cb.mark(g)
    ok, why = _saop(g, ctx, "intent", what)
    acks = []
    deadline = time.time() + ACK_S
    while ok:                                             # the ack is logged in the op's own frame; the log's tail can lag the step's answer
        acks = intent_acks(cb.new(g, at))
        if acks or time.time() >= deadline:
            break
        time.sleep(0.05)
    return ok, why, (acks[-1] if acks else None)


def sa_press(g, ctx: dict, site: str) -> dict:
    """A seated support confirm at ``site`` (A1 Confirm / A2 Special on the support list's first lit row) through coop_guest_menu's census
    PLAN (SITE_PLANS: the bar's Equip, the list's lit row, the key) and its moves -- but NOT its drive_site, which Cancels back to the root
    after the census: a forwarded entry's HoldMs (3 s) runs from the press, so the leg's `intent duplicate` follows it at once and the
    walk back is the leg's (its next press, or the close). The rec {reached, forwarded, why, before, after, back, trail}: the census counts a
    forward (sa.sent +1) as well as a refusal (refused +1) or a pass. THE STAND-IN'S SEAM: offline this function is replaced by one that
    drives fakegame's gm_sa_press (it draws no screens)."""
    rec = {"reached": False, "forwarded": False, "why": "no try ran", "before": None, "after": None, "back": False, "trail": []}
    trail = rec["trail"]
    for screen, char, steps in GM.SITE_PLANS[site]:
        if not GM._back_to_root(g):
            rec["why"] = f"not on the root ({g.state.ui_state!r})" + GM._trail_text(trail)
            return rec
        before = snap(g.state)
        trail.append(f"{screen} c{char}")
        state, why = GM.goto_screen(g, screen, char=char)
        if state is None:
            rec["why"] = why + GM._trail_text(trail)
            continue
        r0, p0 = int(_n(before, "refused", "count")), int(_n(before, "passes"))
        f0 = int(_n(before, "sa", "sent", default=0) or 0)

        def census(s, r0=r0, p0=p0, f0=f0):
            gm = GM._gm(s)
            return (int((gm.get("refused") or {}).get("count", 0)) > r0 or int(gm.get("passes", 0)) > p0
                    or int((gm.get("sa") or {}).get("sent", 0) or 0) > f0)
        hit, stop, whys = None, None, []
        for step in steps:
            kind = step[0]
            if kind == "expect":
                stop = GM._expect_step(g, screen, site, step, trail, whys)
                if stop:
                    break
                continue
            if kind == "group":
                if GM._group(g, step[1], f"{site}: {step[1]}") is None:
                    stop = f"{screen}: never reached {step[1]} (read {GM._where(g)})"
                    break
                continue
            if kind == "bar":
                if not any(GM._pick(g, lb, directions=("right", "down"), why=whys) for lb in step[1]):
                    stop = f"{screen}: no {step[1]} on the bar ({'; '.join(whys)})"
                    break
            elif kind == "key":
                g.press(step[1])
            else:
                continue
            hit = cb.poll(g, census, GM.STEP_S, f"{site}'s census")
            trail.append(GM._where(g))
            if hit is not None:
                break
        if hit is None:
            rec["why"] = (stop or f"{screen}: no census confirm counted (refused +0, passes +0, sa.sent +0)") + GM._trail_text(trail)
            continue
        GM._skew(g)
        after = snap(g.state)
        fwd = _d(before, after, "sa", "sent") == 1 and _d(before, after, "refused", "count") == 0
        rec.update(reached=True, forwarded=fwd, why="", before=before, after=after, screen=state)
        return rec
    return rec


def _settle(g, seconds: float = 0.5) -> dict:
    g.wait_frames(GM.SKEW_FRAMES)
    t = time.time() + seconds
    while time.time() < t:
        time.sleep(0.05)
    return snap(g.state)


def _answered(g, seq: int, timeout: float = ANSWER_S) -> dict:
    """The snap once sa.last_answer names ``seq`` and nothing is pending (or the timeout's)."""
    st = cb.poll(g, lambda s: (GM._gm(s).get("sa") or {}).get("last_answer", {}).get("seq") == seq
                 and (GM._gm(s).get("sa") or {}).get("pending") == 0, timeout, f"the answer for seq {seq}")
    return snap(st or g.state)


def _seat(g, ctx: dict) -> tuple:
    return GM._seat(g, ctx, marker=ctx["marker"])


def _measure(ctx: dict, rows, shape: bool) -> None:
    GM._measure(ctx, rows, shape)


# ------------------------------------------------------------------------------------------------ the legs (S)
def _leg_proof(g, led: cb.Ledger, ctx: dict) -> None:
    lines = cb.log_lines(g)
    ww, sb, gmw, where = GM.proof_wants(max(179, ctx.get("stage") or 179))     # [ff9mapkit netsync s180] by stage (GM2-REGRESS)
    g.note(f"GM1-PROOF's wants: world walk {ww}, seat bracket {sb}, guest menu {gmw} ({where})")
    led.check("GM1-PROOF", *GM.judge_proof(lines, ww, sb, gmw))
    src_rows = proof_source_rows()
    for row in ("GM1-CODEC", "GM1-LANE", "GM1-WIPE"):
        led.check(row, *judge_proof_family(row, lines, gmw, src_rows))


def proof_source_rows():
    """The s179 proof's row names off its source (FG.s179_engine_source), or None (no s179 source reachable: the fallback list)."""
    try:
        from harness import fakegame as FG
        text = FG.s179_engine_source("NetSyncGuestMenu.cs")
    except Exception:                                        # noqa: BLE001 - an unreadable source is the named fallback
        return None
    if not text:
        return None
    return set(re.findall(r'"((?:codec|lane|apply|ledger|ring|answer|press|view|reseat|redraw|release|gates|seq|block|drain|frame|line)'
                          r'\.[a-z0-9_]+)"', text))


def _leg_loop(g, led: cb.Ledger, ctx: dict) -> None:
    rows = LEG_ROWS["loop"]
    at = cb.mark(g)
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(rows, why)
        return
    base = snap(g.state)
    rec = sa_press(g, ctx, "A1")
    pressed = _settle(g)
    if ctx["pulled"] == "applyoff":
        _measure(ctx, rows, _d(base, pressed, "refused", "count") == 1 and _d(base, pressed, "sa", "sent") == 0)
    seq = int(_sa(base).get("next_seq", -1))
    okd, whyd, ack = _intent(g, ctx, "duplicate") if rec.get("forwarded") else (False, "no entry forwarded", None)
    answered = _answered(g, seq) if okd else snap(g.state)
    okd2, _w2, ack2 = _intent(g, ctx, "duplicate") if okd else (False, "", None)
    again = _settle(g) if okd2 else snap(g.state)
    before2 = snap(g.state)
    rec2 = sa_press(g, ctx, "A2")
    pressed2 = _settle(g)
    seq2 = int(_sa(before2).get("next_seq", -1))
    okd3, _w3, _ack3 = _intent(g, ctx, "duplicate") if rec2.get("forwarded") else (False, "", None)
    answered2 = _answered(g, seq2) if okd3 else snap(g.state)
    closed = GM.cancel_out(g, ctx)
    lines = cb.new(g, at)
    if not okd and rec.get("forwarded"):
        g.note(f"`intent duplicate` refused: {whyd}")
    led.check("GM1-LOOP", *judge_loop(base, pressed, rec, answered, ack, lines, closed))
    led.check("GM1-ONCE", *(judge_once(answered, again, ack2, lines, seq) if okd else (False, "not reached: no first answer")))
    led.check("GM1-PATHS", *judge_paths(rec2, before2, pressed2, answered2, lines))


def _leg_inv(g, led: cb.Ledger, ctx: dict) -> None:
    rows = LEG_ROWS["inv"]
    if GM._ready(g, ctx) is None:
        led.unreached(rows, f"no FieldHUD with control (ui {g.state.ui_state!r})")
        return
    chars = party_chars(g.state)
    g.note(f"my party's CharacterIds {chars}: in-party (slot 1) {in_party_char(chars)}, out-of-party {out_of_party_char(chars)}")
    seq = 0
    for name in CASES:
        row = f"GM1-INV-{name}"
        made = case_entry(name, chars)
        if made[0] is None:
            led.check(row, False, f"not reached: {made[1]}")
            continue
        okf, whyf = GM._frame(g, ctx, ctx["marker"])          # ONE CASE PER FRAME: the bench host re-armed from my own party
        epoch = _sa(snap(g.state)).get("epoch", -1)
        if not okf or epoch in (None, -1):
            led.check(row, False, f"not reached: the bench frame ({whyf or 'no ring epoch drawn'})")
            continue
        seq += 1
        before = snap(g.state)
        ok, why, ack = _intent(g, ctx, craft_hex(epoch, seq, *made))
        after = _settle(g)
        if not ok:
            led.check(row, False, f"not reached: `intent <hex>` refused: {why}")
            continue
        led.check(row, *judge_case(name, made, before, after, ack))
        lv = ctx["pulled"] or ""
        if lv.startswith("check:") and name in _BY_CHECK.get(lv.split(":")[1], ()):
            _measure(ctx, row, check_measured(name, after, ack))
    # GM1-GAP: two ALREADY entries (before [] after [] on my in-party member) at seq n and n+2
    c = in_party_char(chars)
    okf, _w = GM._frame(g, ctx, ctx["marker"])
    epoch = _sa(snap(g.state)).get("epoch", -1)
    if c is None or not okf or epoch in (None, -1):
        led.check("GM1-GAP", False, "not reached: no in-party member or no bench frame")
        return
    at = cb.mark(g)
    before = snap(g.state)
    seqs = (seq + 1, seq + 3)
    acks = []
    for s in seqs:
        ok, why, ack = _intent(g, ctx, craft_hex(epoch, s, c, [], []))
        if ack:
            acks.append(ack)
    after = _settle(g)
    led.check("GM1-GAP", *judge_gap(before, after, acks, cb.new(g, at), seqs))


def _leg_trip(g, led: cb.Ledger, ctx: dict) -> None:
    if GM._ready(g, ctx) is None:
        led.unreached(("GM1-TRIP",), f"no FieldHUD with control (ui {g.state.ui_state!r})")
        return
    chars = party_chars(g.state)
    raw = os.environ.get(TRIP_ENV, "")
    c, named_why = pick_member(ids_member(raw), list(chars)[1:4], in_party_char(chars))
    ids = parse_ids(raw)
    if named_why is not None:
        led.check("GM1-TRIP", False, f"not reached: {named_why} (slots 1-3 of my party {list(chars)})")
        return
    if c is None or ids is None:
        led.check("GM1-TRIP", False, "not reached: " + ("no in-party member" if c is None else
                                                         f"no trip ids: {TRIP_ENV}=+ids:- unset (learned ids past this member's max.capa)"))
        return
    made = (c, sorted(ids[1]), sorted(ids[0]))
    if ctx["pulled"] != "nocheck":
        _saop(g, ctx, "check", "off", "capacity")
    okf, whyf = GM._frame(g, ctx, ctx["marker"])
    epoch = _sa(snap(g.state)).get("epoch", -1)
    if not okf or epoch in (None, -1):
        led.check("GM1-TRIP", False, f"not reached: the bench frame ({whyf or 'no ring epoch'})")
        return
    at = cb.mark(g)
    before = snap(g.state)
    ok, why, ack = _intent(g, ctx, craft_hex(epoch, 1, *made))
    after = _settle(g)
    _ok2, _w, probe = _intent(g, ctx, craft_hex(epoch, 2, c, [], []))
    lines = cb.new(g, at)
    if ctx["pulled"] == "nocheck":
        _measure(ctx, "GM1-TRIP", bool(ack) and ack["last"] == "stones" and ack["writes"] == 0)
    else:
        _saop(g, ctx, "check", "on")
    led.check("GM1-TRIP", *(judge_trip(made, before, after, ack, probe, lines) if ok else (False, f"not reached: {why}")))


def _leg_hold(g, led: cb.Ledger, ctx: dict) -> None:
    rows = LEG_ROWS["hold"]
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(rows, why)
        return
    t0 = time.time()                                      # the navigation's start (the 'took' note); the hold's clock is t_press
    rec = sa_press(g, ctx, "A1")
    t_press = time.time()                                 # THE HOLD'S CLOCK: the A1 forward has happened by the time sa_press returns
    pressed = _settle(g, 0.1)
    if not rec.get("forwarded"):
        led.unreached(rows, f"the A1 press forwarded nothing ({rec.get('why') or 'refused'})")
        GM.cancel_out(g, ctx)
        return
    if ctx["pulled"] != "nodrop":
        _saop(g, ctx, "intent", "drop")
    _intent(g, ctx, "duplicate")
    g.note(f"GM1-HOLD: the press, `intent drop` and `intent duplicate` took {time.time() - t0:.2f} s (HoldMs {BW.GM_HOLD_MS} ms)")
    held, dropped, t_drop = [], None, None
    deadline = t_press + HOLD_PAST_S + 3.0                # from the PRESS, never from t0: the seat-to-list navigation took ~5 s
    while time.time() < deadline:                         # sample while pending; the snap the drop is first read on, its LINE still live
        s = snap(g.state)
        if _d(pressed, s, "sa", "hold_drops") >= 1 or int(_sa(s).get("pending", 0)) == 0:
            dropped, t_drop = s, time.time()
            break
        held.append(s)
        time.sleep(SAMPLE_S)
    dropped = dropped or snap(g.state)
    early = t_drop is not None and t_drop - t_press < BW.GM_HOLD_MS / 1000.0 - 0.25
    if early:
        g.note(f"GM1-HOLD: the entry left the ring {t_drop - t_press:.2f} s after the press (under HoldMs)")
        held = []                                          # a drop before HoldMs: the row's 'kept while pending' fails
    if ctx["pulled"] == "nodrop":
        _measure(ctx, rows, _last(dropped).get("result") == "applied" and _d(pressed, dropped, "sa", "hold_drops") == 0)
    _ok, _w, ack = _intent(g, ctx, "duplicate")
    late = _settle(g, 0.6)
    GM.cancel_out(g, ctx)
    led.check("GM1-HOLD", *judge_hold(pressed, held, dropped, rec))
    led.check("GM1-LATE", *judge_late(dropped, late, ack, pressed=pressed))


def _leg_linkdown(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, _s = _seat(g, ctx)
    if not ok:
        led.unreached(("GM1-LINKDOWN",), why)
        return
    if ctx["pulled"] != "nostale":
        GM._ns(g, "stale", 1)
    before = snap(g.state)
    rec = sa_press(g, ctx, "A1")
    after = _settle(g, 0.2)
    GM._ns(g, "stale", 0)
    if ctx["pulled"] == "nostale":
        _measure(ctx, "GM1-LINKDOWN", _d(before, after, "sa", "sent") == 1)
    GM.cancel_out(g, ctx)
    led.check("GM1-LINKDOWN", *judge_linkdown(rec, before, after))


def _leg_viewonly(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why, seated = _seat(g, ctx)
    if not ok:
        led.unreached(("GM1-VIEWONLY",), why)
        return
    seated = snap(g.state)
    before, rec, after = seated, {"reached": False, "why": "no view-only member"}, seated
    if _sa(seated).get("view_only"):
        before = snap(g.state)
        rec = sa_press(g, ctx, "A1")
        after = _settle(g, 0.2)
    GM.cancel_out(g, ctx)
    led.check("GM1-VIEWONLY", *judge_viewonly(seated, rec, before, after))


FNS_S = {"proof": _leg_proof, "loop": _leg_loop, "inv": _leg_inv, "trip": _leg_trip, "hold": _leg_hold, "linkdown": _leg_linkdown,
         "viewonly": _leg_viewonly}


# ------------------------------------------------------------------------------------------------ the run
def run(g, field: int | None = None):
    calibrate = cb.CALIBRATE
    legs = SOLO_LEGS or ()
    lever = lever_of(legs[0], LEVER_RAW) if calibrate and len(legs) == 1 else None
    led = cb.Ledger(g, catalog(legs, lever, calibrate=calibrate), finals=("S179-R", "S179-HR", "S179-CAL"), width=DETAIL_W)
    ctx = {"calibrate": calibrate, "legs": legs, "lever": lever, "pulled": None, "new": False, "s179": False, "measured": {},
           "marker": MARKER, "field": SA_FIELD, "fade_ms": None, "stage": None, "own_seen": False, "bag_why": None, "had_bench": False,
           "peer": None, "peers": [], "ini_edited": False, "port": _env_int(PORT_ENV, DEFAULT_PORT, 1024, 65535)}
    first = "S179-H0" if is_h(legs) else "S179-INI"
    if not legs:
        led.check(first, False, f"COOP_SA_LEG={_RAW_LEG!r} names no leg: one of {LEGS}")
        led.close("not launched: no leg named", final=True)
        return
    if not is_h(legs) and any(x in LEGS_H for x in legs):
        led.check(first, False, f"COOP_SA_LEG={_RAW_LEG!r} mixes S and H legs: one route per launch")
        led.close("not launched: one route per launch", final=True)
        return
    if calibrate and len(legs) != 1:
        led.check("S179-CAL", False, f"EACH LEG NEEDS ITS OWN LAUNCH: COOP_CALIBRATE=1 needs COOP_SA_LEG naming exactly one of {LEGS} "
                                     f"(got {_RAW_LEG!r}) -- nothing was launched")
        led.close("not launched: a calibration names exactly one leg", final=True)
        return
    if calibrate and LEVER_RAW is not None and lever is None:
        led.check("S179-CAL", False, f"COOP_SA_LEVER={LEVER_RAW!r} is not leg {legs[0]!r}'s: one of {LEG_LEVERS[legs[0]] or '(none)'} -- "
                                     "nothing was launched")
        led.close("not launched: the lever is not this leg's", final=True)
        return
    try:
        (_round_h if is_h(legs) else _round_s)(g, led, ctx)
    except HarnessError as err:
        g.note(f"the leg raised: {str(err)[:400]}")
        led.close(f"the leg raised ({str(err)[:200]})")
    finally:
        try:
            _finish(g, led, ctx, legs)
        except HarnessError as err:
            print(f"[coop_guest_menu_sa] the finish raised: {str(err)[:300]}")
        led.close(final=True)


def _finish(g, led: cb.Ledger, ctx: dict, legs) -> None:
    g.note(f"Memoria.log archived: {cb.archive_log(g, 'guest-menu-sa')}")
    led.close()
    if is_h(legs):
        _release_h(g, led, ctx)
    else:
        _release_s(g, led, ctx)
    if ctx.get("stage") is None:
        led.check("S179-CAL", False, "no engine stage was read (the run died before P0)")
        return
    pred = old_predicted(legs) if not ctx["s179"] else lever_predicted(legs[0], ctx["pulled"]) if ctx["pulled"] else ()
    pred = tuple(r for r in pred if r in led.catalog)
    needs = tuple(r for r in pred if r not in SETUP_S and r not in SETUP_H and r != "S179-P1")
    # NOT RUN (CONFIGURATION): s179 only (OLD predicts every leg row red anyway); only rows this launch's catalog holds
    skip = {r: k for r, k in config_skip(legs).items() if r in led.catalog} if ctx["s179"] else {}
    eng = "s179" if ctx["s179"] else f"OLD (s{ctx.get('stage')})"
    g.note(f"S179-CAL: {eng}, legs {list(legs)}, lever {ctx['pulled']!r}: predicted reds {sorted(pred)}; not run (configuration) "
           f"{sorted(skip) or 'none'}")
    led.check("S179-CAL", *judge_cal_sa(led.failed() - {"S179-CAL"}, pred, ctx["measured"], needs, skip, ctx["pulled"]))


def _old_shape(st) -> bool:
    """OLD's shape (PURE): `guestmenu` without `host` and `sa` (s178 / s168), or no `guestmenu` (older)."""
    gm = GM._gm(st)
    return "host" not in gm and "sa" not in gm


def _round_s(g, led: cb.Ledger, ctx: dict) -> None:
    en, fh = cb.ini_value(g, "Netsync", "Enabled"), cb.ini_value(g, "Netsync", "FollowHost")
    ini_ok = (en is None or str(en).strip() in ("0", "")) and fh is not None and str(fh).strip() == "1"
    led.check("S179-INI", ini_ok, f"[Netsync] Enabled {en!r}, FollowHost {fh!r}" + ("" if ini_ok else " -- write them BEFORE launch "
                                                                                      "(solo_ini.py): nothing was sent"))
    if not ini_ok:
        led.close("the install's ini refuses the bench (S179-INI)")
        return
    fade = cb.ini_value(g, "Interface", "FadeDuration")
    ctx["fade_ms"] = int(fade) if fade is not None and str(fade).strip().isdigit() else None
    ok, why, _bag = GM._setup(g, ctx["field"], label="s179: the guest's main menu, rung 1 (support abilities) -- the solo bench"
                              + (" -- CALIBRATION" if ctx["calibrate"] else ""), bag=False)
    led.check("S179-S0", ok and g.state.field_id == ctx["field"], why + f"; on field {g.state.field_id}")
    if not ok:
        led.close(f"the selftest role never came up -- {why}")
        return
    st = g.state
    ctx["new"] = cb.has(st, PROBE)
    ctx["stage"] = GM.stage_of(st)
    ctx["s179"] = ctx["stage"] >= 179
    g.note(f"engine stage: s{ctx['stage']} ({cb.stage_note(st)}); FadeDuration {ctx['fade_ms']!r} ms; marker {ctx['marker']}")
    led.check("S179-P0", *judge_probe(st))
    _p1(g, led, ctx)
    legs = ctx["legs"]
    if not ctx["s179"]:
        shape = _old_shape(st)
        rows = leg_rows(legs)
        _measure(ctx, rows, shape)
        if "proof" in legs:
            ww, sb, gmw, _where = GM.proof_wants(179)
            led.check("GM1-PROOF", *GM.judge_proof(cb.log_lines(g), ww, sb, gmw))
        led.unreached(rows, "OLD: no `netsync.guestmenu.host` -- an engine before s179 (the s179 ops unknown: nothing sent); OLD's shape "
                            f"{'measured' if shape else 'NOT measured'}")
        return
    for leg in LEGS_S + LEGS_STANDIN:
        if leg in legs:
            g.note(f"== leg {leg}")
            if leg != "proof":
                ctx["had_bench"] = True
            FNS_S[leg](g, led, ctx)
            GM._home(g, ctx)
            GM._ns(g, "bench", 1)


def _p1(g, led: cb.Ledger, ctx: dict) -> None:
    ok, why = cb.try_ns(g, "bench", 1)
    st = cb.poll(g, lambda s: (s.netsync or {}).get("bench") is True, 3.0, "the field-gate bench") or g.state
    if not ok:
        led.check("S179-P1", False, f"`netsync bench 1` refused: {why}")
        return
    if not ctx["s179"]:
        okr, whyr = GM.judge_rest(st, BW.GUEST_MENU_LEVER_DEFAULTS_S179) if ctx["new"] else (False, "OLD: no guestmenu block")
        led.check("S179-P1", okr, whyr + " -- OLD: the s179 levers `apply` / `check` are not published")
        return
    want = dict(GM.lever_defaults(ctx["stage"]))           # [ff9mapkit netsync s180] by stage: s180's seventeen
    note = ""
    lever = ctx["lever"]
    if ctx["calibrate"] and lever is not None:
        op = LEVER_OPS.get(lever)
        if op is None:
            ctx["pulled"] = lever
            note = f"; CALIBRATION `{lever}` (a leg-internal skip: nothing to read back)"
        else:
            okl, whyl = _saop(g, ctx, *op)
            field_, word = LEVER_READ[lever]
            want[field_] = word
            want.update(GM.s180_lever_also(ctx["stage"], op))       # [ff9mapkit netsync s180] `apply off` moves apply_mask too
            ctx["pulled"] = lever if okl else None
            note = f"; CALIBRATION `guestmenu {' '.join(op)}` {'pulled (held through the run)' if okl else 'REFUSED: ' + whyl}"
    st = cb.poll(g, lambda s: GM.judge_rest(s, want)[0], 3.0, "the guestmenu levers read back") or g.state
    ok, why = GM.judge_rest(st, want)
    led.check("S179-P1", ok, why + note)


def _release_s(g, led: cb.Ledger, ctx: dict) -> None:
    """S179-R: a lever pulled just before `reset` (so the release line is owed), the role released, the levers at their defaults, and the
    bench ring restarted when a bench host was held."""
    if "S179-R" not in led.catalog:
        return
    if ctx.get("s179"):
        GM._ns(g, "bench", 1)
        GM._gmop(g, ctx, "chip", "off")
    at = cb.mark(g)

    def extra(st):
        if not ctx.get("s179"):
            return True, "OLD: no s179 lever to read"
        return judge_release_s179(st, ctx.get("had_bench", False))
    cb.release(g, led, "S179-R", expect_lines=(BW.LOG_GUESTMENU_RELEASED,) if ctx.get("s179") else (), at=at, extra=extra)
    if ctx.get("s179"):
        n = cb.count(cb.new(g, at), BW.LOG_GUESTMENU_RELEASED)
        if n != 1:
            led.check("S179-R", False, f"the release line {n} times (want once)")


# ------------------------------------------------------------------------------------------------ the H route
def _pb():
    import _coop_peer_bench as pb                         # noqa: PLC0415 - only the H legs need the peer bench
    return pb


def host_values(port: int) -> dict:
    return {"Enabled": "1", "Role": "host", "RelayUrl": f"ws://127.0.0.1:{port}", "SessionCode": CODE, "GhostAs": "", "GuestSlots": "0"}


def peer_args(port: int, extra=()) -> list:
    return ["--port", str(port), "--status", "5", *[str(a) for a in extra]]


def _run_dir(g) -> Path:
    return Path(getattr(g, "scenario_dir", None) or g.run_dir)


def stop_peer(g, ctx: dict) -> None:
    p = ctx.get("peer")
    if p is not None and p.how_ended is None:
        g.note(f"coop_peer serve-guest ({p.log_path.name}): {p.stop()}")


def start_peer(g, ctx: dict, name: str, extra=()) -> tuple:
    """ONE change: stop the running peer, wait for the port, start ``extra``'s, wait for it to listen and for the host to dial. (ok, why)."""
    pb = _pb()
    stop_peer(g, ctx)
    t0 = time.time()
    free, why = pb.port_free(ctx["port"])
    while not free and time.time() - t0 < REBIND_S:
        time.sleep(1.0)
        free, why = pb.port_free(ctx["port"])
    if not free:
        return False, f"the port never bound again within {REBIND_S:g} s: {why}"
    rd = _run_dir(g)
    p = pb.PeerProc("serve-guest", peer_args(ctx["port"], extra), log_path=rd / f"coop_peer-{name}.log", out_path=rd / f"coop_peer-{name}.out")
    g.note(f"starting ({name}): {p.command_text()}")
    p.start()
    ctx["peer"] = p
    ctx["peers"].append(p)
    up = p.wait_for(pb.PEER["listening"], LISTEN_S)
    err = p.first(pb.PEER["error"])
    if up is None or err is not None:
        return False, f"the peer never listened ({err[1] if err else p.tail()})"
    conn = p.wait_for(pb.PEER["host_connected"], CONNECT_S)
    if conn is None or conn[2].group(1) != CODE:
        return False, f"the host never dialled the peer ({conn[1] if conn else p.tail()})"
    return True, conn[1]


def _h_setup(g, led: cb.Ledger, ctx: dict) -> bool:
    pb = _pb()
    cb.provenance(g)
    if getattr(g, "instance", None) is None:
        led.check("S179-H0", False, "refused: no --instance root (the H legs write Role=host into an instance ROOT's Memoria.ini, never the "
                                    "shared install's)")
        return False
    if ctx["port"] in (pb.OWNER_PORT, pb.WORLD_PORT, 49257):
        led.check("S179-H0", False, f"refused: {PORT_ENV}={ctx['port']} is another bench's port")
        return False
    free, why = pb.port_free(ctx["port"])
    if not free:
        led.check("S179-H0", False, f"refused: {why} -- nothing was edited")
        return False
    g.newgame()
    g.note(cb.seed_party(g, back_to=ctx["field"]))
    if g.state.field_id != ctx["field"]:
        g.warp(ctx["field"])
    try:
        g.no_encounters(True)
    except (HarnessError, AttributeError) as err:
        g.note(f"noencounter refused ({str(err)[:120]})")
    rd = _run_dir(g)
    p = pb.PeerProc("serve-guest", peer_args(ctx["port"]), log_path=rd / "coop_peer-idle.log", out_path=rd / "coop_peer-idle.out")
    p.start()
    ctx["peer"] = p
    ctx["peers"].append(p)
    if p.wait_for(pb.PEER["listening"], LISTEN_S) is None:
        led.check("S179-H0", False, f"the idle peer never listened ({p.tail()}) -- nothing was edited")
        return False
    ctx["ini_edited"] = True
    try:
        bak = g.instance.netsync(host_values(ctx["port"]), backup_to=rd / "ini")
        g.note(f"the instance ini: [Netsync] {host_values(ctx['port'])} (backup {bak})")
    except Exception as err:                             # noqa: BLE001 - an ini write never kills the run
        led.check("S179-H0", False, f"the instance ini edit failed: {err!r}"[:400])
        return False
    g.warp(ctx["field"])                                 # a same-field re-warp: Ensure reads the ini at a field load
    conn = p.wait_for(pb.PEER["host_connected"], CONNECT_S)
    ok = conn is not None and conn[2].group(1) == CODE
    led.check("S179-H0", ok, f"peer: {conn[1] if conn else 'no HOST connection: ' + p.tail(3)}")
    return ok


def _round_h(g, led: cb.Ledger, ctx: dict) -> None:
    if not _h_setup(g, led, ctx):
        led.close("not reached: S179-H0 (the host route) refused")
        return
    st = g.state
    ctx["new"] = cb.has(st, PROBE)
    ctx["stage"] = GM.stage_of(st)
    ctx["s179"] = ctx["stage"] >= 179
    led.check("S179-P0", *judge_probe(st))
    legs = ctx["legs"]
    if not ctx["s179"]:
        _measure(ctx, leg_rows(legs), _old_shape(st))
        led.unreached(leg_rows(legs), "OLD: no `netsync.guestmenu.host` -- an engine before s179 (nothing sent)")
        return
    lever = ctx["lever"]
    if ctx["calibrate"] and lever is not None and LEVER_OPS.get(lever):
        okl, whyl = _saop(g, ctx, *LEVER_OPS[lever])
        ctx["pulled"] = lever if okl else None
        g.note(f"CALIBRATION `guestmenu {' '.join(LEVER_OPS[lever])}` on the HOST: {'pulled' if okl else 'REFUSED: ' + whyl}")
    chars = party_chars(st)
    if "apply" in legs:
        _leg_apply_h(g, led, ctx, chars)
    if "invh" in legs:
        _leg_invh(g, led, ctx, chars)


def _peer_msgs(ctx: dict) -> list:
    p = ctx.get("peer")
    return [m for _t, m in p.lines()] if p is not None else []


def _leg_apply_h(g, led: cb.Ledger, ctx: dict, chars) -> None:
    raw = os.environ.get(H_ADD_ENV, "")
    c, named_why = pick_member(ids_member(raw), [x for x in chars if x is not None and int(x) >= 0],
                               next((x for x in chars if x is not None and int(x) >= 0), None))
    ids = parse_ids(raw)
    if named_why is not None:
        led.check("GM1-APPLY-H", False, f"not reached: {named_why} (the host's party)")
        return
    if c is None or ids is None:
        led.check("GM1-APPLY-H", False, "not reached: " + ("the host's party is empty" if c is None else
                                                            f"no ids: {H_ADD_ENV}=+ids:-ids unset (an SA this member has learned)"))
        return
    before = snap(g.state)
    spec = f"{c}:+{','.join(map(str, ids[0]))}:-{','.join(map(str, ids[1]))}"
    ok, why = start_peer(g, ctx, "apply", ["--intent-at", f"{INTENT_AT_S:g}", "--intent", spec])
    if not ok:
        led.check("GM1-APPLY-H", False, f"not reached: {why}")
        return
    ctx["peer"].wait_for(_RX_VERDICT, PEER_ANSWER_S)
    live = snap(g.state)
    time.sleep(LINE_PAST_S)
    gone = snap(g.state)
    msgs = _peer_msgs(ctx)
    if ctx["pulled"] == "applyoff":
        v = peer_verdict(msgs)
        _measure(ctx, "GM1-APPLY-H", v is not None and v[1] == "lever")
    led.check("GM1-APPLY-H", *judge_apply_h(msgs, before, live, gone, c))


def _leg_invh(g, led: cb.Ledger, ctx: dict, chars) -> None:
    for name in CASES:
        row = f"GM1-INV-{name}-H"
        args, made = h_intent_args(name, chars)
        if made[0] is None:
            led.check(row, False, f"not reached: {made[1]}")
            continue
        before = snap(g.state)
        ok, why = start_peer(g, ctx, f"inv-{name.lower()}", args)
        if not ok:
            led.check(row, False, f"not reached: {why}")
            continue
        ctx["peer"].wait_for(_RX_VERDICT, PEER_ANSWER_S)
        after = _settle(g, 0.3)
        msgs = _peer_msgs(ctx)
        led.check(row, *judge_case_h(name, made, msgs, before, after))
        lv = ctx["pulled"] or ""
        if lv.startswith("check:") and name in _BY_CHECK.get(lv.split(":")[1], ()):
            v = peer_verdict(msgs)
            _measure(ctx, row, v is not None and v[1] != BW.sa_result_name(CASES[name][0]))


def _release_h(g, led: cb.Ledger, ctx: dict) -> None:
    """S179-HR: the peer stopped FIRST, the instance ini put back, the host's levers released."""
    if "S179-HR" not in led.catalog:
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
    lev_ok, lev = True, "OLD: no s179 lever"
    if ctx.get("s179"):
        _saop(g, ctx, "clear")
        want = GM.lever_defaults(ctx.get("stage") or 179)   # [ff9mapkit netsync s180] by stage
        st = cb.poll(g, lambda s: (GM._gm(s).get("lever") or {}) == want, 3.0, "the levers released") or g.state
        lev = GM._gm(st).get("lever")
        lev_ok = lev == want
    stopped = all(p.how_ended is not None for p in ctx.get("peers", ()))
    led.check("S179-HR", stopped and (not ctx.get("ini_edited") or restored is not None) and lev_ok,
              f"peers stopped {stopped}; ini restored {restored!r}; levers {lev}")
