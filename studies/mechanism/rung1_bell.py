"""[[mechanism]], RUNG 1 -- stock 704's east bell door on a `--native` fork, in-game (studies/mechanism/PLAN.md)

Four labs, all deployed by rung1_deploy.py from a fork directory outside the repo -- pass it as MECH_R1_LAB:
  30967 the once lever (sets stock bit 3827, plays animations 0 and 1, hides the bell, opens triangle 212)
  30968 the plain fork (the control: the door stands open)
  30969 the TOGGLE with every Wait cut to 2 ticks (the ON play's settle op beats its stop marker); the endpoint-hold
        reset must clear the stale marker so the way back plays the door shut
  30970 CALIBRATION: 30969 without that reset -- the way back must stop on the stale marker

    set MECH_R1_LAB=<dir>
    py tools/play.py studies/mechanism/rung1_bell.py --label mech-rung1          # from the checkout root

SHOTS ARE TAKEN FROM DETERMINISTIC SPOTS ONLY -- the 704 camera follows the player, so a shot's whole-frame difference
is dominated by where the walk happened to stop (a 10-30u offset moves it 5-25; the door is ~0.4). Either right after
the entrance-510 arrival (506, 1669) with no walking, or at the press spot reached by the SAME walk from that arrival
(its noise floor is a second arrival + walk, so it includes the walk's own spread).

Checks (each can fail, and says how):
  R1-P  the deployed .ebs carry the CURRENT bytes: 30967's pull (with the endpoint resets and the spent-zone end) and
        its replay in Main_Init and after a battle; 30968's Main_Init has no triangle op
  R1-0  30968: the push north reaches triangle 212 with 3827 clear (the defect exists; the instrument sees 212)
  R1-1  30967 before the pull: the same push never reaches 212
  R1-2  Confirm in the lever zone: 3827 reads 1
  R1-3  the push north now exits: field 706 (the triangle opened AND the carried door honoured 3827)
  R1-4  a reload: the arrival shot differs from the pre-pull arrival shot past the noise floor (the replay drew it)
  R1-5  a battle and back: the shot matches the post-pull arrival shot, not the pre-pull one, and the push exits
  R1-T1 30969: the first pull sets 3827 and the door changes (press-spot shots)
  R1-T2 the second pull clears it and the door plays BACK shut -- closer to the before shot than halfway to the ON one
        -- and the push is blocked (despite the stale marker the cut ON play left)
  R1-T3 a third pull opens it again
  CAL-T2 30970 (no reset): the way back must come out WRONG (not back shut) -- else R1-T2 proves nothing
  X     no engine exception over the run
The look of the door animation itself (and the spent zone losing its "!") is the owner's eye.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1] / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit as _pkg  # noqa: E402
assert Path(_pkg.__file__).resolve().parent == (KIT / "ff9mapkit").resolve(), _pkg.__file__

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from ff9mapkit import build as BLD  # noqa: E402
from ff9mapkit.content import mechanism as MECH  # noqa: E402
from ff9mapkit.eb import EbScript, opcodes  # noqa: E402
from ff9mapkit.scene import bgi  # noqa: E402

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
LIVE = GAME / "FF9CustomMap" / "StreamingAssets" / "Assets" / "Resources"
ENTRANCE, ARRIVAL = 510, (506, 1669)
PUSH_FROM = (507, 1650)
ZONE_X, ZONE_Z = (350, 650), (1250, 1550)
PRESS_AT = (500, 1500)             # inside the lever zone, near its north edge (closest to the door)
REGION7_Z = 1828                   # the carried door region: Confirm there softlocks
DOOR_TRI, EXIT_FID, BIT = 212, 706, 3827
SCENE = 67                         # a fight the opening party can flee or win (the after-battle path)
PUSH_FRAMES = 180


def _lab() -> Path:
    lab = os.environ.get("MECH_R1_LAB")
    assert lab, "set MECH_R1_LAB to the fork directory rung1_deploy.py deployed from"
    return Path(lab)


class Fork:
    def __init__(self, fid: int, name: str, toml: str):
        self.fid, self.name = fid, name
        self.project = BLD.FieldProject.load(_lab() / toml)
        self.mechs = BLD.resolve_mechanisms(self.project)
        fbg = f"FBG_N12_{name}"
        self.bgi_file = LIVE / "FieldMaps" / fbg / f"{fbg}.bgi.bytes"
        self.eb_file = LIVE / "CommonAsset" / "EventEngine" / "EventBinary" / "Field" / "us" / f"EVT_{name}.eb.bytes"
        self.M = bgi.BgiWalkmesh.from_file(self.bgi_file)


def _settle(g):
    g.settle()
    g.wait_frames(8)
    return g.settle()


def _go(g, x, z) -> bool:
    for _ in range(3):
        try:
            if g.walk_to(x, z, tolerance=30, strict=False):
                return True
        except Exception as err:                         # noqa: BLE001 -- a basis disagreement: recalibrate
            print(f"[bell] walk_to ({x},{z}): {err} -- recalibrating")
            g.calibrate_axes(recalibrate=True)
    return False


def _buttons(g, want=(0.0, 1.0)) -> tuple:
    """The button (or one vertical + one horizontal pair) whose world direction points closest along ``want``."""
    basis = g.calibrate_axes()
    vert = [("up", basis["v"]), ("down", (-basis["v"][0], -basis["v"][1]))]
    horz = [("right", basis["h"]), ("left", (-basis["h"][0], -basis["h"][1]))]
    best = None
    for vn, vv in vert:
        for hn, hv in horz:
            for combo, vec in (((vn,), vv), ((hn,), hv), ((vn, hn), (vv[0] + hv[0], vv[1] + hv[1]))):
                d = (vec[0] * want[0] + vec[1] * want[1]) / (math.hypot(*vec) or 1.0)
                if best is None or d > best[1]:
                    best = (combo, d)
    return best


def _push(g, f: Fork) -> dict:
    """From PUSH_FROM, hold north PUSH_FRAMES: did any sample stand on triangle 212, the max z, did the field change."""
    btns, dot = _buttons(g)
    _go(g, *PUSH_FROM)
    _settle(g)
    on, zmax, left = False, g.state.player_z, None
    for b in btns:
        g.hold(b, PUSH_FRAMES)
    for _ in range(PUSH_FRAMES // 5 + 8):
        g.wait_frames(5)
        s = g.state
        if s.field_id != f.fid:
            left = s.field_id
            break
        zmax = max(zmax, s.player_z)
        on |= DOOR_TRI in f.M.tris_at(round(s.player_x), round(s.player_z))
    for b in btns:
        g.release(b)
    if left is None:
        _settle(g)
    return {"on212": on, "zmax": round(zmax), "left_to": left, "buttons": "+".join(btns), "cos": round(dot, 2)}


def _arrive(g, f: Fork):
    g.warp(f.fid, entrance=ENTRANCE)
    g.wait_for(lambda s: s.field_id == f.fid and s.control and abs(s.player_x - ARRIVAL[0]) < 40
               and abs(s.player_z - ARRIVAL[1]) < 40, timeout=40.0, what=f"{f.fid}: control at the arrival")
    _settle(g)


def _img(p: Path):
    return np.asarray(Image.open(p).convert("RGB"), dtype=np.int16)


def _diff(a, b) -> float:
    return float(np.abs(a - b).mean())


def _still_shot(g, name):
    """A shot where the player now stands -- no walking (the camera stays where the deterministic spot put it)."""
    _settle(g)
    g.wait_frames(20)
    return _img(g.shot(name))


def _arrive_shot(g, f: Fork, name):
    _arrive(g, f)
    return _still_shot(g, name)


def _at_press(g, f: Fork) -> bool:
    """Arrive, then the SAME walk to the press spot every time; True if he stands inside the lever zone (and south of
    region 7, where a Confirm softlocks)."""
    _arrive(g, f)
    _go(g, *PRESS_AT)
    s = _settle(g)
    return ZONE_X[0] < s.player_x < ZONE_X[1] and ZONE_Z[0] < s.player_z < ZONE_Z[1] and s.player_z < REGION7_Z


def _pull(g, want: int) -> bool:
    """Confirm where he stands -- ONLY if that is inside the lever zone -- and wait for 3827 == ``want``."""
    s = g.state
    if not (ZONE_X[0] < s.player_x < ZONE_X[1] and ZONE_Z[0] < s.player_z < ZONE_Z[1]):
        print(f"[bell] not in the lever zone at ({s.player_x:.0f}, {s.player_z:.0f}) -- not pressing")
        return False
    g.press("confirm", 4)
    try:
        g.wait_for(lambda st: st.flag(BIT) == want and st.control, timeout=15.0, what=f"3827 == {want}, control back")
    except Exception as err:                             # noqa: BLE001 -- the check reports it
        print(f"[bell] pull -> {want}: {err}")
        return False
    _settle(g)
    return True


def _battle_and_back(g, f: Fork) -> bool:
    g.start_battle(SCENE)
    if not g.flee():
        g.fight()
    try:
        g.wait_for(lambda s: s.field_id == f.fid and s.control and not s.in_battle, timeout=90.0,
                   what="back on the fork with control after the battle")
    except Exception as err:                             # noqa: BLE001
        print(f"[bell] no return: {err}")
        return False
    _settle(g)
    return True


def _init_has(data: bytes, op: int) -> bool:
    eb = EbScript.from_bytes(data)
    return any(i.op == op for i in eb.instrs(eb.entry(0).func_by_tag(0)))


def _toggle(g, f: Fork) -> dict:
    """Pull ON, OFF, ON from the press spot, shooting each state from there; the push after the OFF pull."""
    g.flag(BIT, False)
    r = {"in_zone": _at_press(g, f)}
    t0 = _still_shot(g, f"{f.name}-t0")
    r["in_zone"] &= _at_press(g, f)
    r["noise"] = _diff(t0, _still_shot(g, f"{f.name}-t0-repeat"))
    r["on"] = _pull(g, 1)
    t1 = _still_shot(g, f"{f.name}-t1-on")
    r["off"] = _pull(g, 0)
    t2 = _still_shot(g, f"{f.name}-t2-back")
    r["push"] = _push(g, f)
    r["d01"], r["d02"], r["d12"] = _diff(t0, t1), _diff(t0, t2), _diff(t1, t2)
    r["on_shows"] = r["d01"] > max(3 * r["noise"], 0.05)
    r["back_shut"] = r["d02"] < 0.5 * r["d01"]
    r["again"] = _at_press(g, f) and _pull(g, 1)
    t3 = _still_shot(g, f"{f.name}-t3-again")
    r["again_open"] = _diff(t1, t3) < _diff(t0, t3)
    return r


def run(g):
    M = Fork(30967, "BELL704M", "mech.field.toml")
    P = Fork(30968, "BELL704P", "plain.field.toml")
    T = Fork(30969, "BELL704T", "toggle.field.toml")
    C = Fork(30970, "BELL704C", "togglecal.field.toml")
    (m,) = M.mechs
    data = M.eb_file.read_bytes()
    eb = EbScript.from_bytes(data)
    f0, f10 = eb.entry(0).func_by_tag(0), eb.entry(0).func_by_tag(10)
    replay = MECH.replay_block(m)
    init, handler = data[f0.abs_start:f0.abs_end], data[f10.abs_start:f10.abs_end] if f10 else b""
    retire_end = (MECH._region.if_block(MECH._region.cond_truthy(MECH.FLAG_CLASS, BIT), opcodes.terminate_entry(255)))
    g.check(m.flag == BIT and m.open_tris == [DOOR_TRI] and MECH.fire_body(m) in data and retire_end in data
            and replay in init and opcodes.wait(2) + replay in handler,
            "R1-P: 30967 carries the current pull (endpoint resets, the spent zone's end) and replays the door",
            f"init {init[:64].hex()} handler {handler.hex()}")
    g.check(not _init_has(P.eb_file.read_bytes(), MECH.ENABLE_PATH_TRIANGLE),
            "R1-P: 30968 (the plain fork) has no triangle op in Main_Init -- the control is today's fork")
    (tm,), (cm,) = T.mechs, C.mechs
    g.check(bytes([MECH.SET_TILE_ANIMATION_PAUSE]) in T.eb_file.read_bytes()
            and opcodes.wait(2) in T.eb_file.read_bytes() and tm.mode == "toggle" and cm.mode == "toggle",
            "R1-P: 30969 is the cut-wait toggle WITH the endpoint resets")

    mark = g.log_mark()
    g.newgame()
    g.no_encounters(True)
    g.watch(BIT)
    print("[bell] booster state is not published -- the cut-wait labs stand in for it")

    # R1-0: the control
    _arrive(g, P)
    r = _push(g, P)
    g.check(r["on212"] and r["left_to"] is None and g.state.flag(BIT) == 0,
            "R1-0: on the plain fork the push walks onto triangle 212 (the door stands open; the instrument sees it)",
            str(r))

    # R1-1: the fork, before the pull
    s0 = _arrive_shot(g, M, "bell-s0")
    noise = _diff(s0, _arrive_shot(g, M, "bell-s0-repeat"))
    r = _push(g, M)
    g.check(not r["on212"] and r["left_to"] is None, "R1-1: before the pull the push never reaches triangle 212", str(r))

    # R1-2 / R1-3: the pull, then the door opens onto 706
    inz = _at_press(g, M)
    ok = inz and _pull(g, 1)
    g.check(ok and g.state.flag(BIT) == 1, "R1-2: Confirm in the lever zone sets 3827",
            f"in zone {inz} flag {g.state.flag(BIT)}")
    r = _push(g, M)
    g.check(r["left_to"] == EXIT_FID, "R1-3: the push north now exits to 706", str(r))

    # R1-4: a reload draws it open
    s1 = _arrive_shot(g, M, "bell-s1")
    change = _diff(s0, s1)
    g.check(change > max(3 * noise, 0.05), "R1-4: after a reload the door area differs from before the pull",
            f"change {change:.3f} noise {noise:.3f}")

    # R1-5: a battle and back keeps it
    _arrive(g, M)
    back = _battle_and_back(g, M)
    s2 = _still_shot(g, "bell-s2-battle") if back else None
    r = _push(g, M) if back else {}
    ok = back and _diff(s1, s2) < _diff(s0, s2) and r.get("left_to") == EXIT_FID
    g.check(ok, "R1-5: after a battle the scene matches the post-pull shot and the push exits",
            f"back {back} push {r}" + (f" vs after {_diff(s1, s2):.3f} vs before {_diff(s0, s2):.3f}" if back else ""))

    # R1-T: the cut-wait toggle, and its calibration
    t = _toggle(g, T)
    g.check(t["in_zone"] and t["on"] and t["on_shows"], "R1-T1: 30969's first pull sets 3827 and the door changes",
            str({k: (round(v, 3) if isinstance(v, float) else v) for k, v in t.items()}))
    g.check(t["off"] and t["back_shut"] and not t["push"]["on212"] and t["push"]["left_to"] is None,
            "R1-T2: the second pull clears it, the door plays BACK shut despite the cut ON play, the push is blocked",
            f"d(t0,t2) {t['d02']:.3f} vs d(t0,t1) {t['d01']:.3f}, push {t['push']}")
    g.check(t["again"] and t["again_open"], "R1-T3: a third pull opens it again")
    c = _toggle(g, C)
    ran = c["in_zone"] and c["on"] and c["off"] and c["on_shows"]
    g.check(ran and not c["back_shut"],
            "CAL-T2: 30970 (no endpoint reset) -- the way back comes out WRONG (the stale marker stops it)",
            f"ran {ran} d(t0,t2) {c['d02']:.3f} vs d(t0,t1) {c['d01']:.3f} -- if it came back shut here, the cut "
            f"wait left no stale marker and R1-T2 proves nothing")

    exc = g.exceptions_since(mark)
    g.check(not exc, "X: no engine exception over the run", "; ".join(str(e)[:160] for e in exc[:4]))
