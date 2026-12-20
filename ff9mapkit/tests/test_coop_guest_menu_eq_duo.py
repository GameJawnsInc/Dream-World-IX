"""[ff9mapkit netsync s180] THE GUEST'S MAIN MENU, RUNG 2 (equipment) -- THE DUO (D) ROWS' REPO HALF
(studies/test-harness/scenarios/coop_guest_menu_eq_duo.py, COOP_EQD_LEG; studies/field-coop/S180-DESIGN.md 10.2's D rows). No duo stand-in
models the two-role s180 wire (fakegame's s180 rung is the selftest bench's), so:

  * THE TABLES agree with each other, the docstring and the design: every row the design marks D is a row here (GM2-HOSTLIST NOT RUN
    (CONFIGURATION), named, and carried by the two-PC sheet);
  * THE PURE JUDGES are green on the shape the leg predicts and red on each wrong shape;
  * EACH STAND-IN FAULT the tables name exists in fakegame.GUEST_MENU_EQ_FAULTS, its row inside its leg;
  * THE ORCHESTRATION through a stub duo (a child process: the scenario reads its knobs at import): OLD sends no `guestmenu` op, reads every
    row "not reached" and calibrates green when s179's shape is measured (red when it is not); a lever is sent to its role's game and read
    back; a bad leg or lever is refused before anything runs; GM2-HOSTLIST reads not run (configuration).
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
DESIGN = REPO / "studies" / "field-coop" / "S180-DESIGN.md"
SHEET = REPO / "studies" / "field-coop" / "TWO-PC-CHECKS-S173.md"


def _load():
    import importlib.util
    for p in (str(REPO / "tools"), str(SCENARIOS)):
        if p not in sys.path:
            sys.path.insert(0, p)
    for k in [k for k in os.environ if k.startswith("COOP_")]:
        os.environ.pop(k, None)
    spec = importlib.util.spec_from_file_location("coop_guest_menu_eq_duo_t", SCENARIOS / "coop_guest_menu_eq_duo.py")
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
    assert len(rows) == len(set(rows)) and set(rows) == set(md.ROWS)
    assert set(md.LEG_ROWS) == set(md.LEGS) and set(md.LEG_LEVERS) == set(md.LEGS)
    for leg in md.LEGS:
        assert re.search(rf"^  {leg}\s", doc, re.M), leg
        for r in md.LEG_ROWS[leg]:
            assert r in doc, r
    for (leg, lv), rows_ in md.LEVER_PREDICTED.items():
        assert lv in md.LEG_LEVERS[leg] and set(rows_) <= set(md.LEG_ROWS[leg])
        assert lv in md.LEVER_OPS and lv in md.LEVER_READ and lv in md.LEVER_ROLE and lv in md.MEASURE
        assert md.LEVER_OPS[lv][0] in BW.GUESTMENU_OPS_S180
    for fault, by in md.FAULT_REDS.items():
        assert fault in FG.GUEST_MENU_EQ_FAULTS, fault
        for leg, rr in by.items():
            assert set(rr) <= set(md.LEG_ROWS[leg]), (fault, leg)
    assert set(md.CONFIG_ROWS) <= set(rows)
    assert md.old_predicted("hostlist") == () and md.old_predicted("apply") == md.LEG_ROWS["apply"]
    assert md.lever_of("apply", None) == "applyoffeq" and md.lever_of("apply", "closeold") is None and md.lever_of("slot", None) is None


def _design_d_rows() -> dict:
    out = {}
    for ln in DESIGN.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\| (GM2-[A-Z0-9-]+) \| ([^|]+) \|", ln)
        if m:
            out[m.group(1)] = [x.strip() for x in m.group(2).split(",")]
    return out


def test_every_d_row_of_the_design_is_a_row_here_or_the_two_pc_sheets(md):
    rows = {r for leg in md.LEGS for r in md.LEG_ROWS[leg]}
    sheet = SHEET.read_text(encoding="utf-8")
    d = {r for r, legs in _design_d_rows().items() if "D" in legs}
    assert d, "the design table has no D rows"
    for r in sorted(d):
        if r == "GM2-REGRESS":                                                # the regress runner's (round_eq_regress.sh)
            continue
        assert r in rows or f"{r}-D" in rows, r
    for r in md.CONFIG_ROWS:
        assert r in sheet, r


# ------------------------------------------------------------------------------------------------ the pure judges
def S(ui="MainMenu", *, eq=None, host=None, players="0xA", equal=True, cut=0, close_line=None, line=None, impactful=0, sa=None,
      seated=True, label=None, group=None, refused=0, last_site=None):
    gm = {"eq": dict({"pending": 0, "sent": 0, "reseats": 0, "bag_reseats": 0, "snapbacks": 0, "local_refusals": 0, "view_only": [],
                      "last_answer": {"seq": -1, "kind": -1, "result": None}}, **(eq or {})),
          "sa": dict({"next_seq": 5, "pending": 0, "sent": 0}, **(sa or {})),
          "host": dict({"last_kind": -1, "line": None, "eq": {"intents_rx": 0, "applied": 0, "refused": 0, "apply_count": 0, "last_why": None,
                                                                 "last_char": -1}, "conserve": {"ok": True}}, **(host or {})),
          "host_fp": {"components": {"players": players}}, "fp": {"equal": equal}, "closes": {"cut": cut}, "impactful": impactful,
          "close_line": {"text": close_line}, "line": {"text": line}, "seated": seated, "refused": {"count": refused, "last_site": last_site}}
    return {"ui": ui, "label": label, "group": group, "gm": gm}


def heq(**kw):
    base = {"intents_rx": 0, "applied": 0, "refused": 0, "apply_count": 0, "last_why": None, "last_char": -1}
    base.update(kw)
    return base


def ans(seq, word):
    return {"seq": seq, "kind": BW.GM_KIND_EQ_SET, "result": word}


def _sent(site, seq, diff="slot 4: 255 -> 40", flags=0):
    return (f"[NetSync] guest menu: equipment for BENCH1 sent to the host ({diff}" + (f", flags {flags}" if flags else "")
            + f") seq {seq} at {site} -- BENCH1 and the bag keep this view until the host answers (at most 3000 ms)")


def _apply_case(md, **over):
    g0 = S()
    rec = {"reached": True, "forwarded": True, "after": S(eq={"sent": 1, "pending": 1})}
    g1 = S(eq={"sent": 1, "reseats": 0, "last_answer": ans(5, "applied")}, sa={"reseats": 1})   # [ff9mapkit netsync s180] eq.reseats +0 by design
    h0 = S(players="0xA")
    h1 = S(players="0xB", host={"last_kind": 2, "eq": heq(intents_rx=1, applied=1, apply_count=1, last_char=1)})
    c = dict(rec=rec, g0=g0, g1=g1, h0=h0, h1=h1, glines=[_sent("E1", 5)], hlines=[md.APPLIED_HEAD + "Vivi (slot 4: 255 -> 40) seq 5"],
             closed=S(equal=True))
    c.update(over)
    return md.judge_apply_e1(**c)


def test_the_apply_judge_and_each_wrong_shape(md):
    assert _apply_case(md)[0]
    assert not _apply_case(md, rec={"reached": False, "why": "x"})[0]
    assert not _apply_case(md, glines=[])[0]                                                     # no 'sent' line
    assert not _apply_case(md, h1=S(players="0xA", host={"last_kind": 2, "eq": heq(intents_rx=1, applied=1, apply_count=1)}))[0]
    assert not _apply_case(md, h1=S(players="0xB", host={"last_kind": 1, "eq": heq(intents_rx=1, applied=1, apply_count=1)}))[0]
    assert not _apply_case(md, h1=S(players="0xB", impactful=1, host={"last_kind": 2, "eq": heq(intents_rx=1, applied=1, apply_count=1)}))[0]
    assert not _apply_case(md, g1=S(eq={"reseats": 1, "last_answer": ans(5, "stale")}))[0]
    assert not _apply_case(md, g1=S(eq={"reseats": 1, "last_answer": {"seq": 5, "kind": 1, "result": "applied"}}))[0]   # a kind-1 echo
    assert not _apply_case(md, closed=S(equal=False))[0]
    assert not _apply_case(md, g1=S(eq={"sent": 1, "last_answer": ans(5, "applied")}))[0]                   # never re-seated (sa.reseats +0)
    assert not _apply_case(md, hlines=[])[0]


def test_the_record_swap_and_opt_judges(md):
    rec = {"reached": True, "forwarded": True}
    g0, g1 = S(), S(eq={"last_answer": ans(5, "applied")})
    h1 = S(host={"conserve": {"ok": True, "40": [0, 2, 1, 1]}})
    assert md.judge_record(rec, g0, g1, h1, 40, 1, -1)[0]
    assert not md.judge_record(rec, g0, g1, h1, 40, -1, 1)[0]
    assert not md.judge_record(rec, g0, g1, S(host={"conserve": {"ok": False, "40": [0, 2, 1, 1]}}), 40, 1, -1)[0]
    assert not md.judge_record(rec, g0, g1, h1, None, 1, -1)[0]
    sw = S(host={"conserve": {"ok": True, "112": [0, 3, 1, 2], "114": [1, 0, 0, 1]}})
    assert md.judge_swap_d(rec, g0, g1, sw, 112)[0]
    assert not md.judge_swap_d(rec, g0, g1, S(host={"conserve": {"ok": True, "112": [0, 3, 0, 3], "114": [1, 0, 0, 1]}}), 112)[0]
    opt = S(host={"line": BW.GM_LINE_PREFIX + "Your partner optimized Vivi's equipment.", "conserve": {"ok": True}})
    lines = [_sent("E3", 5, "slot 1: 112 -> 114, slot 2: 255 -> 89")]
    assert md.judge_opt_d(rec, g0, g1, opt, lines)[0]
    assert not md.judge_opt_d(rec, g0, g1, opt, [_sent("E3", 5)])[0]                              # one slot only
    assert not md.judge_opt_d(rec, g0, g1, opt, lines + [_sent("E3", 6, "slot 4: 255 -> 40")])[0]  # two entries (batch_partial)


def test_the_cascade_and_abilstale_judges(md):
    items = {88: {"abilities": ("SA:46",)}, 192: {"abilities": ("SA:46", "AA:12")}, 112: {"abilities": ()}}
    assert md.taught_sa46([1, 112, 88, 149, 255], items) == [2]
    assert md.taught_sa46([1, 112, 88, 149, 192], items, skip_slot=2) == [4]
    pre, on, off = (True, "only the wrist"), (True, "a1"), (True, "off")
    shots = ["a.png", "b.png"]
    assert md.judge_cascade(pre, on, off, {46, 7}, {7}, (10, 13, 3), shots)[0]
    assert not md.judge_cascade((False, "boots too"), on, off, {46}, set(), (10, 13, 3), shots)[0]
    assert not md.judge_cascade(pre, on, off, {46}, {46}, (10, 13, 3), shots)[0]                  # SA 46 kept
    assert not md.judge_cascade(pre, on, off, {46}, set(), (10, 10, 3), shots)[0]                 # no refund
    assert not md.judge_cascade(pre, on, off, {46}, set(), (None, 13, 3), shots)[0]
    assert not md.judge_cascade(pre, on, off, {46}, set(), (10, 13, 3), [None, "b"])[0]
    aim = {"reached": True}
    assert md.judge_abilstale(aim, off, ("0xA", "0xA"), {7}, {7}, set())[0]
    assert not md.judge_abilstale(aim, off, ("0xA", "0xB"), {7}, {7}, set())[0]                  # the stale confirm wrote
    assert not md.judge_abilstale(aim, off, ("0xA", "0xA"), {7, 46}, {7}, set())[0]              # neither learned nor taught
    assert not md.judge_abilstale({"reached": False, "why": "x"}, off, ("0xA", "0xA"), set(), set(), set())[0]
    p = {"cur": {"capa": 12}}
    assert md._capa(p) == 12 and md._capa({"info": {"capa": 3}}) == 3 and md._capa({}) is None
    learn = {"AA:1": (20, ""), "SA:46": (30, ""), "SA:7": (40, "")}
    assert md.learned_sas({"pa": [20, 30, 39]}, learn) == {46}
    # a real extra save: pa_extended rows keyed by ability id (SA x -> 192 + x), in no learn-list order
    ext = {"pa_extended": [{"id": 192 + 7, "cur": 39}, {"id": 1, "cur": 99}, {"id": 192 + 46, "cur": 30}]}
    assert md.learned_sas(ext, learn) == {46}


def test_the_stale_slot_bag_slot_redraw_cut_save_and_lever_judges(md):
    g0 = S()
    words = BW.GM_LINE_PREFIX + "Your partner changed Vivi's equipment first. Try again."
    g1 = S(eq={"reseats": 1, "last_answer": ans(5, "stale")})
    g1["line_seen"] = [words]
    h_tog = S(players="0xB")
    h1 = S(players="0xB", host={"eq": heq(refused=1, last_why="stale")})
    rec = {"reached": True, "forwarded": True}
    ch = {"reached": True}
    assert md.judge_stale_slot(ch, rec, g0, g1, h_tog, h1)[0]
    assert not md.judge_stale_slot(ch, rec, g0, g1, h_tog, S(players="0xC", host={"eq": heq(refused=1, last_why="stale")}))[0]
    g1b = dict(g1, line_seen=[])
    assert not md.judge_stale_slot(ch, rec, g0, g1b, h_tog, h1)[0]
    gone = S(eq={"last_answer": ans(5, "gone")})
    hg = S(host={"eq": heq(refused=1, last_why="gone")})
    assert md.judge_stale_bag(ch, rec, g0, gone, S(), hg, ({114: 1}, {114: 1}))[0]
    assert not md.judge_stale_bag(ch, rec, g0, gone, S(), hg, ({114: 1}, {114: 2}))[0]           # a duplicate
    assert not md.judge_stale_bag(ch, rec, g0, S(eq={"last_answer": ans(5, "applied")}), S(), hg, ({114: 1}, {114: 1}))[0]
    swap = {"reached": True, "before": [0, 1, 2, 3], "after": [0, 1, 3, 2]}
    ok_s = S(eq={"last_answer": ans(5, "applied")})
    assert md.judge_slot_d(swap, rec, g0, ok_s, S(), S(host={"eq": heq(last_char=3)}))[0]
    assert not md.judge_slot_d(swap, rec, g0, ok_s, S(), S(host={"eq": heq(last_char=2)}))[0]
    h_at = S("Equip", label="Feather Hat", host={"eq": heq(applied=1)})
    assert md.judge_redraw_host({"reached": True}, rec, g0, ok_s, S(), h_at, [], ["a", "b"], "Feather Hat")[0]
    assert not md.judge_redraw_host({"reached": True}, rec, g0, ok_s, S(), h_at, [], ["a", "b"], "Straw Hat")[0]   # the cursor moved
    assert not md.judge_redraw_host({"reached": True}, rec, g0, ok_s, S(), h_at, [md.REDRAW_FAULT], ["a", "b"], "Feather Hat")[0]
    bw = md.battle_words()
    samples = [(0, True, None, 0, None), (1, True, None, 1, None), (2, False, bw, 1, ans(5, "battle"))]
    s_end = S(cut=1, equal=True)
    press = {"reached": True, "forwarded": True}
    assert md.judge_cut(press, S(), samples, s_end, True)[0]
    assert not md.judge_cut(press, S(), [(0, True, bw, 1, ans(5, "battle"))] + samples, s_end, True)[0]    # words under the close
    assert not md.judge_cut(press, S(), samples, S(cut=0), True)[0]
    fp = {"equip": [[1, [3, 112, 255, 149, 255]]], "item_totals": [[40, 1]], "components": {"players": "a", "bag": "b"}}
    a2 = [(True, "e1"), (True, "off")]
    assert md.judge_save(fp, dict(fp), a2)[0]
    assert not md.judge_save(fp, dict(fp, item_totals=[[40, 0]]), a2)[0]
    assert not md.judge_save(fp, dict(fp, components={"players": "a", "bag": "c"}), a2)[0]
    assert not md.judge_save(fp, dict(fp), [(True, "e1")])[0]
    good = {"eq": {"eq": "lever", "sa": "applied"}, "sa": {"eq": "applied", "sa": "lever"}, "all": {"eq": "lever", "sa": "lever"}}
    assert md.judge_lever_d(good)[0] and not md.judge_lever_d(dict(good, sa={"eq": "lever", "sa": "lever"}))[0]


def test_the_d0_old_and_lever_shapes(md):
    class St:
        def __init__(self, stage, field=250, ui="FieldHUD"):
            gm = {"lever": dict(BW.GUEST_MENU_LEVER_DEFAULTS_S180)}
            if stage >= 179:
                gm.update(host={}, sa={})
            if stage >= 180:
                gm["eq"] = {}
            self.raw = {"netsync": {"session": {"mirroring": True}, "guestmenu": gm}}
            self.field_id, self.ui_state = field, ui
    ok, why = md.judge_d0(St(179), St(179))
    assert ok and "OLD" in why
    assert not md.judge_d0(St(180), St(179))[0]                                          # a mixed pair
    assert not md.judge_d0(St(179, field=251), St(179))[0]
    old = {"reached": True, "before": {"gm": {"refused": {"count": 0}, "sa": {"sent": 0}}},
           "after": {"gm": {"refused": {"count": 1, "last_site": "E1"}, "sa": {"sent": 0}}}}
    assert md.old_measured(old)
    assert not md.old_measured(dict(old, after={"gm": {"refused": {"count": 1, "last_site": "E1"}, "sa": {"sent": 0}, "eq": {}}}))
    lv = {"reached": True, "forwarded": False, "before": {"gm": {"refused": {"count": 0}, "eq": {"sent": 0}}},
          "after": {"gm": {"refused": {"count": 1}, "eq": {"sent": 0}}}}
    assert md.applyoffeq_measured(lv, md.lever_words()) and not md.applyoffeq_measured(lv, "other")
    assert md.lever_words() == BW.eq_line_rule(BW.SA_LEVER)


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
import coop_guest_menu_eq_duo as m

SENT = []


class St:
    def __init__(self, stage):
        ns = {"session": {"mirroring": True}}
        gm = {"lever": {}}
        if stage >= 179:
            gm.update(host={}, sa={})
        if stage >= 180:
            gm["eq"] = {}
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
        lv = g.state.raw["netsync"]["guestmenu"]["lever"]
        if args[0] == "apply" and len(args) == 3 and args[2] == "eq":
            lv["apply_mask"] = 1
        else:
            lv[args[0]] = args[1]
    return (False, "refused (the stub)") if doc.get("refuse") else (True, "")


cb.try_ns = try_ns
m.GMD.open_seated = lambda g, **k: ("seated", {}, {})
m.GMD.close_out = lambda g, **k: {}
OLD_REC = {"reached": True, "before": {"gm": {"refused": {"count": 0}, "sa": {"sent": 0}}},
           "after": {"gm": {"refused": {"count": 1, "last_site": "E1"}, "sa": {"sent": 0}}}}
m.eq_press = lambda g, name, slot=None: OLD_REC if doc.get("measured", True) else {"reached": False, "why": "the stub measured nothing"}
ran = []
real = dict(m.FNS)
m.FNS = {k: (real[k] if k == "hostlist" else (lambda d, check, rest, ctx, k=k: (ran.append(k), rest("the stub leg")))) for k in m.LEGS}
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
    res = _child({"cases": [{"leg": leg, "stage": 179} for leg in md.LEGS]})
    for leg, r in zip(md.LEGS, res):
        rows = _rows(r)
        assert rows["GMD-D0"][0], (leg, rows["GMD-D0"])
        assert not [s for s in r["sent"] if s.split(": ", 1)[1].startswith("guestmenu")], (leg, r["sent"])
        assert r["ran"] == []
        for row in md.LEG_ROWS[leg]:
            assert not rows[row][0] and rows[row][1].startswith("not reached: OLD"), (leg, row, rows[row])
        if leg == "hostlist":                                                          # nothing predicted, nothing measured: CAL red
            assert not rows["S180D-CAL"][0]
        else:
            assert rows["S180D-CAL"][0], (leg, rows["S180D-CAL"])
    res = _child({"measured": False, "cases": [{"leg": "apply", "stage": 179}]})
    assert not _rows(res[0])["S180D-CAL"][0]


def test_a_lever_is_sent_to_its_roles_game_read_back_and_held(md):
    res = _child({"cases": [{"leg": "apply", "stage": 180, "lever": "applyoffeq"}, {"leg": "cut", "stage": 180, "lever": "closeold"},
                            {"leg": "slot", "stage": 180}, {"leg": "hostlist", "stage": 180}]})
    apply_, cut, slot, hostlist = res
    assert "host: guestmenu apply off eq" in apply_["sent"] and apply_["ran"] == ["apply"]
    assert any("pulled" in n for n in apply_["notes"])
    assert "guest: guestmenu close old" in cut["sent"]
    assert "host: guestmenu clear" in apply_["sent"] and "guest: guestmenu clear" in cut["sent"]
    assert slot["sent"] == [] and slot["ran"] == ["slot"]
    cal = _rows(apply_)["S180D-CAL"]
    assert not cal[0] and "NOT measured: ['GM2-LOOP-E1-D', 'GM2-LOOP-OFF-D', 'GM2-LOOP-SWAP-D', 'GM2-OPT-D']" in cal[1], cal
    hl = _rows(hostlist)
    assert not hl["GM2-HOSTLIST"][0] and hl["GM2-HOSTLIST"][1].startswith("not run (configuration)")
    assert "not run (configuration): ['GM2-HOSTLIST']" in hl["S180D-CAL"][1]


def test_a_refused_lever_and_a_bad_leg_or_lever_are_named(md):
    res = _child({"refuse": True, "cases": [{"leg": "apply", "stage": 180, "lever": "applyoffeq"}]})
    cal = _rows(res[0])["S180D-CAL"]
    assert not cal[0] and "was not pulled" in cal[1]
    res = _child({"cases": [{"leg": "nope", "stage": 180}, {"leg": "slot", "stage": 180, "lever": "applyoffeq"}]})
    assert _rows(res[0]).get("S180D-LEG") and not _rows(res[0])["S180D-LEG"][0] and res[0]["ran"] == []
    assert not _rows(res[1])["S180D-CAL"][0] and res[1]["ran"] == [] and res[1]["sent"] == []


# ------------------------------------------------------------------------------------------------ the host's route (review bench-1)
class _RouteGame:
    """A harness session stand-in for the seeders: the registrations it is given, the warps it was asked for, the field it stands on."""

    def __init__(self, regs, start=70):
        self.regs, self.warps, self.state = set(regs), [], type("S", (), {"field_id": start, "dialog_open": False})()

    def registered_fields(self):
        return (self.regs, {})

    def warp(self, fld):
        self.warps.append(int(fld))
        self.state.field_id = int(fld)

    def wait_frames(self, n):
        pass

    def press(self, key):
        pass


def test_the_pairs_host_setup_runs_the_whole_equipment_route(md):
    """S180-DESIGN.md:955 'On D the host runs the same route in host_setup': COOPPARTY -> GMBAG -> GMEQUIP -> HOME, never back to 70 --
    without GMBAG / GMEQUIP the host's bag has no Desert Boots, no swap hats and no x99 shirts and every D row built on them is unreachable."""
    party, bag, equip, home = md.cb.PARTY_FIELD, md.GM.BAG_FIELD, md.EQ.EQUIP_FIELD, md.HOME
    setup = md.PAIR["host_setup"]
    assert getattr(setup, "field", None) == home
    g = _RouteGame({party, bag, equip})
    note = setup(g)
    assert g.warps == [party, bag, equip, home], g.warps
    assert g.state.field_id == home and 70 not in g.warps
    assert "bag seeder: warped" in note and md.EQ._EQUIP_SEEDED in note, note
    g = _RouteGame({party})                                                # the seeders not registered: each says so, the pair still lands
    note = setup(g)
    assert g.warps == [party, home] and "not registered" in note, (g.warps, note)
