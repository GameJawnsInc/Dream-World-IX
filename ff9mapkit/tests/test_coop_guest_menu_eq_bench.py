"""[ff9mapkit netsync s180] THE GUEST'S MAIN MENU, RUNG 2 (equipment) -- THE SOLO (S), HOST-CRAFTED (H) AND CALIBRATION (K) BENCH's REPO
HALF (studies/test-harness/scenarios/coop_guest_menu_eq.py, COOP_EQ_LEG; studies/field-coop/S180-DESIGN.md 10.2 / 10.4) and the s168 / s179
benches' BY-STAGE re-keys for s180 (GM2-REGRESS: coop_guest_menu.py / coop_guest_menu_sa.py).

  * THE TABLES: legs, rows, levers, predictions, measures and fault rows agree with each other, the docstring and the design's GM2 table.
  * NEW: every S leg and every stand-in leg through the REAL Session on the s180 stand-in (fakegame's opt-in `guestmenu_eq` rung, seated
    with a four-member party and a bag like GMEQUIP's; tests/_eqbench_child.py). The stand-in draws no screens, so each equipment press goes
    through its gm_eq_press seam (a `netsync __eqpress` the child's stand-in answers inside its own frame loop): green on every row.
  * OLD: on the s179 stand-in each leg is exactly the setup's and its rows red, OLD's shape MEASURED, and no s180 op ever sent.
  * LEVER: each (leg, lever) exactly LEVER_PREDICTED red, each predicted row's shape MEASURED.
  * THE FAULTS: each of fakegame.GUEST_MENU_EQ_FAULTS turns exactly its FAULT_REDS rows red on its legs (a fault mapped to {} on `loop`:
    green there); the PAIRED fault likewise.
  * THE PURE JUDGES go red on each wrong shape -- the H and K judges too (no H leg runs offline: it needs a HOST role and a listener; no K
    leg either: it reads stock).
  * GM2-REGRESS: the s168 and s179 benches' setup and proof read the s180 stand-in green, their by-stage helpers answer s180's sets.

Every scenario-touching run is in a CHILD process (the scenarios read their COOP_* knobs at import). No template cache needed.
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
CHILD = pathlib.Path(__file__).resolve().parent / "_eqbench_child.py"
_CLEAR = ("FF9_S166_CLONE", "FF9_S167_CLONE", "FF9_S168_CLONE", "FF9_S179_CLONE", "FF9_S180_CLONE")

#: the stand-in's case ids (FAKE_EQ_ITEMS: 11 Feather Hat, 2 Iron Sword (Steiner's), 236 Potion, 20 Wrist -- worn by Zidane, none in the
#: bag; 30 Leather Shirt x99 in the bag) -- the operator's knobs in game
STANDIN_CASES = {"COOP_EQ_CASE_SLOTTYPE": "1@2:11", "COOP_EQ_CASE_UNWEARABLE": "1@0:2", "COOP_EQ_CASE_POTION": "1@4:236",
                 "COOP_EQ_CASE_GONE": "1@2:20", "COOP_EQ_CASE_BAGFULL": "1@3:255", "COOP_EQ_TRIP": "1@2:20"}


def _child(payload, *, timeout: float = 1500.0) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("COOP_") and k not in _CLEAR}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    out = subprocess.run([sys.executable, "-X", "utf8", str(CHILD), str(SCENARIOS), str(REPO / "tools"), str(REPO / "ff9mapkit")],
                         env=env, input=json.dumps(payload), capture_output=True, text=True, timeout=timeout)
    assert out.returncode == 0, out.stderr[-4000:]
    line = [ln for ln in out.stdout.splitlines() if ln.startswith("@@")][-1]
    res = json.loads(line[2:])
    for name, r in res.items():
        assert "CHILD-CRASH" not in r["red"], (name, r["detail"].get("CHILD-CRASH"))
    return res


def _runs(**runs) -> dict:
    for r in runs.values():
        r.setdefault("env", dict(STANDIN_CASES))
    return _child({"runs": runs})


def _load(name: str):
    import importlib.util
    sys.path.insert(0, str(SCENARIOS))
    old = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("COOP_")}
    try:
        for n in ("coop_guest_menu", "coop_guest_menu_sa", "coop_guest_menu_eq"):
            sys.modules.pop(n, None)
        spec = importlib.util.spec_from_file_location(name, str(SCENARIOS / f"{name}.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        os.environ.update(old)
    return m


@pytest.fixture(scope="module")
def eq():
    return _load("coop_guest_menu_eq")


@pytest.fixture(scope="module")
def gm():
    return _load("coop_guest_menu")


def _cal(red) -> list:
    red = sorted(set(red))
    return sorted(set(red) | ({"S180-CAL"} if red else set()))


# ================================================================================================ the tables
def test_the_tables_are_the_docstring_the_design_and_each_others(eq):
    legs = list(eq.LEGS)
    rows = [r for leg in legs for r in eq.LEG_ROWS[leg]]
    assert len(rows) == len(set(rows)) and set(rows) == set(eq.ROWS) and set(eq.LEG_ROWS) == set(legs)
    doc = " ".join((eq.__doc__ or "").split())
    for leg in legs:
        assert f" {leg} " in doc, leg
    for name in ("THE ROUTE", "GMEQUIP", "THE BENCH PARTY", "JUDGES NEVER HARD-CODE AN ITEM ID", "ONE AT A TIME", "THE CAL RULE",
                 "WHAT NO LEG HERE REACHES", "IN-GAME UNKNOWNS", "K2-LOCK1", "K3-SWIRL", "NOT RUN (CONFIGURATION)"):
        assert name in doc, name
    assert sum(r.startswith("GM2-INV-") and not r.endswith("-H") for r in rows) == len(eq.CASES)
    assert sum(r.startswith("GM2-INV-") and r.endswith("-H") for r in rows) == len(eq.CASES)
    # every design GM2 row marked S or H is a row here, or named in the docstring (the D rows are the duo's)
    design = DESIGN.read_text(encoding="utf-8")
    seen = 0
    for ln in design.splitlines():
        if ln.startswith("| GM2-"):
            cells = [c.strip() for c in ln.split("|")]
            route = set(re.findall(r"\b[SH]\b", cells[2]))
            for name in re.sub(r" \(.*\)$", "", cells[1]).split(" / "):
                if route and name != "GM2-REGRESS":
                    seen += 1
                    stem = name[:-2] if name.endswith("-x") else name
                    assert any(r == name or r.startswith(stem) for r in rows) or name in doc, name
    assert seen >= 20
    # the levers: ops, read-backs, predictions inside their leg, a measure
    for leg, levers in eq.LEG_LEVERS.items():
        for lv in levers:
            assert lv in eq.LEVER_OPS and lv.split(":")[0] in eq.MEASURE, (leg, lv)
            pred = eq.LEVER_PREDICTED.get((leg, lv))
            assert pred and set(pred) <= set(eq.LEG_ROWS[leg]), (leg, lv)
            if eq.LEVER_OPS[lv] is not None:
                assert eq.LEVER_OPS[lv][0] in BW.GUESTMENU_OPS_S180, lv
                field, word = eq.LEVER_READ[lv]
                assert word in BW.GUEST_MENU_LEVER_WORDS_S180[field], lv
    for (leg, lv) in eq.LEVER_PREDICTED:
        assert lv in eq.LEG_LEVERS[leg]
    # the check levers name real gates, and each case's word skips its own code's gate (BW.eq_check_skips_rule)
    for name, (code, word, kind) in eq.CASES.items():
        assert kind in ("unknown", "party", "malformed", "stale", "already", "weapon", "knob")
        assert BW.sa_result_name_s180(code) not in (None, "")
        if word is not None:
            assert word in eq.CHECK_WORDS and word in BW.SA_CHECK_GATE_NAMES_S180
    # OLD: every leg row (and the setup's); the K legs predict nothing (stock)
    assert set(eq.old_predicted(eq.LEGS_S)) == set(eq.OLD_SETUP_RED_S) | set(eq.leg_rows(eq.LEGS_S))
    assert eq.old_predicted(eq.LEGS_K) == () and eq.old_predicted(("invh",))[0] == "S180-P0"
    # the faults: exactly the stand-in's, their rows inside their legs
    assert set(eq.FAULT_REDS) == set(FG.GUEST_MENU_EQ_FAULTS)
    for fault, by in list(eq.FAULT_REDS.items()) + list(eq.PAIRED_FAULTS.items()):
        for leg, rr in by.items():
            assert leg in eq.LEGS_S + eq.LEGS_STANDIN and set(rr) <= set(eq.LEG_ROWS[leg]), (fault, leg)
    for pair in eq.PAIRED_FAULTS:
        assert all(f in FG.GUEST_MENU_EQ_FAULTS and eq.FAULT_REDS[f] == {} for f in pair)
    # routes
    assert eq.route_of(("loop", "inv")) == "S" and eq.route_of(("invh",)) == "H" and eq.route_of(("k2",)) == "K"
    assert eq.route_of(("loop", "invh")) is None and eq._legs("loop,nope") == ("loop",) and eq._legs("nope") is None
    assert eq.lever_of("loop", None) == "applyoffeq" and eq.lever_of("proof", None) is None and eq.lever_of("inv", "check:room")
    # the ports and the knobs (10.3; K1.md)
    assert eq.DEFAULT_PORT not in eq.EXCLUDED_PORTS and set(eq.EXCLUDED_PORTS) == {49201, 49231, 49257, 49263}
    assert set(eq.K1_KNOBS) == {n for n, (_c, _w, k) in eq.CASES.items() if k == "knob"}
    assert all(eq.parse_case(v) for v in list(eq.K1_KNOBS.values()) + [eq.K1_TRIP])


def test_the_proof_rows_are_the_s180_sources(eq):
    text = FG.s180_engine_source("NetSyncGuestMenu.cs")
    if text is None:
        pytest.skip(f"no s180 engine source -- set {FG.S180_CLONE_ENV}=<the clone's Assembly-CSharp>")
    have = eq.proof_source_rows()
    for row, names in eq.PROOF_ROWS.items():
        for n in names:
            assert f'"{n}"' in text and n in have, (row, n)


# ================================================================================================ NEW on the s180 stand-in
_S_LEGS = ("proof", "headolder", "loop", "swap", "opt", "ability", "paths", "off", "samerow", "hold", "linkdown", "wait", "lever", "inv",
           "trip", "moon")


@pytest.mark.parametrize("leg", _S_LEGS + ("staterow", "wide", "capa", "viewonly"))
def test_every_s_and_stand_in_leg_is_green_on_the_s180_stand_in(eq, leg):
    run = dict(legs=leg)
    if leg == "viewonly":
        run["view_only"] = [1]
    r = _runs(r=run)["r"]
    assert r["red"] == [], (leg, {c: r["detail"].get(c, "")[:600] for c in r["red"]})
    assert set(eq.LEG_ROWS[leg]) <= set(r["all"]), leg
    assert all(s.split()[1] in BW.GUESTMENU_OPS_S180 for s in r["sent"]), (leg, r["sent"])
    d = r["detail"]
    if leg == "loop":
        assert "'evaluated': 1, 'writes': 1" in d["GM2-LOOP-E1"] and "impactful +0 across the intent" in d["GM2-LOOP-E1"]
        assert "'evaluated': 0, 'writes': 0" in d["GM2-ONCE"] and "decision lines for seq 1: 1" in d["GM2-ONCE"]
        assert "bag_before" not in d["GM2-HOLE"] and "(want applied, never engine)" in d["GM2-HOLE"]
    if leg == "ability":
        assert "flags 3 (want 3)" in d["GM2-OPT-ABILITY"] and "guestmenu shift on" in r["sent"] and "guestmenu shift off" in r["sent"]
    if leg == "headolder":
        assert "guestmenu frame policy 02" in r["sent"] and "guestmenu frame policy off" in r["sent"]
    if leg == "lever":
        for op in ("guestmenu apply off eq", "guestmenu apply off sa", "guestmenu apply off", "guestmenu apply on"):
            assert op in r["sent"], op
    if leg == "inv":
        for name, (code, _w, _k) in eq.CASES.items():
            assert f"want {BW.sa_result_name_s180(code)}" in d[f"GM2-INV-{name}"], name


def test_the_route_refusals(eq):
    rs = _runs(vo=dict(legs="wide", standin=False), mix=dict(legs="loop,invh"), none=dict(legs="nope"), two=dict(legs="loop,inv", cal=True),
               foreign=dict(legs="loop", cal=True, lever="nostale"))
    assert "never an in-game launch" in rs["vo"]["detail"]["S180-INI"] and rs["vo"]["sent"] == [] and "GM2-WIDE" in rs["vo"]["red"]
    assert "mixes routes" in rs["mix"]["detail"]["S180-INI"] and rs["mix"]["sent"] == []
    assert "names no leg" in rs["none"]["detail"]["S180-INI"]
    assert "EACH LEG NEEDS ITS OWN LAUNCH" in rs["two"]["detail"]["S180-CAL"] and rs["two"]["sent"] == []
    assert "is not leg 'loop''s" in rs["foreign"]["detail"]["S180-CAL"]


def test_an_h_or_k_leg_offline(eq):
    """The H route needs --instance: offline there is none, so it refuses at S180-H0 with nothing edited and nothing listened on. The K
    route runs on the stand-in to its reads: K2-INI reads the root's ini (no [Battle] lock: red, the rest not reached); K3 needs a battle the
    stand-in starts (its rows are judged by the pure tests below)."""
    rs = _runs(h=dict(legs="invh"), k2=dict(legs="k2"))
    assert "no --instance root" in rs["h"]["detail"]["S180-H0"] and rs["h"]["sent"] == []
    k2 = rs["k2"]
    assert "S180-K0" not in k2["red"], k2["detail"].get("S180-K0")
    assert "K2-INI" in k2["red"] and "LockEquippedAbilities None" in k2["detail"]["K2-INI"]
    assert k2["detail"]["K2-LOCK1"].startswith("not reached")


def test_an_unset_case_knob_reads_not_reached_named_and_is_configuration(eq):
    r = _runs(r=dict(legs="inv", env={}))["r"]
    knobs = sorted(f"GM2-INV-{n}" for n, (_c, _w, k) in eq.CASES.items() if k == "knob")
    assert r["red"] == knobs
    for row in knobs:
        assert "unset or malformed" in r["detail"][row]
    cal = _runs(r=dict(legs="inv", env={}, cal=True, lever="check:owned"))["r"]
    assert "nothing calibrated" in cal["detail"]["S180-CAL"] and "COOP_EQ_CASE_GONE unset" in cal["detail"]["S180-CAL"]
    assert eq.config_skip(("inv", "trip"), {}) == {**{r: f"COOP_EQ_CASE_{r[8:]}" for r in knobs}, "GM2-TRIP": "COOP_EQ_TRIP"}
    assert eq.config_skip(("inv",), {"COOP_EQ_CASE_GONE": "junk"}).get("GM2-INV-GONE") is None          # malformed is not unset


# ================================================================================================ OLD (the s179 rung: the live s179)
@pytest.mark.parametrize("leg", ["proof", "loop", "inv", "trip", "hold", "headolder"])
def test_old_on_the_s179_stand_in_is_exactly_its_rows_measured_and_no_s180_op_is_sent(eq, leg):
    r = _runs(r=dict(legs=leg, cal=True, stage=179))["r"]
    want = sorted(set(eq.old_predicted((leg,))))
    assert r["red"] == want, (r["red"], r["detail"].get("S180-CAL"))
    assert "NOT measured: none" in r["detail"]["S180-CAL"] and "S180-CAL" not in r["red"]
    s180_only = set(BW.GUESTMENU_OPS_S180) - set(BW.GUESTMENU_OPS_S179)
    assert not any(s.split()[1] in s180_only or s.split()[1] in ("apply", "check", "intent") for s in r["sent"]), r["sent"]
    assert "has no `eq` block (s179)" in r["detail"]["S180-P0"]
    if leg == "proof":
        assert "(520, 319)" in r["detail"]["GM2-PROOF"]


# ================================================================================================ LEVER
def _lever_cases():
    eq = _load("coop_guest_menu_eq")
    return sorted(k for k in eq.LEVER_PREDICTED if k[0] in eq.LEGS_S)


@pytest.mark.parametrize("leg,lever", _lever_cases())
def test_each_lever_calibrates_exactly_and_measures_its_shape(eq, leg, lever):
    r = _runs(r=dict(legs=leg, cal=True, lever=lever))["r"]
    want = sorted(eq.LEVER_PREDICTED[(leg, lever)])
    assert r["red"] == want, (r["red"], r["detail"].get("S180-CAL"))
    assert "rows whose shape was NOT measured: none" in r["detail"]["S180-CAL"]
    if eq.LEVER_OPS[lever] is not None:
        assert "guestmenu " + " ".join(eq.LEVER_OPS[lever]) in r["sent"], r["sent"]


# ================================================================================================ THE FAULTS
def _fault_cases():
    eq = _load("coop_guest_menu_eq")
    out = []
    for fault in FG.GUEST_MENU_EQ_FAULTS:
        legs = sorted(eq.FAULT_REDS[fault]) or ["loop"]
        out += [(fault, leg) for leg in legs]
    return out


@pytest.mark.parametrize("fault,leg", _fault_cases())
def test_each_fault_reddens_exactly_its_rows(eq, fault, leg):
    run = dict(legs=leg, faults=[fault])
    if leg == "viewonly":
        run["view_only"] = [1]
    r = _runs(r=run)["r"]
    want = _cal(eq.FAULT_REDS[fault].get(leg, ()))
    assert r["red"] == want, (fault, leg, {c: r["detail"].get(c, "")[:400] for c in set(r["red"]) | set(want)})


def test_the_paired_fault_reddens_its_rows_and_each_half_alone_does_not(eq):
    (pair, by), = eq.PAIRED_FAULTS.items()
    runs = {f"pair_{leg}": dict(legs=leg, faults=list(pair)) for leg in sorted(by)}
    runs.update({f"{f}_trip": dict(legs="trip", faults=[f]) for f in pair})
    rs = _runs(**runs)
    for leg in by:
        assert rs[f"pair_{leg}"]["red"] == _cal(by[leg]), (leg, rs[f"pair_{leg}"]["red"])
    for f in pair:
        assert rs[f"{f}_trip"]["red"] == [], (f, rs[f"{f}_trip"]["red"])


# ================================================================================================ THE PURE JUDGES
def _s(**gm):
    base = {"refused": {"count": 0}, "passes": 0, "captures": 0, "impactful": 0,
            "sa": {"sent": 0, "pending": 0, "next_seq": 1, "epoch": 7},
            "eq": {"pending": 0, "sent": 0, "reseats": 0, "bag_reseats": 0, "snapbacks": 0, "local_refusals": 0, "view_only": [],
                   "last_answer": {"seq": -1, "kind": -1, "result": None}},
            "host": {"last_kind": -1, "line": None, "conserve": {"ok": True},
                     "eq": {"intents_rx": 0, "applied": 0, "refused": 0, "last_why": None, "last_char": -1, "apply_count": 0}},
            "fp": {"equal": True, "outside_equal": True}, "line": {"text": None}}
    for k, v in gm.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k] = dict(base[k], **v)
        else:
            base[k] = v
    return {"gm": base}


def _sent(site, seq, diff="slot 4: 255 -> 40", flags=0):
    return (f"[NetSync] guest menu: equipment for Vivi sent to the host ({diff}" + (f", flags {flags}" if flags else "")
            + f") seq {seq} at {site} -- Vivi and the bag keep this view until the host answers (at most 3000 ms)")


def test_the_loop_judges_red_on_each_wrong_shape(eq):
    a = _s()
    p = _s(eq={"sent": 1, "pending": 1}, captures=1)
    rec = {"reached": True, "forwarded": True, "before": a, "after": p}
    heqd = {"intents_rx": 1, "applied": 1, "refused": 0, "last_why": "applied", "last_char": 1, "apply_count": 1}
    ans = _s(eq={"sent": 1, "reseats": 0, "last_answer": {"seq": 1, "kind": 2, "result": "applied"}}, sa={"reseats": 1},
             host={"last_kind": 2, "eq": heqd, "line": BW.GM_LINE_PREFIX + "Your partner put Desert Boots on Vivi.",
                   "conserve": {"ok": True, "40": [1, 0, 0, 1]}})
    ack = {"dup": True, "evaluated": 1, "writes": 1, "last": "applied"}
    lines = [_sent("E1", 1)]
    closed = _s()
    assert eq.judge_loop_e1(rec, p, ans, ack, lines, closed, 1)[0]
    assert not eq.judge_loop_e1(rec, p, ans, ack, [], closed, 1)[0]                                   # no 'sent' line
    assert not eq.judge_loop_e1(rec, p, ans, dict(ack, writes=0), lines, closed, 1)[0]
    assert not eq.judge_loop_e1(rec, p, dict(ans, gm=dict(ans["gm"], impactful=1)), ack, lines, closed, 1)[0]   # impactful_on_apply
    assert not eq.judge_loop_e1(rec, p, ans, ack, lines, _s(fp={"equal": False}), 1)[0]
    # [ff9mapkit netsync s180] the re-seat witness is sa.reseats (every re-seat): eq.reseats +0 is the engine on an applied answer whose
    # stock body already wore the set (GM:7392); NO re-seat at all is red
    assert not eq.judge_loop_e1(rec, p, dict(ans, gm=dict(ans["gm"], sa=dict(ans["gm"]["sa"], reseats=0))), ack, lines, closed, 1)[0]
    bad = _s(eq={"sent": 1, "reseats": 1, "last_answer": {"seq": 1, "kind": 1, "result": "applied"}}, host=ans["gm"]["host"])
    assert not eq.judge_loop_e1(rec, p, bad, ack, lines, closed, 1)[0]                                # a kind-1 answer
    # ONCE
    ack2 = {"dup": True, "evaluated": 0, "writes": 0, "last": "applied"}
    dec = ["[NetSync] guest menu: applied equipment for Vivi (slot 4: 255 -> 40) seq 1"]
    assert eq.judge_once(ans, ans, ack2, dec, 1)[0]
    assert not eq.judge_once(ans, ans, ack2, dec * 2, 1)[0]
    assert not eq.judge_once(ans, ans, dict(ack2, evaluated=1), dec, 1)[0]
    # OFF / HOLE / RESEAT-BAG
    off_after = _s(eq={"sent": 2, "reseats": 2, "last_answer": {"seq": 2, "kind": 2, "result": "applied"}}, sa={"reseats": 2},
                   host={"eq": dict(heqd, last_why="applied"), "conserve": {"ok": True, "112": [0, 3, 1, 2]}})
    off_rec = {"reached": True, "forwarded": True, "before": ans, "after": _s(eq={"sent": 2, "pending": 1, "reseats": 1}, sa={"reseats": 1},
                                                                              captures=2)}
    off_rec["before"] = _s(eq={"sent": 1, "reseats": 1}, captures=1)
    assert eq.judge_off(off_rec, ans, off_after, [_sent("E2", 2, "slot 1: 112 -> 255")], 2, [70, 112, 255, 149, 255])[0]
    assert not eq.judge_off(off_rec, ans, _s(host={"conserve": {"ok": True, "112": [0, 3, 0, 2]}}), [_sent("E2", 2)], 2,
                            [70, 112, 255, 149, 255])[0]                                            # off_no_bag_add
    assert eq.judge_hole(True, off_after, 112, True)[0]
    assert eq.judge_hole(True, off_after, 112, False)[1].startswith("not reached")
    assert eq.judge_hole(True, _s(host={"conserve": {"ok": True, "112": [2, 3, 3, 2]}}), 112, True)[1].startswith("not reached")
    seat = _s(seat_fp={"bag_unordered": "0xA"}, host_fp={"bag_unordered": "0xA"},
              eq={"last_answer": {"seq": 1, "kind": 2, "result": "applied"}})
    assert eq.judge_reseat_bag(_s(), seat, _s())[0]
    assert not eq.judge_reseat_bag(_s(), dict(seat, gm=dict(seat["gm"], host_fp={"bag_unordered": "0xB"})), _s())[0]   # replace_list
    assert not eq.judge_reseat_bag(_s(), seat, _s(fp={"equal": False}))[0]
    # [ff9mapkit netsync s180] the S form: no host_fp on the bench (StampHostFp is the real host's), the re-seat line's bag clause instead
    s_seat = _s(seat_fp={"bag_unordered": "0xA"}, eq={"last_answer": {"seq": 1, "kind": 2, "result": "applied"}})
    rl = "[NetSync] guest menu: re-seated Vivi from the host's frame -- editable"
    assert not eq.judge_reseat_bag(_s(), s_seat, _s())[0]                                              # D form: no host bag
    assert eq.judge_reseat_bag(_s(), s_seat, _s(), [rl + "; the bag already matched"])[0]
    assert eq.judge_reseat_bag(_s(), s_seat, _s(), [rl + "; the bag reconciled in place"])[0]
    assert not eq.judge_reseat_bag(_s(), s_seat, _s(), [rl])[0]                                         # no reconcile ran
    assert not eq.judge_reseat_bag(_s(), s_seat, _s(), [rl + "; the bag held (an equipment change is pending)"])[0]
    assert not eq.judge_reseat_bag(_s(), s_seat, _s(), [rl + "; the bag already matched"] * 2)[0]     # one answer, one re-seat
    assert not eq.judge_reseat_bag(_s(), s_seat, _s(), [])[0]
    assert not eq.judge_reseat_bag(_s(), s_seat, _s(fp={"equal": False}), [rl + "; the bag already matched"])[0]
    assert not eq.judge_reseat_bag(_s(), dict(s_seat, gm=dict(s_seat["gm"], eq=dict(s_seat["gm"]["eq"], bag_reseats=2))), _s(),
                                   [rl + "; the bag reconciled in place"])[0]


def test_the_opt_paths_stock_samerow_local_hold_wait_and_lever_judges(eq):
    a = _s()
    fwd = {"reached": True, "forwarded": True, "before": a, "after": _s(eq={"sent": 1, "pending": 1}, captures=1)}
    ans = _s(eq={"last_answer": {"seq": 1, "kind": 2, "result": "applied"}}, sa={"reseats": 1},
             host={"line": BW.GM_LINE_PREFIX + "Your partner optimized Vivi's equipment.", "conserve": {"ok": True}})
    two = [_sent("E3", 1, "slot 1: 10 -> 11, slot 2: 255 -> 21")]
    assert eq.judge_opt(fwd, ans, two, 1)[0]
    assert not eq.judge_opt(fwd, ans, [_sent("E3", 1)], 1)[0]                                        # one slot only
    assert not eq.judge_opt(fwd, dict(ans, gm=dict(ans["gm"], sa=dict(ans["gm"]["sa"], reseats=0))), two, 1)[0]   # never re-seated
    noop = {"reached": True, "before": a, "after": _s(captures=1)}
    assert eq.judge_noop(noop)[0] and not eq.judge_noop({"reached": True, "before": a, "after": _s(eq={"sent": 1})})[0]
    abil = _s(eq={"last_answer": {"seq": 1, "kind": 2, "result": "applied"}}, sa={"reseats": 1},
              host={"line": BW.GM_LINE_PREFIX + "Your partner set Vivi's equipment for learning abilities."})
    assert eq.judge_ability(fwd, abil, [_sent("E3", 1, flags=3)], 1)[0]
    assert not eq.judge_ability(fwd, abil, [_sent("E3", 1, flags=1)], 1)[0]
    nothing = {"reached": True, "before": a, "after": _s(captures=1)}
    assert eq.judge_ability(nothing, abil, [], 1)[1].startswith("not reached")
    recs = {p: {"reached": True} for p in ("E1", "OFF", "ABIL", "OPT")}
    lines = [_sent("E1", 1), _sent("E2", 2), _sent("E3", 3, flags=3), _sent("E3", 4)]
    oks = {p: (True, "") for p in recs}
    assert eq.judge_paths(recs, oks, lines)[0]
    assert not eq.judge_paths(recs, oks, lines[:3])[0] and not eq.judge_paths(recs, dict(oks, OPT=(False, "x")), lines)[0]
    assert eq.judge_stock_refusal({"reached": True, "before": a, "after": _s()})[0]                     # the weapon Off: no HEAD
    assert not eq.judge_stock_refusal({"reached": True, "before": a, "after": _s(eq={"sent": 1}, captures=1)})[0]   # off_empty_forwards
    # review bench-3: the EMPTY-slot Off arms E2's HEAD (above stock's empty check): captures +1 is the correct engine, +0 is not
    assert eq.judge_stock_refusal({"reached": True, "before": a, "after": _s(captures=1)}, captures=1)[0]
    assert not eq.judge_stock_refusal({"reached": True, "before": a, "after": _s()}, captures=1)[0]
    assert not eq.judge_stock_refusal({"reached": True, "before": a, "after": _s(eq={"sent": 1}, captures=1)}, captures=1)[0]
    snapb = {"reached": True, "before": a, "after": _s(eq={"snapbacks": 1}, captures=1)}
    assert eq.judge_samerow(snapb)[0] and not eq.judge_samerow({"reached": True, "before": a, "after": _s(eq={"sent": 1, "pending": 1})})[0]
    older = BW.eq_line_rule(BW.SA_OLDER)
    loc = {"reached": True, "before": a, "after": _s(eq={"local_refusals": 1}, refused={"count": 1}), "line": older}
    assert eq.judge_local(loc, BW.SA_OLDER)[0] and not eq.judge_local(dict(loc, line="x"), BW.SA_OLDER)[0]
    pressed = _s(eq={"pending": 1})
    held = [_s(eq={"pending": 1})]
    drop = _s(eq={"pending": 0}, line={"text": BW.kind_answer_line_rule(BW.GM_KIND_EQ_SET, BW.SA_LOCAL_HOLD, False, None)})
    assert eq.judge_hold(pressed, held, drop, {"reached": True})[0]
    assert not eq.judge_hold(pressed, [], drop, {"reached": True})[0]
    late = _s(sa={"reseats": 1}, line={"text": BW.kind_answer_line_rule(BW.GM_KIND_EQ_SET, BW.SA_APPLIED, True, "Vivi")})
    assert eq.judge_late(drop, late, {"dup": True}, pressed=pressed)[0]
    sa_late = _s(sa={"reseats": 1}, line={"text": BW.sa_answer_line_rule(BW.SA_APPLIED, True, "Vivi")})
    assert not eq.judge_late(drop, sa_late, {"dup": True}, pressed=pressed)[0]                          # the abilities words
    assert eq.judge_late(_s(eq={"pending": 1}), late, {"dup": True}, pressed=pressed)[1].startswith("not reached")
    assert not eq.judge_late(drop, dict(late, gm=dict(late["gm"], sa=dict(late["gm"]["sa"], reseats=0))), {"dup": True}, pressed=pressed)[0]
    wait_line = BW.sa_line_rule_s180(BW.EQ_LOCAL_WAIT, "Steiner")
    w = {"reached": True, "before": a, "after": _s(refused={"count": 1}), "line": wait_line}
    f = {"reached": True, "before": a, "after": _s(sa={"sent": 1})}
    assert eq.judge_wait([("c", f, "fwd", None), ("d", w, "wait", None), ("ans", {"reached": True}, "ans", True)])[0]
    assert not eq.judge_wait([("c", f, "fwd", None), ("d", f, "wait", None)])[0]                       # cross_kind_chain
    # [ff9mapkit netsync s180] the hold guard: a non-refusing wait at/past HoldMs is NOT REACHED; inside it, red; a refusal is green either way
    assert not eq.judge_wait([("c", f, "fwd", None), ("d", f, "wait", 1.0)])[0]
    assert not eq.judge_wait([("c", f, "fwd", None), ("d", f, "wait", 1.0)])[1].startswith("not reached")      # on time: a real red
    late_w = eq.judge_wait([("c", f, "fwd", None), ("d", f, "wait", BW.GM_HOLD_MS / 1000.0)])
    assert not late_w[0] and late_w[1].startswith("not reached at d: the hold expired")
    assert eq.judge_wait([("c", f, "fwd", None), ("d", w, "wait", 9.0), ("ans", {"reached": True}, "ans", True)])[0]
    assert not eq.judge_wait([("c", f, "fwd", None), ("d", w, "wait", 1.0), ("ans", {"reached": True}, "ans", False)])[0]
    good = {"eq": {"eq": "lever", "sa": "applied"}, "sa": {"eq": "applied", "sa": "lever"}, "all": {"eq": "lever", "sa": "lever"}}
    assert eq.judge_lever(good)[0] and not eq.judge_lever(dict(good, eq={"eq": "lever", "sa": "lever"}))[0]


def test_the_case_trip_moon_and_stand_in_judges(eq):
    before = _s()
    made = ((1, 0, [3, 10, 255, 30, 255], [3, 10, 255, 30, 60000]), None)
    after = _s(host={"eq": {"refused": 1, "last_why": "unknown", "applied": 0, "apply_count": 0, "intents_rx": 1, "last_char": 1}})
    ack = {"evaluated": 1, "writes": 0, "last": "unknown"}
    assert eq.judge_case("UNKNOWN", made, before, after, ack)[0]
    assert not eq.judge_case("UNKNOWN", made, before, after, dict(ack, last="applied"))[0]
    assert eq.judge_case("UNKNOWN", (None, "no ids"), before, after, ack)[1].startswith("not reached")
    al = _s(host={"eq": {"refused": 0, "last_why": "already", "applied": 0, "apply_count": 0}})
    assert eq.judge_case("ALREADY", made, before, al, dict(ack, last="already"))[0]                    # already: no refused count
    assert eq.check_measured("UNKNOWN", al, dict(ack, last="already")) and not eq.check_measured("UNKNOWN", after, ack)
    tb = _s(host_fp={"bag_unordered": "0xA", "components": {"bag": "0x1"}})
    ta = _s(host={"eq": {"applied": 0, "apply_count": 1}}, host_fp={"bag_unordered": "0xA", "components": {"bag": "0x1"}})
    tack, probe = {"last": "engine", "writes": 1}, {"last": "already"}
    assert eq.judge_trip(made, tb, ta, tack, probe)[0]
    assert not eq.judge_trip(made, tb, ta, tack, {"last": "stale"})[0]                                # not rolled back
    assert eq.judge_rollback_bag(tb, ta, True)[0]
    assert not eq.judge_rollback_bag(tb, _s(host_fp={"bag_unordered": "0xB", "components": {"bag": "0x1"}}), True)[0]
    assert eq.judge_rollback_bag(tb, ta, False)[1].startswith("not reached")
    assert eq.judge_moon((True, "a"), (True, "b"), _s())[0] and not eq.judge_moon((True, "a"), (True, "b"), _s(fp={"outside_equal": False}))[0]
    assert eq.judge_capa({"last": "engine"}, (4, 9), (4, 9))[0] and not eq.judge_capa({"last": "engine"}, (4, 9), (20, 20))[0]
    wa = _s(host={"eq": {"last_why": "stale"}}, host_fp={"bag_unordered": "0xA"})
    assert eq.judge_wide(wa, wa, {"last": "stale"})[0] and not eq.judge_wide(wa, wa, {"last": "applied"})[0]
    seat = _s(eq={"view_only": [1]})
    vrec = {"reached": True, "before": seat, "after": _s(eq={"view_only": [1], "local_refusals": 1})}
    assert eq.judge_viewonly(seat, vrec, 1)[0] and eq.judge_viewonly(_s(), vrec, 1)[1].startswith("not reached")


def test_the_crafting_helpers(eq):
    assert eq.parse_case("1@4:192") == (1, 4, 192) and eq.parse_case("1@5:1") is None and eq.parse_case("12@0:1") is None
    assert eq.parse_case("x") is None and eq.parse_case("1@0:70000") is None
    chars = [5, 1, 2, 3]
    equip = {1: [3, 10, 255, 30, 255], 2: [1, 255, 255, 31, 41], 3: [2, 10, 255, 31, 40]}
    env = {"COOP_EQ_CASE_GONE": "1@2:20"}
    c, why = eq.case_entry("GONE", chars, equip, env)
    assert c == (1, 0, [3, 10, 255, 30, 255], [3, 10, 20, 30, 255]) and why is None
    assert eq.case_entry("GONE", chars, equip, {})[0] is None
    assert eq.case_entry("PARTY", chars, equip, {})[0][0] == 11
    st = eq.case_entry("STALE", chars, equip, {})[0]
    assert st[2] != equip[1] and st[2] == st[3]
    al = eq.case_entry("ALREADY", chars, equip, {})[0]
    assert al[2] == al[3] == equip[1]
    wp = eq.case_entry("WEAPON", chars, equip, {})[0]
    assert wp[3][0] == 255
    mf = eq.case_entry("MALFORMED", chars, equip, {})[0]
    assert mf[1] == BW.GM_EQ_FLAG_ABILITY and not BW.eq_flags_rule(mf[1])
    assert eq.case_entry("SLOTTYPE", chars, equip, {"COOP_EQ_CASE_SLOTTYPE": "0@2:11"})[0] is None      # slot 0: the impostor
    h = eq.craft_hex(7, 3, *mf)
    assert h and bytes.fromhex(h)
    assert eq.crafted_seq(_s(sa={"next_seq": 5})) == 5 and eq.crafted_seq(_s(sa={"next_seq": 5}), 2) == 7
    assert eq.crafted_seq(_s(sa={"next_seq": -1})) == 1
    args, (made, why) = eq.h_intent_args("GONE", [0, 1, 2, 3], {0: [1, 10, 20, 30, 255]}, {"COOP_EQ_CASE_GONE": "0@2:21"})
    assert "--intent-eq" in args and args[args.index("--intent-eq") + 1] == "0:0:1,10,20,30,255>1,10,21,30,255"
    args, (made, why) = eq.h_intent_args("PARTY", [0, 1, 2, 3], {0: [1, 10, 20, 30, 255]}, {})
    assert "--intent-hex" in args and made[0] == 11
    lines = [_sent("E3", 9, "slot 1: 10 -> 11, slot 4: 255 -> 40", 3)]
    assert eq.sent_records(lines) == [{"diff": "slot 1: 10 -> 11, slot 4: 255 -> 40", "slots": 2, "flags": 3, "seq": 9, "site": "E3"}]
    dl = ["[NetSync] guest menu: applied equipment for Vivi (slot 4: 255 -> 40) seq 12",
          "[NetSync] guest menu: equipment for Vivi already matches (seq 12) -- nothing written",
          "[NetSync] guest menu: equipment for Vivi refused (stale) seq 12", "[NetSync] guest menu: applied equipment for Vivi (x) seq 121"]
    assert len(eq.decision_lines(dl, 12)) == 3


def test_the_h_judges(eq):
    b = _s(host_fp={"components": {"players": "0xA"}})
    a = _s(host={"last_kind": 2, "eq": {"intents_rx": 1, "applied": 0, "apply_count": 0, "last_why": "gone"}},
           host_fp={"components": {"players": "0xA"}})
    msgs = ["INTENT answered: seq 1 -> gone"]
    assert eq.judge_oldhost(msgs, b, a, 180)[0]
    assert not eq.judge_oldhost(["INTENT answered: seq 1 -> older"], b, a, 180)[0]
    assert not eq.judge_oldhost(msgs, b, a, 179)[0]
    assert eq.oldhost_measured(["INTENT answered: seq 1 -> older"], b, b)
    assert not eq.oldhost_measured(["INTENT answered: seq 1 -> older"], b, _s(host_fp={"components": {"players": "0xB"}}))
    made = ((1, 0, [1] * 5, [2] * 5), None)
    assert eq.judge_case_h("GONE", made, msgs, b, a)[0] and not eq.judge_case_h("BAGFULL", made, msgs, b, a)[0]
    where = {"reached": True, "ui": "Shop"}
    busy = _s(host={"eq": {"applied": 0}})
    assert eq.judge_busy(where, ["INTENT answered: seq 1 -> busy"], b, busy)[0]
    assert not eq.judge_busy(where, ["INTENT answered: seq 1 -> applied"], b, busy)[0]               # shop_passes
    assert eq.judge_busy({"reached": False, "why": "x"}, [], b, busy)[1].startswith("not reached")
    applied = _s(host={"eq": {"applied": 1}})
    assert eq.judge_busy(where, ["INTENT answered: seq 1 -> applied"], b, applied, "applied")[0]


def test_the_k_judges(eq):
    items = {88: {"abilities": ("SA:46",)}, 112: {"abilities": ()}, 229: {"abilities": ("SA:1",)}, 197: {"abilities": ("SA:12", "SA:6")}}
    learn = {"Zidane": {"SA:46": (30, ""), "SA:25": (40, "")}, "Vivi": {"SA:24": (30, "")}, "Garnet": {"SA:1": (20, "")},
             "Steiner": {"SA:12": (30, ""), "SA:6": (30, "")}}

    def p(c, equip, sa):
        words = [0, 0]
        for j in sa:
            words[j // 32] |= 1 << (j % 32)
        return {"info": {"slot_no": c}, "equip": equip, "sa": words}
    tree = {"40000_Common": {"players": [p(0, [1, 112, 88, 149, 255], [46]), p(1, [70, 112, 255, 149, 255], []),
                                         p(2, [57, 255, 255, 150, 229], [1]), p(3, [16, 137, 255, 177, 197], [12, 6])]}}
    assert eq.judge_k2(tree, items, learn)[0]
    assert not eq.judge_k2(tree, items, learn, drop=True)[0]                                         # the instrument can fail
    off = {"40000_Common": {"players": [p(0, [1, 112, 88, 149, 255], [])] + tree["40000_Common"]["players"][1:]}}
    assert not eq.judge_k2(off, items, learn)[0]
    assert eq.judge_k2({"40000_Common": {"players": tree["40000_Common"]["players"][:2]}}, items, learn)[1].startswith("not reached")
    assert eq.taught_of([1, 88, 255], items) == {46} and eq._sa_ids({"sa_extended": [3, 4]}) == {3, 4}
    swirl = [{"control": True, "ui": "FieldHUD", "gmode": 1}, {"control": False, "ui": "FieldHUD", "gmode": 1},
             {"control": False, "ui": "BattleHUD", "gmode": 2}]
    assert eq.judge_k3_swirl(swirl)[0] and not eq.judge_k3_swirl(swirl[:1] + swirl[2:])[0]
    menu = [{"control": False, "ui": "MainMenu", "gmode": 1}] * 3
    assert eq.judge_k3_menu(menu)[0] and eq.judge_k3_instrument(menu)[0]
    assert not eq.judge_k3_menu([{"control": False, "ui": "FieldHUD", "gmode": 1}])[0]
    assert eq.k3_busy({"control": False, "ui": "FieldHUD", "gmode": 1}) and not eq.k3_busy({"control": False, "ui": "MainMenu", "gmode": 1})


def test_the_probe_cal_and_release_judges(eq):
    class St:
        def __init__(self, gm):
            self.raw = {"netsync": {"guestmenu": gm}}
    s179 = St({"host": {}, "sa": {}})
    ok, why = eq.judge_probe(s179)
    assert not ok and "has no `eq` block (s179)" in why
    assert eq._old_shape(s179) and not eq._old_shape(St({"host": {}, "sa": {}, "eq": {}}))
    assert eq.stage_s180(St({"host": {}, "sa": {}, "eq": {}})) and not eq.stage_s180(s179)
    rel = St({"lever": dict(BW.GUEST_MENU_LEVER_DEFAULTS_S180), "bench": {"marker": -1}})
    assert eq.judge_release_s180(rel)[0]
    assert not eq.judge_release_s180(St({"lever": dict(BW.GUEST_MENU_LEVER_DEFAULTS_S180, shift="on"), "bench": {"marker": -1}}))[0]
    ok, _w = eq.judge_cal_eq(set(), (), {}, (), {})
    assert ok
    ok, why = eq.judge_cal_eq({"GM2-LOOP-E1"}, ("GM2-LOOP-E1",), {"GM2-LOOP-E1": False}, ("GM2-LOOP-E1",), {})
    assert not ok and "NOT measured" in why


# ================================================================================================ GM2-REGRESS: the s168 / s179 benches on s180
def test_the_s168_and_s179_setup_and_proof_read_the_s180_stand_in_by_stage():
    rs = _runs(gm=dict(scenario="gm", legs="proof"), sa=dict(scenario="sa", legs="proof"))
    for name, r in rs.items():
        assert r["red"] == [], (name, {c: r["detail"].get(c) for c in r["red"]})
    tallies = tuple(FG.guest_menu_proof_tallies_s180())
    assert str(tallies) in rs["gm"]["detail"]["GM0-PROOF"], rs["gm"]["detail"]["GM0-PROOF"]
    assert str(tallies) in rs["sa"]["detail"]["GM1-PROOF"], rs["sa"]["detail"]["GM1-PROOF"]


def test_the_s168_by_stage_helpers_answer_s180(gm):
    assert gm.forwards_at(180, "E1") and gm.forwards_at(180, "E3") and gm.forwards_at(180, "A1")
    assert not gm.forwards_at(179, "E1") and not gm.forwards_at(180, "I1")
    assert gm.refuse_sites(180) == ("I1",) and gm.refuse_sites(179) == ("I1", "E1")
    assert gm.lever_defaults(180) == BW.GUEST_MENU_LEVER_DEFAULTS_S180 and gm.lever_defaults(179) == BW.GUEST_MENU_LEVER_DEFAULTS_S179
    assert set(gm.lever_predicted("refuse", "applyoff", 180)) >= {"GM0-REFUSE-E1", "GM0-REFUSE-A1"}
    assert "GM0-REFUSE-E1" not in gm.lever_predicted("refuse", "applyoff", 179)
    assert gm.lever_predicted("refuse", "applyoffeq") == ("GM0-REFUSE-E1",)
    assert gm.s180_lever_also(180, ("apply", "off", "eq")) == {"apply_mask": BW.GM_APPLY_MASK_SA_SET, "apply": "off"}
    assert gm.s180_lever_also(180, ("apply", "off")) == {"apply_mask": 0, "apply": "off"}
    assert gm.s180_lever_also(179, ("apply", "off")) == {} and gm.s180_lever_also(180, ("close", "old")) == {}
    assert gm.proof_wants(180)[2] == FG.guest_menu_proof_tallies_s180()
    assert "applyoffeq" in gm.LEG_LEVERS["refuse"] and "applyoffeq" in gm.LEG_LEVERS["deep"]
    line = _sent("E1", 3)
    assert gm.sent_lines_at([line], "E1") == [line] and gm.sent_lines_at([line], "E2") == []


def test_the_ability_optimize_puts_bronze_gloves_on_steiners_empty_wrist_and_nothing_else(eq):
    """[ff9mapkit netsync s180] bench re-run 20261219-224515: Steiner's Ability optimize changed no slot -- the Feather Hat and the Leather
    Wrist teach abilities on his list, but his CharacterMask bit is 0 on both (Items.csv 114 / 89: Z/V/G), and stock keeps only pieces he
    can wear (CanEquip, EquipUI.cs:893-898). The model REPRODUCES that measurement without the Bronze Gloves, PREDICTS the one-slot change
    with them, and goes red if the wearer check is dropped (the mistake that let the first pick through review)."""
    a = eq.PRESSES["ABIL"][1]
    assert eq.ability_optimize(a) == [16, 137, 102, 177, 197]                  # the wrist (EquipUI slot 2) takes the gloves, alone
    assert eq.ability_strips(a) == []
    without = [i for i in eq.K1_BAG if i != 102]
    assert eq.ability_optimize(a, bag=without) == list(eq.K1_WORN[a])         # the measured red: nothing on A to learn from the old bag
    assert 102 not in [x for s in (1, 2) for x in eq.ability_optimize(s)]      # Vivi and Garnet cannot wear it
    # the instrument can fail: without the wearer check the old bag "teaches" Steiner (the Feather Hat, eq_lv 53 < his helm's 56)
    wears = dict(eq.K1_WEARS)
    try:
        eq.K1_WEARS.update({i: {1, 2, 3} for i in eq.K1_WEARS})
        assert eq.ability_optimize(a, bag=without) != list(eq.K1_WORN[a])
    finally:
        eq.K1_WEARS.clear()
        eq.K1_WEARS.update(wears)
    # stock's AP rule: a bag piece replaces the worn learnable one only with a STRICTLY lower eq_lv (the Iron Sword, AA 142 on his list,
    # eq_lv 2, never beats the Broadsword's 1)
    assert eq.ability_optimize(a)[0] == 16 and 17 in eq.K1_BAG


def test_the_gmequip_seeder_gives_every_k1_bag_piece_the_bronze_gloves_last(eq):
    """[ff9mapkit netsync s180] the model's bag is the seeder's: every K1_BAG id but GMBAG's Desert Boots is a GMEQUIP give, and the Bronze
    Gloves come LAST (bag row 16), so rows 9-15 -- and GM2-HOLE's first hole, row 14 -- keep their places."""
    import tomllib
    sys.path.insert(0, str(REPO / "ff9mapkit"))
    from ff9mapkit import items
    doc = tomllib.loads((REPO / "studies" / "field-coop" / "s180" / "bench" / "gmequip.field.toml").read_text(encoding="utf-8"))
    gives = [items.resolve(n) for n, _c in doc["on_entry"][0]["items"]]
    assert gives[-1] == 102 and gives[:7] == [114, 89, 17, 113, 149, 229, 197]
    assert set(eq.K1_BAG) - {192} <= set(gives)
    assert set(doc["on_entry"][0]["equip"]) == {"garnet", "steiner"}            # the gloves stay in the bag until the ABIL press


def test_the_ability_optimize_member_strips_nothing_onto_the_x99_stack(eq):
    """review bench-2: EquipForAbilityLearning (EquipUI.cs:1083-1092) takes off every worn piece that teaches the member nothing once any slot
    can learn. On Vivi (M) that is her Leather Shirt -> GMEQUIP's x99 stack -> the host refuses the whole entry bag_full. The ABIL press's
    member must strip nothing onto that stack -- and K1's tables must still predict Vivi's strip (the instrument can fail)."""
    slot = eq.PRESSES["ABIL"][1]
    assert eq.PLANS["ABIL"][0][1] == slot
    assert eq.K1_X99 not in eq.ability_strips(slot), (slot, eq.ability_strips(slot))
    assert eq.ability_strips(1) == [eq.K1_X99]                              # Vivi: the shirt comes off (the finding, reproduced)
    assert eq.ability_strips(3) == []                                       # Steiner: every worn piece teaches him something


# ================================================================================================ s180 bench-run fixes (instrument)
def test_the_s_route_reads_its_own_equipment_before_the_selftest_force(eq):
    """[ff9mapkit netsync s180] a forced selftest role (FollowHost=1 copied from the ini, NetSyncClient.cs:15583) suppresses every field
    entry's autosave (:4386 -> EventEngine.cs:677), so cb.fingerprint's warp read must run before `netsync selftest 1`."""
    import inspect
    src = inspect.getsource(eq._round_s)
    assert 0 <= src.index("read_own_equip(g, ctx)") < src.index('cb.try_ns(g, "selftest", 1)')


def test_own_equip_serves_the_s0_read_and_never_rewarps(eq, monkeypatch):
    def boom(g, ctx):
        raise AssertionError("own_equip re-read through the autosave warp after the force")
    monkeypatch.setattr(eq, "read_own_equip", boom)
    got, why = eq.own_equip(None, {"own_equip": ({1: [1, 2, 3, 4, 5]}, "")})
    assert got == {1: [1, 2, 3, 4, 5]} and why == ""
    assert eq.own_equip(None, {"own_equip": ({}, "own_equip: no autosave")}) == ({}, "own_equip: no autosave")
    monkeypatch.setattr(eq, "read_own_equip", lambda g, ctx: ({0: [1] * 5}, ""))
    assert eq.own_equip(None, {}) == ({0: [1] * 5}, "")                        # the H route: no S0 read, the warp path
    made, why = eq.case_entry("STALE", [0, 1, 2, 3], {}, {}, ewhy="own_equip: the warp wrote no fresh autosave")
    assert made is None and "the warp wrote no fresh autosave" in why


class _G:
    class state:
        ui_state = "MainMenu"

    def press(self, *a, **k):
        pass

    def wait_frames(self, n):
        pass


def _drive_stubs(eq, monkeypatch, *, labels_ok=lambda lb, d: True, expect=None):
    picks = []
    monkeypatch.setattr(eq.GM, "_back_to_root", lambda g: True)
    monkeypatch.setattr(eq.GM, "goto_screen", lambda g, screen, char=None: ("state", ""))
    monkeypatch.setattr(eq.GM, "_where", lambda g: ("Equip.Inventory", "Desert Boots", "Item 0"))
    monkeypatch.setattr(eq.GM, "_skew", lambda g: None)
    monkeypatch.setattr(eq.GM, "_expect_step", lambda g, screen, site, step, trail, whys: expect)

    def pick(g, lb, directions=("down",), why=None, **k):
        for d in directions:
            picks.append((lb, d))
            if labels_ok(lb, d):
                return True
        return False
    monkeypatch.setattr(eq.GM, "_pick", pick)
    monkeypatch.setattr(eq.cb, "poll", lambda g, pred, t, what: None)
    monkeypatch.setattr(eq, "snap", lambda st: {"gm": {}})
    return picks


def test_drive_plan_counts_an_aim_ending_on_its_list_as_walked(eq, monkeypatch):
    """[ff9mapkit netsync s180] GM2-CUT's aim (E1 minus its last Confirm) ENDS on an 'expect' step: none_ok must read it reached."""
    _drive_stubs(eq, monkeypatch)
    steps = eq.PLANS["E1"][0][2][:-1]
    assert steps[-1][0] == "expect"
    assert eq.drive_plan(_G(), {}, [("Equip", 1, steps)], none_ok=True)["reached"]
    assert not eq.drive_plan(_G(), {}, [("Equip", 1, steps)])["reached"]                  # without none_ok: no census is still red
    _drive_stubs(eq, monkeypatch, expect="Equip: Equip.Inventory opened on 'x'")
    assert not eq.drive_plan(_G(), {}, [("Equip", 1, steps)], none_ok=True)["reached"]    # a missed aim is never reached


def test_the_ability_bar_seeks_ability_first_and_walks_back(eq, monkeypatch):
    """[ff9mapkit netsync s180] under `shift on` the bar reads Equip / Ability / Off (EquipUI.cs:51): 'Ability' is sought first, and a
    later label may walk left/up from where an earlier one stopped."""
    assert eq.PLANS["ABIL"][0][2][0] == ("bar", ("Ability", "Optimize"))
    picks = _drive_stubs(eq, monkeypatch, labels_ok=lambda lb, d: lb == "Optimize" and d == "left")
    eq.drive_plan(_G(), {}, [("Equip", 3, (("bar", ("Ability", "Optimize")),))], none_ok=True)
    assert ("Ability", "left") in picks and ("Optimize", "left") in picks


def test_invh_tracks_the_hosts_live_slots_after_a_lever_applies(eq, monkeypatch):
    """[ff9mapkit netsync s180] check:wearable lets SLOTTYPE-H APPLY on the live host: BAGFULL-H on the same member must craft its `before`
    from the slots the host now wears, else the CAS (gate 7, ahead of the room gate) answers it stale."""
    seen = {}

    def args(name, chars, equip):
        seen[name] = [int(x) for x in equip[1]]
        cur = list(equip[1])
        after = list(cur)
        after[2] = 114 if name == "SLOTTYPE" else after[2]
        return [], ((1, 0, cur, after), None)
    monkeypatch.setattr(eq, "h_intent_args", args)
    monkeypatch.setattr(eq, "CASES", {"SLOTTYPE": eq.CASES["SLOTTYPE"], "BAGFULL": eq.CASES["BAGFULL"]})

    class P:
        def wait_for(self, *a):
            return None
    verdicts = iter([[(1, "applied")], [(2, "bag_full")]])
    monkeypatch.setattr(eq, "peer_verdict", lambda msgs: msgs[0] if msgs else None)
    monkeypatch.setattr(eq, "start_peer", lambda g, ctx, tag, a: (True, ""))
    monkeypatch.setattr(eq, "_peer_msgs", lambda ctx: next(verdicts))
    monkeypatch.setattr(eq, "_settle", lambda g, s=0.5: {"gm": {}})
    monkeypatch.setattr(eq, "snap", lambda st: {"gm": {}})

    class L:
        def check(self, *a):
            pass
    ctx = {"peer": P(), "s180": True, "pulled": "check:wearable", "measured": {}}
    eq._leg_invh(_G(), L(), ctx, [0, 1, 2, 3], {1: [70, 112, 255, 149, 255]})
    assert seen["SLOTTYPE"] == [70, 112, 255, 149, 255] and seen["BAGFULL"] == [70, 112, 114, 149, 255]


# ================================================================================================ GM2-WAIT's in-place hops (s180 bench re-run)
class _Menu:
    """[ff9mapkit netsync s180] A frame-stepped stand-in for the two stock screens GM2-WAIT hops across (the stand-in fakegame draws no
    screens): EquipUI's bar / slot list and its shoulder keys (EquipUI.cs:458-509: on Equip.SubMenu or Equip.Equipment, the group, the Off
    menu and the slot kept, input dropped while the avatar tween's Loading holds), Special between Equip.SubMenu and Ability.SubMenu
    (EquipUI.cs:436-455, AbilityUI.cs:625-637: a hide, then the other screen on the same member), the support list (a Special ON it is A2:
    recorded, the plan must never make it). A Confirm that is a press records (site, bench slot, EquipUI slot) and counts a capture."""
    BARS = {"Equip": ("Equip", "Optimize", "Off"), "Ability": ("Use", "Equip")}
    GEAR = {0: ["Javelin", "Rubber Helm", "Bronze Gloves", "Linen Cuirass", ":"], 1: ["Mage Staff", "Leather Hat", ":", "Leather Shirt", ":"],
            2: ["Rod", ":", ":", "Silk Shirt", "Moonstone"], 3: ["Broadsword", ":", ":", "Bronze Armor", "Battle Boots"]}
    LIT = ("Beast Killer", "MP Attack", "HP+20%")

    def __init__(self, tween=12, hide=8):
        self.frame, self.ui, self.group, self.member = 0, "Equip", "Equip.Equipment", 3      # after C's hat Off: on C's head, Off menu
        self.bar, self.menu, self.part, self.busy_until = 2, "Off", 1, 0
        self.tween, self.hide, self.switch, self.presses = tween, hide, None, []

    def _step(self, n=1):
        for _ in range(int(n)):
            self.frame += 1
            if self.switch and self.frame >= self.switch[0]:
                _at, self.ui, self.group = self.switch
                self.bar, self.switch = 0, None

    def wait_frames(self, n):
        self._step(n)

    @property
    def state(self):
        from types import SimpleNamespace
        if self.group in ("Equip.SubMenu", "Ability.SubMenu"):
            label = self.BARS[self.ui][self.bar]
        elif self.group == "Equip.Equipment":
            label = self.GEAR[self.member][self.part]
        elif self.group == "Ability.SupportAbility":
            label = self.LIT[0]
        else:
            label = None
        raw = {"netsync": {"guestmenu": {"captures": len(self.presses)}}, "menu": {"button": f"{self.group}:{self.bar}:{self.part}"}}
        return SimpleNamespace(frame=self.frame, ui_state=self.ui, menu_group=self.group, menu_label=label, menu_selected=None, raw=raw)

    def wait_for(self, pred, timeout=1.0, what=""):
        from harness.channel import HarnessError
        for _ in range(int(timeout * 60) + 1):
            st = self.state
            if pred(st):
                return st
            self._step()
        raise HarnessError(f"timed out: {what}")

    def menu_pick(self, label, direction="down", max_steps=14, confirm=True):
        from harness.channel import HarnessError
        bar = self.BARS.get(self.ui) if self.group.endswith(".SubMenu") else None
        if not bar or label not in bar:
            raise HarnessError(f"no {label!r} (group {self.group!r})")
        self._step(10 * abs(bar.index(label) - self.bar))
        self.bar = bar.index(label)
        if confirm:
            self.press("confirm")
            self._step(25)

    def press(self, key):
        self._step()
        if self.frame < self.busy_until or self.switch:
            return                                                          # UIScene's Loading: the key is dropped
        g = self.group
        if key in ("l1", "r1") and g in ("Equip.SubMenu", "Equip.Equipment"):
            self.member = (self.member + (-1 if key == "l1" else 1)) % 4
            self.busy_until = self.frame + self.tween
        elif key in ("down", "up") and g == "Equip.Equipment":
            self.part = max(0, min(4, self.part + (1 if key == "down" else -1)))
        elif key == "cancel":
            self.group = {"Equip.Equipment": "Equip.SubMenu", "Ability.SupportAbility": "Ability.SubMenu"}.get(g, "")
            if not self.group:
                self.ui = "MainMenu"
        elif key == "special" and g == "Equip.SubMenu":
            self.group, self.switch = "", (self.frame + self.hide, "Ability", "Ability.SubMenu")
        elif key == "special" and g == "Ability.SubMenu":
            self.group, self.switch = "", (self.frame + self.hide, "Equip", "Equip.SubMenu")
        elif key == "special" and g == "Ability.SupportAbility":
            self.presses.append(("A2", self.member, None))
        elif key == "confirm" and g == "Equip.SubMenu":
            lb = self.BARS["Equip"][self.bar]
            if lb == "Optimize":
                self.presses.append(("E3", self.member, None))
            else:
                self.group, self.menu, self.busy_until = "Equip.Equipment", lb, self.frame + 6
        elif key == "confirm" and g == "Equip.Equipment" and self.menu == "Off":
            self.presses.append(("E2", self.member, self.part))
        elif key == "confirm" and g == "Ability.SubMenu" and self.BARS["Ability"][self.bar] == "Equip":
            self.group, self.busy_until = "Ability.SupportAbility", self.frame + 6
        elif key == "confirm" and g == "Ability.SupportAbility":
            self.presses.append(("A1", self.member, None))


#: GM2-WAIT's budget per window: HoldMs less judge_wait's 0.3 s margin, at the measured 59 fps (the stand-in's frames are a floor on the
#: in-game cost, never the cost itself: a press, a poll and a publish each add real time)
_WAIT_FRAMES = int((BW.GM_HOLD_MS / 1000.0 - 0.3) * 59)


def test_the_wait_leg_hops_in_place_onto_the_right_member_slot_and_screen(eq):
    """[ff9mapkit netsync s180] the three windows' presses walked through drive_plan on the menu stand-in: D's body Off on Garnet (L1),
    C's body Off on Steiner (R1), C's A1 on the support list (Cancel, Special, the bar's Equip), C's A1 again in place, C's Optimize
    (Cancel, Special back) -- never a root, never an A2, each from its window's start inside the hold's frames."""
    g = _Menu()
    marks = []

    def go(fn):
        f0 = g.frame
        rec = fn()
        marks.append(g.frame - f0)
        assert rec["reached"], rec["why"]
        return rec
    go(lambda: eq.eq_press(g, {}, "WAIT_D"))
    assert g.presses[-1] == ("E2", eq.MOON_SLOT, 3) and g.ui == "Equip"           # Garnet's body (Silk Shirt)
    go(lambda: eq.eq_press(g, {}, "WAIT_CB"))
    assert g.presses[-1] == ("E2", eq.C_SLOT, 3)                                   # back on Steiner, his body (Bronze Armor)
    go(lambda: eq.sa_press_here(g, {}, eq.C_SLOT))
    assert g.presses[-1] == ("A1", eq.C_SLOT, None) and g.ui == "Ability"
    go(lambda: eq.sa_press_here(g, {}, eq.C_SLOT))
    assert g.presses[-1] == ("A1", eq.C_SLOT, None)
    go(lambda: eq.eq_press(g, {}, "WAIT_C2"))
    assert g.presses[-1] == ("E3", eq.C_SLOT, None) and g.ui == "Equip"
    assert not [p for p in g.presses if p[0] == "A2"] and len(g.presses) == 5
    assert max(marks) < _WAIT_FRAMES, (marks, _WAIT_FRAMES)


def test_a_swallowed_shoulder_key_or_a_wrong_screen_is_not_reached_and_presses_nothing(eq):
    """[ff9mapkit netsync s180] a tween longer than BUMP_FRAMES drops the downs (UIScene's Loading): the label check stops the try before
    the Confirm -- NOT REACHED, never an Off on the wrong member's slot. An in-place try on another screen is refused, nothing pressed."""
    g = _Menu(tween=eq.BUMP_FRAMES + 40)
    rec = eq.eq_press(g, {}, "WAIT_D")
    assert not rec["reached"] and "the label read" in rec["why"] and "Silk Shirt" in rec["why"] and g.presses == []
    g = _Menu()
    g.ui, g.group = "Ability", "Ability.SupportAbility"
    rec = eq.eq_press(g, {}, "WAIT_D")
    assert not rec["reached"] and rec["why"].startswith("not in place on Equip") and g.presses == []


def test_drive_plan_in_place_never_walks_the_root(eq, monkeypatch):
    """[ff9mapkit netsync s180] an "@<ui>" try starts where the menu is: no _back_to_root, no goto_screen; refused when ui_state differs."""
    def boom(*a, **k):
        raise AssertionError("an in-place try walked the root")
    monkeypatch.setattr(eq.GM, "_back_to_root", boom)
    monkeypatch.setattr(eq.GM, "goto_screen", boom)
    g = _Menu()
    g.member, g.part = eq.MOON_SLOT, 3                                              # WAIT_CB's start: on D's body, after W1
    assert eq.drive_plan(g, {}, eq.PLANS["WAIT_CB"], fast=True)["reached"] and g.presses == [("E2", eq.C_SLOT, 3)]
    g = _Menu()
    g.ui = "MainMenu"
    rec = eq.drive_plan(g, {}, eq.PLANS["WAIT_CB"], fast=True)
    assert not rec["reached"] and "not in place on Equip" in rec["why"] and g.presses == []
    for name in ("WAIT_D", "WAIT_CB", "WAIT_C2"):
        assert all(t[0].startswith("@") for t in eq.PLANS[name]) and name in eq.FAST_PRESSES, name
