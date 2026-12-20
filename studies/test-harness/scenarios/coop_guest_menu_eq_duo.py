"""s180 -- THE GUEST'S MAIN MENU, RUNG 2 (equipment): THE DUO (D) ROWS. [ff9mapkit netsync s180]
studies/field-coop/S180-DESIGN.md section 10.2's rows marked D (tools/harness/duo.py: two real games, one DLL through the instance junction,
the guest MIRRORING the host on its pairing field). coop_guest_menu_duo.py's duo moves, coop_guest_menu_sa_duo.py's aim / Order swap /
line sampler and coop_guest_menu_eq.py's plans, press walker, readers and judges are IMPORTED, never copied.

THE STAGE, read off EACH game's probe (coop_guest_menu.stage_of): `netsync.guestmenu.eq` on both = s180 (NEW, LEVER); both without it = OLD
(the live s179: `host` and `sa`, no `eq`); a mixed pair is GMD-D0 red. On OLD no s180 op and no `guestmenu` lever is EVER sent: every leg row
reads "not reached" and the launch MEASURES s179's shape -- the seated guest's E1 on the Equip screen refused by the census (refused +1 at
E1, nothing sent, no `eq` block: GM2-LOOP-E1's OLD column, "census refused +1, sent +0").

THE ROUTE: duo.py pairs both games on HOME (250) with the HOST's party seeded through COOPPARTY (Zidane, Vivi, Garnet, Steiner in
DefaultEquipment) and then through GMBAG and GMEQUIP (the solo bench's own route, _seed_host_eq_to), so the seat is the host's party and the
host's seeded bag (each leg still reads its ids off the host's save, never a hard-coded id). THE MEMBER C: the seat's slot
EQ.M_SLOT (Vivi) unless a leg names another; Zidane (slot 0) for the SA-46 rows. THE LAWS: coop_guest_menu_sa_duo's (THE ECHO LAW, EVERY
LEG PUTS THE HOST BACK -- each change undone by its own pair, in a note, never judged --, THE DUO CANNOT PULL A SELFTEST-ROLE LEVER, THE CAL
RULE), ONE AT A TIME (each guest press answered before the next).

THE LEGS (COOP_EQD_LEG, one per launch: `py tools/harness/duo.py studies/test-harness/scenarios/coop_guest_menu_eq_duo.py`):
  apply     GM2-LOOP-E1-D the guest's E1 on C's accessory: one entry ('sent ... at E1'); the HOST applies it (host.eq intents_rx / applied /
            apply_count +1, last_kind 2, conserve ok, its players fingerprint moved, its 'applied equipment for' line, impactful +0);
            THE ECHO: answered {seq, kind 2, applied}, pending 0, sa.reseats +1, C not view only; the guest's fp equal at the close.
            GM2-LOOP-OFF-D the same piece Off (E2): applied, the record bag +1 / worn -1 (the host put back). GM2-LOOP-SWAP-D C's hat from
            the list (E1 on the head) applied with the record's old +1 / new -1, then swapped back. GM2-OPT-D C's Optimize: one entry,
            at least two slots, applied atomically, the host's 'optimized' line. LEVER `applyoffeq` (the HOST's `guestmenu apply off eq`: the
            guest's section 12 b1 clear, its E1 refused LEVER at HEAD: all four rows red).
  cascade   GM2-CASCADE (Zidane, the SA-46 wearer): PRECONDITION asserted first -- no other piece Zidane wears teaches SA 46 (the
            host's save, decoded through K1's tables: only the Wrist); then the guest's A1 turns Flee-Gil on (s179), then the guest's Off
            of the Wrist: the host's set drops SA 46 (its save) and its stones refund (the host's own `sa` capa read off the save: cur
            capa back up by Flee-Gil's cost); the guest's Equip and Ability screens shot (READ: both redrawn alike). Then the Wrist back
            on (a note). LEVER none in game (the proof's `eqgui.ability_redraw`).
  abilstale GM2-ABIL-STALE (lock 0/2 -- the default ini): the HOST on its own Ability support list for Zidane with Flee-Gil enabled and
            unlearned; the guest takes off the Wrist (applied); the host's Confirm on Flee-Gil writes nothing (its players fingerprint
            unchanged, no stones paid); the host's save holds no SA that is neither learned nor taught (decision 21). Then the Wrist back
            on (a note). LEVER none in game (the proof's generation-stamp mutant).
  staleslot GM2-STALE-SLOT the guest seated; the HOST takes C's hat Off on its own Equip screen first (its players fingerprint moved); the
            guest's E1 on C's accessory (its `before` the seat's): answered stale (host.eq refused +1, last_why stale, applied +0), the
            buzz, the STALE words, C re-seated; the host's edit survives. Then the host's hat back on (a note). LEVER none (the stand-in's
            cas_deleted, offline).
  stalebag  GM2-STALE-BAG the HOST puts the bag's LAST copy of a hat (COOP_EQD_LAST_HAT, a label: the K1 default "Feather Hat") on
            Zidane; the guest (seated before) equips that hat on C: answered gone, host.eq applied +0, no duplicate on either save (the
            host's item_totals for it unchanged by the guest's entry). LEVER none (the stand-in's owned_deleted, offline).
  slot      GM2-SLOT the HOST reorders slots 3 and 2 on its Order screen; the guest's E1 for C (seated before the swap) lands on C's
            CharacterId: answered applied, host.eq.last_char C. Then undone and swapped back (notes).
  redraw    GM2-REDRAW-HOST the HOST on its own Equip screen on C's Inventory list (two shots); the guest's E1 on C applies while the host
            still shows the list: no 'co-op redraw faulted' line, the host's highlighted row label UNCHANGED across the redraw (section 4.8:
            the cursor follows the previously highlighted item), the shots READ (equipment, parameters, list redrawn).
  hostlist  GM2-HOSTLIST needs the host's `redraw_off_equip`, which the s180 engine has as a PROOF mutant only (no harness lever): NOT RUN
            (CONFIGURATION), named -- the row is the two-PC sheet's and the proof's (`eqgui.list_guard`).
  cut       GM2-CUT (COOP_GMD_BATTLE=0: not run, configuration) the guest seated and AIMED on C's accessory list row; the host's `battle 67
            -1`; at the host's gMode 2 the guest's Confirm: one entry; the menu closes at the cut (closes.cut +1); answered battle (kind
            2); the battle words never under a live close line; back on 250 after the fight, fp equal. LEVER `closeold` (the guest's).
  save      GM2-SAVE the host's players fingerprint and decoded equipment / item_totals read (a same-field re-entry autosave) before and
            after the guest's E1 + Off on C (both applied): the equipment equal before and after (the Off undid the E1), item_totals
            equal, and nothing else moved (the save's other components).
  lever     GM2-LEVER-D three host levers in turn: `apply off eq` -- the guest's E1 LEVER, its A1 on Steiner applied; `apply off sa` -- E1
            applied, A1 LEVER; bare `apply off` -- both LEVER. Each applied change undone (notes).

WHAT NO LEG HERE REACHES (named): GM2-HOSTLIST's guard in game (no lever); true version skew (two PCs); the mixed-lock cascade (a per-root
ini: an untested duo idea); the redraw's pixels (the shots, READ).
OFFLINE (tests/test_coop_guest_menu_eq_duo.py): the tables agree with each other, the docstring and the design's D rows; every pure judge
red on each wrong shape; OLD and each lever through a stub duo (no s180 op on OLD, each lever its prediction, MEASURED).

PRECONDITIONS (THE OPERATOR'S): the s180 DLL deployed for NEW / LEVER, the live s179 for OLD (nothing here deploys); COOPPARTY (30604)
registered; controllers OFF, nobody at the keyboard; never under a running test suite; close the games after a lab.

    COOP_EQD_LEG=apply py tools/harness/duo.py studies/test-harness/scenarios/coop_guest_menu_eq_duo.py [--bridge-ports H,G]
    COOP_CALIBRATE=1 COOP_EQD_LEG=<leg> [COOP_EQD_LEVER=<lever>]   (OLD on s179; LEVER on s180)
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _coop_battle as cb                                  # noqa: E402 - the shared bench helpers beside this file
import coop_guest_menu as GM                               # noqa: E402 - rung 0's readers, moves and judges (imported)
import coop_guest_menu_duo as GMD                          # noqa: E402 - the s168 duo's moves (imported)
import coop_guest_menu_sa_duo as SAD                       # noqa: E402 - rung 1's duo: aim, the Order swap, the line sampler (imported)
import coop_guest_menu_eq as EQ                            # noqa: E402 - rung 2's plans, walker, readers and judges (imported)

HarnessError = cb.HarnessError
BW = GM.BW

# ================================================================================================ the places, the times
HOME = GMD.HOME
SCENE, GROUP = GMD.SCENE, GMD.GROUP
C_SLOT = EQ.M_SLOT                                       # THE MEMBER C: the seat's slot 1 (Vivi on the COOPPARTY party)
Z_SLOT = 0                                               # Zidane: the SA-46 wearer (the Wrist)
SA46 = 46                                                # Flee-Gil (K1: taught by the Wrist 88, the Desert Boots 192, the Gold Choker)
FLEE_GIL = ("Flee-Gil", "Flee Gil")                      # its support-list label
ANSWER_S = 6.0
HOST_FP_S = 4.0
BATTLE_S = 15.0
CUT_WATCH_S = 30.0
LAST_HAT = (os.environ.get("COOP_EQD_LAST_HAT") or "Feather Hat").strip()
REDRAW_FAULT = "the Equip screen's co-op redraw faulted"   # EquipUI.CoopRedrawEquip's catch line (EquipUI.cs, the s180 clone)
APPLIED_HEAD = "[NetSync] guest menu: applied equipment for "
DETAIL_W = 1400
D_BATTLE = GMD.D_BATTLE

# ================================================================================================ the legs and rows
LEGS = ("apply", "cascade", "abilstale", "staleslot", "stalebag", "slot", "redraw", "hostlist", "cut", "save", "lever")
_RAW = (os.environ.get("COOP_EQD_LEG") or "apply").strip().lower()
LEG = _RAW if _RAW in LEGS else None
LEVER_RAW = (os.environ.get("COOP_EQD_LEVER") or "").strip().lower() or None

LEG_ROWS = {
    "apply": ("GM2-LOOP-E1-D", "GM2-LOOP-OFF-D", "GM2-LOOP-SWAP-D", "GM2-OPT-D"),
    "cascade": ("GM2-CASCADE",),
    "abilstale": ("GM2-ABIL-STALE",),
    "staleslot": ("GM2-STALE-SLOT",),
    "stalebag": ("GM2-STALE-BAG",),
    "slot": ("GM2-SLOT",),
    "redraw": ("GM2-REDRAW-HOST",),
    "hostlist": ("GM2-HOSTLIST",),
    "cut": ("GM2-CUT",),
    "save": ("GM2-SAVE",),
    "lever": ("GM2-LEVER-D",),
}
D0_TEXT = ("the pair: both games on 250 (FieldHUD), the guest mirroring; each game's stage read off its probe (both s180, or both s179 = "
           "OLD); EQ.judge_probe green on each s180 game")
ROWS = {
    "GM2-LOOP-E1-D": "the guest's E1: one entry; the host applies it (host.eq intents_rx / applied / apply_count +1, last_kind 2, conserve "
                     "ok, its players fingerprint moved, one applied line, impactful +0); the echo: answered kind 2 applied, pending 0, "
                     "sa.reseats +1, C not view only; the guest's fp equal at the close",
    "GM2-LOOP-OFF-D": "the same piece Off: answered applied, the record bag +1 / worn -1",
    "GM2-LOOP-SWAP-D": "C's hat swapped from the list: applied, the record's old hat bag +1 / worn -1, the new bag -1 / worn +1",
    "GM2-OPT-D": "C's Optimize: one entry changing at least two slots, applied, conserve ok, the host's 'optimized' line",
    "GM2-CASCADE": "precondition: only the Wrist teaches Zidane SA 46; Flee-Gil on (A1), then the Wrist Off: the host's save drops SA 46 and "
                   "its stones refund; both guest screens shot (READ)",
    "GM2-ABIL-STALE": "the host on Zidane's support list (Flee-Gil enabled, unlearned); the guest's Wrist Off applied; the host's Confirm on "
                      "Flee-Gil writes nothing; its save holds no SA neither learned nor taught",
    "GM2-STALE-SLOT": "the host changes C's hat first; the guest's E1: answered stale (host refused +1, last_why stale, applied +0), the buzz, "
                      "the STALE words, C re-seated; the host's edit survives",
    "GM2-STALE-BAG": "the host equips the bag's last copy on Zidane; the guest's equip of it on C: answered gone, applied +0, the host's "
                     "item_totals for it unchanged by the guest's entry",
    "GM2-SLOT": "the host swaps its party's slots 3 and 2; the guest's E1 for C: answered applied, host.eq.last_char C",
    "GM2-REDRAW-HOST": "the host on its own Equip Inventory list for C through the guest's apply: applied there, no redraw-fault line, the "
                       "highlighted label unchanged across the redraw, two shots (READ)",
    "GM2-HOSTLIST": "the host's list guard under `redraw_off_equip`: not run (configuration) -- no harness lever (the proof's mutant only)",
    "GM2-CUT": "the guest aimed on C's list row, the host's battle at gMode 2, the guest's Confirm: one entry; closes.cut +1; answered "
               "battle (kind 2); the battle words never under a live close line; back on 250, fp equal",
    "GM2-SAVE": "the host's decoded equipment and item_totals equal before and after the guest's E1 + Off (both applied); nothing else "
                "moved",
    "GM2-LEVER-D": "host `apply off eq`: E1 LEVER, A1 applied; `apply off sa`: E1 applied, A1 LEVER; bare `apply off`: both LEVER",
}
CAL_TEXT = ("THE CAL RULE: exactly the predicted reds (OLD on s179: every leg row; a lever on s180: LEVER_PREDICTED; NEW: none), each "
            "predicted row MEASURING its shape")

LEG_LEVERS = {leg: () for leg in LEGS}
LEG_LEVERS.update({"apply": ("applyoffeq",), "cut": ("closeold",)})
LEVER_OPS = {"applyoffeq": ("apply", "off", "eq"), "closeold": ("close", "old")}
LEVER_READ = {"applyoffeq": ("apply_mask", BW.GM_APPLY_MASK_SA_SET), "closeold": ("close", "old")}
LEVER_ROLE = {"applyoffeq": "host", "closeold": "guest"}
LEVER_PREDICTED = {("apply", "applyoffeq"): LEG_ROWS["apply"], ("cut", "closeold"): LEG_ROWS["cut"]}
#: rows a launch never runs by its configuration (NOT RUN, named): the row -> why
CONFIG_ROWS = {"GM2-HOSTLIST": "the s180 engine has `redraw_off_equip` as a proof mutant only: no harness lever suppresses the host's redraw"}
MEASURE = {
    "old": "the seated guest's E1 refused by the census (refused +1 at E1, nothing sent) and no `eq` block: s179",
    "applyoffeq": "the guest's E1 refused LEVER at HEAD: refused +1, eq.sent +0, the LEVER words",
    "closeold": "no forced close at the host's battle (closes.cut +0) and the battle words shown while still seated",
}
#: the stand-in's GUEST_MENU_EQ_FAULTS -> the D row each reddens (pinned offline through the twins: no duo stand-in models the two-role wire)
FAULT_REDS = {
    "cas_deleted": {"staleslot": ("GM2-STALE-SLOT",)},
    "owned_deleted": {"stalebag": ("GM2-STALE-BAG",)},
    "slot_index_decoder": {"slot": ("GM2-SLOT",)},
    "impactful_on_apply": {"apply": ("GM2-LOOP-E1-D",)},
    "batch_partial": {"apply": ("GM2-OPT-D",)},
    "slot_before_moves": {"apply": ("GM2-LOOP-SWAP-D",)},
    "off_no_bag_add": {"apply": ("GM2-LOOP-OFF-D",)},
    "mask_ignored": {"lever": ("GM2-LEVER-D",)},
}


def leg_rows(leg: str) -> tuple:
    return LEG_ROWS.get(leg, ())


def old_predicted(leg: str) -> tuple:
    """OLD (PURE): s179 -- every leg row but the configuration's (none reads the same on s179: each needs a kind-2 forward)."""
    return tuple(r for r in leg_rows(leg) if r not in CONFIG_ROWS)


def lever_of(leg: str, raw):
    levers = LEG_LEVERS.get(leg, ())
    if raw is None:
        return levers[0] if levers else None
    return raw if raw in levers else None


def catalog(leg: str, calibrate: bool = False) -> dict:
    c = {"GMD-D0": D0_TEXT}
    c.update({r: ROWS[r] for r in LEG_ROWS[leg]})
    if calibrate:
        c["S180D-CAL"] = CAL_TEXT
    return c


# ================================================================================================ the pure readers
_n, _d, snap = GM._n, GM._d, GM.snap
_eq, _sa, _host, _heq, _last, _line = EQ._eq, EQ._sa, EQ._host, EQ._heq, EQ._last, EQ._line
players_fp, party_of, close_line_live, lines_with = SAD.players_fp, SAD.party_of, SAD.close_line_live, SAD.lines_with


def stage(st) -> int:
    return GM.stage_of(st)


def _answer_is(s: dict, seq: int, word: str) -> bool:
    return _last(s) == {"seq": int(seq), "kind": BW.GM_KIND_EQ_SET, "result": word}


def battle_words():
    return BW.eq_line_rule(BW.SA_BATTLE)


def lever_words(name=None):
    return BW.eq_line_rule(BW.SA_LEVER, name)


def stale_words(name=None):
    return BW.eq_line_rule(BW.SA_STALE, name)


# ================================================================================================ the pure judges
def judge_d0(hs, gs, field: int = HOME) -> tuple:
    """GMD-D0 (PURE): both on ``field`` (FieldHUD), the guest mirroring, the stages equal and readable (both s180 = NEW, both s179 = OLD),
    EQ.judge_probe green on each s180 game."""
    both = (hs is not None and gs is not None and hs.field_id == field and gs.field_id == field and hs.ui_state == "FieldHUD"
            and gs.ui_state == "FieldHUD" and cb.path(gs, "netsync.session.mirroring") is True)
    sh, sg = (stage(hs) if hs is not None else 0), (stage(gs) if gs is not None else 0)
    probes = [EQ.judge_probe(x) for x in (hs, gs)] if sh >= 180 and sg >= 180 else []
    ok = both and sh == sg and sh >= 179 and all(p[0] for p in probes)
    return ok, (f"host {getattr(hs, 'ui_state', None)} {getattr(hs, 'field_id', None)} (s{sh}); guest {getattr(gs, 'ui_state', None)} "
                f"{getattr(gs, 'field_id', None)} (s{sg}), mirroring {cb.path(gs, 'netsync.session.mirroring') if gs is not None else None!r}"
                f"; probes {[p[1][:160] for p in probes] or 'OLD (no `eq` block): nothing s180 sent'}")


def old_measured(rec: dict) -> bool:
    """OLD's shape (PURE): the seated E1 refused by the census -- refused +1 at E1, nothing sent, no `eq` block."""
    a, b = rec.get("before") or {}, rec.get("after") or {}
    ref = _n(b, "refused", default={}) or {}
    return (bool(rec.get("reached")) and _d(a, b, "refused", "count") == 1 and ref.get("last_site") == "E1"
            and _d(a, b, "sa", "sent") == 0 and "eq" not in (b.get("gm") or {}))


def applyoffeq_measured(rec: dict, line=None) -> bool:
    """`applyoffeq`'s shape (PURE): the E1 refused LEVER at HEAD -- refused +1, eq.sent +0, the LEVER words (``line`` None = unread)."""
    a, b = rec.get("before") or {}, rec.get("after") or {}
    return (bool(rec.get("reached")) and not rec.get("forwarded") and _d(a, b, "refused", "count") == 1 and _d(a, b, "eq", "sent") == 0
            and (line is None or line == lever_words()))


def judge_apply_e1(rec: dict, g0: dict, g1: dict, h0: dict, h1: dict, glines, hlines, closed: dict) -> tuple:
    """GM2-LOOP-E1-D (PURE): ``g0`` / ``g1`` the guest before the press / after its answer, ``h0`` / ``h1`` the host likewise."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    sent = EQ.eq_sent_lines(glines, "E1")
    fwd = bool(rec.get("forwarded")) and _d(g0, rec.get("after") or g0, "eq", "sent") == 1 and len(sent) == 1
    char = _heq(h1).get("last_char")
    host_ok = (_d(h0, h1, "host", "eq", "intents_rx") >= 1 and _d(h0, h1, "host", "eq", "applied") == 1
               and _d(h0, h1, "host", "eq", "apply_count") == 1 and _host(h1).get("last_kind") == BW.GM_KIND_EQ_SET
               and bool((_host(h1).get("conserve") or {}).get("ok")) and len(lines_with(hlines, APPLIED_HEAD)) == 1
               and players_fp(h1) is not None and players_fp(h1) != players_fp(h0) and _d(h0, h1, "impactful") == 0)
    # [ff9mapkit netsync s180] the re-seat witness is sa.reseats (every re-seat, GM:6980): eq.reseats counts only CHANGED slots (GM:7392),
    # +0 here by design (the guest's stock body already wears the host's set)
    echo = (_answer_is(g1, seq, "applied") and int(_eq(g1).get("pending", -1)) == 0 and _d(g0, g1, "sa", "reseats") >= 1
            and char not in (_eq(g1).get("view_only") or []))
    fp_ok = bool((_n(closed, "fp", default={}) or {}).get("equal"))
    ok = fwd and host_ok and echo and fp_ok
    return ok, (f"the press: forwarded {rec.get('forwarded')}, 'at E1' lines {len(sent)}; the host: intents_rx "
                f"+{_d(h0, h1, 'host', 'eq', 'intents_rx')} applied +{_d(h0, h1, 'host', 'eq', 'applied')} apply_count "
                f"+{_d(h0, h1, 'host', 'eq', 'apply_count')} last_kind {_host(h1).get('last_kind')!r} last_char {char!r}, conserve "
                f"{_host(h1).get('conserve')}, applied lines {len(lines_with(hlines, APPLIED_HEAD))}, players fp {players_fp(h0)!r} -> "
                f"{players_fp(h1)!r}, impactful +{_d(h0, h1, 'impactful')}; the echo {_last(g1)} (want seq {seq} kind 2 applied), pending "
                f"{_eq(g1).get('pending')}, sa.reseats +{_d(g0, g1, 'sa', 'reseats')} (eq.reseats +{_d(g0, g1, 'eq', 'reseats')}), view_only {_eq(g1).get('view_only')}; at the close fp "
                f"equal {fp_ok}")


def judge_record(rec: dict, g0: dict, g1: dict, h1: dict, item, bag_d: int, worn_d: int) -> tuple:
    """(PURE) A forward answered applied whose host.conserve record for ``item`` moved bag by ``bag_d`` and worn by ``worn_d``."""
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    r = EQ.conserve_rows(h1).get(int(item)) if item is not None else None
    ok = (bool(rec.get("forwarded")) and _answer_is(g1, seq, "applied") and r is not None and r[2] - r[0] == bag_d and r[3] - r[1] == worn_d
          and bool((_host(h1).get("conserve") or {}).get("ok")))
    return ok, (f"forwarded {rec.get('forwarded')}, answered {_last(g1)} (want seq {seq} kind 2 applied); the record for {item}: {r} (want "
                f"bag {bag_d:+d}, worn {worn_d:+d}), ok {(_host(h1).get('conserve') or {}).get('ok')}")


def judge_swap_d(rec: dict, g0: dict, g1: dict, h1: dict, old_hat) -> tuple:
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    rows = EQ.conserve_rows(h1)
    new = next((i for i, r in rows.items() if i != old_hat and r[2] - r[0] == -1 and r[3] - r[1] == 1), None)
    ro = rows.get(int(old_hat)) if old_hat is not None else None
    seq = int(_sa(g0).get("next_seq", -1))
    ok = (bool(rec.get("forwarded")) and _answer_is(g1, seq, "applied") and ro is not None and ro[2] - ro[0] == 1 and ro[3] - ro[1] == -1
          and new is not None)
    return ok, f"answered {_last(g1)} (want seq {seq} applied); the old hat {old_hat}: {ro}; the new piece {new}"


def judge_opt_d(rec: dict, g0: dict, g1: dict, h1: dict, glines) -> tuple:
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    sent = [x for x in EQ.sent_records(glines) if x["site"] == "E3"]
    slots = sent[-1]["slots"] if sent else 0
    seq = int(_sa(g0).get("next_seq", -1))
    hl = _host(h1).get("line")
    ok = (bool(rec.get("forwarded")) and len(sent) == 1 and slots >= 2 and _answer_is(g1, seq, "applied")
          and bool((_host(h1).get("conserve") or {}).get("ok")) and isinstance(hl, str) and "optimized" in hl)
    return ok, f"'at E3' lines {len(sent)}, slots {slots} (want >= 2); answered {_last(g1)}; conserve {_host(h1).get('conserve')}; line {hl!r}"


def taught_sa46(equip, items: dict, skip_slot=None) -> list:
    """The slots of ``equip`` whose piece teaches SA 46 (K1's Items table), ``skip_slot`` left out."""
    return [k for k, v in enumerate(equip or ()) if k != skip_slot and int(v) != EQ.NO
            and f"SA:{SA46}" in ((items.get(int(v)) or {}).get("abilities") or ())]


def judge_cascade(pre: tuple, on: tuple, off: tuple, sa_before: set, sa_after: set, capa: tuple, shots) -> tuple:
    """GM2-CASCADE (PURE): ``pre`` the precondition (ok, why); ``on`` / ``off`` the A1 / the Wrist Off answers (ok, why); ``sa_before`` /
    ``sa_after`` Zidane's enabled SAs on the host's save after A1 and after the Off; ``capa`` (cur capa after A1, after the Off, the cost)."""
    if not pre[0]:
        return False, f"not reached: the precondition -- {pre[1]}"
    if not on[0]:
        return False, f"not reached: Flee-Gil on -- {on[1]}"
    c1, c2, cost = capa
    ok = (off[0] and SA46 in sa_before and SA46 not in sa_after and c1 is not None and c2 is not None and cost is not None
          and c2 - c1 == cost and len([p for p in (shots or ()) if p]) == 2)
    return ok, (f"{pre[1]}; Flee-Gil on: {on[1][:120]}; the Wrist Off: {off[1][:160]}; Zidane's SAs {sorted(sa_before)} -> "
                f"{sorted(sa_after)} (want {SA46} dropped); cur capa {c1} -> {c2} (want +{cost}); shots {list(shots or ())} (READ)")


def judge_abilstale(aim: dict, off: tuple, fp_at: tuple, sa_on, learned, taught) -> tuple:
    """GM2-ABIL-STALE (PURE): ``aim`` the host on Flee-Gil {reached, why}; ``off`` the Wrist Off's answer; ``fp_at`` the host's players
    fingerprint (before its Confirm, after it); ``sa_on`` / ``learned`` / ``taught`` Zidane's on-set, learned set and gear-taught set (the
    host's save after)."""
    if not aim.get("reached"):
        return False, f"not reached: the host on Flee-Gil -- {aim.get('why')}"
    if not off[0]:
        return False, f"not reached: the Wrist Off -- {off[1]}"
    stray = sorted(set(sa_on or ()) - set(learned or ()) - set(taught or ()))
    ok = fp_at[0] is not None and fp_at[0] == fp_at[1] and not stray
    return ok, (f"the host's Confirm on Flee-Gil: players fp {fp_at[0]!r} -> {fp_at[1]!r} (want unchanged); SAs on and neither learned nor "
                f"taught: {stray or 'none'}")


def judge_stale_slot(changed: dict, rec: dict, g0: dict, g1: dict, h_tog: dict, h1: dict) -> tuple:
    if not changed.get("reached"):
        return False, f"not reached: the host's own change -- {changed.get('why')}"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    seen = g1.get("line_seen") or []
    words = any(isinstance(t, str) and t.startswith(BW.GM_LINE_PREFIX + "Your partner changed ") and t.endswith(" Try again.") for t in seen)
    ok = (bool(rec.get("forwarded")) and _answer_is(g1, seq, "stale") and _d(h_tog, h1, "host", "eq", "refused") == 1
          and _heq(h1).get("last_why") == "stale" and _d(h_tog, h1, "host", "eq", "applied") == 0 and players_fp(h1) == players_fp(h_tog)
          and _d(g0, g1, "eq", "reseats") >= 1 and words)
    return ok, (f"answered {_last(g1)} (want seq {seq} stale); host refused +{_d(h_tog, h1, 'host', 'eq', 'refused')} last_why "
                f"{_heq(h1).get('last_why')!r} applied +{_d(h_tog, h1, 'host', 'eq', 'applied')}; the host's edit survives "
                f"{players_fp(h1) == players_fp(h_tog)}; reseats +{_d(g0, g1, 'eq', 'reseats')}; the STALE words {words} ({seen[-3:]})")


def judge_stale_bag(taken: dict, rec: dict, g0: dict, g1: dict, h_tog: dict, h1: dict, totals: tuple) -> tuple:
    """GM2-STALE-BAG (PURE): ``totals`` the host's item_totals for the hat (after the host's own equip, after the guest's answer)."""
    if not taken.get("reached"):
        return False, f"not reached: the host's own equip of the last copy -- {taken.get('why')}"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    ok = (bool(rec.get("forwarded")) and _answer_is(g1, seq, "gone") and _heq(h1).get("last_why") == "gone"
          and _d(h_tog, h1, "host", "eq", "applied") == 0 and totals[0] is not None and totals[0] == totals[1])
    return ok, (f"answered {_last(g1)} (want seq {seq} gone); host last_why {_heq(h1).get('last_why')!r} applied "
                f"+{_d(h_tog, h1, 'host', 'eq', 'applied')}; the hat's item_totals {totals[0]!r} -> {totals[1]!r} (want unchanged)")


def judge_slot_d(swap: dict, rec: dict, g0: dict, g1: dict, h0: dict, h1: dict) -> tuple:
    if not swap.get("reached"):
        return False, f"not reached: the host's Order swap -- {swap.get('why')}"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    before, after = list(swap.get("before") or []), list(swap.get("after") or [])
    c = before[SAD.C_SLOT] if len(before) > SAD.C_SLOT else -1
    moved = c >= 0 and c in after and after.index(c) != SAD.C_SLOT
    seq = int(_sa(g0).get("next_seq", -1))
    ok = moved and bool(rec.get("forwarded")) and _answer_is(g1, seq, "applied") and _heq(h1).get("last_char") == c
    return ok, (f"the host's party {before} -> {after}: C {c} moved {moved}; answered {_last(g1)} (want seq {seq} applied); last_char "
                f"{_heq(h1).get('last_char')!r} (want {c})")


def judge_redraw_host(aim: dict, rec: dict, g0: dict, g1: dict, h0: dict, h_at: dict, hlines, shots, label_before) -> tuple:
    if not aim.get("reached"):
        return False, f"not reached: the host's own Equip list -- {aim.get('why')}"
    if not rec.get("reached"):
        return False, f"not reached: {rec.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    on_list = h_at.get("ui") == "Equip"
    fault = lines_with(hlines, REDRAW_FAULT)
    shot_ok = len([p for p in (shots or ()) if p]) == 2
    kept = label_before is not None and h_at.get("label") == label_before
    ok = (bool(rec.get("forwarded")) and _answer_is(g1, seq, "applied") and _d(h0, h_at, "host", "eq", "applied") == 1 and on_list
          and not fault and shot_ok and kept)
    return ok, (f"answered {_last(g1)} (want seq {seq} applied); the host at the apply: ui {h_at.get('ui')!r} group {h_at.get('group')!r} "
                f"label {h_at.get('label')!r} (before {label_before!r}); redraw-fault lines {len(fault)}; shots {list(shots or ())} (READ)")


def judge_cut(press: dict, g0: dict, samples: list, s_end: dict, landed: bool) -> tuple:
    if not press.get("reached"):
        return False, f"not reached: {press.get('why')}"
    seq = int(_sa(g0).get("next_seq", -1))
    bw = battle_words()
    under = [i for i, x in enumerate(samples) if x[1] and x[2] == bw]
    closes = [i for i, x in enumerate(samples) if x[1]]
    after = [i for i, x in enumerate(samples) if not x[1] and x[2] == bw and closes and i > closes[0]]
    want = {"seq": seq, "kind": BW.GM_KIND_EQ_SET, "result": "battle"}
    answered = any(x[4] == want for x in samples) or _last(s_end) == want
    cut = _d(g0, s_end, "closes", "cut") == 1
    fp_ok = bool((_n(s_end, "fp", default={}) or {}).get("equal"))
    ok = bool(press.get("forwarded")) and cut and answered and bool(closes) and not under and bool(after) and landed and fp_ok
    return ok, (f"the press at host gMode {press.get('host_gmode')!r}: forwarded {press.get('forwarded')}; closes.cut "
                f"+{_d(g0, s_end, 'closes', 'cut')}; answered battle {answered}; close line live on {len(closes)}, the battle words under it "
                f"on {len(under)}, after it on {len(after)}; back on {HOME} {landed}, fp equal {fp_ok}")


def judge_save(fp0, fp1, answers) -> tuple:
    """GM2-SAVE (PURE): ``fp0`` / ``fp1`` the host's cb.fingerprint before / after; ``answers`` [(ok, why)] the E1 and the Off."""
    if fp0 is None or fp1 is None:
        return False, "not reached: the host's save was not read"
    bad = [w for ok, w in answers if not ok]
    if bad or len(answers) != 2:
        return False, f"not reached: the guest's changes did not both apply ({bad})"
    eq_same = fp0.get("equip") == fp1.get("equip")
    tot_same = fp0.get("item_totals") == fp1.get("item_totals")
    moved = sorted(k for k in (set(fp0.get("components") or {}) | set(fp1.get("components") or {}))
                   if (fp0.get("components") or {}).get(k) != (fp1.get("components") or {}).get(k))
    ok = eq_same and tot_same and not moved
    return ok, f"equipment equal {eq_same}; item_totals equal {tot_same}; other components moved: {moved or 'none'}"


def judge_lever_d(phases: dict) -> tuple:
    return EQ.judge_lever(phases)


def cal_verdict(new: bool, lever, pulled, failed, pred, measured: dict, needs, skip=()) -> tuple:
    """S180D-CAL (PURE): coop_guest_menu_sa_duo.cal_verdict's rule for this round's LEVER_OPS."""
    if new and lever in LEVER_OPS and pulled is None:
        return False, (f"the calibration lever `guestmenu {' '.join(LEVER_OPS[lever])}` was not pulled (refused or never read back) -- "
                       "nothing calibrated")
    if new and pulled and not pred:
        return False, f"nothing calibrated: every predicted row unrun (configuration: {sorted(skip) or 'none'})"
    return GM.judge_cal(failed, pred, measured, needs)


# ================================================================================================ the moves
def _gmop(g, ctx: dict, *args) -> tuple:
    """`netsync guestmenu <args>` on ``g`` -- NEVER to a game without `netsync.guestmenu.eq` (OLD answers the usage line)."""
    if stage(g.state) < 180:
        return False, f"`guestmenu {' '.join(map(str, args))}` not sent (no `netsync.guestmenu.eq`: an engine before s180)"
    ok, why = cb.try_ns(g, "guestmenu", *[str(a) for a in args])
    g.wait_frames(GM.SKEW_FRAMES)
    if ok:
        ctx.setdefault("sent", set()).add(id(g))
    return ok, why


def eq_press(g, name: str, slot: int | None = None) -> dict:
    """A guest equipment press (EQ.PLANS[name], the bench slot replaced by ``slot`` when given). A seam the tests replace."""
    tries = [(scr, slot if slot is not None else ch, steps) for scr, ch, steps in EQ.PLANS[name]]
    return EQ.drive_plan(g, {}, tries, none_ok=name in EQ.STOCK_REFUSALS)


def sa_press_at(g, slot: int, labels=None) -> dict:
    """A support-ability A1 on bench ``slot``'s first of ``labels`` (default: coop_guest_menu's lit list for that slot). A seam."""
    lit = tuple(labels) if labels else dict(GM._LIT_SAS).get(int(slot))
    if not lit:
        return {"reached": False, "forwarded": False, "why": f"no lit labels for slot {slot}", "before": None, "after": None, "line": None}
    return EQ.drive_plan(g, {}, [("Ability", int(slot), (("bar", ("Equip",)), ("expect", "Ability.SupportAbility", lit), ("key", "confirm")))])


def host_change(host, name: str, slot: int) -> dict:
    """The HOST's own menu: EQ.PLANS[name] on ``slot`` walked to its last key (no census: none_ok), its players fingerprint moved. A seam."""
    h0 = snap(host.state)
    rec = {"reached": False, "why": "", "label": None}
    if GMD.ready(host) is None or GM.press_menu(host, GMD._gctx(host))[0] != "own":
        rec["why"] = f"the host's own menu did not open ({host.state.ui_state!r})"
        return rec
    r = EQ.drive_plan(host, {}, [(scr, slot, steps) for scr, _c, steps in EQ.PLANS[name]], none_ok=True)
    st = cb.poll(host, lambda s: players_fp(snap(s)) != players_fp(h0), HOST_FP_S, "the host's players fingerprint moved")
    GMD.close_out(host)
    rec.update(reached=bool(r.get("reached")) and st is not None, label=getattr(host.state, "menu_label", None),
               why=r.get("why") or ("" if st is not None else f"the host's {name} changed nothing (players fp {players_fp(h0)!r})"))
    return rec


def host_aim(host, screen: str, slot: int, steps) -> dict:
    """The HOST's own menu walked onto ``screen`` for ``slot`` through ``steps`` (never the last Confirm). A seam."""
    rec = {"reached": False, "why": "", "label": None}
    if GMD.ready(host) is None or GM.press_menu(host, GMD._gctx(host))[0] != "own":
        rec["why"] = f"the host's own menu did not open ({host.state.ui_state!r})"
        return rec
    r = EQ.drive_plan(host, {}, [(screen, slot, tuple(steps))], none_ok=True)
    rec.update(reached=bool(r.get("reached")), why=r.get("why") or "", label=getattr(host.state, "menu_label", None))
    return rec


def host_save(host) -> tuple:
    """The host's own save (a same-field re-entry autosave): (fingerprint, tree) -- either None, named in the notes. A seam."""
    fp, _why = cb.fingerprint(host, field=HOME)
    tree, _w2 = cb.extra_tree(host, field=HOME)
    return fp, tree


def k1_tables(g):
    return EQ.k1_tables(g)


def _capa(p: dict):
    """A save PLAYER's current stone capacity: `cur.capa` (PLAYER.cur), else `info.capa` / `capa` -- None when no such key (named)."""
    for path in (("cur", "capa"), ("info", "capa"), ("capa",)):
        v = p
        for k in path:
            v = v.get(k) if isinstance(v, dict) else None
        if isinstance(v, int):
            return v
    return None


def learned_sas(p: dict, learn: dict) -> set:
    """The SAs a save PLAYER has LEARNED: its learn list's SA rows whose AP (`pa` / `pa_extended`, the learn list's order) reached the row's
    AP (K1's learn table: {"SA:x": (ap, comment)} in file order)."""
    pa = p.get("pa_extended") if isinstance(p.get("pa_extended"), list) else p.get("pa") or []
    # [ff9mapkit netsync s180] a real extra save's pa_extended is [{"id": ability id, "cur": ap}], keyed by ID (an SA x is ability id
    # ff9abil.GetAbilityIdFromSupportAbility(x) = (x // 64) * 256 + x % 64 + 192), not by the learn list's order; the positional int form
    # is the old-format `pa`
    by_id = {int(e["id"]): int(e.get("cur", 0)) for e in pa if isinstance(e, dict) and "id" in e}
    out = set()
    for i, (k, v) in enumerate(learn.items()):
        if not str(k).startswith("SA:"):
            continue
        sa = int(str(k)[3:])
        if by_id:
            cur = by_id.get((sa // 64) * 256 + sa % 64 + 192)
        else:
            cur = pa[i] if i < len(pa) and not isinstance(pa[i], dict) else None
        if cur is not None and int(cur) >= int(v[0]):
            out.add(sa)
    return out


def _zidane(tree) -> dict:
    players = ((tree or {}).get("40000_Common") or {}).get("players") or []
    return next((p for p in players if (p.get("info") or {}).get("slot_no") == 0), {}) or {}


def _answered(g, seq: int, timeout: float = ANSWER_S, *, watch_line: bool = False) -> dict:
    seen = []

    def done(st):
        t = (GM._gm(st).get("line") or {}).get("text")
        if watch_line and t and (not seen or seen[-1] != t):
            seen.append(t)
        e = GM._gm(st).get("eq") or {}
        return (e.get("last_answer") or {}).get("seq") == seq and e.get("pending") == 0
    st = cb.poll(g, done, timeout, f"the kind-2 answer for seq {seq}")
    GM._skew(g)
    s = snap(st or g.state)
    s["line_seen"] = seen
    return s


def _press_answer(guest, name: str, slot=None) -> tuple:
    g0 = snap(guest.state)
    rec = eq_press(guest, name, slot)
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if rec.get("forwarded") else snap(guest.state)
    return rec, g0, g1


# ================================================================================================ the duo
def _seed_host_eq_to(field: int):
    """PAIR's host_setup (S180-DESIGN.md:955, review bench-1): the HOST runs the solo bench's route -- COOPPARTY -> GMBAG -> GMEQUIP -> the
    leg's ``field`` -- so its bag holds the Desert Boots (E1), the swap hats (SWAP, the last-copy hat), the x99 shirts and the better gear
    (OPT) every D leg presses. Like GMD._seed_host_to it never warps back to ``g.state.field_id`` (field 70 right after New Game): each
    seeder hands on to the NEXT seeder when that one is registered, else straight to ``field``. One note, the three seeders' joined."""
    def seed(g) -> str:
        party = cb.seed_party(g, back_to=GM.BAG_FIELD if EQ._registered(g, GM.BAG_FIELD) else field)
        bag = GM.seed_bag(g, back_to=EQ.EQUIP_FIELD if EQ._registered(g, EQ.EQUIP_FIELD) else field)
        equip = EQ.seed_equip(g, back_to=field)
        if g.state.field_id != field:
            g.warp(field)
        return f"{party}; {bag}; {equip}"
    seed.field = field
    return seed


PAIR = {"field": HOME, "host_setup": _seed_host_eq_to(HOME)}


def run_duo(d) -> None:
    """One duo leg (COOP_EQD_LEG): every row recorded (strict off); COOP_CALIBRATE=1 judges S180D-CAL by the stage (OLD) or the lever."""
    calibrate = cb.CALIBRATE
    strict, d.strict = d.strict, False
    if LEG is None:
        d.check(False, f"S180D-LEG: COOP_EQD_LEG={_RAW!r} names one of {LEGS}", "nothing was run past the pairing", cid="S180D-LEG")
        d.strict = strict
        return
    leg = LEG
    lever = lever_of(leg, LEVER_RAW) if calibrate else None
    if calibrate and LEVER_RAW is not None and lever is None:
        d.check(False, f"S180D-CAL: COOP_EQD_LEVER={LEVER_RAW!r} is not leg {leg!r}'s ({LEG_LEVERS[leg] or 'none'})", "nothing was edited",
                cid="S180D-CAL")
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
            d.check(ok, "S180D-CAL: CALIBRATION -- exactly the predicted duo rows red (OLD by the stage, else the lever's)",
                    f"{'s180' if ctx['new'] else 'OLD (s179)'}, lever {ctx['pulled']!r}: {why}; not run (configuration): "
                    f"{sorted(skip) or 'none'}", cid="S180D-CAL")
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
    ctx["new"] = stage(gs) >= 180 and stage(hs) >= 180
    d.note(f"the guest reads s{stage(gs)}, the host s{stage(hs)}")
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
    """OLD (s179): MEASURE the seated guest's E1 refused by the census once, then every leg row reads 'not reached'. True = NEW."""
    if ctx["new"]:
        return True
    out, _pre, s = GMD.open_seated(d.guest)
    rec = {"reached": False, "why": f"the press did not seat ({out})"}
    if out == "seated":
        rec = eq_press(d.guest, "E1")
        GMD.close_out(d.guest)
    shape = old_measured(rec)
    _measure(ctx, old_predicted(ctx["leg"]), shape)
    d.note(f"s179's shape on the seated guest: the E1 confirm {'refused by the census (MEASURED)' if shape else 'NOT measured: ' + str(rec.get('why'))[:200]}")
    rest(f"OLD: no `netsync.guestmenu.eq` -- an engine before s180 (nothing s180 sent); the E1 refusal {'measured' if shape else 'NOT measured'}")
    return False


def _seat(d, rest) -> bool:
    out, _pre, s = GMD.open_seated(d.guest)
    if out != "seated":
        rest(f"the guest's press did not seat ({out}: ui {s.get('ui')!r}, why {_n(s, 'why', default=None)!r})")
        return False
    return True


def _c_equip(d) -> list | None:
    fp, _t = host_save(d.host)
    party = party_of(d.host.state)
    c = party[C_SLOT] if len(party) > C_SLOT else None
    return next((list(v) for ch, v in (fp or {}).get("equip") or [] if ch == c), None)


# ---- apply
def _leg_apply(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    worn = _c_equip(d)
    if not _seat(d, rest):
        return
    h0, g0 = snap(host.state), snap(guest.state)
    ga, ha = cb.mark(guest), cb.mark(host)
    rec = eq_press(guest, "E1")
    if ctx["pulled"] == "applyoffeq":
        line = _line(snap(guest.state))
        _measure(ctx, LEG_ROWS["apply"], applyoffeq_measured(rec, line))
        d.note(f"applyoffeq: the E1 {'refused' if not rec.get('forwarded') else 'FORWARDED'}; line {line!r}")
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if rec.get("forwarded") else snap(guest.state)
    h1 = snap(host.state)
    glines, hlines = cb.new(guest, ga), cb.new(host, ha)
    new_acc = next((i for i, r in EQ.conserve_rows(h1).items() if r[3] - r[1] == 1), None)
    r2, g2a, g2 = _press_answer(guest, "MOON_OFF", C_SLOT) if rec.get("forwarded") else ({"reached": False, "why": "the E1 forwarded nothing"},
                                                                                           g1, g1)
    h2 = snap(host.state)
    r3, g3a, g3 = _press_answer(guest, "SWAP", C_SLOT) if r2.get("forwarded") else ({"reached": False, "why": "the Off forwarded nothing"},
                                                                                     g2, g2)
    h3 = snap(host.state)
    ga4 = cb.mark(guest)
    r4, g4a, g4 = _press_answer(guest, "OPT", C_SLOT) if r3.get("reached") else ({"reached": False, "why": "the swap never ran"}, g3, g3)
    h4 = snap(host.state)
    glines4 = cb.new(guest, ga4)
    closed = GMD.close_out(guest)
    check("GM2-LOOP-E1-D", *judge_apply_e1(rec, g0, g1, h0, h1, glines, hlines, closed))
    check("GM2-LOOP-OFF-D", *judge_record(r2, g2a, g2, h2, new_acc, 1, -1))
    check("GM2-LOOP-SWAP-D", *judge_swap_d(r3, g3a, g3, h3, (worn or [EQ.NO, EQ.NO])[1] if worn else None))
    check("GM2-OPT-D", *judge_opt_d(r4, g4a, g4, h4, glines4))
    d.note(f"the host's C before the leg {worn}: put back by the operator's reload if the Optimize kept slots (players fp "
           f"{players_fp(h0)!r} -> {players_fp(h4)!r})")


# ---- cascade
def _leg_cascade(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    tables = k1_tables(host)
    fp, tree = host_save(host)
    z = _zidane(tree)
    if tables is None or not z:
        rest(f"K1's tables or the host's save unread ({'tables' if tables is None else 'save'})")
        return
    items = tables[0]
    equip = list(z.get("equip") or [])
    wrist = taught_sa46(equip, items)
    others = taught_sa46(equip, items, skip_slot=2)
    pre = ((wrist == [2] and not others), f"Zidane's gear {equip}: SA-46 teachers at slots {wrist} (want only the wrist, slot 2)")
    if not pre[0]:
        check("GM2-CASCADE", *judge_cascade(pre, (False, ""), (False, ""), set(), set(), (None, None, None), ()))
        return
    if not _seat(d, rest):
        return
    g0 = snap(guest.state)
    a = sa_press_at(guest, Z_SLOT, FLEE_GIL)
    a1 = SAD._answered(guest, int(_sa(g0).get("next_seq", -1))) if a.get("forwarded") else snap(guest.state)
    on = ((_sa(a1).get("last_answer") or {}).get("result") == "applied", f"the A1: {a.get('why') or _sa(a1).get('last_answer')}")
    GMD.close_out(guest)
    _fp1, t1 = host_save(host)
    z1 = _zidane(t1)
    sa1, c1 = EQ._sa_ids(z1), _capa(z1)
    if not _seat(d, rest):
        return
    shots = []
    g2a = snap(guest.state)
    r2 = EQ.drive_plan(guest, {}, [("Equip", Z_SLOT, EQ._off_steps(2))])
    g2 = _answered(guest, int(_sa(g2a).get("next_seq", -1))) if r2.get("forwarded") else snap(guest.state)
    off = (_answer_is(g2, int(_sa(g2a).get("next_seq", -1)), "applied"), f"answered {_last(g2)}")
    shots.append(GMD.shot_note(d, guest, "s180-cascade-equip"))
    GMD.close_out(guest)
    if _seat(d, rest):
        EQ.drive_plan(guest, {}, [("Ability", Z_SLOT, (("bar", ("Equip",)),))], none_ok=True)
        shots.append(GMD.shot_note(d, guest, "s180-cascade-ability"))
        GMD.close_out(guest)
    _fp2, t2 = host_save(host)
    z2 = _zidane(t2)
    sa2, c2 = EQ._sa_ids(z2), _capa(z2)
    gem = tables[1].get(SA46) if isinstance(tables[1], dict) else None
    cost = gem[1] if isinstance(gem, tuple) else None
    check("GM2-CASCADE", *judge_cascade(pre, on, off, sa1, sa2, (c1, c2, cost), shots))
    d.note("the Wrist back on Zidane is the operator's (a reload of the pairing field's save)")


# ---- abilstale
def _leg_abilstale(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    tables = k1_tables(host)
    if not _seat(d, rest):
        return
    aim = host_aim(host, "Ability", Z_SLOT, (("bar", ("Equip",)), ("expect", "Ability.SupportAbility", FLEE_GIL)))
    g0 = snap(guest.state)
    r = EQ.drive_plan(guest, {}, [("Equip", Z_SLOT, EQ._off_steps(2))]) if aim.get("reached") else {"reached": False}
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if r.get("forwarded") else snap(guest.state)
    off = (_answer_is(g1, int(_sa(g0).get("next_seq", -1)), "applied"), f"answered {_last(g1)}")
    fpa = players_fp(snap(host.state))
    if aim.get("reached"):
        host.press("confirm")
        host.wait_frames(20)
    fpb = players_fp(snap(host.state))
    GMD.close_out(host)
    GMD.close_out(guest)
    _fp, tree = host_save(host)
    z = _zidane(tree)
    items = (tables or (None,))[0] or {}
    taught = EQ.taught_of(z.get("equip") or (), items)
    learned = learned_sas(z, (tables or (None, None, {}))[2].get("Zidane") or {})
    check("GM2-ABIL-STALE", *judge_abilstale(aim, off, (fpa, fpb), EQ._sa_ids(z), learned, taught))


# ---- staleslot
def _leg_staleslot(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    changed = host_change(host, "OFF", C_SLOT)
    h_tog, g0 = snap(host.state), snap(guest.state)
    rec = eq_press(guest, "E1") if changed.get("reached") else {"reached": False, "why": "the host's change did not land"}
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1)), watch_line=True) if rec.get("forwarded") else snap(guest.state)
    h1 = snap(host.state)
    GMD.close_out(guest)
    check("GM2-STALE-SLOT", *judge_stale_slot(changed, rec, g0, g1, h_tog, h1))
    d.note("the host's hat back on C is the operator's (a reload of the pairing field's save)")


# ---- stalebag
def _leg_stalebag(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    taken = {"reached": False, "why": ""}
    if GMD.ready(host) is not None and GM.press_menu(host, GMD._gctx(host))[0] == "own":
        r = EQ.drive_plan(host, {}, [("Equip", Z_SLOT, EQ._equip_steps(1, (LAST_HAT,)))], none_ok=True)
        GMD.close_out(host)
        taken = {"reached": bool(r.get("reached")), "why": r.get("why")}
    else:
        taken["why"] = f"the host's own menu did not open ({host.state.ui_state!r})"
    fp0, _t = host_save(host) if taken["reached"] else (None, None)
    h_tog, g0 = snap(host.state), snap(guest.state)
    tries = [("Equip", C_SLOT, EQ._equip_steps(1, (LAST_HAT,)))]
    rec = EQ.drive_plan(guest, {}, tries) if taken["reached"] else {"reached": False, "why": "the host's equip did not land"}
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if rec.get("forwarded") else snap(guest.state)
    h1 = snap(host.state)
    GMD.close_out(guest)
    fp1, _t = host_save(host) if rec.get("forwarded") else (None, None)

    def tot(fp):
        return dict((fp or {}).get("item_totals") or []) if fp else None
    check("GM2-STALE-BAG", *judge_stale_bag(taken, rec, g0, g1, h_tog, h1, (tot(fp0), tot(fp1))))


# ---- slot
def _leg_slot(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    swap = SAD.order_swap(host)
    h0, g0 = snap(host.state), snap(guest.state)
    rec = eq_press(guest, "E1", SAD.C_SLOT) if swap.get("reached") else {"reached": False, "why": "the host's Order swap did not land"}
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if rec.get("forwarded") else snap(guest.state)
    h1 = snap(host.state)
    GMD.close_out(guest)
    check("GM2-SLOT", *judge_slot_d(swap, rec, g0, g1, h0, h1))
    if swap.get("reached"):
        back = SAD.order_swap(host)
        d.note(f"the host's party put back: {back.get('before')} -> {back.get('after')} ({back.get('why') or 'ok'})")


# ---- redraw
def _leg_redraw(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not _seat(d, rest):
        return
    steps = (("bar", ("Equip",)), ("key", "down"), ("key", "down"), ("key", "down"), ("key", "down"), ("key", "confirm"))
    aim = host_aim(host, "Equip", C_SLOT, steps)
    shots = [GMD.shot_note(d, host, "s180-redraw-before") if aim.get("reached") else None]
    label = getattr(host.state, "menu_label", None)
    h0, g0, ha = snap(host.state), snap(guest.state), cb.mark(host)
    rec = eq_press(guest, "E1") if aim.get("reached") else {"reached": False, "why": "the host is not on C's Equip list"}
    at = GMD.poll(host, lambda s: _d(h0, snap(s), "host", "eq", "applied") >= 1, ANSWER_S, "the host applied") if rec.get("forwarded") else None
    host.wait_frames(GM.SKEW_FRAMES)
    h_at = snap(at or host.state)
    shots.append(GMD.shot_note(d, host, "s180-redraw-after") if at is not None else None)
    g1 = _answered(guest, int(_sa(g0).get("next_seq", -1))) if rec.get("forwarded") else snap(guest.state)
    hlines = cb.new(host, ha)
    GMD.close_out(guest)
    GMD.close_out(host)
    check("GM2-REDRAW-HOST", *judge_redraw_host(aim, rec, g0, g1, h0, h_at, hlines, shots, label))


# ---- hostlist
def _leg_hostlist(d, check, rest, ctx: dict) -> None:
    ctx["config_skip"].add("GM2-HOSTLIST")
    check("GM2-HOSTLIST", False, f"not run (configuration): {CONFIG_ROWS['GM2-HOSTLIST']} -- the two-PC sheet's and the proof's row")


# ---- cut
def _leg_cut(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    if not D_BATTLE:
        ctx["config_skip"].add("GM2-CUT")
        check("GM2-CUT", False, "not run (configuration): COOP_GMD_BATTLE=0 (the stand-in duo has no diorama model)")
        return
    if not _seat(d, rest):
        return
    steps = EQ.PLANS["E1"][0][2][:-1]                     # every step but the list's Confirm: aimed
    a = EQ.drive_plan(guest, {}, [("Equip", C_SLOT, steps)], none_ok=True)
    if not a.get("reached"):
        rest(f"the guest never aimed on C's accessory list: {a.get('why')}")
        GMD.close_out(guest)
        return
    g0 = snap(guest.state)
    try:
        host.send(f"battle {SCENE} {GROUP}", wait=False)
    except HarnessError as err:
        rest(f"the host's battle never started ({str(err)[:160]})")
        GMD.close_out(guest)
        return
    hb = cb.poll(host, lambda s: s.gmode in (2, 4), BATTLE_S, "the host at gMode 2")
    watch = SAD._LineWatch(guest, g0, CUT_WATCH_S)
    watch.start()
    guest.press("confirm")
    guest.wait_frames(GM.SKEW_FRAMES)
    gp = snap(guest.state)
    press = {"reached": hb is not None, "why": "the host never reached gMode 2" if hb is None else "",
             "forwarded": _d(g0, gp, "eq", "sent") == 1, "host_gmode": getattr(hb, "gmode", None)}
    if hb is not None and not press["forwarded"]:
        press.update(reached=False, why="the race: the guest's Confirm forwarded nothing (its cut close may have begun) -- an IN-GAME UNKNOWN")
    if ctx["pulled"] == "closeold":
        time.sleep(EQ.LINE_PAST_S)
        s_seated = snap(guest.state)
        _measure(ctx, LEG_ROWS["cut"], SAD.closeold_measured(g0, watch.samples, s_seated) or
                 (_d(g0, s_seated, "closes", "cut") == 0 and bool(_n(s_seated, "seated", default=False))))
        GMD.close_out(guest)
    GMD._fight_out(host)
    landed = GMD.wait_field(guest, HOME, GMD.RETURN_S) is not None
    samples = watch.stop()
    check("GM2-CUT", *judge_cut(press, g0, samples, snap(guest.state), landed))


# ---- save
def _leg_save(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    fp0, _t0 = host_save(host)
    if not _seat(d, rest):
        return
    answers = []
    r1, g1a, g1 = _press_answer(guest, "E1")
    answers.append((_answer_is(g1, int(_sa(g1a).get("next_seq", -1)), "applied"), f"E1 {_last(g1)}"))
    r2, g2a, g2 = _press_answer(guest, "MOON_OFF", C_SLOT) if r1.get("forwarded") else ({}, g1, g1)
    answers.append((_answer_is(g2, int(_sa(g2a).get("next_seq", -1)), "applied"), f"Off {_last(g2)}"))
    GMD.close_out(guest)
    fp1, _t1 = host_save(host)
    check("GM2-SAVE", *judge_save(fp0, fp1, answers))


# ---- lever
def _leg_lever(d, check, rest, ctx: dict) -> None:
    host, guest = d.host, d.guest
    phases = {}
    for kind in ("eq", "sa", "all"):
        _gmop(host, ctx, "apply", "on")
        okl, whyl = _gmop(host, ctx, *(("apply", "off") if kind == "all" else ("apply", "off", kind)))
        if not okl:
            d.note(f"`apply off {kind}` refused on the host: {whyl}")
            break
        if not _seat(d, rest):
            break
        out = {}
        r, g0, g1 = _press_answer(guest, "E1")
        out["eq"] = (_last(g1).get("result") if r.get("forwarded") else
                     "lever" if r.get("reached") and (r.get("line") or "") == lever_words() else f"other ({r.get('why') or r.get('line')})")
        if r.get("forwarded"):
            _press_answer(guest, "MOON_OFF", C_SLOT)
        s0 = snap(guest.state)
        a = sa_press_at(guest, SAD.C_SLOT)
        if a.get("forwarded"):
            s1 = SAD._answered(guest, int(_sa(s0).get("next_seq", -1)))
            out["sa"] = (_sa(s1).get("last_answer") or {}).get("result")
            sa_press_at(guest, SAD.C_SLOT)
        else:
            out["sa"] = "lever" if a.get("reached") and (a.get("line") or "") == BW.sa_line_rule(BW.SA_LEVER) else f"other ({a.get('why')})"
        GMD.close_out(guest)
        phases[kind] = out
    _gmop(host, ctx, "apply", "on")
    check("GM2-LEVER-D", *judge_lever_d(phases))


FNS = {"apply": _leg_apply, "cascade": _leg_cascade, "abilstale": _leg_abilstale, "staleslot": _leg_staleslot, "stalebag": _leg_stalebag,
       "slot": _leg_slot, "redraw": _leg_redraw, "hostlist": _leg_hostlist, "cut": _leg_cut, "save": _leg_save, "lever": _leg_lever}
