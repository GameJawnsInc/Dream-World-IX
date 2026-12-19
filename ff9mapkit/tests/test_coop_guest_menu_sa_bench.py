"""[ff9mapkit netsync s179] THE GUEST'S MAIN MENU, RUNG 1 (support abilities) -- THE SOLO (S) AND HOST-CRAFTED (H) BENCH's REPO HALF
(studies/test-harness/scenarios/coop_guest_menu_sa.py, COOP_SA_LEG; studies/field-coop/S168-DESIGN.md the GM1 rows, "Grounding on the new
base (s179)" (d)) and the s168 bench's BY-STAGE re-keys (coop_guest_menu.py: judge_probe / judge_rest / CR-1).

  * THE TABLES: legs, rows, levers, predictions, measures and fault rows agree with each other, the docstring and the design's GM1 table.
  * NEW: every S leg through the REAL Session on the s179 stand-in (fakegame's opt-in `guestmenu_sa` rung). The stand-in draws no screens,
    so the support list's A1 / A2 press goes through its gm_sa_press seam (a `netsync __sapress <site>` the child's stand-in answers inside
    its own frame loop): green on every row.
  * OLD: on the s168 stand-in (the live s178's rung: `guestmenu` with no `host` block) each leg is exactly the setup's and its rows red,
    OLD's shape MEASURED, and no s179 op (`apply`, `check`, `intent`) ever sent.
  * LEVER: each (leg, lever) exactly LEVER_PREDICTED red, each predicted row's shape MEASURED.
  * THE FAULTS: each of fakegame.GUEST_MENU_SA_FAULTS turns exactly its FAULT_REDS rows red on its legs.
  * THE PURE JUDGES go red on each wrong shape -- the H judges too (no H leg runs offline: it needs a HOST role and a listener).
  * THE s168 RE-KEYS: coop_guest_menu's S168-P0 / P1 / GM0-PROOF read the s179 stand-in green, and CR-1's GM0-REFUSE-A1 / -A2 judge the
    forward there (the refusal shape under `applyoff`).

Every scenario-touching run is in a CHILD process: the scenarios put their own dir on sys.path and read their COOP_* knobs at import. These
tests need no template cache (the stand-in only).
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
_CLEAR = ("FF9_S166_CLONE", "FF9_S167_CLONE", "FF9_S168_CLONE", "FF9_S179_CLONE")

#: the stand-in's case ids (its modelled PLAYER: forced {31}, hidden {30}, 32 off the preset's list, the in-party member's max.capa 3, gem
#: 1 + id % 4) -- the operator's knobs in game
STANDIN_CASES = {"COOP_SA_CASE_LEARNED": "+32:-", "COOP_SA_CASE_STONES": "+3:-", "COOP_SA_CASE_FORCED": "+31:-",
                 "COOP_SA_CASE_HIDDEN": "+30:-", "COOP_SA_CASE_SHAPE": "+20,24:-", "COOP_SA_TRIP": "+3:-"}

# ------------------------------------------------------------------------------------------------ the child
_CHILD = r'''
import importlib.util, json, os, pathlib, sys, tempfile
scen, tools, kit = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, tools)
sys.path.insert(0, kit)
sys.path.insert(0, scen)
doc = json.loads(sys.stdin.read() or "{}")
from harness import Session
from harness import fakegame as FG
from harness import battlewire as BW
SENT = []

_orig_player = BW.sa_player
def _player(*a, **k):                     # the stand-in's modelled PLAYER, per the case table: forced 31, hidden 30, 32 unlearned
    p = _orig_player(*a, **k)
    p["forced"] = set(p["forced"]) | {31}
    p["hidden"] = set(p["hidden"]) | {30}
    p["on_list"] = set(range(64)) - {32}
    return p
BW.sa_player = _player

def root(ini):
    t = pathlib.Path(tempfile.mkdtemp(prefix="gmsab_"))
    (t / "x64").mkdir()
    (t / "x64" / "FF9.exe").write_bytes(b"MZ")
    (t / "Memoria.log").write_text("fake log\n", encoding="utf-8")
    (t / "FF9CustomMap").mkdir()
    (t / "FF9CustomMap" / "DictionaryPatch.txt").write_text("FieldScene 30801 31 JOURNAL JOURNAL 30801\nFieldScene 30602 31 LOCKT2 LOCKT2 "
                                                            "30602\n", encoding="utf-8")
    (t / "Memoria.ini").write_text(ini, encoding="utf-8")
    return t

def fake_for(t, run):
    # THE CLOCK: the virtual clock runs at the wall's (render_fps == fps), so the bench's wall-timed windows (HoldMs, HostLineMs,
    # AnsLiveMs) are the stand-in's own ms -- at the default 60 virtual fps a 600-fps loop runs the hold ten times too fast
    f = FG.FakeGame(t, fps=120, render_fps=120.0, walkmesh=(-2000.0, -3000.0, 2000.0, 2000.0))
    f.world_walk_pieces = tuple(FG.FAKE_WORLD_WALK_S167_PIECES)
    stage = run.get("stage", 179)
    if stage >= 179:
        FG.guest_menu_sa_stand_in(f, faults=tuple(run.get("faults", ())), s168_faults=tuple(run.get("s168_faults", ())))
    elif stage >= 168:
        FG.guest_menu_stand_in(f, faults=tuple(run.get("s168_faults", ())))
    f.swap_qpc = None
    for m in f.save_party:
        if m is not None and int(m["char"]) == 1:
            m["max_capa"] = 3                      # the in-party member a crafted case names (my slot 1)
    if run.get("view_only"):
        f.gm_sa_view_only_chars = set(run["view_only"])
    real_ns = f._netsync
    def ns(args, _real=real_ns):
        if args and str(args[0]).lower() == "__sapress":
            return sapress(f, str(args[1]))
        if args and str(args[0]).lower() == "guestmenu":
            SENT.append(" ".join(str(a) for a in args))
        _real(args)
    f._netsync = ns
    return f

def sapress(f, site):
    """THE STAND-IN'S PRESS SEAM: the seated Ability screen's support confirm at A1 / A2 on the frame's slot-0 member, toggling SA 5."""
    g = f._gm
    if g["rec"] is None or g["frame"] is None:
        raise RuntimeError("netsync __sapress: not seated")
    char = int(next(m for m in g["frame"]["party"] if m is not None)["char"])
    m = f._gm_sa_member(char)
    on = m is not None and 5 in (m.get("sa") or [])
    code = BW.GM_CENSUS_A1 if site == "A1" else BW.GM_CENSUS_A2
    f.gm_sa_press(char, add=() if on else (5,), remove=(5,) if on else (), site=code)

def rows_of(checks):
    rows = [(r["what"].split(":")[0], bool(r["ok"]), r["detail"][:1600]) for r in checks]
    return {"red": sorted(c for c, ok, _d in rows if not ok), "all": [c for c, _ok, _d in rows],
            "detail": {c: d for c, _ok, d in rows}}

def fake_drive(GM, cb):
    orig = GM.drive_site
    def drive(g, ctx, site):
        if site not in ("A1", "A2"):
            return orig(g, ctx, site)
        before = GM.snap(g.state)
        ok, why = cb.try_ns(g, "__sapress", site)
        g.wait_frames(4)
        after = GM.snap(g.state)
        fwd = GM._d(before, after, "sa", "sent") == 1 and GM._d(before, after, "refused", "count") == 0
        hit = fwd or GM._d(before, after, "refused", "count") == 1 or GM._d(before, after, "passes") == 1
        return {"reached": ok and hit, "forwarded": fwd, "why": why or ("" if hit else "no census counted"), "before": before,
                "after": after, "back": True, "reached_pass": GM._d(before, after, "passes") == 1, "trail": [], "screen": "Ability"}
    return drive

def solo(run):
    for k in [k for k in os.environ if k.startswith("COOP_")] + ["FF9_S166_CLONE", "FF9_S167_CLONE", "FF9_S168_CLONE", "FF9_S179_CLONE"]:
        os.environ.pop(k, None)
    os.environ.update(run.get("env", {}))
    which = run.get("scenario", "sa")
    if which == "sa":
        os.environ["COOP_SA_LEG"] = run.get("legs", "loop")
        if run.get("lever"):
            os.environ["COOP_SA_LEVER"] = run["lever"]
    else:
        os.environ["COOP_GM_LEG"] = run.get("legs", "refuse")
        if run.get("lever"):
            os.environ["COOP_GM_LEVER"] = run["lever"]
    for name in ("coop_guest_menu_sa", "coop_guest_menu"):
        sys.modules.pop(name, None)
    import coop_guest_menu as GM
    import coop_guest_menu_sa as SA
    cb = GM.cb
    for k, v in dict(OPEN_S=4.0, CLOSE_S=5.0, SEL_S=0.6, STEP_S=0.6, HOLD_S=0.3, SAVE_S=0.5, TALK_S=1.0, EXIT_S=4.0, CFG_S=3.0).items():
        setattr(GM, k, v)
    GM.drive_site = fake_drive(GM, cb)
    SA.sa_press = GM.drive_site                  # the S legs' own press (sa_press) through the same seam
    t = root(run.get("ini", "[Netsync]\nEnabled = 0\nFollowHost = 1\n"))
    f = fake_for(t, run)
    cb.CALIBRATE = bool(run.get("cal"))
    g = Session(game_path=t, run_dir=t / "run", save_dir=t / "player-saves", pid_probe=lambda: [],
                launcher=lambda exe, f=f: f.start(), boot_timeout=15.0, verbose=False)
    g._booted_once = True
    with g:
        (SA if which == "sa" else GM).run(g)
        out = rows_of(list(g.checks))
    out["sent"] = list(SENT)
    return out

results = {}
for name, run in doc.get("runs", {}).items():
    SENT.clear()
    results[name] = solo(run)
print("@@" + json.dumps(results))
'''


def _child(payload, *, timeout: float = 1500.0) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("COOP_") and k not in _CLEAR}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    out = subprocess.run([sys.executable, "-X", "utf8", "-c", _CHILD, str(SCENARIOS), str(REPO / "tools"), str(REPO / "ff9mapkit")],
                         env=env, input=json.dumps(payload), capture_output=True, text=True, timeout=timeout)
    assert out.returncode == 0, out.stderr[-4000:]
    line = [ln for ln in out.stdout.splitlines() if ln.startswith("@@")][-1]
    return json.loads(line[2:])


def _runs(**runs) -> dict:
    for r in runs.values():
        r.setdefault("env", dict(STANDIN_CASES))
    return _child({"runs": runs})


def _load(name: str):
    import importlib.util
    sys.path.insert(0, str(SCENARIOS))
    old = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("COOP_")}
    try:
        for n in ("coop_guest_menu", "coop_guest_menu_sa"):
            sys.modules.pop(n, None)
        spec = importlib.util.spec_from_file_location(name, str(SCENARIOS / f"{name}.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        os.environ.update(old)
    return m


@pytest.fixture(scope="module")
def sa():
    return _load("coop_guest_menu_sa")


@pytest.fixture(scope="module")
def gm():
    return _load("coop_guest_menu")


def _cal(red) -> list:
    red = sorted(set(red))
    return sorted(set(red) | ({"S179-CAL"} if red else set()))


# ================================================================================================ the tables
def test_the_tables_are_the_docstring_the_design_and_each_others(sa):
    legs = list(sa.LEGS)
    assert legs == ["proof", "loop", "inv", "trip", "hold", "linkdown", "viewonly", "apply", "invh"]
    rows = [r for leg in legs for r in sa.LEG_ROWS[leg]]
    assert len(rows) == len(set(rows)) and set(rows) == set(sa.ROWS)
    doc = " ".join((sa.__doc__ or "").split())
    for leg in legs:
        assert f" {leg} " in doc, leg
    for name in ("THE NEW-GAME LAW", "THE BENCH HOST IS A COPY", "ONE CASE PER FRAME", "THE CAL RULE", "WHAT NO LEG HERE REACHES",
                 "IN-GAME UNKNOWNS", "GM1-RESTART", "GM1-CHAIN"):
        assert name in doc, name
    # the task's S and H rows: every one is a row here
    for r in ("GM1-PROOF", "GM1-CODEC", "GM1-LANE", "GM1-LOOP", "GM1-TRIP", "GM1-WIPE", "GM1-ONCE", "GM1-PATHS", "GM1-VIEWONLY", "GM1-HOLD",
              "GM1-LINKDOWN", "GM1-APPLY-H"):
        assert r in rows, r
    assert sum(r.startswith("GM1-INV-") and not r.endswith("-H") for r in rows) == len(sa.CASES)
    assert sum(r.startswith("GM1-INV-") and r.endswith("-H") for r in rows) == len(sa.CASES)
    # every design GM1 row marked S or H is a row, or named in the docstring
    design = DESIGN.read_text(encoding="utf-8")
    for ln in design.splitlines():
        if ln.startswith("| GM1-"):
            cells = [c.strip() for c in ln.split("|")]
            route = set(re.findall(r"\b[SH]\b", cells[2]))
            name = cells[1]
            if route:
                stem = name[:-2] if name.endswith("-x") else name
                assert any(r == name or r.startswith(stem) for r in rows) or name in doc, name
    # the levers: ops, read-backs, predictions inside their leg, a measure
    for leg, levers in sa.LEG_LEVERS.items():
        for lv in levers:
            assert lv in sa.LEVER_OPS, (leg, lv)
            assert lv.split(":")[0] in sa.MEASURE, (leg, lv)
            pred = sa.LEVER_PREDICTED.get((leg, lv))
            assert pred and set(pred) <= set(sa.LEG_ROWS[leg]), (leg, lv)
            if sa.LEVER_OPS[lv] is not None:
                assert sa.LEVER_OPS[lv][0] in BW.GUESTMENU_ANY_ROLE_OPS_S179, lv      # ANY role: the S bench and the H host alike
                field, word = sa.LEVER_READ[lv]
                assert word in BW.GUEST_MENU_LEVER_WORDS_S179[field], lv
    # every leg row can go red offline: OLD (every one), a lever, a fault, or its pure judge (below)
    assert set(sa.old_predicted(tuple(sa.LEGS_S))) == set(sa.OLD_SETUP_RED_S) | set(sa.leg_rows(sa.LEGS_S))
    # the faults: exactly the stand-in's, their rows inside their legs
    assert set(sa.FAULT_REDS) == set(FG.GUEST_MENU_SA_FAULTS)
    for fault, by in sa.FAULT_REDS.items():
        for leg, rr in by.items():
            assert leg in sa.LEGS_S + sa.LEGS_STANDIN and set(rr) <= set(sa.LEG_ROWS[leg]) | {"S179-R"}, (fault, leg)
    # [s179 triage] GM1-VIEWONLY is not an S leg (it can only read "not reached" there): a stand-in leg, run by name, its judge kept
    assert "viewonly" not in sa.LEGS_S and sa.LEGS_STANDIN == ("viewonly",) and sa._legs("viewonly") == ("viewonly",)
    # the cases: each check word skips its own code's gate (BW's table)
    for name, (code, word, kind) in sa.CASES.items():
        assert kind in ("unknown", "party", "knob")
        if word is not None:
            assert BW.sa_check_gate_index(word) > 0
    assert sa.lever_of("loop", None) == "applyoff" and sa.lever_of("proof", None) is None and sa.lever_of("inv", "check:shape")
    assert sa._legs("loop,apply") == ("loop", "apply") and sa._legs("nope") is None and sa.is_h(("apply", "invh"))


def test_the_proof_rows_are_the_s179_sources():
    """PROOF_ROWS (the fallback) names rows the s179 source's proof really has -- else SKIP (no s179 source on this branch)."""
    sa = _load("coop_guest_menu_sa")
    text = FG.s179_engine_source("NetSyncGuestMenu.cs")
    if text is None:
        pytest.skip(f"no s179 engine source -- set {FG.S179_CLONE_ENV}=<the clone's Assembly-CSharp>")
    have = sa.proof_source_rows()
    for row, names in sa.PROOF_ROWS.items():
        for n in names:
            assert f'"{n}"' in text and n in have, (row, n)


# ================================================================================================ NEW on the s179 stand-in
def test_every_s_leg_is_green_on_the_s179_stand_in(sa):
    rs = _runs(proof=dict(legs="proof"), loop=dict(legs="loop"), inv=dict(legs="inv"), trip=dict(legs="trip"), hold=dict(legs="hold"),
               linkdown=dict(legs="linkdown"), viewonly=dict(legs="viewonly", view_only=[2]))
    for leg, r in rs.items():
        assert r["red"] == [], (leg, {c: r["detail"].get(c, "")[:500] for c in r["red"]})
        assert set(sa.LEG_ROWS[leg]) <= set(r["all"]), leg
        assert all(s.split()[1] in BW.GUESTMENU_OPS_S179 for s in r["sent"]), (leg, r["sent"])
    d = rs["loop"]["detail"]
    assert "'evaluated': 1, 'writes': 1" in d["GM1-LOOP"] and "impactful +0 across the intent" in d["GM1-LOOP"]
    assert "'evaluated': 0, 'writes': 0" in d["GM1-ONCE"]
    assert "at A1 1, at A2 1" in d["GM1-PATHS"]
    assert "guestmenu intent duplicate" in rs["loop"]["sent"]
    di = rs["inv"]["detail"]
    for name, (code, _w, _k) in sa.CASES.items():
        assert f"host.last_why '{BW.sa_result_name(code)}'" in di[f"GM1-INV-{name}"], name
    assert "TRIPPED lines 1" in rs["trip"]["detail"]["GM1-TRIP"] and "'last': 'already'" in rs["trip"]["detail"]["GM1-TRIP"]
    assert "hold_drops +1, buzzes +1" in rs["hold"]["detail"]["GM1-HOLD"]
    assert "after all." in rs["hold"]["detail"]["GM1-LATE"]
    assert "view_only [2]" in rs["viewonly"]["detail"]["GM1-VIEWONLY"]
    assert "guestmenu intent drop" in rs["hold"]["sent"]


def test_viewonly_reads_not_reached_when_no_member_is_view_only(sa):
    """In game the bench frame copies this install's own sets: an empty view_only reads "not reached", named -- never a pass."""
    r = _runs(r=dict(legs="viewonly"))["r"]
    assert r["red"] == ["GM1-VIEWONLY", "S179-CAL"] and "no seated member is view only" in r["detail"]["GM1-VIEWONLY"]


def test_an_unset_case_knob_reads_not_reached_named(sa):
    """An unset knob's row still reads "not reached" (never a pass) -- but NOT RUN (CONFIGURATION): out of the CAL, named in it."""
    r = _runs(r=dict(legs="inv,trip", env={}))["r"]
    knob = [f"GM1-INV-{n}" for n, (_c, _w, k) in sa.CASES.items() if k == "knob"]
    assert set(r["red"]) == set(knob) | {"GM1-TRIP"}, r["red"]
    for row in knob:
        assert "no case ids" in r["detail"][row], row
    assert "no trip ids" in r["detail"]["GM1-TRIP"]
    for row in ("GM1-INV-UNKNOWN", "GM1-INV-PARTY", "GM1-GAP"):
        assert row not in r["red"], row
    cal = r["detail"]["S179-CAL"]
    assert "unpredicted reds: none" in cal and "not run (configuration): " in cal, cal
    for row in knob + ["GM1-TRIP"]:
        assert row in cal.split("not run (configuration): ")[1], (row, cal)


def test_a_malformed_knob_is_not_configuration(sa):
    """A knob SET but malformed is the operator's error, not an unset knob: its row stays in the verdict (an unpredicted red)."""
    env = dict(STANDIN_CASES, COOP_SA_CASE_STONES="garbage", COOP_SA_TRIP="nope")
    r = _runs(r=dict(legs="inv,trip", env=env))["r"]
    assert set(r["red"]) == {"GM1-INV-STONES", "GM1-TRIP", "S179-CAL"}, r["red"]
    cal = r["detail"]["S179-CAL"]
    assert "'GM1-INV-STONES'" in cal and "'GM1-TRIP'" in cal and "not run (configuration): none" in cal, cal


def test_config_skip_and_its_cal_judge_are_pure(sa):
    full = dict(STANDIN_CASES, COOP_SA_H_ADD="+46:-")
    for legs in (("inv",), ("invh",), ("trip",), ("apply",), ("loop",), ("hold",)):
        assert sa.config_skip(legs, env=full) == {}, legs
    knob = [n for n, (_c, _w, k) in sa.CASES.items() if k == "knob"]
    assert sa.config_skip(("inv",), env={}) == {f"GM1-INV-{n}": f"COOP_SA_CASE_{n}" for n in knob}
    assert sa.config_skip(("invh",), env={"COOP_SA_CASE_LEARNED": "+24:-", "COOP_SA_CASE_SHAPE": " "}) == {
        f"GM1-INV-{n}-H": f"COOP_SA_CASE_{n}" for n in knob if n != "LEARNED"}             # blank reads unset; a set knob stays
    assert sa.config_skip(("trip",), env={}) == {"GM1-TRIP": "COOP_SA_TRIP"}
    assert sa.config_skip(("apply",), env={}) == {"GM1-APPLY-H": "COOP_SA_H_ADD"}
    assert sa.config_skip(("trip",), env={"COOP_SA_TRIP": "bad"}) == {}                 # malformed is not unset
    assert sa.config_skip(("loop", "hold", "linkdown", "proof", "viewonly"), env={}) == {}
    J = sa.judge_cal_sa
    skip = {"GM1-INV-STONES": "COOP_SA_CASE_STONES"}
    ok, why = J({"GM1-INV-UNKNOWN", "GM1-INV-STONES"}, ("GM1-INV-UNKNOWN",), {"GM1-INV-UNKNOWN": True}, ("GM1-INV-UNKNOWN",), skip,
                "check:known")
    assert ok and "GM1-INV-STONES (COOP_SA_CASE_STONES unset)" in why, why
    ok, why = J({"GM1-INV-STONES"}, ("GM1-INV-STONES",), {}, ("GM1-INV-STONES",), skip, "check:capacity")
    assert not ok and "nothing calibrated" in why and "GM1-INV-STONES" in why, why
    ok, why = J({"GM1-INV-STONES", "GM1-INV-FORCED"}, (), {}, (), skip, None)            # a row given a knob stays judged
    assert not ok and "'GM1-INV-FORCED'" in why, why
    ok, why = J({"GM1-INV-UNKNOWN"}, ("GM1-INV-UNKNOWN",), {}, ("GM1-INV-UNKNOWN",), {}, "check:known")   # unmeasured stays red
    assert not ok and "NOT measured: ['GM1-INV-UNKNOWN']" in why, why


@pytest.mark.parametrize("leg,lever,env,want,green", [
    # the bench's own knob set (LEARNED + SHAPE given; STONES / FORCED / HIDDEN / TRIP unset)
    ("inv", "check:known", {"COOP_SA_CASE_LEARNED": "+32:-", "COOP_SA_CASE_SHAPE": "+20,24:-"}, ("GM1-INV-UNKNOWN",), True),
    ("inv", "check:learned", {"COOP_SA_CASE_LEARNED": "+32:-", "COOP_SA_CASE_SHAPE": "+20,24:-"}, ("GM1-INV-LEARNED",), True),
    ("inv", "check:shape", {"COOP_SA_CASE_LEARNED": "+32:-", "COOP_SA_CASE_SHAPE": "+20,24:-"}, ("GM1-INV-SHAPE",), True),
    ("inv", "check:capacity", {"COOP_SA_CASE_LEARNED": "+32:-", "COOP_SA_CASE_SHAPE": "+20,24:-"}, (), False),
    ("inv", "check:allowed", {"COOP_SA_CASE_LEARNED": "+32:-", "COOP_SA_CASE_SHAPE": "+20,24:-"}, (), False),
    ("trip", "nocheck", {}, (), False),
])
def test_a_lever_with_unset_knobs_judges_only_the_configured_rows(sa, leg, lever, env, want, green):
    """THE S179 LEVER BENCH'S SHAPE: the unset knobs' rows read "not reached" and are out of the CAL; a lever whose every predicted row
    they took calibrated nothing (red, named) -- never a vacuous green."""
    r = _runs(r=dict(legs=leg, cal=True, lever=lever, env=env))["r"]
    skip = sa.config_skip((leg,), env=env)
    assert r["red"] == sorted(set(want) | set(skip) | (set() if green else {"S179-CAL"})), (r["red"], r["detail"].get("S179-CAL"))
    for row in skip:
        assert "not reached" in r["detail"][row], row
    cal = r["detail"]["S179-CAL"]
    if green:
        assert "unpredicted reds: none" in cal and "rows whose shape was NOT measured: none" in cal, cal
        for row in skip:
            assert row in cal, (row, cal)
    else:
        assert "nothing calibrated" in cal, cal


def test_the_route_refusals(sa):
    rs = _runs(mixed=dict(legs="loop,apply"), none=dict(legs="nope"), two=dict(legs="loop,inv", cal=True),
               foreign=dict(legs="loop", cal=True, lever="nostale"))
    assert "one route per launch" in rs["mixed"]["detail"]["S179-INI"] and rs["mixed"]["sent"] == []
    assert "names no leg" in rs["none"]["detail"]["S179-INI"]
    assert "EACH LEG NEEDS ITS OWN LAUNCH" in rs["two"]["detail"]["S179-CAL"] and rs["two"]["sent"] == []
    assert "is not leg 'loop''s" in rs["foreign"]["detail"]["S179-CAL"]


def test_an_h_leg_without_an_instance_refuses_before_any_edit(sa):
    """The H route needs --instance (a host role written into an instance ROOT's ini): offline there is none, so it refuses at S179-H0
    with nothing edited and nothing listened on -- the H legs never run offline."""
    r = _runs(r=dict(legs="apply"))["r"]
    assert "no --instance root" in r["detail"]["S179-H0"] and "GM1-APPLY-H" in r["red"] and r["sent"] == []


# ================================================================================================ OLD (the s168 rung: the live s178)
@pytest.mark.parametrize("leg", ["proof", "loop", "inv", "trip", "hold", "linkdown", "viewonly"])
def test_old_on_the_s168_stand_in_is_exactly_its_rows_measured_and_no_s179_op_is_sent(sa, leg):
    r = _runs(r=dict(legs=leg, cal=True, stage=168))["r"]
    want = sorted(set(sa.old_predicted((leg,))))
    assert r["red"] == want, (r["red"], r["detail"].get("S179-CAL"))
    assert "NOT measured: none" in r["detail"]["S179-CAL"] and "S179-CAL" not in r["red"]
    assert not any(s.split()[1] in ("apply", "check", "intent") for s in r["sent"]), r["sent"]
    assert "has no `host` block" in r["detail"]["S179-P0"]
    if leg == "proof":
        assert "(420, 249)" in r["detail"]["GM1-PROOF"] or "420" in r["detail"]["GM1-PROOF"]


# ================================================================================================ LEVER
def _lever_cases():
    sa = _load("coop_guest_menu_sa")
    return sorted(k for k in sa.LEVER_PREDICTED if k[0] in sa.LEGS_S)


@pytest.mark.parametrize("leg,lever", _lever_cases())
def test_each_lever_calibrates_exactly_and_measures_its_shape(sa, leg, lever):
    r = _runs(r=dict(legs=leg, cal=True, lever=lever))["r"]
    want = sorted(sa.LEVER_PREDICTED[(leg, lever)])
    assert r["red"] == want, (r["red"], r["detail"].get("S179-CAL"))
    assert "rows whose shape was NOT measured: none" in r["detail"]["S179-CAL"]
    if sa.LEVER_OPS[lever] is not None:
        assert "guestmenu " + " ".join(sa.LEVER_OPS[lever]) in r["sent"], r["sent"]


# ================================================================================================ THE FAULTS
def _fault_cases():
    sa = _load("coop_guest_menu_sa")
    out = []
    for fault in FG.GUEST_MENU_SA_FAULTS:
        legs = sorted(sa.FAULT_REDS[fault]) or ["loop"]
        out += [(fault, leg) for leg in legs]
    return out


@pytest.mark.parametrize("fault,leg", _fault_cases())
def test_each_fault_reddens_exactly_its_rows(sa, fault, leg):
    run = dict(legs=leg, faults=[fault])
    if leg == "viewonly":
        run["view_only"] = [2]
    r = _runs(r=run)["r"]
    want = _cal(sa.FAULT_REDS[fault].get(leg, ()))
    assert r["red"] == want, (fault, leg, {c: r["detail"].get(c, "")[:400] for c in set(r["red"]) | set(want)})


def test_the_s168_proof_fault_reddens_the_whole_proof_leg(sa):
    r = _runs(r=dict(legs="proof", s168_faults=["guest_menu_proof_fail"]))["r"]
    assert r["red"] == _cal(sa.LEG_ROWS["proof"]), r["red"]
    assert "FAIL lines 1" in r["detail"]["GM1-CODEC"]


# ================================================================================================ THE PURE JUDGES
def _s(**gm):
    base = {"sa": dict(BW.GUEST_MENU_SA_SENTINELS, last_answer={"seq": -1, "result": None}), "host": dict(BW.GUEST_MENU_HOST_SENTINELS),
            "refused": {"count": 0, "last_site": None}, "captures": 0, "passes": 0, "impactful": 0, "fp": {"equal": True}, "line": None}
    for k, v in gm.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k] = dict(base[k], **v)
        else:
            base[k] = v
    return {"gm": base}


def test_the_loop_judges_red_on_each_wrong_shape(sa):
    line = BW.log_sa_sent("BENCH9", [], [5], 1, BW.GM_CENSUS_A1)
    base = _s(sa={"next_seq": 1})
    pressed = _s(sa={"next_seq": 2, "sent": 1, "pending": 1}, captures=1)
    hl = BW.GM_LINE_PREFIX + "Your partner equipped SA5 on BENCH9."
    answered = _s(sa={"next_seq": 2, "sent": 1, "pending": 0, "reseats": 1, "last_answer": {"seq": 1, "result": "applied"}}, captures=1,
                  host={"intents_rx": 1, "applied": 1, "apply_count": 1, "line": hl})
    ack = {"dup": True, "evaluated": 1, "writes": 1, "last": "applied"}
    rec = {"reached": True, "forwarded": True}
    closed = _s()
    assert sa.judge_loop(base, pressed, rec, answered, ack, [line], closed)[0]
    bad = [
        sa.judge_loop(base, pressed, {"reached": False, "why": "x"}, answered, ack, [line], closed),
        sa.judge_loop(base, pressed, rec, answered, ack, [], closed),                                  # no 'sent' line
        sa.judge_loop(base, pressed, rec, answered, dict(ack, writes=2), [line], closed),              # two write passes
        sa.judge_loop(base, pressed, rec, _s(**dict(answered["gm"], impactful=1)), ack, [line], closed),   # IMPACT
        sa.judge_loop(base, pressed, rec, answered, ack, [line], _s(fp={"equal": False})),            # the guest's fp moved
        sa.judge_loop(base, pressed, rec, _s(**dict(answered["gm"], host=dict(answered["gm"]["host"], line=None))), ack, [line], closed),
        # [critic] an APPLIED answer that buzzes (G-40: never on APPLIED) -- only the buzzes clause tells
        sa.judge_loop(base, pressed, rec, _s(**dict(answered["gm"], sa=dict(answered["gm"]["sa"], buzzes=1))), ack, [line], closed),
    ]
    assert not any(ok for ok, _w in bad)
    again = answered
    assert sa.judge_once(answered, again, {"dup": True, "evaluated": 0, "writes": 0})[0]
    assert not sa.judge_once(answered, _s(**dict(answered["gm"], host=dict(answered["gm"]["host"], apply_count=2))),
                             {"dup": True, "evaluated": 0, "writes": 0})[0]
    assert not sa.judge_once(answered, again, {"dup": True, "evaluated": 1, "writes": 1})[0]
    # ONE host decision line per seq: a ledger that re-decides a repeat (its ALREADY writes nothing) shows only there
    applied, already = BW.log_sa_host_applied("BENCH9", [], [5], 1), BW.log_sa_host_already("BENCH9", 1)
    nil = {"dup": True, "evaluated": 0, "writes": 0}
    assert sa.judge_once(answered, again, nil, [applied, BW.log_sa_host_applied("BENCH9", [], [5], 11)], 1)[0]
    assert not sa.judge_once(answered, again, nil, [applied, already], 1)[0]
    assert len(sa.decision_lines([applied, already, BW.log_sa_host_refused("X", BW.SA_STALE, 1), "seq 1"], 1)) == 3


def test_the_case_gap_trip_hold_late_link_and_view_judges(sa):
    made = (1, [], [200])
    b = _s()
    a = _s(host={"refused": 1, "last_why": "unknown"})
    ack = {"evaluated": 1, "writes": 0, "last": "unknown"}
    assert sa.judge_case("UNKNOWN", made, b, a, ack)[0]
    assert not sa.judge_case("UNKNOWN", made, b, _s(host={"refused": 1, "last_why": "stale"}), dict(ack, last="stale"))[0]
    assert "NEW-GAME LAW broken" in sa.judge_case("UNKNOWN", made, b, _s(host={"refused": 1, "last_why": "stale"}), ack)[1]
    assert not sa.judge_case("UNKNOWN", (None, "why"), b, a, ack)[0]
    assert not sa.judge_case("UNKNOWN", made, b, _s(host={"refused": 1, "applied": 1, "last_why": "unknown"}), ack)[0]
    # [critic] refused, yet a write pass ran (a gate that writes before it refuses): only apply_count tells
    assert not sa.judge_case("UNKNOWN", made, b, _s(host={"refused": 1, "apply_count": 1, "last_why": "unknown"}), ack)[0]
    assert sa.check_measured("UNKNOWN", _s(host={"last_why": "not_learned"}), {"evaluated": 1, "last": "not_learned"})
    assert not sa.check_measured("UNKNOWN", a, ack)
    gl = [BW.log_sa_gap_skip(4, 6)]
    acks = [{"evaluated": 1, "last": "already"}] * 2
    assert sa.judge_gap(b, _s(host={"intents_rx": 2}), acks, gl, (4, 6))[0]
    assert not sa.judge_gap(b, _s(host={"intents_rx": 1}), acks[:1], gl, (4, 6))[0]
    assert not sa.judge_gap(b, _s(host={"intents_rx": 2}), acks, [], (4, 6))[0]
    tl = [BW.log_sa_tripped("Vivi", True, False)]
    tack, probe = {"last": "engine", "writes": 1}, {"last": "already"}
    assert sa.judge_trip((1, [], [3]), b, _s(host={"last_why": "engine"}), tack, probe, tl)[0]
    assert not sa.judge_trip((1, [], [3]), b, _s(host={"last_why": "engine"}), tack, {"last": "stale"}, tl)[0]   # the rollback failed
    assert not sa.judge_trip((1, [], [3]), b, _s(host={"last_why": "applied", "applied": 1}), dict(tack, last="applied"), probe, [])[0]
    pressed = _s(sa={"pending": 1})
    held = [pressed, pressed]
    dropped = _s(sa={"pending": 0, "hold_drops": 1, "buzzes": 1}, line={"text": BW.sa_line_rule(BW.SA_LOCAL_HOLD)})
    assert sa.judge_hold(pressed, held, dropped, {"reached": True})[0]
    assert not sa.judge_hold(pressed, [_s(sa={"pending": 1, "reseats": 1})], dropped, {"reached": True})[0]   # a frame re-seated it
    assert not sa.judge_hold(pressed, held, _s(**dict(dropped["gm"], sa=dict(dropped["gm"]["sa"], buzzes=0))), {"reached": True})[0]
    late = _s(sa={"reseats": 1, "last_answer": {"seq": 1, "result": "applied"}},
              line={"text": BW.sa_answer_line_rule(BW.SA_APPLIED, True, "BENCH9")})
    assert sa.judge_late(dropped, late, {"evaluated": 0})[0]
    assert not sa.judge_late(dropped, _s(**dict(late["gm"], line={"text": BW.sa_line_rule(BW.SA_APPLIED)})), {"evaluated": 0})[0]
    assert not sa.judge_late(dropped, _s(**dict(late["gm"], sa=dict(late["gm"]["sa"], reseats=0))), {"evaluated": 0})[0]   # [critic] words, no re-seat
    assert sa.judge_late(dropped, late, {"evaluated": 0}, pressed=pressed)[0]          # the hold dropped (+1): judged as before
    # [s179 triage] the hold never dropped (the deadline ran out first): an on-time APPLIED re-seats silently -- NOT REACHED, never an engine red
    ontime = _s(sa={"pending": 0, "hold_drops": 0, "reseats": 1, "last_answer": {"seq": 1, "result": "applied"}})
    ok, why = sa.judge_late(_s(sa={"pending": 1}), ontime, {"evaluated": 0}, pressed=pressed)
    assert not ok and why.startswith("not reached: the hold never dropped")
    lk = _s(refused={"count": 1, "last_site": "A1"}, line={"text": BW.sa_line_rule(BW.SA_LOCAL_LINK)})
    assert sa.judge_linkdown({"reached": True}, b, lk)[0]
    assert not sa.judge_linkdown({"reached": True}, b, _s(sa={"sent": 1, "pending": 1}))[0]
    assert not sa.judge_linkdown({"reached": True}, b, _s(**dict(lk["gm"], sa={"sent": 1, "pending": 0})))[0]   # [critic] refused AND sent
    seated = _s(sa={"view_only": [2]})
    vo = _s(refused={"count": 1}, line={"text": BW.sa_view_only_line_rule("BENCH9")})
    assert sa.judge_viewonly(seated, {"reached": True}, b, vo)[0]
    assert not sa.judge_viewonly(_s(), {"reached": True}, b, vo)[0]
    assert not sa.judge_viewonly(seated, {"reached": True}, b, _s(sa={"sent": 1}))[0]
    assert not sa.judge_viewonly(seated, {"reached": True}, b, _s(**dict(vo["gm"], sa={"sent": 1})))[0]   # [critic] the words, yet sent


def test_the_h_judges_and_the_peer_arguments(sa):
    msgs = ["INTENT sent from session second 3.0: guest epoch 7, seq 1 -- x", "INTENT answered: seq 1 -> applied (the host's section 13)"]
    b = _s()
    live = _s(host={"intents_rx": 1, "applied": 1, "apply_count": 1, "last_char": 0, "line": BW.GM_LINE_PREFIX + "Your partner x"})
    gone = _s(host={"line": None})
    assert sa.judge_apply_h(msgs, b, live, gone, 0)[0]
    assert not sa.judge_apply_h(msgs[:1], b, live, gone, 0)[0]                         # never answered
    assert not sa.judge_apply_h([msgs[0], "INTENT answered: seq 1 -> lever (x)"], b, live, gone, 0)[0]
    assert not sa.judge_apply_h(msgs, b, live, live, 0)[0]                             # the host line never ended
    made = (0, [], [200])
    hmsgs = ["INTENT answered: seq 1 -> unknown (x)"]
    after = _s(host={"refused": 1, "last_why": "unknown"})
    assert sa.judge_case_h("UNKNOWN", made, hmsgs, b, after)[0]
    assert not sa.judge_case_h("UNKNOWN", made, ["INTENT answered: seq 1 -> applied (x)"], b, after)[0]
    assert not sa.judge_case_h("UNKNOWN", made, hmsgs, b, _s(host={"refused": 1, "last_why": "stale"}))[0]   # [critic] the host's own why
    assert not sa.judge_case_h("UNKNOWN", made, hmsgs, b, _s(host={"refused": 1, "last_why": "unknown", "apply_count": 1}))[0]
    args, made = sa.h_intent_args("UNKNOWN", [0, 1, -1, -1])
    assert args == ["--intent-at", "3", "--intent", "0:+200:-"] and made == (0, [], [200])
    args, made = sa.h_intent_args("PARTY", [0, 1, 2, 3])
    assert args[2] == "--intent-hex" and made[0] == 11
    ring = BW.gm_try_read_ring(bytes.fromhex(args[3]))
    assert ring["entries"][0]["char"] == 11 and ring["entries"][0]["after"] == [0]
    assert sa.h_intent_args("SHAPE", [0], env={})[1][0] is None
    assert sa.h_intent_args("SHAPE", [0], env={"COOP_SA_CASE_SHAPE": "+20,24:-"})[0][-1] == "0:+20,24:-"
    assert sa.host_values(49263)["Role"] == "host" and sa.peer_args(49263, ["--x"])[-1] == "--x"
    assert sa.DEFAULT_PORT not in (49201, 49231, 49257)


def test_the_crafting_helpers(sa):
    assert sa.parse_ids("+3,17:-40") == ((3, 17), (40,)) and sa.parse_ids("+:-") == ((), ()) and sa.parse_ids("3") is None
    assert sa.in_party_char([0, 1, -1, -1]) == 1 and sa.in_party_char([0, -1, -1, -1]) is None
    assert sa.out_of_party_char([0, 1, -1, -1]) == 11 and sa.out_of_party_char(list(range(11))) is None
    c, before, after = sa.case_entry("UNKNOWN", [0, 1, -1, -1])
    assert (c, before, after) == (1, [], [200])
    assert sa.case_entry("PARTY", [0, 1, -1, -1]) == (11, [], [0])
    assert sa.case_entry("STONES", [0, 1], env={})[0] is None
    assert sa.case_entry("STONES", [0, 1], env={"COOP_SA_CASE_STONES": "+3:-"}) == (1, [], [3])
    # [s179 triage] a case knob may NAME its member (`C@`): Steiner (3) in bench slot 3 instead of my slot-1 member
    assert sa.parse_ids("3@+13,14:-") == ((13, 14), ()) and sa.ids_member("3@+13,14:-") == 3 and sa.ids_member("+13:-") is None
    assert sa.parse_ids("12@+1:-") is None and sa.ids_member("12@+1:-") is None and sa.parse_ids("@+1:-") is None
    assert sa.case_entry("SHAPE", [0, 1, 2, 3], env={"COOP_SA_CASE_SHAPE": "3@+13,14:-"}) == (3, [], [13, 14])
    assert sa.case_entry("SHAPE", [0, 1, 2, 3], env={"COOP_SA_CASE_SHAPE": "+13,14:-"}) == (1, [], [13, 14])
    miss = sa.case_entry("SHAPE", [0, 1, 2, -1], env={"COOP_SA_CASE_SHAPE": "3@+13,14:-"})
    assert miss[0] is None and "3@" in miss[1]
    impostor = sa.case_entry("SHAPE", [0, 1, 2, 3], env={"COOP_SA_CASE_SHAPE": "0@+13:-"})          # slot 0 is the impostor's
    assert impostor[0] is None and "0@" in impostor[1]
    assert sa.case_entry("UNKNOWN", [0, 1, 2, 3], env={"COOP_SA_CASE_UNKNOWN": "3@+1:-"}) == (1, [], [200])   # a built case ignores it
    assert sa.h_intent_args("SHAPE", [0, 1, 2, 3], env={"COOP_SA_CASE_SHAPE": "3@+13,14:-"})[0][-1] == "3:+13,14:-"
    assert sa.h_intent_args("SHAPE", [0, 1], env={"COOP_SA_CASE_SHAPE": "3@+13,14:-"})[1][0] is None
    assert sa.pick_member(None, [1, 2], 1) == (1, None) and sa.pick_member(2, [1, 2], 1) == (2, None)
    h = sa.craft_hex(0x1234, 7, 1, [], [3])
    e = BW.gm_try_read_ring(bytes.fromhex(h))
    assert e["epoch"] == 0x1234 and e["entries"][0]["seq"] == 7 and e["entries"][0]["after"] == [3]
    ack = ("[NetSync] harness: guestmenu intent <hex> -- 21 B through the real decoder into the bench host's copy: 1 entry evaluated, "
           "0 write passes (guest epoch 4660, through 7, last unknown); the bench frame rebuilt (300 B: sections 1, 2, 3, 12 and 13)")
    assert ack == BW.log_guestmenu_intent(False, 21, 1, 0, 4660, 7, "unknown", 300, True)
    assert sa.intent_acks([ack]) == [{"dup": False, "bytes": 21, "evaluated": 1, "writes": 0, "epoch": 4660, "through": 7, "last": "unknown"}]
    assert sa.intent_acks([BW.log_guestmenu_intent(True, 21, 2, 1, 1, 2, "applied", 300, True)])[0]["evaluated"] == 2


def test_the_probe_and_release_judges_by_stage(sa):
    class St:
        def __init__(self, ns):
            self.raw = {"netsync": ns}
            self.netsync = ns
    ok168 = {"guestmenu": {"lever": {}}}
    assert not sa.judge_probe(St(ok168))[0] and "has no `host` block" in sa.judge_probe(St(ok168))[1]
    assert "absent (older than s168)" in sa.judge_probe(St({}))[1]
    gm = {"lever": dict(BW.GUEST_MENU_LEVER_DEFAULTS_S179), "bench": {"marker": -1}, "sa": {"epoch": -1, "pending": 0}}
    assert sa.judge_release_s179(St({"guestmenu": gm}), True)[0]
    assert not sa.judge_release_s179(St({"guestmenu": dict(gm, sa={"epoch": 77, "pending": 0})}), True)[0]   # the ring kept
    assert sa.judge_release_s179(St({"guestmenu": dict(gm, sa={"epoch": 77, "pending": 0})}), False)[0]
    assert not sa.judge_release_s179(St({"guestmenu": dict(gm, lever=dict(gm["lever"], apply="off"))}), True)[0]


# ================================================================================================ THE s168 BENCH ON THE s179 STAND-IN (re-keyed by stage)
def test_the_s168_setup_rows_read_the_s179_stand_in_by_stage(gm):
    """coop_guest_menu on an s179 engine: S168-P0 at the s179 sentinels and fourteen levers, S168-P1 / S168-R at the s179 defaults,
    GM0-PROOF at the s179 tallies -- the proof leg green."""
    r = _runs(r=dict(scenario="gm", legs="proof"))["r"]
    assert r["red"] == [], {c: r["detail"].get(c) for c in r["red"]}
    assert r["detail"]["S168-P0"].startswith("s179: guestmenu last") and "(520, 319)" in r["detail"]["GM0-PROOF"]


def test_cr1_a1_a2_forward_on_s179_and_keep_the_refusal_shape_under_apply_off(gm):
    """CR-1: GM0-REFUSE-A1 / -A2 judge the FORWARD on the s179 stand-in (I1 / E1 stay the stand-in's census gap: not reached); under the
    s179-only `applyoff` lever they refuse again, MEASURED."""
    rs = _runs(new=dict(scenario="gm", legs="refuse"), lever=dict(scenario="gm", legs="refuse", cal=True, lever="applyoff"))
    d = rs["new"]["detail"]
    for site in ("A1", "A2"):
        assert f"GM0-REFUSE-{site}" not in rs["new"]["red"], d[f"GM0-REFUSE-{site}"]
        assert "s179 (CR-1" in d[f"GM0-REFUSE-{site}"] and "sa.sent +1" in d[f"GM0-REFUSE-{site}"]
    assert {"GM0-REFUSE-I1", "GM0-REFUSE-E1"} <= set(rs["new"]["red"])               # the stand-in's census gap (no screens)
    lv = rs["lever"]
    assert {"GM0-REFUSE-A1", "GM0-REFUSE-A2"} <= set(lv["red"]) and "guestmenu apply off" in lv["sent"]
    cal = lv["detail"]["S168-CAL"]
    assert "predicted reds that stayed GREEN: none" in cal and "NOT measured: none" in cal


def test_cr1_judges_by_stage(gm):
    rec = {"reached": True, "forwarded": True, "back": True, "before": _s(), "after": _s(sa={"sent": 1, "pending": 1}, captures=1, seated=True)}
    closed = _s()
    line = [BW.log_sa_sent("BENCH9", [], [5], 1, BW.GM_CENSUS_A1)]
    assert gm.judge_site("A1", rec, closed, line, 179)[0]
    assert not gm.judge_site("A1", rec, closed, line, 168)[0]                       # s168 judges the refusal
    assert not gm.judge_site("A1", rec, closed, [], 179)[0]                         # no 'sent' line
    assert gm.forwards_at(179, "A2") and not gm.forwards_at(168, "A2") and not gm.forwards_at(179, "I1")
    assert gm.refuse_sites(179) == ("I1", "E1") and gm.refuse_sites(168) == ("I1", "E1", "A1", "A2")
    shape = {"reached": True, "forwarded": False, "before": _s(), "after": _s(refused={"count": 1, "last_site": "A1"})}
    assert gm.applyoff_measured(shape) and not gm.applyoff_measured(rec)
    assert gm.lever_defaults(179) == BW.GUEST_MENU_LEVER_DEFAULTS_S179 and gm.lever_defaults(168) == BW.GUEST_MENU_LEVER_DEFAULTS_S168
    assert gm.release_set(179)["apply"] == ("apply", "off") and "apply" not in gm.release_set(168)
    assert gm.proof_wants(179)[2] == FG.guest_menu_proof_tallies_s179() and gm.proof_wants(168)[2] == FG.guest_menu_proof_tallies()
