"""[ff9mapkit netsync s179] THE GUEST'S MAIN MENU, RUNG 1 (support abilities) -- THE DUO (D) ROWS' REPO HALF
(studies/test-harness/scenarios/coop_guest_menu_sa_duo.py, COOP_SAD_LEG; studies/field-coop/S168-DESIGN.md's GM1 rows and "Grounding on
the new base (s179)" (d)). No duo stand-in models the two-role s179 wire (fakegame's s179 rung is the selftest bench's), so:

  * THE TABLES agree with each other, the docstring and the design: every GM1 row the design marks D is a row here (GM1-RESTART the
    two-PC sheet's, and the sheet carries it with steps);
  * THE PURE JUDGES are green on the shape the leg predicts and red on each wrong shape;
  * EACH STAND-IN FAULT the tables name reddens exactly its row, the mutant evaluated through the battlewire twins the stand-in itself runs
    (gate 8 deleted, the slot-keyed decoder) or as the shape the fault leaves (the host's count raised, A2 unbracketed, the buzz silent, the
    drawn set stale);
  * THE ORCHESTRATION through a stub duo (a child process: the scenario reads its knobs at import): OLD sends no `guestmenu` op, reads
    every row "not reached" and calibrates green when the s178 shape is measured (red when it is not); a lever is sent to its role's game
    and read back; a bad leg or lever is refused before anything runs.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
from harness import battlewire as BW                                   # noqa: E402
from harness import fakegame as FG                                     # noqa: E402

SCENARIOS = REPO / "studies" / "test-harness" / "scenarios"
DESIGN = REPO / "studies" / "field-coop" / "S168-DESIGN.md"
SHEET = REPO / "studies" / "field-coop" / "TWO-PC-CHECKS-S173.md"


def _load():
    import importlib.util
    for p in (str(REPO / "tools"), str(SCENARIOS)):
        if p not in sys.path:
            sys.path.insert(0, p)
    for k in [k for k in os.environ if k.startswith("COOP_")]:
        os.environ.pop(k, None)
    spec = importlib.util.spec_from_file_location("coop_guest_menu_sa_duo_t", SCENARIOS / "coop_guest_menu_sa_duo.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def md():
    saved = {k: v for k, v in os.environ.items() if k.startswith("COOP_")}
    try:
        return _load()
    finally:
        os.environ.update(saved)


# ------------------------------------------------------------------------------------------------ the tables
def test_the_tables_agree_with_each_other_and_the_docstring(md):
    doc = md.__doc__
    rows = [r for leg in md.LEGS for r in md.LEG_ROWS[leg]]
    assert len(rows) == len(set(rows))
    assert set(rows) == set(md.ROWS)
    assert set(md.LEG_LEVERS) == set(md.LEGS)
    for leg in md.LEGS:
        assert re.search(rf"^  {leg}\s", doc, re.M), leg                    # each leg has its docstring paragraph
        for r in md.LEG_ROWS[leg]:
            assert r in doc, r
        for lv in md.LEG_LEVERS[leg]:
            assert lv in md.LEVER_OPS and lv in md.LEVER_READ and lv in md.LEVER_ROLE and lv in md.MEASURE
            assert f"`{lv}`" in doc, lv
            assert set(md.LEVER_PREDICTED[(leg, lv)]) <= set(md.LEG_ROWS[leg])
    assert "old" in md.MEASURE
    for (leg, lv) in md.LEVER_PREDICTED:
        assert lv in md.LEG_LEVERS[leg]
    # THE DUO CANNOT PULL A SELFTEST-ROLE LEVER: every lever op is an ANY-ROLE `guestmenu` op of the s179 / s168 usage
    for lv, op in md.LEVER_OPS.items():
        assert op in (("apply", "off"), ("close", "old")), lv
    assert md.LEVER_ROLE == {"applyoff": "host", "closeold": "guest"}
    for fault, legs in md.FAULT_REDS.items():
        assert fault in FG.GUEST_MENU_SA_FAULTS, fault
        for leg, rs in legs.items():
            assert set(rs) <= set(md.LEG_ROWS[leg]), (fault, leg)
    # OLD predicts every row (no D row reads the same on s178: each needs an s179 forward)
    for leg in md.LEGS:
        assert md.old_predicted(leg) == md.LEG_ROWS[leg]
        assert md.lever_of(leg, None) == (md.LEG_LEVERS[leg][0] if md.LEG_LEVERS[leg] else None)
        assert md.lever_of(leg, "nope") is None
    assert set(md.catalog("apply", True)) == {"GMD-D0", "GM1-APPLY-D", "GM1-PATHS-D", "GM1-IMPACT", "S179D-CAL"}


def _design_d_rows() -> dict:
    """The design's s169 GM1 table: row -> its H column."""
    out = {}
    for ln in DESIGN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| (GM1-[A-Z-]+) \| ([^|]+) \|", ln)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def test_every_d_row_of_the_design_is_a_row_here_and_restart_is_the_two_pc_sheets(md):
    rows = _design_d_rows()
    d_rows = {r for r, h in rows.items() if re.search(r"\bD\b", h)}
    assert {"GM1-APPLY", "GM1-STALE", "GM1-PATHS", "GM1-SLOT", "GM1-IMPACT", "GM1-REDRAW", "GM1-CUT"} <= d_rows
    mine = set(md.ROWS)
    for r in d_rows:
        assert r in mine or f"{r}-D" in mine, r
    assert "two-PC sheet" in rows["GM1-RESTART"]
    assert "GM1-RESTART" in md.__doc__ and "TWO-PC-CHECKS-S173.md" in md.__doc__
    sheet = SHEET.read_text(encoding="utf-8")
    assert "GM1-RESTART" in sheet
    for word in ("seq", "applied support abilities for", "already match", "refused (stale)", "Memoria.log"):
        assert word in sheet, word


# ------------------------------------------------------------------------------------------------ the synthetic snaps
SA0 = {"epoch": 7, "next_seq": 5, "pending": 0, "sent": 4, "ring_full": 0, "last_answer": {"seq": 4, "result": "applied"}, "reseats": 4,
       "hold_drops": 0, "buzzes": 0, "view_only": []}
H0 = {"intents_rx": 0, "applied": 0, "refused": 0, "last_why": None, "last_char": -1, "line": None, "line_age_ms": -1, "apply_count": 0}


def S(ui="MainMenu", *, sa=None, host=None, players="0xA", seated=True, equal=True, cut=0, close_line=None, line=None, impactful=0,
      count=0, last_site=None, group=None, label=None, no_sa=False):
    gm = {"sa": dict(SA0, **(sa or {})), "host": dict(H0, **(host or {})), "seated": seated, "impactful": impactful,
          "host_fp": {"value": "0x1", "components": {"players": players}}, "fp": {"equal": equal},
          "closes": {"cut": cut}, "close_line": {"text": close_line, "age": 1 if close_line else -1}, "line": {"text": line, "age": 1},
          "refused": {"count": count, "last_site": last_site, "last_screen": None}, "captures": 0, "passes": 0}
    if no_sa:
        gm.pop("sa")
        gm.pop("host")
    return {"frame": 1, "ui": ui, "field": 250, "control": True, "dialog": False, "gm": gm, "mr": {}, "world": None, "label": label,
            "group": group, "booted": False, "fading": False, "save": None}


def sa_plus(s, **kw):
    return dict(SA0, **{**s, **kw})


def _sent_line(site, seq):
    return BW.log_sa_sent("Steiner", [], [1], seq, BW.GM_CENSUS_NAMES.index(site))


def _apply_case(md, **over):
    """GM1-APPLY-D's green inputs; ``over`` replaces any of them."""
    g0 = S()
    rec = {"reached": True, "forwarded": True, "before": g0, "after": S(sa={"sent": 5, "pending": 1})}
    g1 = S(sa={"sent": 5, "next_seq": 6, "last_answer": {"seq": 5, "result": "applied"}, "reseats": 5})
    h0 = S("FieldHUD", players="0xA")
    h_live = S("FieldHUD", host={"line": "FF9 co-op: Your partner equipped Bird Killer on Steiner."})
    h1 = S("FieldHUD", players="0xB", host={"intents_rx": 1, "applied": 1, "apply_count": 1, "last_char": 3})
    h_gone = S("FieldHUD", players="0xB", host={"intents_rx": 1, "applied": 1, "apply_count": 1, "last_char": 3, "line": None})
    glines = [_sent_line("A1", 5)]
    hlines = [BW.log_sa_host_applied("Steiner", [], [1], 5)]
    closed = S("FieldHUD", seated=False, equal=True)
    case = dict(rec=rec, g0=g0, g1=g1, h0=h0, h_live=h_live, h1=h1, h_gone=h_gone, glines=glines, hlines=hlines, closed=closed)
    case.update(over)
    return case


def test_the_apply_judge_and_each_wrong_shape(md):
    ok, why = md.judge_apply_d(**_apply_case(md))
    assert ok, why
    bad = {
        "not forwarded": dict(rec={"reached": True, "forwarded": False, "before": S(), "after": S()}),
        "two sent lines": dict(glines=[_sent_line("A1", 5), _sent_line("A1", 6)]),
        "host never applied": dict(h1=S("FieldHUD", players="0xB", host={"intents_rx": 1, "refused": 1, "last_char": 3})),
        "two write passes": dict(h1=S("FieldHUD", players="0xB", host={"intents_rx": 1, "applied": 1, "apply_count": 2, "last_char": 3})),
        "players unmoved": dict(h1=S("FieldHUD", players="0xA", host={"intents_rx": 1, "applied": 1, "apply_count": 1, "last_char": 3})),
        "no applied line": dict(hlines=[]),
        "no host line": dict(h_live=S("FieldHUD")),
        "line never gone": dict(h_gone=S("FieldHUD", host={"line": "FF9 co-op: Your partner equipped X on Steiner."})),
        "answer stale": dict(g1=S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "stale"}, "reseats": 5})),
        "answer for another seq": dict(g1=S(sa={"sent": 5, "last_answer": {"seq": 4, "result": "applied"}, "reseats": 5})),
        "no re-seat": dict(g1=S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "applied"}, "reseats": 4})),
        "a buzz": dict(g1=S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "applied"}, "reseats": 5, "buzzes": 1})),
        "C view only": dict(g1=S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "applied"}, "reseats": 5, "view_only": [3]})),
        "fp moved": dict(closed=S("FieldHUD", seated=False, equal=False)),
    }
    for name, over in bad.items():
        ok, why = md.judge_apply_d(**_apply_case(md, **over))
        assert not ok, name
    ok, why = md.judge_apply_d(**_apply_case(md, rec={"reached": False, "why": "no lit row"}))
    assert not ok and why.startswith("not reached: no lit row")


def _paths_case(md, **over):
    g1 = S(sa={"next_seq": 6, "sent": 5})
    rec2 = {"reached": True, "forwarded": True, "before": g1, "after": S(sa={"next_seq": 6, "sent": 6, "pending": 1})}
    g2 = S(sa={"next_seq": 7, "sent": 6, "last_answer": {"seq": 6, "result": "applied"}})
    h1 = S("FieldHUD", players="0xB", host={"applied": 1})
    h2 = S("FieldHUD", players="0xA", host={"applied": 2})
    h0 = S("FieldHUD", players="0xA")
    case = dict(rec2=rec2, g1=g1, g2=g2, h1=h1, h2=h2, h0=h0, glines2=[_sent_line("A2", 6)])
    case.update(over)
    return case


def test_the_paths_and_impact_judges(md):
    assert md.judge_paths_d(**_paths_case(md))[0]
    for name, over in {
        "A2 forwarded nothing (capture on one path only)": dict(rec2={"reached": True, "forwarded": False, "before": S(), "after": S()}),
        "no 'at A2' line": dict(glines2=[]),
        "an 'at A1' line instead": dict(glines2=[_sent_line("A1", 6)]),
        "not applied": dict(g2=S(sa={"next_seq": 7, "sent": 6, "last_answer": {"seq": 6, "result": "stale"}})),
        "the host not back": dict(h2=S("FieldHUD", players="0xC", host={"applied": 2})),
    }.items():
        assert not md.judge_paths_d(**_paths_case(md, **over))[0], name
    h0, h2 = S("FieldHUD", impactful=3), S("FieldHUD", impactful=3, host={"applied": 2})
    assert md.judge_impact(h0, h2)[0]
    assert not md.judge_impact(h0, S("FieldHUD", impactful=5, host={"applied": 2}))[0]      # raised by the apply
    assert not md.judge_impact(h0, S("FieldHUD", impactful=3, host={"applied": 1}))[0]      # one apply only: nothing to judge across
    assert not md.judge_impact(S("FieldHUD", impactful=-1), S("FieldHUD", impactful=-1, host={"applied": 2}))[0]   # unread


def _stale_case(md, **over):
    toggled = {"reached": True, "why": "", "label": "Bird Killer", "other": "Bug Killer"}
    g0 = S()
    rec = {"reached": True, "forwarded": True, "before": g0, "after": S(sa={"sent": 5, "pending": 1})}
    g1 = S(sa={"sent": 5, "next_seq": 6, "last_answer": {"seq": 5, "result": "stale"}, "reseats": 5, "buzzes": 1})
    g1["line_seen"] = [md.stale_words("Steiner")]
    h0 = S("Ability", players="0xA")
    h_tog = S("Ability", players="0xC")
    h1 = S("Ability", players="0xC", host={"intents_rx": 1, "refused": 1, "last_why": "stale", "last_char": 3})
    closed = S("FieldHUD", seated=False)
    case = dict(toggled=toggled, rec=rec, g0=g0, g1=g1, h0=h0, h_tog=h_tog, h1=h1, closed=closed)
    case.update(over)
    return case


def test_the_stale_judge_and_each_wrong_shape(md):
    ok, why = md.judge_stale(**_stale_case(md))
    assert ok, why
    g1_applied = S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "applied"}, "reseats": 5})
    g1_applied["line_seen"] = []
    g1_silent = S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "stale"}, "reseats": 5, "buzzes": 0})
    g1_silent["line_seen"] = [md.stale_words("Steiner")]
    g1_wordless = S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "stale"}, "reseats": 5, "buzzes": 1})
    g1_wordless["line_seen"] = []
    for name, over in {
        "the host's toggle did not land": dict(toggled={"reached": False, "why": "no stones"}),
        "the host's fp never moved": dict(h_tog=S("Ability", players="0xA"),
                                          h1=S("Ability", players="0xA", host={"refused": 1, "last_why": "stale"})),
        "applied over the host's edit": dict(g1=g1_applied, h1=S("Ability", players="0xD", host={"applied": 1, "apply_count": 1})),
        "no buzz": dict(g1=g1_silent),
        "no words": dict(g1=g1_wordless),
        "refused for another reason": dict(h1=S("Ability", players="0xC", host={"refused": 1, "last_why": "stones"})),
        "fp moved": dict(closed=S("FieldHUD", seated=False, equal=False)),
        # [critic] answered stale, yet the host's players moved past its own toggle: the host's edit did not survive
        "the host's edit overwritten": dict(h1=S("Ability", players="0xD", host={"intents_rx": 1, "refused": 1, "last_why": "stale",
                                                                                  "last_char": 3})),
    }.items():
        assert not md.judge_stale(**_stale_case(md, **over))[0], name


def _slot_case(md, **over):
    swap = {"reached": True, "why": "", "before": [0, 1, 2, 3], "after": [0, 1, 3, 2]}
    g0 = S()
    rec = {"reached": True, "forwarded": True, "before": g0, "after": S(sa={"sent": 5})}
    g1 = S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "applied"}, "reseats": 5})
    h0 = S("FieldHUD")
    h1 = S("FieldHUD", host={"applied": 1, "apply_count": 1, "last_char": 3})
    case = dict(swap=swap, rec=rec, g0=g0, g1=g1, h0=h0, h1=h1, closed=S("FieldHUD", seated=False))
    case.update(over)
    return case


def test_the_slot_judge_and_each_wrong_shape(md):
    ok, why = md.judge_slot(**_slot_case(md))
    assert ok, why
    for name, over in {
        "no swap": dict(swap={"reached": False, "why": "no Order row"}),
        "the swap left C on slot 3": dict(swap={"reached": True, "before": [0, 1, 2, 3], "after": [1, 0, 2, 3]}),
        "landed on another member": dict(h1=S("FieldHUD", host={"applied": 1, "apply_count": 1, "last_char": 2})),
        "refused": dict(g1=S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "stale"}})),
    }.items():
        assert not md.judge_slot(**_slot_case(md, **over))[0], name


def _redraw_case(md, **over):
    aim = {"reached": True, "why": "", "label": "Bird Killer"}
    g0 = S()
    rec = {"reached": True, "forwarded": True, "before": g0, "after": S(sa={"sent": 5})}
    g1 = S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "applied"}, "reseats": 5})
    h0 = S("Ability", group=md.SA_GROUP)
    h_at = S("Ability", group=md.SA_GROUP, label="Bird Killer", host={"applied": 1})
    case = dict(aim=aim, rec=rec, g0=g0, g1=g1, h0=h0, h_at=h_at, hlines=[], shots=["a.png", "b.png"])
    case.update(over)
    return case


def test_the_redraw_judge_and_each_wrong_shape(md):
    ok, why = md.judge_redraw(**_redraw_case(md))
    assert ok, why and "READ" in why
    assert md.judge_redraw(**_redraw_case(md, drawn=[1, 2], want=[2, 1]))[0]
    for name, over in {
        "the host off its list": dict(aim={"reached": False, "why": "no Ability"}),
        "the host left the list": dict(h_at=S("MainMenu", group="MainMenu.SubMenu", host={"applied": 1})),
        "not applied": dict(h_at=S("Ability", group=md.SA_GROUP)),
        "the redraw faulted": dict(hlines=[f"[NetSync] guest menu: {md.REDRAW_FAULT} -- X: y (logged once per process)"]),
        "a shot missing": dict(shots=["a.png", None]),
        "the drawn set stale (the stand-in's witness)": dict(drawn=[1], want=[1, 2]),
    }.items():
        assert not md.judge_redraw(**_redraw_case(md, **over))[0], name


def _cut_samples(md, *order):
    bw = md.battle_words()
    lines = {"none": (False, None), "close": (True, None), "under": (True, bw), "after": (False, bw)}
    return [(i * 0.05,) + lines[k] + (1 if k != "none" else 0, {"seq": 5, "result": "battle"} if k in ("under", "after") else {})
            for i, k in enumerate(order)]


def test_the_cut_judge_defers_the_line_past_the_close_and_names_the_race(md):
    g0 = S()
    press = {"reached": True, "why": "", "forwarded": True, "host_gmode": 2, "ms_after_battle": 30}
    end = S("FieldHUD", seated=False, cut=1, sa={"last_answer": {"seq": 5, "result": "battle"}})
    ok, why = md.judge_cut(press, g0, _cut_samples(md, "none", "close", "close", "after", "after"), end, True)
    assert ok, why
    assert not md.judge_cut(press, g0, _cut_samples(md, "none", "close", "under", "after"), end, True)[0]   # the line under the close
    assert not md.judge_cut(press, g0, _cut_samples(md, "none", "close", "close", "none"), end, True)[0]   # never shown
    assert not md.judge_cut(press, g0, _cut_samples(md, "after", "close", "close"), end, True)[0]          # before the close only
    assert not md.judge_cut(press, g0, _cut_samples(md, "none", "after"), end, True)[0]                    # no close line at all
    assert not md.judge_cut(press, g0, _cut_samples(md, "close", "after"), S("FieldHUD", cut=0), True)[0]  # closes.cut +0
    assert not md.judge_cut(press, g0, _cut_samples(md, "close", "after"), end, False)[0]                  # never back on 250
    raced = dict(press, reached=False, why="the race: the guest's Confirm forwarded nothing at host gMode 2")
    ok, why = md.judge_cut(raced, g0, [], end, True)
    assert not ok and "the race" in why
    applied = S("FieldHUD", seated=False, cut=1, sa={"last_answer": {"seq": 5, "result": "applied"}})
    assert not md.judge_cut(press, g0, [(0.0, True, None, 1, {}), (0.1, False, None, 1, {})], applied, True)[0]
    # `closeold`: no close and the battle words while seated
    assert md.closeold_measured(g0, _cut_samples(md, "none", "after"), S(seated=True, cut=0))
    assert not md.closeold_measured(g0, _cut_samples(md, "none", "after"), S(seated=True, cut=1))
    assert not md.closeold_measured(g0, _cut_samples(md, "none"), S(seated=True, cut=0))


def test_the_d0_old_and_lever_shapes(md):
    class St:
        def __init__(self, gm, field=250, ui="FieldHUD", mirroring=True):
            self.field_id, self.ui_state = field, ui
            ns = {"session": {"mirroring": mirroring}}
            if gm is not None:
                ns["guestmenu"] = gm
            self.raw = {"netsync": ns}
    s168 = {"lever": {}}
    ok, why = md.judge_d0(St(s168), St(s168))
    assert ok and "OLD" in why
    assert not md.judge_d0(St(s168), St({"host": {}, "sa": {}}))[0]            # a mixed pair
    assert not md.judge_d0(St(s168), St(s168, mirroring=False))[0]
    assert not md.judge_d0(St(None), St(None))[0]                              # s167 on both: not this round's OLD
    assert not md.judge_d0(St({"host": {}}), St({"host": {}}))[0]              # s179 with a broken probe: SA.judge_probe red
    old = {"reached": True, "before": S(no_sa=True), "after": S(no_sa=True, count=1, last_site="A1")}
    assert md.old_measured(old)
    assert not md.old_measured(dict(old, after=S(count=1, last_site="A1")))   # an `sa` block: not s178
    assert not md.old_measured(dict(old, after=S(no_sa=True, count=0)))
    assert not md.old_measured(dict(old, after=S(no_sa=True, count=1, last_site="A1", impactful=1)))
    lev = {"reached": True, "forwarded": False, "before": S(), "after": S(count=1)}
    assert md.applyoff_measured(lev, md.lever_words())
    assert md.applyoff_measured(lev, None)
    assert not md.applyoff_measured(lev, md.stale_words())
    assert not md.applyoff_measured(dict(lev, after=S(count=1, sa={"sent": 5})), None)


# ------------------------------------------------------------------------------------------------ each fault, through the twins
def _host_party(order=(0, 1, 2, 3), sets=None):
    sets = sets or {}
    return [BW.sa_player(c, sets.get(c, ()), gem={i: 1 for i in range(64)}, name=f"C{c}") for c in order]


def test_each_stand_in_fault_reddens_exactly_its_d_row(md):
    """Each FAULT_REDS fault, evaluated as the stand-in evaluates it (the same twins), turns its row red; the clean twin keeps it green."""
    seen = set()
    # cas_skipped: the host toggled 20 on C (3); the guest's entry before [] after [10] -- gate 8 answers STALE; deleted, it passes
    party = _host_party(sets={3: (20,)})
    f = BW.sa_facts(party=party, gmode=1, ui_state="Ability")
    p = BW.sa_member_of_rule(party, 3)
    clean, mut = BW.sa_host_gates(f, p, [], [10]), BW.sa_host_gates(f, p, [], [10], deleted=(8,))
    assert clean == BW.SA_STALE and mut == BW.SA_PASS

    def stale_from(res):
        word = BW.sa_result_name(BW.SA_APPLIED if res == BW.SA_PASS else res)
        g1 = S(sa={"sent": 5, "last_answer": {"seq": 5, "result": word}, "reseats": 5, "buzzes": 1 if word != "applied" else 0})
        g1["line_seen"] = [BW.sa_line_rule(res, "C3")] if res != BW.SA_PASS else []
        h1 = (S("Ability", players="0xC", host={"refused": 1, "last_why": word}) if res != BW.SA_PASS
              else S("Ability", players="0xD", host={"applied": 1, "apply_count": 1, "last_why": "applied"}))
        return _stale_case(md, g1=g1, h1=h1)
    assert md.judge_stale(**stale_from(clean))[0]
    assert not md.judge_stale(**stale_from(mut))[0]
    seen.add("cas_skipped")
    # refusal_silent: the STALE answer with no 102
    g1 = S(sa={"sent": 5, "last_answer": {"seq": 5, "result": "stale"}, "reseats": 5, "buzzes": 0})
    g1["line_seen"] = [md.stale_words("C3")]
    assert not md.judge_stale(**_stale_case(md, g1=g1))[0]
    seen.add("refusal_silent")
    # slot_index_decoder: after the swap [0, 1, 3, 2] the entry for C 3 lands on slot 3's member (2) when slot-keyed
    swapped = _host_party(order=(0, 1, 3, 2))
    good, bad = BW.sa_member_of_rule(swapped, 3), BW.sa_member_of_rule(swapped, 3, slot_keyed=True)
    assert good["index"] == 3 and bad["index"] == 2
    for p_, want in ((good, True), (bad, False)):
        h1 = S("FieldHUD", host={"applied": 1, "apply_count": 1, "last_char": p_["index"]})
        assert md.judge_slot(**_slot_case(md, h1=h1))[0] is want
    seen.add("slot_index_decoder")
    # impactful_on_apply: the host's count rises with each remote apply
    assert not md.judge_impact(S("FieldHUD", impactful=0), S("FieldHUD", impactful=2, host={"applied": 2}))[0]
    seen.add("impactful_on_apply")
    # capture_one_path: A2's stock body unbracketed -- BW's census at A2 under the fault reads no forward
    assert BW.gm_census_rule_s179(BW.GM_CENSUS_A2, True, False, True, True) == BW.GM_CV_FORWARD
    rec2 = {"reached": True, "forwarded": False, "before": S(sa={"sent": 5}), "after": S(sa={"sent": 5})}
    assert not md.judge_paths_d(**_paths_case(md, rec2=rec2, glines2=[]))[0]
    seen.add("capture_one_path")
    # redraw_off: the host's drawn set is the pre-apply one
    assert not md.judge_redraw(**_redraw_case(md, drawn=[], want=[10]))[0]
    seen.add("redraw_off")
    # close_leaves_sa_line (GM1-CUT, the order line-then-close): the BATTLE line was up (live) when the cut's close line armed -- the
    # twin parks it (after the close), the fault leaves it under the close line and gone before it ends
    assert BW.sa_line_park_on_close_rule(True, True) and not BW.sa_line_park_on_close_rule(True, False)
    assert not BW.sa_line_park_on_close_rule(False, True)
    press = {"reached": True, "why": "", "forwarded": True, "host_gmode": 2, "ms_after_battle": 30}
    end = S("FieldHUD", seated=False, cut=1, sa={"last_answer": {"seq": 5, "result": "battle"}})

    def cut_order(parks):
        return _cut_samples(md, "none", "close", "close", "after") if parks else _cut_samples(md, "none", "under", "under", "close")
    assert md.judge_cut(press, S(), cut_order(BW.sa_line_park_on_close_rule(True, True)), end, True)[0]
    assert not md.judge_cut(press, S(), cut_order(False), end, True)[0]
    seen.add("close_leaves_sa_line")
    assert seen == set(md.FAULT_REDS)


# ------------------------------------------------------------------------------------------------ the orchestration (a stub duo)
_CHILD = r'''
import json, os, sys
scen, tools = sys.argv[1], sys.argv[2]
sys.path.insert(0, tools)
sys.path.insert(0, scen)
for k in [k for k in os.environ if k.startswith("COOP_")]:
    os.environ.pop(k)
doc = json.loads(sys.stdin.read() or "{}")
import _coop_battle as cb
import coop_guest_menu_sa_duo as m

SENT = []


class St:
    def __init__(self, stage, lever=None):
        ns = {"session": {"mirroring": True}}
        gm = {"lever": dict(lever or {})}
        if stage >= 179:
            gm.update(host={}, sa={})
        if stage >= 168:
            ns["guestmenu"] = gm
        self.raw = {"netsync": ns}
        self.field_id, self.ui_state, self.gmode = 250, "FieldHUD", 1


class G:
    def __init__(self, role, stage):
        self.role, self.state = role, St(stage)

    def wait_frames(self, n):
        pass

    def wait_for(self, pred, timeout=0.0, what=""):
        if pred(self.state):
            return self.state
        raise cb.HarnessError("timeout")


class D:
    def __init__(self, stage):
        self.host, self.guest, self.strict, self.rows, self.notes = G("host", stage), G("guest", stage), True, [], []

    def check(self, ok, what, detail="", *, role=None, cid=None):
        self.rows.append([cid, bool(ok), str(detail)[:300]])
        return bool(ok)

    def note(self, msg):
        self.notes.append(str(msg))


def try_ns(g, sub, *args, timeout=20.0):
    SENT.append(f"{g.role}: {sub} " + " ".join(args))
    if sub == "guestmenu" and len(args) >= 2 and not doc.get("refuse"):
        g.state.raw["netsync"]["guestmenu"]["lever"][args[0]] = args[1]
    return (False, "refused (the stub)") if doc.get("refuse") else (True, "")


cb.try_ns = try_ns
m.GMD.open_seated = lambda g, **k: ("seated", {}, {})
m.GMD.close_out = lambda g, **k: {}
OLD_REC = {"reached": True, "before": {"gm": {"refused": {"count": 0}, "impactful": 0}},
           "after": {"gm": {"refused": {"count": 1, "last_site": "A1"}, "impactful": 0}}}
m.sa_press = lambda g, site: OLD_REC if doc.get("measured", True) else {"reached": False, "why": "the stub measured nothing"}
ran = []
m.FNS = {k: (lambda d, check, rest, ctx, k=k: (ran.append(k), rest("the stub leg"))) for k in m.LEGS}
out = []
for case in doc["cases"]:
    SENT.clear()
    ran.clear()
    m.LEG, m.LEVER_RAW, m.cb.CALIBRATE = (case.get("leg") if case.get("leg") in m.LEGS else None), case.get("lever"), True
    m._RAW = str(case.get("leg"))
    d = D(case["stage"])
    m.run_duo(d)
    out.append({"rows": d.rows, "sent": list(SENT), "ran": list(ran), "notes": d.notes})
print("@@" + json.dumps(out))
'''


def _child(doc) -> list:
    env = {k: v for k, v in os.environ.items() if not k.startswith("COOP_")}
    out = subprocess.run([sys.executable, "-c", _CHILD, str(SCENARIOS), str(REPO / "tools")], input=json.dumps(doc), env=env,
                         capture_output=True, text=True, timeout=300)
    tail = [ln for ln in out.stdout.splitlines() if ln.startswith("@@")]
    assert tail, out.stdout[-2000:] + out.stderr[-3000:]
    return json.loads(tail[-1][2:])


def _rows(r) -> dict:
    return {cid: (ok, det) for cid, ok, det in r["rows"]}


def test_old_sends_nothing_reads_every_row_not_reached_and_calibrates_measured(md):
    res = _child({"cases": [{"leg": leg, "stage": 168} for leg in md.LEGS]})
    for leg, r in zip(md.LEGS, res):
        rows = _rows(r)
        assert rows["GMD-D0"][0], (leg, rows["GMD-D0"])
        assert not [s for s in r["sent"] if s.split(": ", 1)[1].startswith("guestmenu")], (leg, r["sent"])
        assert r["ran"] == []
        for row in md.LEG_ROWS[leg]:
            assert not rows[row][0] and rows[row][1].startswith("not reached: OLD"), (leg, row, rows[row])
        assert rows["S179D-CAL"][0], (leg, rows["S179D-CAL"])
    # the s178 shape NOT measured: the calibration is red
    res = _child({"measured": False, "cases": [{"leg": "apply", "stage": 168}]})
    assert not _rows(res[0])["S179D-CAL"][0]


def test_a_lever_is_sent_to_its_roles_game_read_back_and_held(md):
    res = _child({"cases": [{"leg": "apply", "stage": 179, "lever": "applyoff"}, {"leg": "cut", "stage": 179, "lever": "closeold"},
                            {"leg": "stale", "stage": 179}]})
    apply_, cut, stale = res
    assert "host: guestmenu apply off" in apply_["sent"] and apply_["ran"] == ["apply"]
    assert any("pulled" in n for n in apply_["notes"])
    assert "guest: guestmenu close old" in cut["sent"]
    assert "host: guestmenu clear" in apply_["sent"] and "guest: guestmenu clear" in cut["sent"]
    assert stale["sent"] == [] and stale["ran"] == ["stale"]          # no lever: nothing sent
    # the stub legs read their rows "not reached": the lever's prediction is exactly those rows, but unmeasured -> CAL red, named
    cal = _rows(apply_)["S179D-CAL"]
    assert not cal[0] and "NOT measured: ['GM1-APPLY-D', 'GM1-IMPACT', 'GM1-PATHS-D']" in cal[1], cal
    # NEW without a lever: every stub row red is an unpredicted red
    assert not _rows(stale)["S179D-CAL"][0] and "GM1-STALE" in _rows(stale)["S179D-CAL"][1]


def test_a_refused_lever_and_a_bad_leg_or_lever_are_named(md):
    res = _child({"refuse": True, "cases": [{"leg": "apply", "stage": 179, "lever": "applyoff"}]})
    cal = _rows(res[0])["S179D-CAL"]
    assert not cal[0] and "was not pulled" in cal[1]
    res = _child({"cases": [{"leg": "nope", "stage": 179}, {"leg": "stale", "stage": 179, "lever": "applyoff"}]})
    assert _rows(res[0]).get("S179D-LEG") and not _rows(res[0])["S179D-LEG"][0] and res[0]["ran"] == []
    assert not _rows(res[1])["S179D-CAL"][0] and res[1]["ran"] == [] and res[1]["sent"] == []
