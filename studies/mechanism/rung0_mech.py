"""[[mechanism]], RUNG 0 -- a lever that lowers a bridge, in-game: the pull, the reload, the battle return
(studies/mechanism/PLAN.md)

Bench 30965 (bench/mech0.field.toml): three lanes running north (+z). The WEST lane's gap band (z -900..-700) is closed
until the lever (a [[choice]] in the east lane) pulls the `bridge` mechanism, which opens it, hides the CYAN gap overlay
and shows the MAGENTA bridge overlay; the MIDDLE lane's identical band is always open (the reach control) under a
YELLOW witness overlay. Calibration copy 30966 (bench/mech0calib.field.toml, deployed by calib_deploy.py) is the same
field with Main_Init closing the gap UNCONDITIONALLY and no after-battle replay.

    py tools/play.py studies/mechanism/rung0_mech.py --label mech-rung0          # from the checkout root

Checks (each can fail, and says how):
  P1  the deployed .bgi == resolve_walkmesh(project); the mechanism opens exactly the west gap band's triangles, and
      neither the spawn nor the lever zone stands on one
  P2  the deployed .eb: 30965's Main_Init carries the flag-gated replay (after [behavior]'s own resets) and its
      after-battle handler Wait(2) + the replay; 30966's Main_Init the unconditional OFF state, its handler no replay
  P3  the instrument: the yellow witness counts in the arrival shot, and a repeat shot agrees (its noise floor)
  A0  before the pull: flag 0, cyan present, magenta absent
  A1  pushing north up the WEST lane never reaches the gap (PTRI never a gap triangle, z stays south of it)
  A2  the same push up the MIDDLE lane crosses its band (the push had the reach, so A1 measured the gap)
  A3  "Leave it" at the lever: the flag stays 0, cyan stays
  B1  "Pull": the flag reads 1, magenta present, cyan absent
  B2  the west push now crosses the gap
  C1  a proven reload (from north of the band, back at spawn) with the flag set: magenta only, the push crosses
  C2  the flag cleared by hand, a proven reload: cyan only, the push is blocked
  D1  flag set, a battle and back: magenta only, the push crosses (the after-battle replay of ON)
  D2  a fresh party, flag clear, a battle and back: cyan only, the push is blocked (the replay of OFF)
  CAL-C1  30966: pull, then a proven reload -- the state must come back WRONG (cyan, blocked) or C1 proves nothing
  CAL-D2  30966: flag clear, a battle and back -- the gap must come back WRONG (magenta shows or the push crosses)
  X   no engine exception in either log over the run (a bad overlay / triangle index throws)
"""
from __future__ import annotations

import re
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
SCENE = 67                                    # a fight the opening party can flee or win
GAP_Z = (-900, -700)
WEST_X, MID_X = -813, 0
START_Z = -1450
SPAWN = (-813, -1500)
LEVER = (800, -1500)
OFF_SPAWN = (MID_X, -1000)                    # where a reload starts from, so landing at spawn proves it happened
PUSH_FRAMES = 150
HUES = {"cyan": (0, 255, 255), "magenta": (255, 0, 255), "yellow": (255, 255, 0)}
TOL = 60


class Bench:
    def __init__(self, toml: str, fid: int, name: str):
        self.path = HERE / "bench" / toml
        self.fid, self.name = fid, name
        self.project = BLD.FieldProject.load(self.path)
        (self.mech,) = BLD.resolve_mechanisms(self.project)
        self.bit = self.mech.flag
        fbg = f"FBG_N11_{name}"
        self.bgi_file = LIVE / "FieldMaps" / fbg / f"{fbg}.bgi.bytes"
        self.eb_file = LIVE / "CommonAsset" / "EventEngine" / "EventBinary" / "Field" / "us" / f"EVT_{name}.eb.bytes"
        self.M = bgi.BgiWalkmesh.from_file(self.bgi_file)
        wv = self.M.world_verts()

        def cen(t):
            return (sum(wv[v][0] for v in t.vtx) / 3, sum(wv[v][2] for v in t.vtx) / 3)
        self.gap = {i for i, t in enumerate(self.M.tris) if -1220 < cen(t)[0] < -407 and GAP_Z[0] < cen(t)[1] < GAP_Z[1]}
        self.mid_band = {i for i, t in enumerate(self.M.tris)
                         if -407 < cen(t)[0] < 407 and GAP_Z[0] < cen(t)[1] < GAP_Z[1]}
        self.header = re.search(r"== (.+?) ==", self.project.raw["behavior"]["hud"][0]["text"]).group(1)


def _hud(st, b: Bench) -> dict | None:
    for text in st.texts:
        if b.header in text:
            got = {k: int(v) for k, v in re.findall(r"(?m)^(PTRI)\s+(-?\d+)", text)}
            if got:
                return got
    return None


def _settle(g):
    g.settle()
    g.wait_frames(8)
    return g.settle()


def _go(g, x, z):
    for _ in range(3):
        try:
            g.walk_to(x, z, tolerance=40, strict=False)
            return
        except Exception as err:                         # noqa: BLE001 -- a basis disagreement: recalibrate
            print(f"[mech0] walk_to ({x},{z}): {err} -- recalibrating")
            g.calibrate_axes(recalibrate=True)


def _north_button(g) -> str:
    basis = g.calibrate_axes()
    cands = [("up", basis["v"]), ("down", (-basis["v"][0], -basis["v"][1])),
             ("right", basis["h"]), ("left", (-basis["h"][0], -basis["h"][1]))]
    name, vec = max(cands, key=lambda c: c[1][1])
    assert vec[1] > 0.7, f"no button walks +z here: {basis}"
    return name


def _push(g, b: Bench, x) -> tuple:
    """Stand at (x, START_Z), hold the +z button PUSH_FRAMES and sample: (max z, the PTRI set seen)."""
    _go(g, x, START_Z)
    _settle(g)
    btn = _north_button(g)
    _go(g, x, START_Z)
    _settle(g)
    seen, zmax = set(), g.state.player_z
    g.hold(btn, PUSH_FRAMES)
    for _ in range(PUSH_FRAMES // 6 + 6):
        g.wait_frames(6)
        s = g.state
        zmax = max(zmax, s.player_z)
        h = _hud(s, b)
        if h:
            seen.add(h["PTRI"])
    g.release(btn)
    _settle(g)
    return zmax, seen


def _blocked(zmax, seen, b):
    return zmax < GAP_Z[0] and not (seen & b.gap)


def _crossed(zmax, seen, b):
    return zmax > GAP_Z[1] + 80 and bool(seen & b.gap)


def _hues(path: Path) -> dict:
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)
    return {k: int((np.abs(a - np.array(rgb, dtype=np.int16)).max(axis=2) <= TOL).sum()) for k, rgb in HUES.items()}


def _look(g, b: Bench, name: str) -> dict:
    """The hue counts from one standing spot (the middle lane, south of the bands -- both bands in view)."""
    _go(g, MID_X, START_Z)
    _settle(g)
    g.wait_frames(10)
    return _hues(g.shot(name))


class Judge:
    """Present / absent against the yellow witness of the same shot (P3 calibrates it)."""

    def __init__(self):
        self.floor = None

    def present(self, h, k):
        return h[k] >= 0.25 * max(1, h["yellow"])

    def absent(self, h, k):
        return h[k] <= max(30, 0.03 * h["yellow"])

    def shows(self, h, on: bool) -> bool:
        """ON: magenta only; OFF: cyan only (and the witness in view)."""
        a, b = ("magenta", "cyan") if on else ("cyan", "magenta")
        return h["yellow"] >= 300 and self.present(h, a) and self.absent(h, b)


def _flag(g, b: Bench):
    return g.state.flag(b.bit)


def _lever(g, b: Bench, option: str) -> bool:
    _go(g, *LEVER)
    _settle(g)
    # not g.interact(): the bench's own [behavior.hud] window is always open, and interact() refuses to credit a press
    # while any box is up -- press and wait for the CHOICE instead (studies/sims' _open_menu shape)
    for _ in range(3):
        g.press("confirm", 4)
        try:
            g.wait_for(lambda s: s.choice is not None, timeout=3.0, what="the lever's menu")
            break
        except Exception:                                # noqa: BLE001 -- retried, then reported
            continue
    else:
        print("[mech0] the lever did not respond")
        return False
    got = g.choose_landed(g.option_index(option))
    print(f"[mech0] pick {option!r}: {got.get('landed')} after {got.get('confirms')} confirm(s) {got.get('why') or ''}")
    g.wait_for(lambda s: s.choice is None and s.control, timeout=15, what="control back after the lever")
    _settle(g)
    return True


def _reload(g, b: Bench) -> bool:
    """A PROVEN reload: start north of spawn, re-warp to the same field, require the player back at spawn."""
    _go(g, *OFF_SPAWN)
    _settle(g)
    g.warp(b.fid)
    try:
        g.wait_for(lambda s: s.field_id == b.fid and s.control and abs(s.player_x - SPAWN[0]) < 40
                   and abs(s.player_z - SPAWN[1]) < 40, timeout=30.0, what="the reload landed at spawn")
        g.wait_for(lambda s: _hud(s, b) is not None, timeout=30.0, what="the HUD after the reload")
    except Exception as err:                             # noqa: BLE001
        print(f"[mech0] reload: {err}")
        return False
    _settle(g)
    return True


def _battle_and_back(g, b: Bench) -> bool:
    g.start_battle(SCENE)
    if not g.flee():
        g.fight()
    try:
        g.wait_for(lambda s: s.field_id == b.fid and s.control and not s.in_battle, timeout=90.0,
                   what="back on the bench with control after the battle")
        g.wait_for(lambda s: _hud(s, b) is not None, timeout=30.0, what="the HUD after the battle")
    except Exception as err:                             # noqa: BLE001
        print(f"[mech0] no return: {err}")
        return False
    _settle(g)
    return True


def _fresh(g, b: Bench):
    g.soft_reset()
    g.newgame()
    g.no_encounters(True)
    g.watch(b.bit)
    g.warp(b.fid)
    g.wait_for(lambda s: s.field_id == b.fid and _hud(s, b) is not None, timeout=30.0, what=f"the {b.name} HUD")
    _settle(g)


def _preflight(g, b: Bench, fixed: bool) -> None:
    built = bgi.BgiWalkmesh.from_bytes(BLD.resolve_walkmesh(b.project, None, []))
    g.check(b.bgi_file.read_bytes() == built.to_bytes(), f"P1: {b.fid}'s deployed .bgi == resolve_walkmesh(project)")
    picked = set(b.mech.open_tris)
    on_spawn, on_lever = set(b.M.tris_at(*SPAWN)), set(b.M.tris_at(*LEVER))
    g.check(picked == b.gap and len(picked) == 2 and on_spawn and on_lever and not (on_spawn | on_lever) & picked,
            f"P1: {b.fid}'s mechanism opens exactly the west gap band's triangles, clear of spawn and lever",
            f"open {sorted(picked)} gap {sorted(b.gap)} spawn tri {on_spawn} lever tri {on_lever}")
    data = b.eb_file.read_bytes()
    eb = EbScript.from_bytes(data)
    f0, f10 = eb.entry(0).func_by_tag(0), eb.entry(0).func_by_tag(10)
    init = data[f0.abs_start:f0.abs_end]
    handler = data[f10.abs_start:f10.abs_end] if f10 else b""
    replay, off = MECH.replay_block(b.mech), MECH.settle(b.mech, False)
    g.check(MECH.fire_body(b.mech) in data, f"P2: {b.fid}'s .eb carries the CURRENT pull (a stale deploy fails here)")
    if fixed:
        g.check(replay in init and opcodes.wait(2) + replay in handler,
                f"P2: {b.fid}'s Main_Init carries the flag-gated replay and the after-battle handler replays it",
                f"init={init[:48].hex()} handler={handler.hex()}")
    else:
        g.check(off in init and replay not in init and replay not in handler and f10 is not None,
                f"P2: {b.fid} (calibration) closes the gap unconditionally and has no after-battle replay",
                f"init={init[:48].hex()} handler={handler.hex()}")


def run(g):
    A = Bench("mech0.field.toml", 30965, "MECH0")
    C = Bench("mech0calib.field.toml", 30966, "MECH0C")
    J = Judge()
    _preflight(g, A, True)
    _preflight(g, C, False)
    mark = g.log_mark()
    g.newgame()
    g.no_encounters(True)
    g.watch(A.bit)
    g.warp(A.fid)
    g.wait_for(lambda s: _hud(s, A) is not None, timeout=30.0, what="the MECH 0 HUD")
    _settle(g)

    # --- P3 + A: before the pull
    h0 = _look(g, A, "mech0-a0")
    h0b = _hues(g.shot("mech0-a0-repeat"))
    g.check(h0["yellow"] >= 300 and abs(h0["yellow"] - h0b["yellow"]) <= 0.1 * h0["yellow"],
            "P3: the yellow witness is counted, and a repeat shot agrees", f"{h0} / repeat {h0b}")
    g.check(_flag(g, A) == 0 and J.shows(h0, False), "A0: before the pull -- flag 0, cyan only",
            f"flag {_flag(g, A)} hues {h0}")
    zmax, seen = _push(g, A, WEST_X)
    g.check(_blocked(zmax, seen, A), "A1: the push up the WEST lane never reaches the closed gap",
            f"max z {zmax:.0f} (gap starts {GAP_Z[0]}), PTRI seen {sorted(seen)}, gap tris {sorted(A.gap)}")
    zmax, seen = _push(g, A, MID_X)
    g.check(zmax > GAP_Z[1] + 80 and bool(seen & A.mid_band),
            "A2: the same push up the MIDDLE lane crosses its band (the push had the reach)",
            f"max z {zmax:.0f}, PTRI seen {sorted(seen)}, middle-band tris {sorted(A.mid_band)}")
    ok = _lever(g, A, "Leave it")
    h = _look(g, A, "mech0-a3")
    g.check(ok and _flag(g, A) == 0 and J.shows(h, False), "A3: \"Leave it\" leaves it -- flag 0, cyan only",
            f"responded {ok} flag {_flag(g, A)} hues {h}")

    # --- B: the pull
    ok = _lever(g, A, "Pull")
    h = _look(g, A, "mech0-b1")
    g.check(ok and _flag(g, A) == 1 and J.shows(h, True), "B1: \"Pull\" -- flag 1, magenta only",
            f"responded {ok} flag {_flag(g, A)} hues {h}")
    g.shot("mech0-b1-wide")
    zmax, seen = _push(g, A, WEST_X)
    g.check(_crossed(zmax, seen, A), "B2: the west push now crosses the gap", f"max z {zmax:.0f}, PTRI {sorted(seen)}")

    # --- C: the reload replays both states
    back = _reload(g, A)
    h = _look(g, A, "mech0-c1") if back else {}
    zmax, seen = _push(g, A, WEST_X) if back else (0, set())
    g.check(back and _flag(g, A) == 1 and J.shows(h, True) and _crossed(zmax, seen, A),
            "C1: a proven reload with the flag set -- magenta only, the push crosses",
            f"reloaded {back} flag {_flag(g, A)} hues {h} max z {zmax:.0f} PTRI {sorted(seen)}")
    g.flag(A.bit, False)
    back = _reload(g, A)
    h = _look(g, A, "mech0-c2") if back else {}
    zmax, seen = _push(g, A, WEST_X) if back else (0, set())
    g.check(back and _flag(g, A) == 0 and J.shows(h, False) and _blocked(zmax, seen, A),
            "C2: the flag cleared, a proven reload -- cyan only, the push is blocked",
            f"reloaded {back} flag {_flag(g, A)} hues {h} max z {zmax:.0f} PTRI {sorted(seen)}")

    # --- D1: the after-battle replay of ON
    g.flag(A.bit, True)
    back = _reload(g, A)
    back = back and _battle_and_back(g, A)
    h = _look(g, A, "mech0-d1") if back else {}
    zmax, seen = _push(g, A, WEST_X) if back else (0, set())
    g.check(back and J.shows(h, True) and _crossed(zmax, seen, A),
            "D1: flag set, a battle and back -- magenta only, the push crosses",
            f"back {back} flag {_flag(g, A)} hues {h} max z {zmax:.0f} PTRI {sorted(seen)}")

    # --- D2: the after-battle replay of OFF, on a FRESH party (a second fight on one party once ended in a Game Over)
    _fresh(g, A)
    back = _battle_and_back(g, A)
    h = _look(g, A, "mech0-d2") if back else {}
    zmax, seen = _push(g, A, WEST_X) if back else (0, set())
    g.check(back and _flag(g, A) == 0 and J.shows(h, False) and _blocked(zmax, seen, A),
            "D2: a fresh party, flag clear, a battle and back -- cyan only, the push is blocked",
            f"back {back} flag {_flag(g, A)} hues {h} max z {zmax:.0f} PTRI {sorted(seen)}")

    # --- CALIBRATION on 30966: each must come back WRONG, or its main check proved nothing
    _fresh(g, C)
    ok = _lever(g, C, "Pull")
    back = ok and _reload(g, C)
    h = _look(g, C, "mech0c-c1") if back else {}
    zmax, seen = _push(g, C, WEST_X) if back else (0, set())
    c1 = J.shows(h, True) and _crossed(zmax, seen, C)
    g.check(back and _flag(g, C) == 1 and not c1,
            "CAL-C1: 30966 (no flag read on entry) -- after the pull and a reload the state comes back WRONG",
            f"ran {back} flag {_flag(g, C)} hues {h} max z {zmax:.0f} PTRI {sorted(seen)} -- if C1's condition "
            f"held here, the reload did not reset the scene and C1 proves nothing")
    g.flag(C.bit, False)
    back = _reload(g, C)
    back = back and _battle_and_back(g, C)
    h = _look(g, C, "mech0c-d2") if back else {}
    zmax, seen = _push(g, C, WEST_X) if back else (0, set())
    d2 = J.shows(h, False) and _blocked(zmax, seen, C)
    g.check(back and not d2,
            "CAL-D2: 30966 (no after-battle replay) -- after a battle the gap comes back WRONG",
            f"ran {back} hues {h} max z {zmax:.0f} PTRI {sorted(seen)} -- if D2's condition held here, the battle "
            f"did not reset the scene and D2 proves nothing")

    exc = g.exceptions_since(mark)
    g.check(not exc, "X: no engine exception over the run", "; ".join(str(e)[:160] for e in exc[:4]))
