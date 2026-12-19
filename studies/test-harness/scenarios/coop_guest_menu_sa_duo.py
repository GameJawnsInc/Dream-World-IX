"""s179 -- THE GUEST'S MAIN MENU, RUNG 1 (support abilities): THE DUO (D) ROWS. [ff9mapkit netsync s179]
studies/field-coop/S168-DESIGN.md decisions 22-30, the GM1 bench rows and "Grounding on the new base (s179)" (d): every GM1 row the table
marks D -- APPLY's guest-to-host half, STALE, PATHS, SLOT, IMPACT, REDRAW, CUT -- on THE DUO (tools/harness/duo.py: two real games, one DLL
through the instance junction, the guest MIRRORING the host on its pairing field). coop_guest_menu_duo.py's duo moves and coop_guest_menu_
sa.py's press, readers and judges are IMPORTED, never copied (open_seated, close_out, ready, poll, wait_field, _fight_out, sa_press, the
`sa` / `host` readers). GM1-RESTART is not here: duo has no single-side relaunch (G-33) -- it is a row of the two-PC sheet
(studies/field-coop/TWO-PC-CHECKS-S173.md, C3), with its offline halves the proof's ledger rows.

THE STAGE, read off EACH game's probe (coop_guest_menu.stage_of): `netsync.guestmenu.host` published on both = s179 (NEW, LEVER); both
without it = OLD (the live s178: the s168 rung, `guestmenu` with no `host` / `sa` block); a mixed pair is GMD-D0 red. On OLD no s179 op
(`apply`, `check`, `intent`) and no `guestmenu` lever is EVER sent: every leg row reads "not reached" and the launch MEASURES s178's shape --
the seated guest's A1 confirm on the support list refused by the s168 census (refused +1 at A1, impactful 0, no `sa` block: GM1-APPLY's OLD
column, "buzz, sent +0").

THE ROUTE: duo.py pairs both games on HOME (250) with the HOST's party seeded through COOPPARTY (Zidane, Vivi, Garnet, Steiner), so the
seat is the host's party. THE MEMBER C: coop_guest_menu.SITE_PLANS["A1"]'s tries in order -- slot 0's lit labels are the solo bench's
impostor's (Freya), never Zidane's, so on the duo that try stops at its expect and slot 3 (Steiner, the bench's own lit list) is C; the
host's `host.last_char` names C's CharacterId. THE SUPPORT PRESS is coop_guest_menu_sa.sa_press (the bar's Equip, the list's first lit
row, Confirm = A1 / Special = A2); the HOST'S OWN MENU walks the same plan up to its key (`aim`), so both games point at the same row.
THE LAWS: coop_guest_menu's (THE PRE-INIT SAMPLE, THE ORDER SKEW, NEVER JUDGED WHILE SEATED: fp reads after the close); THE ECHO LAW (an
answer is judged only with the host's own book beside it: the guest's last_answer AND the host's applied / refused / apply_count deltas);
EVERY LEG PUTS THE HOST BACK (each toggle undone by its own pair -- A1 on, A2 off; the Order swap swapped back) and says so in a note,
never judged; THE DUO CANNOT PULL A SELFTEST-ROLE LEVER (the levers are ANY-ROLE `guestmenu` ops: `apply off` on the host, `close old` on
the guest); THE CAL RULE (COOP_CALIBRATE=1: exactly the predicted reds, each MEASURED).

THE LEGS (COOP_SAD_LEG, one per launch: `py tools/harness/duo.py studies/test-harness/scenarios/coop_guest_menu_sa_duo.py`):
  apply   GM1-APPLY-D the guest seated, its A1 on C's first lit row: exactly one entry (sa.sent +1, one 'sent to the host ... at A1'
          line); the HOST applies it (host.intents_rx / applied / apply_count +1, last_char C, its 'applied support abilities for' line,
          host_fp's players moved), its host line live, then gone past HostLineMs (4 s); THE ECHO: the guest's answer {that seq, applied},
          pending 0, reseats +1, buzzes +0, C not view only (both screens agree on C's set); at the close the GUEST's fp equal.
          GM1-PATHS-D an A2 Special on the same row forwards exactly one more entry (sent +1, one 'at A2' line), answered applied -- the
          host's players fingerprint back to the leg's start (the A1 toggle undone). GM1-IMPACT the host's own `impactful`
          (MainMenuScene.ImpactfulActionCount) +0 across both remote applies, while host.applied rose by 2.
          LEVER `applyoff` (the HOST's `guestmenu apply off`, held from GMD-D0: section 12's applyMask b0 clear -- the guest's A1 refused
          LEVER at HEAD: refused +1, sent +0, the LEVER words; all three rows red).
  stale   GM1-STALE both in menus: the guest seated; the HOST opens its own menu onto C's support list and toggles a DIFFERENT lit row
          (THE STALE SHAPE: the same row would make the guest's entry equal the host's set -- ALREADY, never STALE), its players
          fingerprint moved; then the guest's A1: answered stale (host.refused +1, last_why stale, applied +0, apply_count +0), the buzz
          (sa.buzzes +1, G-40), the STALE words, C re-seated (reseats +1: the snap back), and the host's edit survives (its players
          fingerprint unchanged by the guest's entry). Then the host toggles its row back (a note). LEVER none in game (gate 8 has no
          `check off`, by design: "cas" is refused); offline the stand-in's cas_skipped / refusal_silent.
  slot    GM1-SLOT the guest seated (C at its seat's slot 3); the HOST reorders its party on its own Order screen (slot 3 with slot 2:
          `netsync.dress.party` moves C), back to its HUD; the guest's A1 for C: answered applied, host.last_char C -- the entry is keyed
          by CharacterId, so it lands on C wherever C now stands. Then A1 again (undone) and the swap back (notes). LEVER none in game;
          offline the stand-in's slot_index_decoder (BW.sa_member_of_rule slot-keyed: the entry lands on the member at slot 3).
  redraw  GM1-REDRAW the guest seated; the HOST on its own Ability screen showing C's support list (ui Ability, group
          Ability.SupportAbility) with a shot; the guest's A1: applied while the host still shows that list, no 'co-op redraw faulted'
          line in the host's log, a second host shot. THE REDRAW ITSELF IS READ, not judged: the agent publishes no row state (only the
          highlighted label), so the two shots -- C's row lit as equipped and the stones count down in the second -- are the evidence
          (READ them). Then the guest's A2 undoes it (a note). LEVER none in game; offline the stand-in's redraw_off.
  cut     GM1-CUT (COOP_GMD_BATTLE=0: not run, configuration) the guest seated and AIMED on C's lit row (the plan up to its key); the
          host's `battle 67 -1`, unawaited; when the host reads gMode 2 (G-33: injected after the host's battle starts, so BATTLE is
          deterministic -- COOP_SAD_CUT_MS=<ms> presses that long after the send instead), the guest's Confirm: one entry sent; the menu
          closes at the cut (closes.cut +1); the answer {that seq, battle}; THE DEFERRED LINE: the battle words never on a sample whose
          close line is live, and seen after it; back on 250 after the fight, fp equal. IN-GAME UNKNOWN: whether the guest's own cut close
          has begun when the host reaches gMode 2 -- a press it swallowed reads "not reached (the race)", named, never a pass. LEVER
          `closeold` (the guest's `guestmenu close old`: closes.cut +0, the battle words shown while still seated).

WHAT NO LEG HERE REACHES (named, not hidden): GM1-RESTART (the two-PC sheet, C3); the redraw's pixels (the shots, READ); the in-flight half
of the `apply off` lever (an entry already sent when the host's lever lands, answered LEVER: no duo route times a lever inside one relay
hop -- the proof's gate-1 row); GM1-STALE / -SLOT / -REDRAW's mutants in game (no lever by design: the stand-in's faults, through the
twins, in tests/test_coop_guest_menu_sa_duo.py).
OFFLINE (tests/test_coop_guest_menu_sa_duo.py): the tables agree with each other, the docstring and the design's D rows; every pure judge
red on each wrong shape; each stand-in fault the tables name reddens exactly its row through the battlewire twins; OLD and each lever
through a stub duo (no s179 op on OLD, each lever its prediction, MEASURED).

PRECONDITIONS (THE OPERATOR'S): the s179 DLL deployed for NEW / LEVER, the live s178 for OLD (nothing here deploys); COOPPARTY (30604)
registered; controllers OFF, nobody at the keyboard; never under a running test suite; close the games after a lab.

    COOP_SAD_LEG=apply py tools/harness/duo.py studies/test-harness/scenarios/coop_guest_menu_sa_duo.py [--bridge-ports H,G]
    COOP_CALIBRATE=1 COOP_SAD_LEG=<leg> [COOP_SAD_LEVER=<lever>]   (OLD on s178; LEVER on s179)
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _coop_battle as cb                                  # noqa: E402 - the shared bench helpers beside this file
import coop_guest_menu as GM                               # noqa: E402 - rung 0's readers, moves and judges (imported)
import coop_guest_menu_duo as GMD                          # noqa: E402 - the s168 duo's moves (imported)
import coop_guest_menu_sa as SA                            # noqa: E402 - rung 1's press, readers and judges (imported)

HarnessError = cb.HarnessError
BW = GM.BW


def _env_int(name: str, default: int, lo: int = -1, hi: int = 600000) -> int:
    raw = str(os.environ.get(name, "") or "").strip()
    try:
        v = int(raw)
    except ValueError:
        return default
    return v if lo <= v <= hi else default


# ================================================================================================ the places, the times
HOME = GMD.HOME                                          # 250: duo.py's pairing field
SCENE, GROUP = GMD.SCENE, GMD.GROUP                      # `battle 67 -1` (the s168 cut leg's)
SA_GROUP = "Ability.SupportAbility"                      # the support list's NGUI group (SITE_PLANS' expect)
ORDER_GROUP = "MainMenu.Order"                           # MainMenuUI.OrderGroupButton (MainMenuUI.cs:907): the Order list
C_SLOT = 3                                               # THE MEMBER C: the seat's slot 3 (Steiner on the COOPPARTY party)
ANSWER_S = 6.0                                           # a press -> its answer (one relay hop each way, the host's tick)
LINE_PAST_S = SA.LINE_PAST_S                             # past HostLineMs: the host line is gone
HOST_FP_S = 4.0                                          # a host-side toggle -> its players fingerprint moved
PARTY_S = 4.0                                            # the Order swap -> `netsync.dress.party` moved
BATTLE_S = 15.0                                          # the host's `battle` -> gMode 2
CUT_WATCH_S = 30.0                                       # the line sampler's life from the press
CUT_MS = _env_int("COOP_SAD_CUT_MS", -1)                 # -1: press at the host's gMode 2; else that many ms after the send
REDRAW_FAULT = "the Ability screen's co-op redraw faulted"   # AbilityUI.CoopRedrawSupport's catch line (AbilityUI.cs, the s179 clone)
APPLIED_HEAD = "[NetSync] guest menu: applied support abilities for "    # BW.log_sa_host_applied's head
DETAIL_W = 1400
D_BATTLE = GMD.D_BATTLE

# ================================================================================================ the legs and rows
LEGS = ("apply", "stale", "slot", "redraw", "cut")
_RAW = (os.environ.get("COOP_SAD_LEG") or "apply").strip().lower()
LEG = _RAW if _RAW in LEGS else None
LEVER_RAW = (os.environ.get("COOP_SAD_LEVER") or "").strip().lower() or None

LEG_ROWS = {
    "apply": ("GM1-APPLY-D", "GM1-PATHS-D", "GM1-IMPACT"),
    "stale": ("GM1-STALE",),
    "slot": ("GM1-SLOT",),
    "redraw": ("GM1-REDRAW",),
    "cut": ("GM1-CUT",),
}
D0_TEXT = ("the pair: both games on 250 (FieldHUD), the guest mirroring; each game's stage read off its probe (both s179, or both s178 = "
           "OLD); SA.judge_probe green on each s179 game")
ROWS = {
    "GM1-APPLY-D": "the guest's A1: one entry sent (one 'at A1' line); the host applies it (intents_rx / applied / apply_count +1, last_char "
                   "C, its applied line, its players fingerprint moved), the host line live then gone past HostLineMs; the echo: answered "
                   "applied, pending 0, reseats +1, buzzes +0, C not view only; the guest's fp equal at the close",
    "GM1-PATHS-D": "an A2 Special on the same row forwards exactly one more entry (one 'at A2' line), answered applied; the host's players "
                   "fingerprint back to the leg's start",
    "GM1-IMPACT": "the host's own ImpactfulActionCount (`impactful`) +0 across both remote applies, host.applied +2",
    "GM1-STALE": "the host toggles another row of C first; the guest's A1: answered stale (host refused +1, last_why stale, applied +0, "
                 "apply_count +0), buzzes +1, the STALE words, reseats +1; the host's players fingerprint unchanged by the guest's entry",
    "GM1-SLOT": "the host swaps its party's slots 3 and 2 (dress.party moves C); the guest's A1 for C: answered applied, host.last_char C",
    "GM1-REDRAW": "the host on its own Ability screen showing C's support list through the guest's apply (applied +1 there), no "
                  "redraw-fault line; two host shots (READ: the row lit, the stones down)",
    "GM1-CUT": "the guest aimed on C's row, the host's battle at gMode 2, the guest's Confirm: one entry sent; closes.cut +1; answered "
               "battle; the battle words never under a live close line and seen after it; back on 250, fp equal",
}
CAL_TEXT = ("THE CAL RULE: exactly the predicted reds (OLD on s178: every leg row; a lever on s179: LEVER_PREDICTED; NEW: none), each "
            "predicted row MEASURING its shape")

#: [calibration] the levers per leg (COOP_SAD_LEVER; unset = the leg's first), each an ANY-ROLE `guestmenu` op on LEVER_ROLE's game
LEG_LEVERS = {"apply": ("applyoff",), "stale": (), "slot": (), "redraw": (), "cut": ("closeold",)}
LEVER_OPS = {"applyoff": ("apply", "off"), "closeold": ("close", "old")}
LEVER_READ = {"applyoff": ("apply", "off"), "closeold": ("close", "old")}
LEVER_ROLE = {"applyoff": "host", "closeold": "guest"}
LEVER_PREDICTED = {("apply", "applyoff"): LEG_ROWS["apply"], ("cut", "closeold"): LEG_ROWS["cut"]}
MEASURE = {
    "old": "the seated guest's A1 refused by the s168 census (refused +1 at A1, impactful 0) and no `sa` block: s178",
    "applyoff": "the guest's A1 refused LEVER at HEAD: refused +1, sa.sent +0, the LEVER words",
    "closeold": "no forced close at the host's battle (closes.cut +0) and the battle words shown while still seated",
}
#: the stand-in's GUEST_MENU_SA_FAULTS -> the D row each reddens (pinned offline through the battlewire twins: no duo stand-in models the
#: two-role wire, fakegame's s179 rung is the selftest bench's)
FAULT_REDS = {
    "cas_skipped": {"stale": ("GM1-STALE",)},             # gate 8 deleted: the guest's entry applies over the host's edit
    "refusal_silent": {"stale": ("GM1-STALE",)},          # no 102 on the STALE answer (G-40)
    "slot_index_decoder": {"slot": ("GM1-SLOT",)},        # the entry lands on whoever stands at slot 3
    "impactful_on_apply": {"apply": ("GM1-IMPACT",)},     # the remote apply raises the host's own count
    "capture_one_path": {"apply": ("GM1-PATHS-D",)},      # A2's stock body unbracketed: nothing forwarded
    "redraw_off": {"redraw": ("GM1-REDRAW",)},            # the hook off: the stale row (offline: the drawn set; in game: the shots)
    "close_leaves_sa_line": {"cut": ("GM1-CUT",)},        # the battle words under the close line, never after it (G-33's other order)
}


def leg_rows(leg: str) -> tuple:
    return LEG_ROWS.get(leg, ())


def old_predicted(leg: str) -> tuple:
    """OLD (PURE): s178 -- every leg row (none reads the same on s178: each needs an s179 forward)."""
    return leg_rows(leg)


def lever_of(leg: str, raw):
    levers = LEG_LEVERS.get(leg, ())
    if raw is None:
        return levers[0] if levers else None
    return raw if raw in levers else None


def catalog(leg: str, calibrate: bool = False) -> dict:
    c = {"GMD-D0": D0_TEXT}
    c.update({r: ROWS[r] for r in LEG_ROWS[leg]})
    if calibrate:
        c["S179D-CAL"] = CAL_TEXT
    return c


# ================================================================================================ the pure readers
_n, _d, snap = GM._n, GM._d, GM.snap
_sa, _host, _last, _line = SA._sa, SA._host, SA._last, SA._line


def stage(st) -> int:
    return GM.stage_of(st)


def players_fp(s: dict):
    """The host's own players fingerprint (`host_fp.components.players`; None until a section-12 build stamped it)."""
    return ((_n(s, "host_fp", default={}) or {}).get("components") or {}).get("players")


def party_of(st) -> list:
    """`netsync.dress.party` -- the CharacterId per party slot (-1 empty)."""
    p = cb.path(st, "netsync.dress.party") if st is not None else None
    return [int(x) for x in p] if isinstance(p, list) else []


def close_line_live(s: dict) -> bool:
    return bool((_n(s, "close_line", default={}) or {}).get("text"))


def lines_with(lines, needle: str) -> list:
    return [ln for ln in lines if needle in ln]


def stale_words(name=None):
    return BW.sa_line_rule(BW.SA_STALE, name)


def battle_words():
    return BW.sa_line_rule(BW.SA_BATTLE)


def lever_words(name=None):
    return BW.sa_line_rule(BW.SA_LEVER, name)


# ================================================================================================ the pure judges
def judge_d0(hs, gs, field: int = HOME) -> tuple:
    """GMD-D0 (PURE): both on ``field`` (FieldHUD), the guest mirroring, the stages equal and readable (both s179 = NEW, both s178 = OLD),
    SA.judge_probe green on each s179 game."""
    both = (hs is not None and gs is not None and hs.field_id == field and gs.field_id == field and hs.ui_state == "FieldHUD"
            and gs.ui_state == "FieldHUD" and cb.path(gs, "netsync.session.mirroring") is True)
    sh, sg = (stage(hs) if hs is not None else 0), (stage(gs) if gs is not None else 0)
    probes = [SA.judge_probe(x) for x in (hs, gs)] if sh >= 179 and sg >= 179 else []
    ok = both and sh == sg and sh >= 168 and all(p[0] for p in probes)
    return ok, (f"host {getattr(hs, 'ui_state', None)} {getattr(hs, 'field_id', None)} (s{sh}); guest {getattr(gs, 'ui_state', None)} "
                f"{getattr(gs, 'field_id', None)} (s{sg}), mirroring {cb.path(gs, 'netsync.session.mirroring') if gs is not None else None!r}"
                f"; probes {[p[1][:160] for p in probes] or 'OLD (no `host` block): nothing s179 sent'}")


def old_measured(rec: dict) -> bool:
    """OLD's shape (PURE): the seated A1 refused by the s168 census -- refused +1 at A1, impactful 0, no `sa` block."""
    a, b = rec.get("before") or {}, rec.get("after") or {}
    ref = _n(b, "refused", default={}) or {}
    return (bool(rec.get("reached")) and _d(a, b, "refused", "count") == 1 and ref.get("last_site") == "A1"
            and int(_n(b, "impactful", default=-1)) == 0 and "sa" not in (b.get("gm") or {}))


def applyoff_measured(rec: dict, line=None) -> bool:
    """`applyoff`'s shape (PURE): the A1 refused LEVER at HEAD -- refused +1, sa.sent +0, the LEVER words (``line``: the guest's line read
    right after the press; None = unread, not required)."""
    a, b = rec.get("before") or {}, rec.get("after") or {}
    return (bool(rec.get("reached")) and not rec.get("forwarded") and _d(a, b, "refused", "count") == 1 and _d(a, b, "sa", "sent") == 0
            and (line is None or line == lever_words()))


def _answer_is(s: dict, seq: int, word: str) -> bool:
    return _last(s) == {"seq": int(seq), "result": word}


def judge_apply_d(rec: dict, g0: dict, g1: dict, h0: dict, h_live: dict, h1: dict, h_gone: dict, glines, hlines, closed: dict) -> tuple:
    """GM1-APPLY-D (PURE). ``rec`` the guest's A1 press (sa_press), ``g0`` / ``g1`` the guest before the press / after its answer, ``h0`` /
    ``h_live`` / ``h1`` / ``h_gone`` the host before, while its line lives, after the answer and past HostLineMs, ``glines`` / ``hlines``
    each game's new log lines, ``closed`` the guest's settled snap after its close."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    sent = SA.sent_lines(glines, "A1")
    fwd = bool(rec.get("forwarded")) and _d(g0, rec.get("after") or g0, "sa", "sent") == 1 and len(sent) == 1
    char = _host(h1).get("last_char")
    hl = _host(h_live).get("line")
    host_ok = (_d(h0, h1, "host", "intents_rx") >= 1 and _d(h0, h1, "host", "applied") == 1 and _d(h0, h1, "host", "apply_count") == 1
               and isinstance(char, int) and char >= 0 and len(lines_with(hlines, APPLIED_HEAD)) == 1
               and players_fp(h1) is not None and players_fp(h1) != players_fp(h0))
    line_ok = isinstance(hl, str) and hl.startswith(BW.GM_LINE_PREFIX + "Your partner ") and _host(h_gone).get("line") is None
    echo = (_answer_is(g1, seq, "applied") and int(_sa(g1).get("pending", -1)) == 0 and _d(g0, g1, "sa", "reseats") == 1
            and _d(g0, g1, "sa", "buzzes") == 0 and char not in (_sa(g1).get("view_only") or []))
    fp_ok = bool((_n(closed, "fp", default={}) or {}).get("equal"))
    ok = fwd and host_ok and line_ok and echo and fp_ok
    return ok, (f"the press: forwarded {rec.get('forwarded')}, 'at A1' lines {len(sent)}; the host: intents_rx "
                f"+{_d(h0, h1, 'host', 'intents_rx')} applied +{_d(h0, h1, 'host', 'applied')} apply_count +{_d(h0, h1, 'host', 'apply_count')}"
                f" last_char {char!r}, applied lines {len(lines_with(hlines, APPLIED_HEAD))}, players fp {players_fp(h0)!r} -> "
                f"{players_fp(h1)!r}; its line {hl!r}, past HostLineMs {_host(h_gone).get('line')!r}; the echo {_last(g1)} (want seq {seq} "
                f"applied), pending {_sa(g1).get('pending')}, reseats +{_d(g0, g1, 'sa', 'reseats')}, buzzes +{_d(g0, g1, 'sa', 'buzzes')}, "
                f"view_only {_sa(g1).get('view_only')}; at the close fp equal {fp_ok}")


def judge_paths_d(rec2: dict, g1: dict, g2: dict, h1: dict, h2: dict, h0: dict, glines2) -> tuple:
    """GM1-PATHS-D (PURE): ``rec2`` the A2 press on the same row, ``g1`` / ``g2`` the guest before it / after its answer, ``h1`` / ``h2`` the
    host before / after, ``h0`` the host at the leg's start (its players fingerprint is back), ``glines2`` the guest's lines since A1's
    answer."""
    if not rec2.get("reached"):
        return False, f"not reached: {rec2.get('why')}"
    seq = int(_sa(g1).get("next_seq", -1))
    sent2 = SA.sent_lines(glines2, "A2")
    ok = (bool(rec2.get("forwarded")) and _d(g1, rec2.get("after") or g1, "sa", "sent") == 1 and len(sent2) == 1
          and _answer_is(g2, seq, "applied") and _d(h1, h2, "host", "applied") == 1
          and players_fp(h2) is not None and players_fp(h2) == players_fp(h0))
    return ok, (f"A2: forwarded {rec2.get('forwarded')}, sent +{_d(g1, rec2.get('after') or g1, 'sa', 'sent')}, 'at A2' lines {len(sent2)}; "
                f"answered {_last(g2)} (want seq {seq} applied); host applied +{_d(h1, h2, 'host', 'applied')}; players fp "
                f"{players_fp(h2)!r} (the leg's start {players_fp(h0)!r})")


def judge_impact(h0: dict, h2: dict) -> tuple:
    """GM1-IMPACT (PURE): the host's own `impactful` +0 across the remote applies, which happened (applied +2)."""
    imp0, imp2 = _n(h0, "impactful", default=None), _n(h2, "impactful", default=None)
    ok = (isinstance(imp0, int) and isinstance(imp2, int) and imp0 >= 0 and imp2 == imp0 and _d(h0, h2, "host", "applied") == 2)
    return ok, (f"the host's impactful {imp0!r} -> {imp2!r} across host.applied +{_d(h0, h2, 'host', 'applied')} (want +0 across +2)")


def judge_stale(toggled: dict, rec: dict, g0: dict, g1: dict, h0: dict, h_tog: dict, h1: dict, closed: dict) -> tuple:
    """GM1-STALE (PURE). ``toggled`` the host's own toggle {reached, why, label, other}; ``rec`` the guest's A1; ``g0`` / ``g1`` the guest
    before the press / after the answer (``g1['line_seen']``: the guest's line text read while the answer lived); ``h0`` the host before its
    own toggle, ``h_tog`` after it, ``h1`` after the guest's answer; ``closed`` the guest's settled snap after its close."""
    if not toggled.get("reached"):
        return False, f"not reached: the host's own toggle -- {toggled.get('why')}"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    moved = players_fp(h_tog) is not None and players_fp(h_tog) != players_fp(h0)
    host_ok = (_d(h_tog, h1, "host", "refused") == 1 and _host(h1).get("last_why") == "stale" and _d(h_tog, h1, "host", "applied") == 0
               and _d(h_tog, h1, "host", "apply_count") == 0 and players_fp(h1) == players_fp(h_tog))
    seen = g1.get("line_seen") or []
    words = any(isinstance(t, str) and t.startswith(BW.GM_LINE_PREFIX + "Your partner changed ") and t.endswith(" Try again.") for t in seen)
    guest_ok = (bool(rec.get("forwarded")) and _answer_is(g1, seq, "stale") and _d(g0, g1, "sa", "buzzes") == 1
                and _d(g0, g1, "sa", "reseats") == 1 and words)
    fp_ok = bool((_n(closed, "fp", default={}) or {}).get("equal"))
    ok = moved and host_ok and guest_ok and fp_ok
    return ok, (f"the host's own toggle of {toggled.get('other')!r} (the guest's row {toggled.get('label')!r}): players fp moved {moved}; "
                f"the guest's A1 forwarded {rec.get('forwarded')}, answered {_last(g1)} (want seq {seq} stale), buzzes "
                f"+{_d(g0, g1, 'sa', 'buzzes')}, reseats +{_d(g0, g1, 'sa', 'reseats')}, the STALE words {words} (lines {seen[-3:]}); the "
                f"host refused +{_d(h_tog, h1, 'host', 'refused')} last_why {_host(h1).get('last_why')!r} applied +{_d(h_tog, h1, 'host', 'applied')}"
                f" apply_count +{_d(h_tog, h1, 'host', 'apply_count')}, its edit survives {players_fp(h1) == players_fp(h_tog)}; at the close "
                f"fp equal {fp_ok}")


def judge_slot(swap: dict, rec: dict, g0: dict, g1: dict, h0: dict, h1: dict, closed: dict) -> tuple:
    """GM1-SLOT (PURE). ``swap`` the host's Order swap {reached, why, before, after} (dress.party lists); C = the CharacterId the guest's seat
    holds at C_SLOT (the party BEFORE the swap); after the swap C stands elsewhere; the guest's A1 for C answered applied, host.last_char C."""
    if not swap.get("reached"):
        return False, f"not reached: the host's Order swap -- {swap.get('why')}"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    before, after = list(swap.get("before") or []), list(swap.get("after") or [])
    c = before[C_SLOT] if len(before) > C_SLOT else -1
    moved = c >= 0 and c in after and after.index(c) != C_SLOT
    seq = int(_sa(g0).get("next_seq", -1))
    ok = (moved and bool(rec.get("forwarded")) and _answer_is(g1, seq, "applied") and _d(h0, h1, "host", "applied") == 1
          and _host(h1).get("last_char") == c and bool((_n(closed, "fp", default={}) or {}).get("equal")))
    return ok, (f"the host's party {before} -> {after}: C {c} moved off slot {C_SLOT} {moved}; the guest's A1 forwarded {rec.get('forwarded')}"
                f", answered {_last(g1)} (want seq {seq} applied); host applied +{_d(h0, h1, 'host', 'applied')} last_char "
                f"{_host(h1).get('last_char')!r} (want {c}); at the close fp equal {(_n(closed, 'fp', default={}) or {}).get('equal')}")


def judge_redraw(aim: dict, rec: dict, g0: dict, g1: dict, h0: dict, h_at: dict, hlines, shots, drawn=None, want=None) -> tuple:
    """GM1-REDRAW (PURE). ``aim`` the host's walk onto C's support list {reached, why}; ``rec`` the guest's A1; ``h_at`` the host's snap once
    applied +1 (it must still show the list: ui Ability, group SA_GROUP); ``hlines`` the host's new log lines (no redraw-fault line);
    ``shots`` the two host shots (both taken: READ). ``drawn`` / ``want``: the support set the host's screen draws and the applied set --
    the stand-in's witness (fakegame.gm_sa_screen); None in game, where the shots are the evidence."""
    if not aim.get("reached"):
        return False, f"not reached: the host's own support list -- {aim.get('why')}"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    on_list = h_at.get("ui") == "Ability" and h_at.get("group") == SA_GROUP
    fault = lines_with(hlines, REDRAW_FAULT)
    shot_ok = len([p for p in (shots or ()) if p]) == 2
    drawn_ok = True if drawn is None else sorted(drawn) == sorted(want or ())
    ok = (bool(rec.get("forwarded")) and _answer_is(g1, seq, "applied") and _d(h0, h_at, "host", "applied") == 1 and on_list and not fault
          and shot_ok and drawn_ok)
    return ok, (f"the guest's A1 forwarded {rec.get('forwarded')}, answered {_last(g1)} (want seq {seq} applied); the host at the apply: ui "
                f"{h_at.get('ui')!r} group {h_at.get('group')!r} label {h_at.get('label')!r}, applied +{_d(h0, h_at, 'host', 'applied')}; "
                f"redraw-fault lines {len(fault)}; shots {list(shots or ())} (READ: the row lit, the stones down)"
                + ("" if drawn is None else f"; the drawn set {sorted(drawn)} (the applied {sorted(want or ())})"))


def judge_cut(press: dict, g0: dict, samples: list, s_end: dict, landed: bool) -> tuple:
    """GM1-CUT (PURE). ``press`` {reached, why, forwarded, host_gmode, ms_after_battle}; ``g0`` the guest before the press; ``samples`` the
    line sampler's [(t, close_line_live, line_text, closes_cut_delta, last_answer)] from the press on; ``s_end`` the guest after the
    fight's return; ``landed`` back on HOME."""
    if not press.get("reached"):
        return False, f"not reached: {press.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    bw = battle_words()
    under = [i for i, x in enumerate(samples) if x[1] and x[2] == bw]
    closes = [i for i, x in enumerate(samples) if x[1]]
    after = [i for i, x in enumerate(samples) if not x[1] and x[2] == bw and closes and i > closes[0]]
    answered = any(x[4] == {"seq": seq, "result": "battle"} for x in samples) or _answer_is(s_end, seq, "battle")
    cut = _d(g0, s_end, "closes", "cut") == 1
    fp_ok = bool((_n(s_end, "fp", default={}) or {}).get("equal"))
    ok = bool(press.get("forwarded")) and cut and answered and closes and not under and after and landed and fp_ok
    return ok, (f"the press at host gMode {press.get('host_gmode')!r} ({press.get('ms_after_battle')!r} ms after it): forwarded "
                f"{press.get('forwarded')}; closes.cut +{_d(g0, s_end, 'closes', 'cut')}; answered battle {answered} (want seq {seq}); close "
                f"line live on {len(closes)} sample(s), the battle words under it on {len(under)}, after it on {len(after)}; back on {HOME} "
                f"{landed}, fp equal {fp_ok}")


def closeold_measured(g0: dict, samples: list, s_seated: dict) -> bool:
    """`closeold`'s shape (PURE): no forced close at the host's battle and the battle words shown while still seated."""
    bw = battle_words()
    return _d(g0, s_seated, "closes", "cut") == 0 and any(x[2] == bw for x in samples) and bool(_n(s_seated, "seated", default=False))


def cal_verdict(new: bool, lever, pulled, failed, pred, measured: dict, needs, skip=()) -> tuple:
    """S179D-CAL (PURE): coop_guest_menu.judge_cal -- never green on an s179 launch whose requested lever (one of THIS round's LEVER_OPS:
    GMD.cal_verdict knows s168's only) was not pulled, nor on one whose every predicted row a configuration left unrun."""
    if new and lever in LEVER_OPS and pulled is None:
        return False, (f"the calibration lever `guestmenu {' '.join(LEVER_OPS[lever])}` was not pulled (refused or never read back) -- "
                       "nothing calibrated")
    if new and pulled and not pred:
        return False, f"nothing calibrated: every predicted row unrun (configuration: {sorted(skip) or 'none'})"
    return GM.judge_cal(failed, pred, measured, needs)


# ================================================================================================ the moves
def _gmop(g, ctx: dict, *args) -> tuple:
    """`netsync guestmenu <args>` on ``g`` -- NEVER to a game without the s179 `host` block (OLD answers the usage line)."""
    if stage(g.state) < 179:
        return False, f"`guestmenu {' '.join(map(str, args))}` not sent (no `netsync.guestmenu.host`: an engine before s179)"
    ok, why = cb.try_ns(g, "guestmenu", *[str(a) for a in args])
    g.wait_frames(GM.SKEW_FRAMES)
    if ok:
        ctx.setdefault("sent", set()).add(id(g))
    return ok, why


def sa_press(g, site: str) -> dict:
    """THE SUPPORT PRESS (coop_guest_menu_sa.sa_press; a seam the tests replace)."""
    return SA.sa_press(g, {}, site)


def aim(g, site: str = "A1") -> dict:
    """SITE_PLANS[site] walked from the root up to its key (never pressed): on the list's lit row, on any game (the host's own menu or a
    seated guest). -> {reached, why, label, slot, lit}."""
    rec = {"reached": False, "why": "no try ran", "label": None, "slot": None, "lit": ()}
    trail = []
    for screen, char, steps in GM.SITE_PLANS[site]:
        if not GM._back_to_root(g):
            rec["why"] = f"not on the root ({g.state.ui_state!r})" + GM._trail_text(trail)
            return rec
        trail.append(f"{screen} c{char}")
        state, why = GM.goto_screen(g, screen, char=char)
        if state is None:
            rec["why"] = why + GM._trail_text(trail)
            continue
        stop, whys, lit = None, [], ()
        for step in steps[:-1]:                           # every step but the key
            if step[0] == "expect":
                lit = tuple(step[2])
                stop = GM._expect_step(g, screen, site, step, trail, whys)
            elif step[0] == "bar":
                if not any(GM._pick(g, lb, directions=("right", "down"), why=whys) for lb in step[1]):
                    stop = f"{screen}: no {step[1]} on the bar ({'; '.join(whys)})"
            elif step[0] == "group":
                if GM._group(g, step[1], f"{site}: {step[1]}") is None:
                    stop = f"{screen}: never reached {step[1]}"
            elif step[0] == "key":
                g.press(step[1])
            if stop:
                break
        if stop:
            rec["why"] = stop + GM._trail_text(trail)
            continue
        rec.update(reached=True, why="", label=getattr(g.state, "menu_label", None), slot=char, lit=lit)
        return rec
    return rec


def _host_snap(host) -> dict:
    return snap(host.state)


def _answered(g, seq: int, timeout: float = ANSWER_S, *, watch_line: bool = False) -> dict:
    """The guest once sa.last_answer names ``seq`` with nothing pending (or the timeout's); ``watch_line`` keeps every line text read on
    the way (s['line_seen'])."""
    seen = []

    def done(st):
        t = (GM._gm(st).get("line") or {}).get("text")
        if watch_line and t and (not seen or seen[-1] != t):
            seen.append(t)
        sa = GM._gm(st).get("sa") or {}
        return (sa.get("last_answer") or {}).get("seq") == seq and sa.get("pending") == 0
    st = cb.poll(g, done, timeout, f"the answer for seq {seq}")
    GM._skew(g)
    s = snap(st or g.state)
    t = _line(snap(g.state))
    if watch_line and t and (not seen or seen[-1] != t):
        seen.append(t)
    s["line_seen"] = seen
    return s


def _host_toggle_other(host, lit, label) -> dict:
    """On the host's own support list (aimed at ``label``): seek ANOTHER lit row and Confirm it -> {reached, why, label, other}."""
    others = tuple(x for x in lit if x != label)
    rec = {"reached": False, "why": "", "label": label, "other": None}
    if not others:
        rec["why"] = f"no other lit row than {label!r} in {lit}"
        return rec
    whys = []
    if not GM._seek(host, SA_GROUP, others, (), why=whys):
        rec["why"] = f"no other lit row reached ({'; '.join(whys)[:300]})"
        return rec
    rec["other"] = getattr(host.state, "menu_label", None)
    h0 = _host_snap(host)
    host.press("confirm")
    st = cb.poll(host, lambda s: players_fp(snap(s)) != players_fp(h0), HOST_FP_S, "the host's players fingerprint moved")
    rec["reached"] = st is not None
    if st is None:
        rec["why"] = f"the host's Confirm on {rec['other']!r} changed nothing (players fp {players_fp(h0)!r}; not enough stones?)"
    return rec


def order_swap(host, slot: int = C_SLOT) -> dict:
    """The HOST's own Order screen (MainMenuUI.ToggleOrder, MainMenuUI.cs:638-655): the root's Order, the character pick at ``slot``, the
    Order list one up (slot - 1), Confirm -- the two slots swap; then Cancel back to the HUD. -> {reached, why, before, after}."""
    rec = {"reached": False, "why": "", "before": party_of(host.state), "after": None}
    if GMD.ready(host) is None:
        rec["why"] = f"the host not ready on its HUD ({host.state.ui_state!r})"
        return rec
    out, _s = GM.press_menu(host, GMD._gctx(host))
    if out != "own":
        rec["why"] = f"the host's Menu press read {out!r} (its own menu expected)"
        GMD.close_out(host)
        return rec
    whys = []
    if not GM._pick(host, "Order", why=whys):
        rec["why"] = f"no 'Order' row on the host's root ({'; '.join(whys)[:200]})"
        GMD.close_out(host)
        return rec
    if GM._group(host, GM.CHAR_GROUP, "the Order's character pick") is None:
        rec["why"] = f"the Order pick opened no character pick (read {GM._where(host)})"
        GMD.close_out(host)
        return rec
    for _ in range(GM._char_downs(GM._CHAR_AT.get(id(host), 0), slot)):
        host.press("down")
        host.wait_frames(6)
    host.press("confirm")
    if GM._group(host, ORDER_GROUP, "the Order list") is None:
        rec["why"] = f"no {ORDER_GROUP} after the character pick (read {GM._where(host)})"
        GMD.close_out(host)
        return rec
    host.press("up")
    host.wait_frames(6)
    host.press("confirm")
    st = cb.poll(host, lambda s: party_of(s) != rec["before"], PARTY_S, "the host's party reordered")
    GM._CHAR_AT[id(host)] = slot - 1
    GMD.close_out(host)
    rec["after"] = party_of(host.state)
    rec["reached"] = st is not None
    if st is None:
        rec["why"] = f"the swap never showed on dress.party ({rec['before']} -> {rec['after']})"
    return rec


class _LineWatch(threading.Thread):
    """GM1-CUT's sampler: every 50 ms from the press, the guest's (t, close line live, line text, closes.cut delta, last_answer)."""

    def __init__(self, g, base: dict, seconds: float):
        super().__init__(daemon=True)
        self.g, self.base, self.until, self.samples, self.halt = g, base, time.time() + float(seconds), [], threading.Event()

    def run(self) -> None:
        while not self.halt.is_set() and time.time() < self.until:
            try:
                s = snap(self.g.state)
            except Exception:                              # noqa: BLE001 - a dead channel: the main thread reports it
                return
            self.samples.append((time.time(), close_line_live(s), _line(s), _d(self.base, s, "closes", "cut"), _last(s)))
            time.sleep(0.05)

    def stop(self) -> list:
        self.halt.set()
        self.join(2.0)
        return list(self.samples)


# ================================================================================================ the duo
PAIR = {"field": HOME, "host_setup": GMD._seed_host_to(HOME)}


def run_duo(d) -> None:
    """One duo leg (COOP_SAD_LEG): every row recorded (strict off); COOP_CALIBRATE=1 judges S179D-CAL by the stage (OLD) or the lever."""
    calibrate = cb.CALIBRATE
    strict, d.strict = d.strict, False
    if LEG is None:
        d.check(False, f"S179D-LEG: COOP_SAD_LEG={_RAW!r} names one of {LEGS}", "nothing was run past the pairing", cid="S179D-LEG")
        d.strict = strict
        return
    leg = LEG
    lever = lever_of(leg, LEVER_RAW) if calibrate else None
    if calibrate and LEVER_RAW is not None and lever is None:
        d.check(False, f"S179D-CAL: COOP_SAD_LEVER={LEVER_RAW!r} is not leg {leg!r}'s ({LEG_LEVERS[leg] or 'none'})", "nothing was edited",
                cid="S179D-CAL")
        d.strict = strict
        return
    cat = catalog(leg, calibrate)
    failed, done = [], set()
    ctx = {"leg": leg, "lever": lever, "pulled": None, "measured": {}, "new": False, "config_skip": set(), "sent": set()}

    def check(cid, ok, detail):
        if cid in done:
            return
        done.add(cid)
        if not ok:
            failed.append(cid)
        d.check(bool(ok), f"{cid}: {cat.get(cid, cid)}", str(detail)[:DETAIL_W], cid=cid)

    def rest(why):
        for cid in LEG_ROWS[leg]:
            if cid not in done:
                check(cid, False, f"not reached: {why}"[:DETAIL_W])

    try:
        if _d0(d, check, ctx) and _old_gate(d, rest, ctx):
            FNS[leg](d, check, rest, ctx)
    except HarnessError as err:
        d.note(f"the {leg} leg raised: {str(err)[:400]}")
        rest(f"the leg raised ({str(err)[:200]})")
    finally:
        rest("the leg ended before this row")
        for who, g in (("host", d.host), ("guest", d.guest)):
            if id(g) in ctx["sent"]:
                try:
                    ok, why = cb.try_ns(g, "guestmenu", "clear")
                    d.note(f"`guestmenu clear` on the {who}: {'ok' if ok else why[:120]}")
                except HarnessError:
                    pass
        if calibrate:
            skip = set(ctx["config_skip"])
            pred = old_predicted(leg) if not ctx["new"] else LEVER_PREDICTED.get((leg, ctx["pulled"]), ())
            pred = tuple(r for r in pred if r not in skip)
            ok, why = cal_verdict(ctx["new"], ctx["lever"], ctx["pulled"], set(failed) - skip, pred, ctx["measured"], pred, skip)
            d.check(ok, "S179D-CAL: CALIBRATION -- exactly the predicted duo rows red (OLD by the stage, else the lever's)",
                    f"{'s179' if ctx['new'] else 'OLD (s178)'}, lever {ctx['pulled']!r}: {why}; not run (configuration): "
                    f"{sorted(skip) or 'none'}", cid="S179D-CAL")
        d.strict = strict


def _measure(ctx: dict, rows, shape: bool) -> None:
    for r in rows if isinstance(rows, (tuple, list)) else (rows,):
        ctx["measured"][r] = ctx["measured"].get(r, False) or bool(shape)


def _d0(d, check, ctx: dict) -> bool:
    host, guest = d.host, d.guest
    gs = GMD.poll(guest, lambda s: s.ui_state == "FieldHUD" and s.field_id == HOME and cb.path(s, "netsync.session.mirroring") is True,
                  20.0, "the guest mirroring on the pairing field") or guest.state
    hs = host.state
    ok, why = judge_d0(hs, gs)
    check("GMD-D0", ok, why)
    ctx["new"] = stage(gs) >= 179 and stage(hs) >= 179
    fade = cb.ini_value(guest, "Interface", "FadeDuration")
    GMD.LAUNCH_FADE["ms"] = int(fade) if fade is not None and str(fade).strip().isdigit() else None
    d.note(f"the guest reads s{stage(gs)}, the host s{stage(hs)}; FadeDuration {GMD.LAUNCH_FADE['ms']!r} ms")
    paired = gs.field_id == HOME and gs.ui_state == "FieldHUD" and cb.path(gs, "netsync.session.mirroring") is True
    if not paired or stage(hs) != stage(gs):
        return False
    if ctx["new"] and ctx["lever"] in LEVER_OPS:
        role = LEVER_ROLE[ctx["lever"]]
        g = host if role == "host" else guest
        okl, whyl = _gmop(g, ctx, *LEVER_OPS[ctx["lever"]])
        fld, word = LEVER_READ[ctx["lever"]]
        st = GMD.poll(g, lambda s: (GM._gm(s).get("lever") or {}).get(fld) == word, 3.0, "the lever read back") or g.state
        ctx["pulled"] = ctx["lever"] if okl and (GM._gm(st).get("lever") or {}).get(fld) == word else None
        d.note(f"CALIBRATION `guestmenu {' '.join(LEVER_OPS[ctx['lever']])}` on the {role}: "
               f"{'pulled (held through the leg)' if ctx['pulled'] else 'REFUSED: ' + whyl}")
    return True


def _old_gate(d, rest, ctx: dict) -> bool:
    """OLD (s178): MEASURE the seated guest's A1 refused by the s168 census once, then every leg row reads 'not reached'. True = NEW."""
    if ctx["new"]:
        return True
    out, _pre, s = GMD.open_seated(d.guest)
    rec = {"reached": False, "why": f"the press did not seat ({out})"}
    if out == "seated":
        rec = sa_press(d.guest, "A1")
        GMD.close_out(d.guest)
    shape = old_measured(rec)
    _measure(ctx, old_predicted(ctx["leg"]), shape)
    d.note(f"s178's shape on the seated guest: the A1 confirm {'refused by the census (MEASURED)' if shape else 'NOT measured: ' + str(rec.get('why'))[:200]}")
    rest(f"OLD: no `netsync.guestmenu.host` -- an engine before s179 (nothing s179 sent); the A1 refusal {'measured' if shape else 'NOT measured'}")
    return False


def _seat(d, rest) -> bool:
    out, _pre, s = GMD.open_seated(d.guest)
    if out != "seated":
        rest(f"the guest's press did not seat ({out}: ui {s.get('ui')!r}, why {_n(s, 'why', default=None)!r})")
        return False
    return True


# ---- apply
def _leg_apply(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    h0, g0 = _host_snap(host), snap(guest.state)
    ga, ha = cb.mark(guest), cb.mark(host)
    rec = sa_press(guest, "A1")
    if ctx["pulled"] == "applyoff":
        line = _line(snap(guest.state))
        _measure(ctx, LEG_ROWS["apply"], applyoff_measured(rec, line))
        d.note(f"applyoff: the A1 {'refused' if not rec.get('forwarded') else 'FORWARDED'}; line {line!r}")
    seq = int(_sa(g0).get("next_seq", -1))
    live = GMD.poll(host, lambda s: bool((GM._gm(s).get("host") or {}).get("line")), ANSWER_S, "the host line") if rec.get("forwarded") else None
    h_live = snap(live or host.state)
    g1 = _answered(guest, seq)
    h1 = _host_snap(host)
    time.sleep(LINE_PAST_S)
    h_gone = _host_snap(host)
    glines, hlines = cb.new(guest, ga), cb.new(host, ha)
    # PATHS: A2 on the same row (the toggle undone)
    ga2 = cb.mark(guest)
    rec2 = sa_press(guest, "A2") if rec.get("forwarded") else {"reached": False, "why": "A1 forwarded nothing"}
    g2 = _answered(guest, int(_sa(g1).get("next_seq", -1))) if rec2.get("forwarded") else snap(guest.state)
    h2 = _host_snap(host)
    glines2 = cb.new(guest, ga2)
    closed = GMD.close_out(guest)
    check("GM1-APPLY-D", *judge_apply_d(rec, g0, g1, h0, h_live, h1, h_gone, glines, hlines, closed))
    check("GM1-PATHS-D", *judge_paths_d(rec2, g1, g2, h1, h2, h0, glines2))
    check("GM1-IMPACT", *judge_impact(h0, h2))
    d.note(f"the host put back: players fp {players_fp(h0)!r} -> {players_fp(h2)!r}")


# ---- stale
def _leg_stale(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    if GMD.ready(host) is None or GM.press_menu(host, GMD._gctx(host))[0] != "own":
        rest(f"the host's own menu did not open ({host.state.ui_state!r})")
        GMD.close_out(guest)
        return
    h0 = _host_snap(host)
    a = aim(host, "A1")
    toggled = {"reached": False, "why": a.get("why"), "label": a.get("label"), "other": None}
    if a.get("reached"):
        toggled = _host_toggle_other(host, a["lit"], a["label"])
    h_tog = _host_snap(host)
    g0 = snap(guest.state)
    rec = sa_press(guest, "A1") if toggled.get("reached") else {"reached": False, "why": "the host's toggle did not land"}
    seq = int(_sa(g0).get("next_seq", -1))
    g1 = _answered(guest, seq, watch_line=True) if rec.get("forwarded") else snap(guest.state)
    h1 = _host_snap(host)
    closed = GMD.close_out(guest)
    check("GM1-STALE", *judge_stale(toggled, rec, g0, g1, h0, h_tog, h1, closed))
    if toggled.get("reached"):                            # EVERY LEG PUTS THE HOST BACK: its own row toggled back
        host.press("confirm")
        cb.poll(host, lambda s: players_fp(snap(s)) == players_fp(h0), HOST_FP_S, "the host's toggle undone")
    GMD.close_out(host)
    d.note(f"the host put back: players fp {players_fp(h0)!r} -> {players_fp(_host_snap(host))!r}")


# ---- slot
def _leg_slot(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    swap = order_swap(host)
    h0, g0 = _host_snap(host), snap(guest.state)
    rec = sa_press(guest, "A1") if swap.get("reached") else {"reached": False, "why": "the host's Order swap did not land"}
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if rec.get("forwarded") else snap(guest.state)
    h1 = _host_snap(host)
    undo = sa_press(guest, "A1") if rec.get("forwarded") else {}
    if undo.get("forwarded"):
        _answered(guest, int(_sa(g1).get("next_seq", -1)))
    closed = GMD.close_out(guest)
    check("GM1-SLOT", *judge_slot(swap, rec, g0, g1, h0, h1, closed))
    if swap.get("reached"):
        back = order_swap(host)
        d.note(f"the host's party put back: {back.get('before')} -> {back.get('after')} ({back.get('why') or 'ok'})")


# ---- redraw
def _leg_redraw(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    if GMD.ready(host) is None or GM.press_menu(host, GMD._gctx(host))[0] != "own":
        rest(f"the host's own menu did not open ({host.state.ui_state!r})")
        GMD.close_out(guest)
        return
    a = aim(host, "A1")
    shots = [GMD.shot_note(d, host, "s179-redraw-before") if a.get("reached") else None]
    h0, g0, ha = _host_snap(host), snap(guest.state), cb.mark(host)
    rec = sa_press(guest, "A1") if a.get("reached") else {"reached": False, "why": "the host is not on C's support list"}
    at = GMD.poll(host, lambda s: _d(h0, snap(s), "host", "applied") >= 1, ANSWER_S, "the host applied") if rec.get("forwarded") else None
    host.wait_frames(GM.SKEW_FRAMES)
    h_at = snap(at or host.state)
    shots.append(GMD.shot_note(d, host, "s179-redraw-after") if at is not None else None)
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if rec.get("forwarded") else snap(guest.state)
    hlines = cb.new(host, ha)
    undo = sa_press(guest, "A2") if rec.get("forwarded") else {}
    if undo.get("forwarded"):
        _answered(guest, int(_sa(g1).get("next_seq", -1)))
    GMD.close_out(guest)
    GMD.close_out(host)
    check("GM1-REDRAW", *judge_redraw(a, rec, g0, g1, h0, h_at, hlines, shots))


# ---- cut
def _leg_cut(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not D_BATTLE:
        ctx["config_skip"].add("GM1-CUT")
        check("GM1-CUT", False, "not run (configuration): COOP_GMD_BATTLE=0 (the stand-in duo has no diorama model)")
        return
    if not _seat(d, rest):
        return
    a = aim(guest, "A1")
    if not a.get("reached"):
        rest(f"the guest never aimed on C's lit row: {a.get('why')}")
        GMD.close_out(guest)
        return
    g0 = snap(guest.state)
    t0 = time.time()
    try:
        host.send(f"battle {SCENE} {GROUP}", wait=False)
    except HarnessError as err:
        rest(f"the host's battle never started ({str(err)[:160]})")
        GMD.close_out(guest)
        return
    if CUT_MS >= 0:
        time.sleep(CUT_MS / 1000.0)
        hb = host.state
    else:
        hb = cb.poll(host, lambda s: s.gmode in (2, 4), BATTLE_S, "the host at gMode 2")
    tb = time.time()
    watch = _LineWatch(guest, g0, CUT_WATCH_S)
    watch.start()
    guest.press("confirm")
    guest.wait_frames(GM.SKEW_FRAMES)
    gp = snap(guest.state)
    press = {"reached": hb is not None, "why": "the host never reached gMode 2" if hb is None else "",
             "forwarded": _d(g0, gp, "sa", "sent") == 1, "host_gmode": getattr(hb, "gmode", None),
             "ms_after_battle": int((tb - t0) * 1000) if CUT_MS >= 0 else int((time.time() - tb) * 1000)}
    if hb is not None and not press["forwarded"]:
        press.update(reached=False, why=(f"the race: the guest's Confirm forwarded nothing at host gMode {press['host_gmode']!r} (its cut close "
                                         f"{'had begun' if _d(g0, gp, 'closes', 'cut') else 'not begun'}, ui {gp.get('ui')!r}) -- an IN-GAME "
                                         "UNKNOWN, retime with COOP_SAD_CUT_MS"))
    if ctx["pulled"] == "closeold":
        time.sleep(LINE_PAST_S)
        s_seated = snap(guest.state)
        _measure(ctx, LEG_ROWS["cut"], closeold_measured(g0, watch.samples, s_seated))
        GMD.close_out(guest)
    GMD._fight_out(host)
    landed = GMD.wait_field(guest, HOME, GMD.RETURN_S) is not None
    samples = watch.stop()
    s_end = snap(guest.state)
    check("GM1-CUT", *judge_cut(press, g0, samples, s_end, landed))


FNS = {"apply": _leg_apply, "stale": _leg_stale, "slot": _leg_slot, "redraw": _leg_redraw, "cut": _leg_cut}
