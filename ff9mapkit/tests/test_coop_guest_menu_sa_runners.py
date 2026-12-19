"""[ff9mapkit netsync s179] THE GUEST'S MAIN MENU, RUNG 1 -- THE RUNNERS' REPO HALF (studies/field-coop/s179/round_sa_*.sh and their Python
guard round_sa_guard.py). One leg per launch, so a runner that names a leg or a lever its scenario refuses burns a launch, one that drops a
leg drops a row, and a guard that cannot fail guards nothing. Pinned offline (nothing launched, no install read, nothing listening):

  * every runner: LF and ASCII, sourcing round_sa_lib.sh and its preflight by kind (old / new);
  * the library: round GM's guards kept (benchguard, FF9 closed, the owner's bridge, solo_ini.py, the gate window, the port check), THE DLL
    PIN READ FROM THE INSTALL AT RUN TIME (dllstage; OLD records the s178 sha16, NEW refuses it), FF9_S179_CLONE exported, FF9_S168_CLONE
    never defaulted;
  * THE PLAN (ROUND_SA_PLAN=1): OLD calibrates every S / H / D leg the scenarios define; NEW runs each once; LEVER runs every (leg, lever)
    the scenarios define, exactly, plus CR-1's `applyoff` on the s168 refuse leg; REGRESS re-runs round GM's NEW legs with FF9_S168_CLONE
    set EXPLICITLY on every one, and refuses to start without an s168 source;
  * the guard: the stage off a DLL's string heap, the movers (only the guest menu line), the diff (the world walk and seat bracket lines
    must equal s178's), THE CLONE MOVED ON (an FF9_S168_CLONE carrying the s179 tag).
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCENARIOS = REPO / "studies" / "test-harness" / "scenarios"
RUNNERS = REPO / "studies" / "field-coop" / "s179"
NAMES = ("round_sa_lib.sh", "round_sa_old.sh", "round_sa_new.sh", "round_sa_lever.sh", "round_sa_regress.sh")

sys.path.insert(0, str(RUNNERS))
import round_sa_guard as G  # noqa: E402

_TABLES = r"""
import json, os, sys
scen, tools = sys.argv[1], sys.argv[2]
sys.path.insert(0, tools)
sys.path.insert(0, scen)
for k in [k for k in os.environ if k.startswith("COOP_")]:
    os.environ.pop(k)
import coop_guest_menu_sa as sa, coop_guest_menu_sa_duo as sad, coop_guest_menu as gm
print(json.dumps({"s": list(sa.LEGS_S), "h": list(sa.LEGS_H), "d": list(sad.LEGS), "sa_levers": {k: list(v) for k, v in sa.LEG_LEVERS.items()},
                  "d_levers": {k: list(v) for k, v in sad.LEG_LEVERS.items()}, "gm_s179": list(gm.S179_LEVERS)}))
"""


@pytest.fixture(scope="module")
def tables() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("COOP_")}
    out = subprocess.run([sys.executable, "-c", _TABLES, str(SCENARIOS), str(REPO / "tools")], env=env, capture_output=True, text=True,
                         timeout=300)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


def _bash():
    if os.name == "nt":
        for p in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
            if Path(p).is_file():
                return p
    return shutil.which("bash")


def _run(tmp_path, runner: str, plan: bool = True, **env_extra):
    bash = _bash()
    if bash is None:
        pytest.skip("no POSIX bash for the runners")
    logs = tmp_path / runner.replace(".sh", "")
    logs.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("COOP_", "ROUND_SA_", "FF9_S16", "FF9_S17"))}
    env.update(ROUND_SA_LOGS=logs.as_posix(), **env_extra)
    if plan:
        env["ROUND_SA_PLAN"] = "1"
    return subprocess.run([bash, (RUNNERS / runner).as_posix()], cwd=str(REPO), env=env, capture_output=True, text=True, timeout=120)


def _plan(tmp_path, runner: str, **env_extra) -> list:
    out = _run(tmp_path, runner, **env_extra)
    assert out.returncode == 0, (out.returncode, out.stdout[-2000:], out.stderr[-2000:])
    rows = []
    for ln in out.stdout.splitlines():
        m = re.match(r"^-- \[(\d+)\] (.+?) \((solo|h|t2|duo)\): (.*)$", ln)
        if m:
            rows.append((int(m.group(1)), m.group(2).strip(), m.group(3), m.group(4)))
    return rows


def _env(cmd: str, key: str):
    m = re.search(rf"\b{key}=(\S+)", cmd)
    return m.group(1) if m else None


def _leg_of(cmd: str):
    return _env(cmd, "COOP_SA_LEG") or _env(cmd, "COOP_SAD_LEG") or _env(cmd, "COOP_GM_LEG") or _env(cmd, "COOP_GMD_LEG") \
        or _env(cmd, "COOP_GMT_LEG")


# ================================================================================================ the files
def test_every_runner_is_lf_ascii_and_sources_the_library():
    for name in NAMES:
        raw = (RUNNERS / name).read_bytes()
        assert b"\r" not in raw, name
        raw.decode("ascii")
        text = raw.decode("ascii")
        assert text.startswith("#!/usr/bin/env bash\n"), name
        if name != "round_sa_lib.sh":
            assert re.search(r'^\. "\$\(dirname "\$0"\)/round_sa_lib\.sh"$', text, re.M), name
            assert re.search(r"^preflight (old|new)\b", text, re.M), name


def test_the_library_keeps_round_gms_guards_and_reads_the_dll_pin_at_run_time():
    lib = (RUNNERS / "round_sa_lib.sh").read_text(encoding="ascii")
    for needle in ("benchguard", "ff9_closed", "bridge_down", "solo_ini.py", "round_gm_guard.py", "window", "ports", "dllstage",
                   "S178_PIN_FILE", 'export FF9_S179_CLONE="${FF9_S179_CLONE:-C:/gd/FFIX/Memoria/Assembly-CSharp}"', "proofdiff"):
        assert needle in lib, needle
    assert "S167_DLL" not in lib and not re.search(r"\b[0-9a-f]{16}\b", lib)            # no baked-in sha: OLD reads it from the install
    assert "export FF9_S168_CLONE" not in lib                                           # never defaulted
    assert "FF9_S168_CLONE=$S168_SRC" in (RUNNERS / "round_sa_regress.sh").read_text(encoding="ascii")


# ================================================================================================ the plan
def test_old_calibrates_every_s_h_and_d_leg(tables, tmp_path):
    legs = _plan(tmp_path, "round_sa_old.sh")
    by = {k: [_leg_of(c) for _n, _name, kind, c in legs if kind == k] for k in ("solo", "h", "duo")}
    assert by["solo"] == tables["s"] and by["h"] == tables["h"] and by["duo"] == tables["d"]
    assert all(_env(c, "COOP_CALIBRATE") == "1" for *_x, c in legs)
    assert all(_env(c, "COOP_SA_LEVER") is None and _env(c, "COOP_SAD_LEVER") is None for *_x, c in legs)
    assert [n for n, *_r in legs] == list(range(1, len(legs) + 1))


def test_new_runs_every_leg_once(tables, tmp_path):
    legs = _plan(tmp_path, "round_sa_new.sh")
    assert [(k, _leg_of(c)) for _n, _name, k, c in legs] == ([("solo", x) for x in tables["s"]] + [("h", x) for x in tables["h"]]
                                                           + [("duo", x) for x in tables["d"]])
    assert not any(_env(c, "COOP_CALIBRATE") for *_x, c in legs)
    for _n, _name, k, c in legs:
        if k == "h":
            assert "--instance" in c and _env(c, "COOP_SA_PORT")


def test_the_known_good_knobs_ride_each_leg_per_route_and_the_operator_overrides_them(tables, tmp_path):
    """[s179 triage] the documented defaults on each leg's command line (so the plan shows them), COOP_SA_CASE_SHAPE PER ROUTE (S and H read
    the same variable), an operator's value wins; STONES / TRIP / FORCED / HIDDEN never defaulted; no `viewonly` on S."""
    legs = _plan(tmp_path, "round_sa_new.sh")
    solo = [c for _n, _name, k, c in legs if k == "solo"]
    h = [c for _n, _name, k, c in legs if k == "h"]
    assert solo and h and "viewonly" not in [_leg_of(c) for c in solo]
    for c in solo:
        assert _env(c, "COOP_SA_CASE_LEARNED") == "+24:-" and _env(c, "COOP_SA_CASE_SHAPE") == "3@+13,14:-"
        assert _env(c, "COOP_SA_H_ADD") is None
    for c in h:
        assert (_env(c, "COOP_SA_CASE_LEARNED"), _env(c, "COOP_SA_CASE_SHAPE"), _env(c, "COOP_SA_H_ADD")) == ("+24:-", "+38,46:-", "+46:-")
    for *_x, c in legs:
        for k in ("COOP_SA_CASE_STONES", "COOP_SA_TRIP", "COOP_SA_CASE_FORCED", "COOP_SA_CASE_HIDDEN"):
            assert _env(c, k) is None, (k, c)
    out = _run(tmp_path / "plan", "round_sa_new.sh")
    assert "PLAN: the knobs:" in out.stdout and "unset unless set: STONES TRIP" in out.stdout
    over = _plan(tmp_path / "over", "round_sa_new.sh", COOP_SA_CASE_LEARNED="+20:-", COOP_SA_H_ADD="+38:-", ROUND_SA_SHAPE_S="2@+1,2:-")
    assert all(_env(c, "COOP_SA_CASE_LEARNED") == "+20:-" for _n, _name, k, c in over if k in ("solo", "h"))
    assert all(_env(c, "COOP_SA_CASE_SHAPE") == "2@+1,2:-" for _n, _name, k, c in over if k == "solo")
    assert all(_env(c, "COOP_SA_CASE_SHAPE") == "+38,46:-" and _env(c, "COOP_SA_H_ADD") == "+38:-" for _n, _name, k, c in over if k == "h")
    both = _plan(tmp_path / "both", "round_sa_new.sh", COOP_SA_CASE_SHAPE="+5:-")           # the operator's one value: both routes
    assert all(_env(c, "COOP_SA_CASE_SHAPE") == "+5:-" for _n, _name, k, c in both if k in ("solo", "h"))


def test_lever_pulls_each_scenario_lever_alone_and_exactly(tables, tmp_path):
    legs = _plan(tmp_path, "round_sa_lever.sh")
    got = []
    for _n, _name, k, c in legs:
        assert _env(c, "COOP_CALIBRATE") == "1"
        lv = _env(c, "COOP_SA_LEVER") or _env(c, "COOP_SAD_LEVER") or _env(c, "COOP_GM_LEVER")
        got.append((k, _leg_of(c), lv))
    want = [(("h" if leg in tables["h"] else "solo"), leg, lv) for leg, lvs in tables["sa_levers"].items() for lv in lvs]
    want += [("duo", leg, lv) for leg, lvs in tables["d_levers"].items() for lv in lvs]
    want += [("solo", "refuse", lv) for lv in tables["gm_s179"]]                          # CR-1 on the s168 refuse leg
    assert sorted(got) == sorted(want)
    assert len(got) == len(set(got))
    names = [re.search(r"solo_ini\.py (\S+)", c).group(1) for *_x, c in legs if "solo_ini.py" in c]
    assert len(names) == len(set(names))                                                  # a unique solo_ini label per launch


def test_regress_sets_the_s168_source_on_every_leg_and_refuses_without_one(tmp_path):
    legs = _plan(tmp_path, "round_sa_regress.sh", ROUND_SA_S168_CLONE="C:/s168src")
    assert legs
    for _n, _name, _k, c in legs:
        assert _env(c, "FF9_S168_CLONE") == "C:/s168src" and _env(c, "FF9_S179_CLONE")
    got = {(k, _leg_of(c)) for _n, _name, k, c in legs}
    for leg in ("proof", "seat", "refuse", "deep", "why", "witness", "door", "held", "master", "diorama", "release", "close", "quit", "cfg",
                "world", "quitexit"):
        assert ("solo", leg) in got, leg
    for leg in ("key", "leave", "door", "out", "rejoin", "ramp", "rampquit", "cut", "title", "scene", "chest", "stall", "caps", "dialog",
                "hudstrip", "world"):
        assert ("duo", leg) in got, leg
    for leg in ("hole", "older166", "older167"):
        assert ("t2", leg) in got, leg
    assert _leg_of(legs[-1][3]) == "quitexit"
    out = _run(tmp_path, "round_sa_regress.sh", plan=False)                               # no s168 source: refused before any launch
    assert out.returncode == 3 and "no s168 source" in out.stdout


# ================================================================================================ the guard
def test_the_dll_stage_reads_the_string_heap():
    s168 = b"junk" + G.MARK_S168.encode("utf-16-le") + b"junk"
    s179 = s168 + G.MARK_S179.encode("utf-16-le")
    assert G.dll_stage(b"nothing") == 167
    assert G.dll_stage(s168) == 168
    assert G.dll_stage(s179) == 179
    assert G.dll_stage(G.MARK_S179.encode("ascii")) == 167                    # an ASCII copy is not the string heap


def test_the_markers_are_the_clones_literals():
    """The markers must be literals the C# carries (else the stage read cannot tell): pinned against the s179 source when it is reachable."""
    clone = Path(os.environ.get("FF9_S179_CLONE") or "C:/gd/FFIX/Memoria/Assembly-CSharp")
    netsync = clone / "Memoria" / "Netsync"
    if not (netsync / "NetSyncGuestMenu.cs").is_file():
        pytest.skip("no s179 clone reachable")
    text = "".join(f.read_text(encoding="utf-8-sig", errors="replace") for f in sorted(netsync.glob("*.cs")))
    if G.S179_TAG not in text:
        pytest.skip("the reachable clone carries no s179 source")
    assert f'"{G.MARK_S179}' in text and f'"{G.MARK_S168}' in text


def test_the_proof_diff_lets_only_the_guest_menu_line_move():
    ref = {"world walk selftest": "OK (534 rows, 198 mutants)", "seat bracket selftest": "OK (19 rows, 7 mutants caught)",
           "guest menu selftest": "OK (420 rows, 249 mutants caught)", "diorama seat selftest": "OK (5 rows)",
           "diorama containment selftest": "OK (3 rows)", "main menu refusal selftest": "OK (14 rows)"}
    mv = G.movers("new", (520, 319))
    assert mv == {"guest menu selftest": "OK (520 rows, 319 mutants caught)"}
    assert G.movers("old") == {}
    with pytest.raises(ValueError):
        G.movers("bracket")
    got = dict(ref, **mv)
    ok, lines = G.proof_diff(ref, got, mv)
    assert ok, lines
    assert not G.proof_diff(ref, ref, mv)[0]                                          # the guest menu line did not move
    assert not G.proof_diff(ref, dict(got, **{"world walk selftest": "OK (536 rows, 200 mutants)"}), mv)[0]
    assert not G.proof_diff(ref, dict(got, **{"seat bracket selftest": "OK (20 rows, 7 mutants caught)"}), mv)[0]
    assert not G.proof_diff(None, got, mv)[0]                                         # no reference
    assert G.MUST_EQUAL != G.G.MUST_EQUAL and G.G.MUST_EQUAL == ("diorama seat selftest", "diorama containment selftest",
                                                                  "main menu refusal selftest")      # s168's left as it was


def test_the_clone_moved_on(tmp_path):
    src = tmp_path / "a" / "Memoria" / "Netsync"
    src.mkdir(parents=True)
    f = src / "NetSyncGuestMenu.cs"
    f.write_text("// [ff9mapkit netsync s168]\n", encoding="utf-8")
    assert G.s168_clone_is_s179({"FF9_S168_CLONE": str(tmp_path / "a")}) is None
    f.write_text("// [ff9mapkit netsync s179]\n", encoding="utf-8")
    assert G.s168_clone_is_s179({"FF9_S168_CLONE": str(tmp_path / "a")}) == str(f)
    assert G.s168_clone_is_s179({}) is None
