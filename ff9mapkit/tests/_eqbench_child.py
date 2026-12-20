"""[ff9mapkit netsync s180] The child process of tests/test_coop_guest_menu_eq_bench.py: runs coop_guest_menu_eq.py (and, for GM2-REGRESS's
offline half, coop_guest_menu.py / coop_guest_menu_sa.py) through the REAL harness Session on fakegame's s180 stand-in. Reads a JSON
{"runs": {name: run}} on stdin and prints "@@" + {name: {red, all, detail, sent}}. Never listens, never reads the real install: the game
root is a fresh temp dir with its own DictionaryPatch / Memoria.ini / Memoria.log.

    py tests/_eqbench_child.py <scenarios dir> <tools dir> <kit dir>  < runs.json
"""
import json
import os
import pathlib
import sys
import tempfile

scen, tools, kit = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, tools)
sys.path.insert(0, kit)
sys.path.insert(0, scen)
from harness import Session                       # noqa: E402
from harness import fakegame as FG                # noqa: E402
from harness import battlewire as BW              # noqa: E402

NO = BW.EQ_NO_ITEM
SENT = []
#: the stand-in's bench party after its "GMEQUIP" (FAKE_EQ_ITEMS' ids): Zidane, Vivi (M), Garnet (the Moonstone), Steiner (C: an SA 5 to
#: toggle, the Desert Boots worn)
PARTY = [
    {"char": 0, "name": "Zidane", "equip": [1, 10, 20, 30, NO]},
    {"char": 1, "name": "Vivi", "equip": [3, 10, NO, 30, NO]},
    {"char": 2, "name": "Garnet", "equip": [1, NO, NO, 31, FG.FAKE_EQ_MOONSTONE]},
    {"char": 3, "name": "Steiner", "equip": [2, 10, NO, 31, 40]},
]
BAG = [[236, 2], [11, 1], [21, 1], [40, 1], [30, 99], [2, 1]]


def root(ini):
    t = pathlib.Path(tempfile.mkdtemp(prefix="gmeqb_"))
    (t / "x64").mkdir()
    (t / "x64" / "FF9.exe").write_bytes(b"MZ")
    (t / "Memoria.log").write_text("fake log\n", encoding="utf-8")
    (t / "FF9CustomMap").mkdir()
    (t / "FF9CustomMap" / "DictionaryPatch.txt").write_text(
        "FieldScene 30801 31 JOURNAL JOURNAL 30801\nFieldScene 30602 31 LOCKT2 LOCKT2 30602\nFieldScene 30816 31 GMBAG GMBAG 30816\n"
        "FieldScene 30817 31 GMEQUIP GMEQUIP 30817\n", encoding="utf-8")
    (t / "Memoria.ini").write_text(ini, encoding="utf-8")
    return t


def seed(f):
    """The stand-in's GMEQUIP: the four members' gear and the bag (the real seeder's shapes, FAKE_EQ_ITEMS' ids)."""
    base = next(m for m in f.save_party if m is not None)
    f.save_party = [dict(base, char=p["char"], name=p["name"], equip=list(p["equip"]), sa=[5] if p["char"] == 3 else [],
                         pa=list(base["pa"]), abils=list(base["abils"])) for p in PARTY]
    f._gm_state["bag"] = [list(r) for r in BAG]


def fake_for(t, run):
    f = FG.FakeGame(t, fps=120, render_fps=120.0, walkmesh=(-2000.0, -3000.0, 2000.0, 2000.0))
    f.world_walk_pieces = tuple(FG.FAKE_WORLD_WALK_S167_PIECES)
    stage = run.get("stage", 180)
    if stage >= 180:
        FG.guest_menu_eq_stand_in(f, faults=tuple(run.get("faults", ())), sa_faults=tuple(run.get("sa_faults", ())))
    elif stage >= 179:
        FG.guest_menu_sa_stand_in(f, faults=tuple(run.get("sa_faults", ())))
    f.swap_qpc = None
    if run.get("view_only") is not None:
        f.gm_eq_view_only_chars = set(run["view_only"])
    real_ns = f._netsync

    def ns(args, _real=real_ns):
        a0 = str(args[0]).lower() if args else ""
        if a0 == "__eqpress":
            return eqpress(f, str(args[1]), str(args[2]), int(args[3]))
        if a0 == "__sapress":
            return sapress(f, int(args[1]))
        if a0 == "guestmenu":
            SENT.append(" ".join(str(a) for a in args))
        _real(args)
    f._netsync = ns
    return f


def _member_at(f, slot):
    g = f._gm
    if g["rec"] is None or g["frame"] is None:
        raise RuntimeError("not seated")
    m = (list(g["frame"]["party"]) + [None] * 4)[slot]
    if m is None:
        raise RuntimeError(f"no member at bench slot {slot}")
    return int(m["char"])


def eqpress(f, name, site, slot):
    """THE STAND-IN'S PRESS SEAM: PRESSES[name] on gm_eq_press (the vectors the in-game plan's stock body would write)."""
    char = _member_at(f, slot)
    cur = [int(v) for v in f._gm_sa_member(char)["equip"]]
    after, reequip, stale = list(cur), None, False
    if name in ("E1", "STALEROW"):
        after[4] = 40
        stale = name == "STALEROW"
    elif name in ("OFF", "WAIT_C"):
        after[1] = NO
    elif name in ("WAIT_D", "WAIT_CB"):                                 # [ff9mapkit netsync s180] GM2-WAIT's in-place body Offs (D, then C)
        after[3] = NO
    elif name in ("WAIT_C2", "MOON_OFF"):                               # WAIT_C2: C's Optimize at E3 (it must WAIT: any vector does)
        after[4] = NO
    elif name == "MOON_ON":
        after[4] = FG.FAKE_EQ_MOONSTONE
    elif name == "SWAP":
        after[1] = 11
    elif name == "OPT":                                                  # EquipStrongest over what the seated bag still holds
        bag = f._gm_state["bag"]
        for s, ids in ((1, (11, 10)), (2, (21,)), (4, (40,))):
            pick = next((i for i in ids if cur[s] == i or BW.eq_bag_live(bag, i) > 0), None)
            if pick is not None:
                after[s] = pick
    elif name == "ABIL":                                                 # A = Steiner (review bench-2): two slots, nothing stripped -- the
        # stand-in's own ids (in game one slot: his wrist <- Bronze Gloves, ability_optimize); two keep batch_partial's falsifier live
        after[1], after[2] = 11, 21
    elif name == "SAMEROW":
        reequip = 3
    off_slot = {"OFF_EMPTY": 2, "OFF_WEAPON": 0}.get(name)                       # the plans' Off rows: the wrist (empty), the weapon
    f.gm_eq_press(char, after, site=site, stale_row=stale, reequip=reequip, off_slot=off_slot)


def sapress(f, slot):
    char = _member_at(f, slot)
    m = f._gm_sa_member(char)
    on = m is not None and 5 in (m.get("sa") or [])
    f.gm_sa_press(char, add=() if on else (5,), remove=(5,) if on else (), site=BW.GM_CENSUS_A1)


def rows_of(checks):
    rows = [(r["what"].split(":")[0], bool(r["ok"]), r["detail"][:1600]) for r in checks]
    return {"red": sorted(c for c, ok, _d in rows if not ok), "all": [c for c, _ok, _d in rows], "detail": {c: d for c, _ok, d in rows}}


def seam_press(GM, cb, op):
    def press(g, ctx, *args):
        before = GM.snap(g.state)
        ok, why = cb.try_ns(g, *op(*args))
        g.wait_frames(4)
        after = GM.snap(g.state)
        fwd = GM._d(before, after, "eq", "sent") == 1 or GM._d(before, after, "sa", "sent") == 1
        line = (GM._n(after, "line", default={}) or {}).get("text")
        return {"reached": ok, "forwarded": fwd, "why": why, "before": before, "after": after, "line": line, "trail": []}
    return press


def solo(run):
    for k in [k for k in os.environ if k.startswith("COOP_")] + ["FF9_S166_CLONE", "FF9_S167_CLONE", "FF9_S168_CLONE", "FF9_S179_CLONE",
                                                                 "FF9_S180_CLONE"]:
        os.environ.pop(k, None)
    os.environ.update(run.get("env", {}))
    which = run.get("scenario", "eq")
    if which == "eq":
        os.environ["COOP_EQ_LEG"] = run.get("legs", "loop")
        if run.get("standin", True):
            os.environ["COOP_EQ_STANDIN"] = "1"
        if run.get("lever"):
            os.environ["COOP_EQ_LEVER"] = run["lever"]
    elif which == "sa":
        os.environ["COOP_SA_LEG"] = run.get("legs", "loop")
    else:
        os.environ["COOP_GM_LEG"] = run.get("legs", "proof")
        if run.get("lever"):
            os.environ["COOP_GM_LEVER"] = run["lever"]
    for name in ("coop_guest_menu_eq", "coop_guest_menu_sa", "coop_guest_menu"):
        sys.modules.pop(name, None)
    import coop_guest_menu as GM
    import coop_guest_menu_sa as SA
    import coop_guest_menu_eq as EQ
    cb = GM.cb
    for k, v in dict(OPEN_S=4.0, CLOSE_S=5.0, SEL_S=0.6, STEP_S=0.6, HOLD_S=0.3, SAVE_S=0.5, TALK_S=1.0, EXIT_S=4.0, CFG_S=3.0).items():
        setattr(GM, k, v)
    t = root(run.get("ini", "[Netsync]\nEnabled = 0\nFollowHost = 1\n"))
    f = fake_for(t, run)
    EQ.eq_press = seam_press(GM, cb, lambda name: ("__eqpress", name, EQ.PRESSES[name][0], EQ.PRESSES[name][1]))
    EQ.sa_press_at = seam_press(GM, cb, lambda slot: ("__sapress", slot))
    EQ.sa_press_here = seam_press(GM, cb, lambda slot: ("__sapress", slot))           # [ff9mapkit netsync s180] GM2-WAIT's in-place A1
    SA.sa_press = seam_press(GM, cb, lambda site: ("__sapress", 0))
    def read_own_equip(g, ctx):
        # [ff9mapkit netsync s180] the real read is an autosave by a warp, and a FORCED selftest role (FollowHost=1 copied from the ini,
        # NetSyncClient.cs:15583 -> SuppressEncounters :4386 -> EventEngine.cs:677 noSave) writes none: a read after the force is red here too
        if f.netsync.get("forced"):
            return {}, (f"own_equip: the warp into {ctx.get('field')} wrote no fresh autosave within 8s (the stand-in: a forced selftest "
                        "role with FollowHost=1 refuses the autosave)")
        return {int(m["char"]): list(m["equip"]) for m in f.save_party if m is not None}, ""
    EQ.read_own_equip = read_own_equip
    real_seed = EQ.seed_equip

    def seed_equip(g, *, back_to):
        note = real_seed(g, back_to=back_to)
        seed(f)
        return note
    EQ.seed_equip = seed_equip

    def wide(g, ctx):
        c = _member_at_host(f, EQ.M_SLOT)
        p = _host_of(f, c)
        cur = [int(v) for v in p["equip"]]
        p["equip"][3] = cur[3] + 65536
        after = list(cur)
        after[4] = 40
        return {"char": c, "before": cur, "after": after}

    def capa(g, ctx):
        c = _member_at_host(f, EQ.M_SLOT)
        p = _host_of(f, c)
        p["capa"], p["max_capa"], p["basis_capa"] = 4, 9, 20
        cur = [int(v) for v in p["equip"]]
        after = list(cur)
        after[2] = 20                                       # the Wrist: no copy in the bench bag (check off owned: the remove twin 0)
        return {"char": c, "before": cur, "after": after, "capa": lambda: (p["capa"], p["max_capa"])}
    EQ.standin_wide, EQ.standin_capa = wide, capa
    cb.CALIBRATE = bool(run.get("cal"))
    g = Session(game_path=t, run_dir=t / "run", save_dir=t / "player-saves", pid_probe=lambda: [],
                launcher=lambda exe, f=f: f.start(), boot_timeout=15.0, verbose=False)
    g._booted_once = True
    with g:
        {"eq": EQ, "sa": SA, "gm": GM}[which].run(g)
        out = rows_of(list(g.checks))
    out["sent"] = list(SENT)
    return out


def _member_at_host(f, slot):
    return int((list(f._gm["frame"]["party"]) + [None] * 4)[slot]["char"])


def _host_of(f, c):
    return next(p for p in f._gm_sa["bench_host"] if p is not None and p["index"] == c)


if __name__ == "__main__":
    doc = json.loads(sys.stdin.read() or "{}")
    results = {}
    for name, run in doc.get("runs", {}).items():
        SENT.clear()
        try:
            results[name] = solo(run)
        except Exception:                                # noqa: BLE001 - one run's crash is that run's verdict, named
            import traceback
            results[name] = {"red": ["CHILD-CRASH"], "all": [], "detail": {"CHILD-CRASH": traceback.format_exc()[-3000:]}, "sent": []}
    print("@@" + json.dumps(results))
