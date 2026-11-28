"""WALKMESH TRIANGLE ATTRIBUTES, RUNG 0 -- a door strip in-game, and after a battle  (studies/walkmesh-attrs/PLAN.md)

Bench 30913 (bench/tri0.field.toml): three lanes running north (+z); the WEST lane's strip band (z -900..-700) is closed
to the player by a [[surface]] row, the MIDDLE lane's identical band is open (the control). Calibration copy 30914
(bench/tri0calib.field.toml, deployed by calib_deploy.py) is the same field built with the PRE-FIX after-battle
handler (no triangle-mask restore, no footstep restore).

    py tools/play.py studies/walkmesh-attrs/rung0_strip.py --label tri-rung0          # from the checkout root

Checks (each can fail, and says how):
  P1  the deployed .bgi carries exactly the attributes the build predicts (2 player-closed, 6 alt-footstep)
  P2  the deployed .eb's after-battle handler: 30913 sets the mask (127, 255 with the grant) and re-registers the
      footsteps (RunScriptAsync 0,250,11 + a player tag-11 copy with sound 907); 30914 does neither
  A1  pushing north up the WEST lane never takes the player onto the strip (PTRI never a strip triangle, z stays south)
  A2  the same push up the MIDDLE lane crosses the band and goes on past it -- the push had the reach; only the
      triangle attribute differs (a pinch blocking both lanes reds here, not in A1)
  A3  the rover NPC marches up the WEST lane across the strip (UTRI reads a strip triangle; it ends north of it) --
      a strip closed to the player is open to NPCs
  B1  after a battle on 30913 (start_battle + flee/fight), A1 again: the strip still holds
  C1  CALIBRATION, 30914: after the same battle the strip does NOT hold -- the push crosses it. If it held, the mask
      is not reset by a battle and B1 proves nothing about the fix (the instrument is reported, not hidden).
Footsteps are the owner's ear (no harness key says which footstep slot played): see PLAN.md, rung 0 owner check.
"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1] / "ff9mapkit"
sys.path.insert(0, str(KIT))
import ff9mapkit as _pkg  # noqa: E402
assert Path(_pkg.__file__).resolve().parent == (KIT / "ff9mapkit").resolve(), _pkg.__file__

from ff9mapkit import build as BLD  # noqa: E402
from ff9mapkit.content import behaviortoml as BT  # noqa: E402
from ff9mapkit.content import npc as N  # noqa: E402
from ff9mapkit.eb import EbScript, opcodes  # noqa: E402
from ff9mapkit.scene import bgi  # noqa: E402

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
LIVE = GAME / "FF9CustomMap" / "StreamingAssets" / "Assets" / "Resources"
SCENE = 67                                    # flee_check's scene: a fight the opening party can flee or win
STRIP_Z = (-900, -700)
WEST_X, MID_X = -813, 0
START_Z = -1450
PUSH_FRAMES = 150


class Bench:
    def __init__(self, toml: str, fid: int, name: str):
        self.path = HERE / "bench" / toml
        self.fid, self.name = fid, name
        self.project = BLD.FieldProject.load(self.path)
        self.raw = tomllib.loads(self.path.read_text(encoding="utf-8"))
        self.fb, _cb = BT.dry_compile(self.raw, floors=BLD.behavior_floor_table(self.project))
        fbg = f"FBG_N11_{name}"
        self.bgi_file = LIVE / "FieldMaps" / fbg / f"{fbg}.bgi.bytes"
        self.eb_file = LIVE / "CommonAsset" / "EventEngine" / "EventBinary" / "Field" / "us" / f"EVT_{name}.eb.bytes"
        self.M = bgi.BgiWalkmesh.from_file(self.bgi_file)
        wv = self.M.world_verts()

        def cen(t):
            return (sum(wv[v][0] for v in t.vtx) / 3, sum(wv[v][2] for v in t.vtx) / 3)
        self.strip = {i for i, t in enumerate(self.M.tris) if BLD.tri_attr(t.tri_flags) & BLD.TRI_ATTR_CPC}
        self.mid_band = {i for i, t in enumerate(self.M.tris)
                         if -407 < cen(t)[0] < 407 and STRIP_Z[0] < cen(t)[1] < STRIP_Z[1]}
        self.header = self.raw["behavior"]["hud"][0]["text"].split("==")[1].strip()

    def flag(self, name):
        return self.fb.bb.flag(name)


def _hud(st, b: Bench) -> dict | None:
    for text in st.texts:
        if b.header in text:
            got = {k: int(v) for k, v in re.findall(r"(?m)^(PTRI|UTRI)\s+(-?\d+)", text)}
            if len(got) == 2:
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
            print(f"[tri0] walk_to ({x},{z}): {err} -- recalibrating")
            g.calibrate_axes(recalibrate=True)


def _north_button(g) -> str:
    """The button whose measured world direction is closest to +z (the push up a lane), never steered."""
    basis = g.calibrate_axes()
    cands = [("up", basis["v"]), ("down", (-basis["v"][0], -basis["v"][1])),
             ("right", basis["h"]), ("left", (-basis["h"][0], -basis["h"][1]))]
    name, vec = max(cands, key=lambda c: c[1][1])
    assert vec[1] > 0.7, f"no button walks +z here: {basis}"
    return name


def _push(g, b: Bench, x) -> tuple:
    """Stand at (x, START_Z), hold the +z button PUSH_FRAMES and sample: (max z, the PTRI set seen)."""
    _go(g, x, START_Z)
    st = _settle(g)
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
    return zmax, seen, st


def _preflight(g, b: Bench, fixed: bool) -> None:
    built = bgi.BgiWalkmesh.from_bytes(BLD.resolve_walkmesh(b.project, None, []))
    g.check(b.bgi_file.read_bytes() == built.to_bytes(), f"P1: {b.fid}'s deployed .bgi == resolve_walkmesh(project)")
    g.check(BLD._tri_attr_counts(b.M) == {"alt_footstep": 6, "closed_to_player": 2, "closed_to_npcs": 0},
            f"P1: {b.fid} ships 2 player-closed + 6 alt-footstep triangles", str(BLD._tri_attr_counts(b.M)))
    data = b.eb_file.read_bytes()
    eb = EbScript.from_bytes(data)
    f10 = eb.entry(0).func_by_tag(10)
    body = data[f10.abs_start:f10.abs_end] if f10 else b""
    restores = (opcodes.run_script_async(0, 250, 11) in body and opcodes.set_triangle_flag_mask(127) in body
                and opcodes.ENABLE_MOVE + opcodes.set_triangle_flag_mask(255) in body)
    pe = N._find_player_entry(eb)
    f11 = eb.entry(pe).func_by_tag(11)
    alt = {tuple(i.args)[3] for i in eb.instrs(f11) if i.op == 0x88 and i.args[0] == 17} if f11 else set()
    if fixed:
        g.check(restores and alt == {907}, f"P2: {b.fid}'s after-battle handler restores the mask + footsteps (907)",
                f"handler={body.hex()} tag11_alt={alt}")
    else:
        g.check(f10 is not None and not restores and f11 is None,
                f"P2: {b.fid} (calibration) carries the PRE-FIX handler: no mask, no footstep restore", body.hex())


def _battle_and_back(g, b: Bench) -> bool:
    g.start_battle(SCENE)
    if not g.flee():
        g.fight()
    try:
        g.wait_for(lambda s: s.field_id == b.fid and s.control and not s.in_battle, timeout=90.0,
                   what="back on the bench with control after the battle")
    except Exception as err:                             # noqa: BLE001
        print(f"[tri0] no return: {err}")
        return False
    _settle(g)
    return True


def run(g):
    A = Bench("tri0.field.toml", 30913, "TRI0")
    C = Bench("tri0calib.field.toml", 30914, "TRI0C")
    _preflight(g, A, True)
    _preflight(g, C, False)
    g.newgame()
    g.no_encounters(True)

    # --- 30913: the strip, the control lane, the rover
    g.warp(A.fid)
    g.wait_for(lambda s: _hud(s, A) is not None, timeout=30.0, what="the TRI 0 HUD")
    g.shot("tri0-arrival")
    zmax, seen, _ = _push(g, A, WEST_X)
    g.check(zmax < STRIP_Z[0] and not (seen & A.strip),
            "A1: the push up the WEST lane never enters the player-closed strip",
            f"max z {zmax:.0f} (strip starts {STRIP_Z[0]}), PTRI seen {sorted(seen)}, strip tris {sorted(A.strip)}")
    zmax, seen, _ = _push(g, A, MID_X)
    g.check(zmax > STRIP_Z[1] + 80 and bool(seen & A.mid_band),
            "A2: the same push up the MIDDLE lane crosses the open band (the push had the reach)",
            f"max z {zmax:.0f}, PTRI seen {sorted(seen)}, middle-band tris {sorted(A.mid_band)}")
    g.flag(A.flag("go"), True)
    utri, rover_z = set(), -99999.0

    def rover(st):
        nonlocal rover_z
        h = _hud(st, A)
        if h:
            utri.add(h["UTRI"])
        for o in st.objects or []:
            if int(o.get("uid", -1)) == 2:
                rover_z = max(rover_z, float(o.get("z", -99999)))
        return rover_z > STRIP_Z[1] + 100
    try:
        g.wait_for(rover, timeout=45.0, what="the rover north of the strip")
    except Exception as err:                             # noqa: BLE001 -- reported by the check
        print(f"[tri0] rover: {err}")
    g.check(rover_z > STRIP_Z[1] + 100 and bool(utri & A.strip),
            "A3: the rover NPC marches across the player-closed strip",
            f"rover max z {rover_z:.0f}, UTRI seen {sorted(utri)}")
    g.shot("tri0-rover")

    # --- the battle return on 30913
    back = _battle_and_back(g, A)
    g.check(back, "B0: back on 30913 with control after the battle")
    if back:
        zmax, seen, _ = _push(g, A, WEST_X)
        g.check(zmax < STRIP_Z[0] and not (seen & A.strip),
                "B1: after the battle the WEST strip still holds (the handler reset the triangle mask)",
                f"max z {zmax:.0f}, PTRI seen {sorted(seen)}")

    # --- calibration: the pre-fix handler on 30914, on a FRESH party (the first run's second fight, with the party
    # the first one left, ended in a Game Over -- and a calibration that never ran must say so, not pass by omission)
    g.soft_reset()
    g.newgame()
    g.no_encounters(True)
    g.warp(C.fid)
    g.wait_for(lambda s: _hud(s, C) is not None, timeout=30.0, what="the TRI 0 CALIB HUD")
    zmax, seen, _ = _push(g, C, WEST_X)
    g.check(zmax < STRIP_Z[0], "C0: before any battle the calibration copy's strip holds too (Main_Init's 255)",
            f"max z {zmax:.0f}")
    back = _battle_and_back(g, C)
    g.check(back, "C0b: back on 30914 with control after the battle (else C1 cannot be judged)")
    if back:
        zmax, seen, _ = _push(g, C, WEST_X)
        g.check(zmax > STRIP_Z[1] or bool(seen & C.strip),
                "C1: CALIBRATION -- with the pre-fix handler the strip stops holding after a battle (mask 0)",
                f"max z {zmax:.0f}, PTRI seen {sorted(seen)} -- if this reds, the battle did not reset the mask "
                f"and B1 proves nothing about the fix")
    g.shot("tri0c-after-battle")
