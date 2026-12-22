"""[ff9mapkit netsync s180] THE GUEST'S MAIN MENU, RUNG 2 (equipment) -- THE RUNNERS' REPO HALF (studies/field-coop/s180/round_eq_*.sh and
their Python guard round_eq_guard.py; studies/field-coop/S180-DESIGN.md 10.3). One leg per launch, so a runner that names a leg or a lever
its scenario refuses burns a launch, one that drops a leg drops a row, and a guard that cannot fail guards nothing. Pinned offline (nothing
launched, no install read, nothing listening, no ini written -- `lockini` is driven against a temp root):

  * every runner: LF and ASCII, sourcing round_eq_lib.sh and its preflight by kind (old / new);
  * the library: round SA's guards kept, THE DLL PIN READ FROM THE INSTALL AT RUN TIME (OLD records the s179 sha16, NEW refuses it),
    FF9_S180_CLONE exported, FF9_S179_CLONE and FF9_S168_CLONE NEVER defaulted (10.3), the H port never another bench's;
  * THE PLAN (ROUND_EQ_PLAN=1): OLD calibrates every S / H / D leg and the K reads (k2 under lockini); NEW runs each once (no stand-in
    leg); LEVER runs every (leg, lever) the scenarios define, exactly, plus GM2-REGRESS's `applyoffeq` on the s168 refuse and deep legs;
    REGRESS re-runs the s179 set and the s168 set with both sources set EXPLICITLY on every leg, and refuses to start without them;
  * the guard: the stage off a DLL's string heap, the movers, the sources moved on, the lock-1 ini edit and its byte-exact restore;
  * the GMEQUIP seeder (studies/field-coop/s180/bench/gmequip.field.toml): its id, name, explicit once flag (never GMBAG's auto flag).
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
RUNNERS = REPO / "studies" / "field-coop" / "s180"
NAMES = ("round_eq_lib.sh", "round_eq_old.sh", "round_eq_new.sh", "round_eq_lever.sh", "round_eq_regress.sh")

sys.path.insert(0, str(RUNNERS))
import round_eq_guard as G  # noqa: E402

_TABLES = r"""
import json, os, sys
scen, tools = sys.argv[1], sys.argv[2]
sys.path.insert(0, tools)
sys.path.insert(0, scen)
for k in [k for k in os.environ if k.startswith("COOP_")]:
    os.environ.pop(k)
import coop_guest_menu_eq as eq, coop_guest_menu_eq_duo as eqd, coop_guest_menu as gm, coop_guest_menu_sa as sa
import coop_guest_menu_sa_duo as sad
print(json.dumps({"s": list(eq.LEGS_S), "h": list(eq.LEGS_H), "k": list(eq.LEGS_K), "standin": list(eq.LEGS_STANDIN), "d": list(eqd.LEGS),
                  "eq_levers": {k: list(v) for k, v in eq.LEG_LEVERS.items()},
                  "d_levers": {k: list(v) for k, v in eqd.LEG_LEVERS.items()}, "gm_s180": list(gm.S180_LEVERS),
                  "gm_s180_legs": sorted(k for k, v in gm.LEG_LEVERS.items() if set(v) & set(gm.S180_LEVERS)),
                  "k1": eq.K1_KNOBS, "k1_trip": eq.K1_TRIP, "port": eq.DEFAULT_PORT, "excluded": list(eq.EXCLUDED_PORTS),
                  "sa_s": ["proof", "loop", "inv", "trip", "hold", "linkdown"], "sa_h": list(sa.LEGS_H), "sa_d": list(sad.LEGS)}))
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
    env = {k: v for k, v in os.environ.items() if not k.startswith(("COOP_", "ROUND_EQ_", "ROUND_SA_", "FF9_S16", "FF9_S17", "FF9_S18"))}
    env.update(ROUND_EQ_LOGS=logs.as_posix(), **env_extra)
    if plan:
        env["ROUND_EQ_PLAN"] = "1"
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
    for k in ("COOP_EQ_LEG", "COOP_EQD_LEG", "COOP_SA_LEG", "COOP_SAD_LEG", "COOP_GM_LEG", "COOP_GMD_LEG", "COOP_GMT_LEG"):
        v = _env(cmd, k)
        if v:
            return v
    return None


def _scen(cmd: str):
    m = re.search(r"scenarios/(coop_guest_menu\w*)\.py", cmd)
    return m.group(1) if m else None


# ================================================================================================ the files
def test_every_runner_is_lf_ascii_and_sources_the_library():
    for name in NAMES + ("round_eq_guard.py",):
        raw = (RUNNERS / name).read_bytes()
        assert b"\r" not in raw or name.endswith(".py"), name                           # bash reads a CR as part of the command; Python does not care
        raw.decode("ascii")
    for name in NAMES:
        text = (RUNNERS / name).read_text(encoding="ascii")
        assert text.startswith("#!/usr/bin/env bash\n"), name
        if name != "round_eq_lib.sh":
            assert re.search(r'^\. "\$\(dirname "\$0"\)/round_eq_lib\.sh"$', text, re.M), name
            assert re.search(r"^preflight (old|new)\b", text, re.M), name


def test_the_library_keeps_round_sas_guards_and_the_10_3_hygiene():
    lib = (RUNNERS / "round_eq_lib.sh").read_text(encoding="ascii")
    for needle in ("benchguard", "ff9_closed", "bridge_down", "solo_ini.py", "round_gm_guard.py", "window", "ports", "dllstage",
                   "S179_PIN_FILE", 'export FF9_S180_CLONE="${FF9_S180_CLONE:-C:/gd/FFIX/Memoria/Assembly-CSharp}"', "proofdiff",
                   "round_eq_guard.py", "lockini", "port_clear"):
        assert needle in lib, needle
    assert not re.search(r"\b[0-9a-f]{16}\b", lib)                                      # no baked-in sha: OLD reads it from the install
    assert "export FF9_S179_CLONE" not in lib and "FF9_S179_CLONE=\"${FF9_S179_CLONE:-" not in lib     # 10.3: never defaulted
    assert "export FF9_S168_CLONE" not in lib
    assert "49201|49231|49257|49263" in lib
    reg = (RUNNERS / "round_eq_regress.sh").read_text(encoding="ascii")
    assert "FF9_S168_CLONE=$S168_SRC" in reg and "FF9_S179_CLONE=$S179_SRC" in reg


# ================================================================================================ the plan
def test_old_calibrates_every_s_h_d_leg_and_the_k_reads(tables, tmp_path):
    legs = _plan(tmp_path, "round_eq_old.sh")
    by = {}
    for _n, _name, kind, c in legs:
        by.setdefault((kind, _scen(c)), []).append(_leg_of(c))
    assert by[("solo", "coop_guest_menu_eq")] == tables["s"] + tables["k"]
    assert by[("h", "coop_guest_menu_eq")] == tables["h"] and by[("duo", "coop_guest_menu_eq_duo")] == tables["d"]
    assert all(_env(c, "COOP_CALIBRATE") == "1" for *_x, c in legs)
    assert all(_env(c, "COOP_EQ_LEVER") is None and _env(c, "COOP_EQD_LEVER") is None for *_x, c in legs)
    assert [n for n, *_r in legs] == list(range(1, len(legs) + 1))
    k2 = [c for *_x, c in legs if _leg_of(c) == "k2"]
    k3 = [c for *_x, c in legs if _leg_of(c) == "k3"]
    assert len(k2) == 1 and "round_eq_guard.py lockini - --" in k2[0] and "solo_ini.py" in k2[0]
    assert len(k3) == 1 and "lockini" not in k3[0]


def test_new_runs_every_leg_once_and_never_a_stand_in_leg(tables, tmp_path):
    legs = _plan(tmp_path, "round_eq_new.sh")
    assert [(k, _leg_of(c)) for _n, _name, k, c in legs] == ([("solo", x) for x in tables["s"]] + [("h", x) for x in tables["h"]]
                                                           + [("duo", x) for x in tables["d"]])
    assert not set(tables["standin"]) & {_leg_of(c) for *_x, c in legs}
    assert not any(_env(c, "COOP_CALIBRATE") for *_x, c in legs)
    for _n, _name, k, c in legs:
        if k == "h":
            assert "--instance" in c and _env(c, "COOP_EQ_PORT") == str(tables["port"])
            assert int(_env(c, "COOP_EQ_PORT")) not in tables["excluded"]
    out = _run(tmp_path / "plan", "round_eq_new.sh")
    assert "NOT RUN -- the stand-in legs" in out.stdout


def test_the_k1_knobs_ride_each_leg_and_the_operator_overrides_them(tables, tmp_path):
    legs = _plan(tmp_path, "round_eq_new.sh")
    eq_legs = [c for _n, _name, k, c in legs if k in ("solo", "h")]
    for c in eq_legs:
        for name, v in tables["k1"].items():
            assert _env(c, f"COOP_EQ_CASE_{name}") == v, (name, c)
        assert _env(c, "COOP_EQ_TRIP") == tables["k1_trip"]
    for _n, _name, k, c in legs:
        if k == "h":
            assert _env(c, "COOP_EQ_H_E1") == "0@4:192"
    over = _plan(tmp_path / "over", "round_eq_new.sh", COOP_EQ_CASE_GONE="1@2:20", COOP_EQ_TRIP="3@1:11")
    assert all(_env(c, "COOP_EQ_CASE_GONE") == "1@2:20" and _env(c, "COOP_EQ_TRIP") == "3@1:11" for _n, _name, k, c in over
               if k in ("solo", "h"))


def test_lever_pulls_each_scenario_lever_alone_and_exactly(tables, tmp_path):
    legs = _plan(tmp_path, "round_eq_lever.sh")
    got = []
    for _n, _name, k, c in legs:
        assert _env(c, "COOP_CALIBRATE") == "1"
        lv = _env(c, "COOP_EQ_LEVER") or _env(c, "COOP_EQD_LEVER") or _env(c, "COOP_GM_LEVER")
        got.append((k, _leg_of(c), lv))
    want = [(("h" if leg in tables["h"] else "solo"), leg, lv) for leg, lvs in tables["eq_levers"].items() for lv in lvs]
    want += [("duo", leg, lv) for leg, lvs in tables["d_levers"].items() for lv in lvs]
    want += [("solo", leg, lv) for leg in tables["gm_s180_legs"] for lv in tables["gm_s180"]]      # GM2-REGRESS on the s168 legs
    assert sorted(got) == sorted(want)
    assert len(got) == len(set(got))
    names = [re.search(r"solo_ini\.py (\S+)", c).group(1) for *_x, c in legs if "solo_ini.py" in c]
    assert len(names) == len(set(names))                                                  # a unique solo_ini label per launch


def test_regress_sets_both_sources_on_every_leg_and_refuses_without_them(tables, tmp_path):
    legs = _plan(tmp_path, "round_eq_regress.sh", ROUND_EQ_S179_CLONE="C:/s179src", ROUND_EQ_S168_CLONE="C:/s168src")
    assert legs
    for _n, _name, _k, c in legs:
        assert _env(c, "FF9_S168_CLONE") == "C:/s168src" and _env(c, "FF9_S179_CLONE") == "C:/s179src" and _env(c, "FF9_S180_CLONE")
        assert _scen(c) in ("coop_guest_menu", "coop_guest_menu_duo", "coop_guest_menu_sa", "coop_guest_menu_sa_duo"), c
        assert _env(c, "COOP_GM_EQ_FIELD") is None                                       # the GMBAG-only route
    got = {(k, _scen(c), _leg_of(c)) for _n, _name, k, c in legs}
    for leg in tables["sa_s"]:
        assert ("solo", "coop_guest_menu_sa", leg) in got, leg
    for leg in tables["sa_h"]:
        assert ("h", "coop_guest_menu_sa", leg) in got, leg
    for leg in tables["sa_d"]:
        assert ("duo", "coop_guest_menu_sa_duo", leg) in got, leg
    for leg in ("proof", "seat", "refuse", "deep", "why", "witness", "door", "held", "master", "diorama", "release", "close", "quit", "cfg",
                "world", "quitexit"):
        assert ("solo", "coop_guest_menu", leg) in got, leg
    for leg in ("key", "leave", "door", "out", "rejoin", "ramp", "rampquit", "cut", "title", "scene", "chest", "stall", "caps", "dialog",
                "hudstrip", "world"):
        assert ("duo", "coop_guest_menu_duo", leg) in got, leg
    for leg in ("hole", "older166", "older167"):
        assert ("t2", "coop_guest_menu_duo", leg) in got, leg
    assert _leg_of(legs[-1][3]) == "quitexit"
    sa_h = [c for _n, _name, k, c in legs if k == "h"]
    assert sa_h and all(_env(c, "COOP_SA_PORT") == "49263" for c in sa_h)                # s179's own H port, its own legs
    out = _run(tmp_path, "round_eq_regress.sh", plan=False)                               # no sources: refused before any launch
    assert out.returncode == 3 and "no s179 source" in out.stdout
    out = _run(tmp_path / "b", "round_eq_regress.sh", plan=False, ROUND_EQ_S179_CLONE="C:/x")
    assert out.returncode == 3 and "no s168 source" in out.stdout


def test_an_h_port_of_another_bench_is_refused_even_in_the_plan(tmp_path):
    out = _run(tmp_path, "round_eq_new.sh", ROUND_EQ_PORT="49263")
    assert out.returncode == 3 and "another bench's" in out.stdout and "-- [1]" not in out.stdout


# ================================================================================================ the guard
def test_the_dll_stage_reads_the_string_heap():
    s168 = b"junk" + G.MARK_S168.encode("utf-16-le") + b"junk"
    s179 = s168 + G.MARK_S179.encode("utf-16-le")
    s180 = s179 + G.MARK_S180.encode("utf-16-le")
    assert G.dll_stage(b"nothing") == 167
    assert G.dll_stage(s168) == 168 and G.dll_stage(s179) == 179 and G.dll_stage(s180) == 180
    assert G.dll_stage(s179 + G.MARK_S180.encode("ascii")) == 179                   # an ASCII copy is not the string heap


def test_the_markers_are_the_clones_literals():
    clone = Path(os.environ.get("FF9_S180_CLONE") or "C:/gd/FFIX/Memoria/Assembly-CSharp")
    netsync = clone / "Memoria" / "Netsync"
    if not (netsync / "NetSyncGuestMenu.cs").is_file():
        pytest.skip("no s180 clone reachable")
    text = "".join(f.read_text(encoding="utf-8-sig", errors="replace") for f in sorted(netsync.glob("*.cs")))
    if G.S180_TAG not in text:
        pytest.skip("the reachable clone carries no s180 source")
    assert f'"{G.MARK_S180}' in text and f'"{G.MARK_S179}' in text and f'"{G.MARK_S168}' in text


def test_the_proof_diff_lets_only_the_guest_menu_line_move():
    ref = {"world walk selftest": "OK (534 rows, 198 mutants)", "seat bracket selftest": "OK (19 rows, 7 mutants caught)",
           "guest menu selftest": "OK (520 rows, 319 mutants caught)", "diorama seat selftest": "OK (5 rows)",
           "diorama containment selftest": "OK (3 rows)", "main menu refusal selftest": "OK (14 rows)"}
    mv = G.movers("new", (613, 395))
    assert mv == {"guest menu selftest": "OK (613 rows, 395 mutants caught)"} and G.movers("old") == {}
    with pytest.raises(ValueError):
        G.movers("bracket")
    got = dict(ref, **mv)
    assert G.proof_diff(ref, got, mv)[0]
    assert not G.proof_diff(ref, ref, mv)[0]
    assert not G.proof_diff(ref, dict(got, **{"world walk selftest": "OK (536 rows, 200 mutants)"}), mv)[0]
    assert not G.proof_diff(ref, dict(got, **{"seat bracket selftest": "OK (20 rows, 7 mutants caught)"}), mv)[0]
    assert G.MUST_EQUAL == G.SG.MUST_EQUAL


def test_the_sources_moved_on(tmp_path):
    def src(name, tag):
        d = tmp_path / name / "Memoria" / "Netsync"
        d.mkdir(parents=True)
        (d / "NetSyncGuestMenu.cs").write_text(f"// {tag}\n", encoding="utf-8")
        return str(tmp_path / name)
    s168, s179, s180 = src("a", "[ff9mapkit netsync s168]"), src("b", "[ff9mapkit netsync s179]"), src("c", "[ff9mapkit netsync s180]")
    assert G.bad_sources({}) == [] and G.bad_sources({"FF9_S179_CLONE": s179, "FF9_S168_CLONE": s168}) == []
    bad = G.bad_sources({"FF9_S179_CLONE": s180})
    assert len(bad) == 1 and bad[0].startswith("FF9_S179_CLONE names an s180 source")
    assert len(G.bad_sources({"FF9_S168_CLONE": s179})) == 1 and len(G.bad_sources({"FF9_S168_CLONE": s180})) == 1
    assert len(G.bad_sources({"FF9_S179_CLONE": s180, "FF9_S168_CLONE": s180})) == 2


def test_the_lock_edit_and_lockini_restore_byte_exact(tmp_path):
    text = "[Battle]\r\nSpeed = 0\r\nLockEquippedAbilities = 0\r\n[Netsync]\r\nEnabled = 0\r\n"
    new, notes, view = G.lock_edit(text)
    assert view == "1" and "LockEquippedAbilities = 1" in new and "\r\n" in new and notes
    new2, _n, view2 = G.lock_edit("[Netsync]\nEnabled = 0\n")                          # no [Battle]: appended
    assert view2 == "1" and "[Battle]" in new2
    game = tmp_path / "game"
    game.mkdir()
    ini = game / "Memoria.ini"
    original = b"\xef\xbb\xbf" + text.encode("utf-8")
    ini.write_bytes(original)
    seen = tmp_path / "seen.txt"
    probe = [sys.executable, "-c", f"import pathlib; pathlib.Path(r'{seen}').write_bytes(pathlib.Path(r'{ini}').read_bytes())"]
    rc = G.lockini(game, probe, backup_root=tmp_path / "backups")
    assert rc == 0 and ini.read_bytes() == original                                     # put back byte-exact
    during = seen.read_bytes()
    assert during.startswith(b"\xef\xbb\xbf") and b"LockEquippedAbilities = 1" in during
    assert len(list((tmp_path / "backups").iterdir())) == 1
    assert G.game_root("-", {"FF9_GAME": str(game)}) == game and G.game_root("-", {}) == G.DEFAULT_GAME
    assert G.game_root("C:/x", {}) == Path("C:/x")


# ================================================================================================ the GMEQUIP seeder (10.1)
def test_the_gmequip_seeder_has_its_id_name_and_its_own_once_flag():
    import tomllib
    eq = tomllib.loads((RUNNERS / "bench" / "gmequip.field.toml").read_text(encoding="utf-8"))
    assert eq["field"]["id"] == 30817 and eq["field"]["name"] == "GMEQUIP"
    hooks = eq.get("on_entry") or []
    assert len(hooks) == 1 and hooks[0].get("flag") == 14823                           # explicit: the auto band's first bit is GMBAG's
    gmbag = tomllib.loads((REPO / "studies" / "field-coop" / "s168" / "bench" / "gmbag.field.toml").read_text(encoding="utf-8"))
    assert all(h.get("flag") != 14823 for h in gmbag.get("on_entry") or [])
    sys.path.insert(0, str(SCENARIOS))
    sys.path.insert(0, str(REPO / "tools"))
    src = (SCENARIOS / "coop_guest_menu_eq.py").read_text(encoding="utf-8")
    assert '_env_int("COOP_GM_EQ_FIELD", 30817, 1)' in src and 'EQUIP_TOML = "studies/field-coop/s180/bench/gmequip.field.toml"' in src
    # the H busy leg walks to the Merchant: SHOP_AT stands in front of it, on the walkmesh
    npc = next(n for n in eq.get("npc") or [] if n.get("name") == "Merchant")
    m = re.search(r"SHOP_AT = \((-?[\d.]+), (-?[\d.]+)\)", src)
    assert m and float(m.group(1)) == npc["pos"][0] and 0 < npc["pos"][1] - float(m.group(2)) <= 152
