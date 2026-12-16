"""Rung C41's lab: where the world map draws the party arrow, against the dots and the art (engine patch s177).

Run as ``py tools/play.py studies/overworld-editor/c41_lab.py``. The engine logs one ``[Minimap]`` line per full-map
opening (the arrow's centre and pivot, every dot drawn, the map image's rect, all in screen pixels) and one per minimap
showing. This lab makes those lines at known places and saves them to ``c41_lab.json``; ``c41_measure.py`` reads them.

So the dots' own frame can be fitted on any save (a New Game has found few stock places), the lab adds six LAB dots,
always shown, spread over both maps (ids 120-125), to the live FF9CustomMap-world MapLocations.txt, and puts the file's
exact bytes back when it ends.

Steps. MAP 0 (the disc-1 Mist chart, scenario 4000): the world by the stock route (c27_reach), open the full map;
walk a little and open it again; cycle Select back to the minimap. MAP 1 (the full world, scenario 6000, by walking out
of field 750): open the full map where the party comes out; teleport to the Waystation's island in the far west, open
it again; cycle back to the minimap there too.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from harness import HarnessError                                       # noqa: E402

_spec = importlib.util.spec_from_file_location("c27_reach", HERE / "c27_reach.py")
reach = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reach)
_spec = importlib.util.spec_from_file_location("c41_measure", HERE / "c41_measure.py")
measure_lines = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(measure_lines)

ON_DOT = 1.5          # screen px: the arrow's centre on the dots' frame (the frame itself fits its dots to ~0.04)
STOCK_OFF = 5.0       # screen px: stock's point must still be this far off, or the check above could not fail

FOLDER = "FF9CustomMap-world"
REL = Path("StreamingAssets/Data/World/MapLocations.txt")
WEST_ISLAND = (124.0, -92.0)            # the Waystation's drawn island, its north band (walkable, far west)
LATE = 6000                             # a scenario past 5990: the full world map (map 1)
# (id, Map1 vx,vy, Map0 vx,vy): a spread over both tables' ranges (map 1 ~0-240 x 0-200; map 0 ~0-242 x 0-230)
LAB_DOTS = [(120, (20, 20), (30, 30)), (121, (120, 20), (120, 30)), (122, (220, 20), (210, 30)),
            (123, (20, 180), (30, 170)), (124, (120, 100), (120, 100)), (125, (220, 180), (210, 170))]
MARK = "# C41 LAB DOTS (studies/overworld-editor/c41_lab.py) -- removed when the lab ends"
FULL = re.compile(r"\[Minimap\] full map (\d): party at world .*")
MINI = re.compile(r"\[Minimap\] minimap (-?\d+): party at world .*")
IMAGES = re.compile(r"\[Minimap\] (full map \d|minimap) images:.*")


def lab_lines() -> str:
    out = [MARK]
    for i, (m1x, m1y), (m0x, m0y) in LAB_DOTS:
        x, z = m1x * 1536 / 240, -m1y * 1280 / 200
        out.append(f"Location {i} [Position={x:.0f},{z:.0f}] [Map1={m1x},{m1y}] [Map0={m0x},{m0y}] [Condition=1 == 1]")
    return "\n".join(out) + "\n"


class Log:
    """Memoria.log read from a mark: each step judges only the lines written since it began."""

    def __init__(self, g):
        self.g = g
        self.mark = self._size()

    def _path(self):
        p = self.g.engine_log()
        if p is None:
            raise HarnessError("no Memoria.log")
        return p

    def _size(self):
        return self._path().stat().st_size

    def since(self) -> str:
        data = self._path().read_bytes()
        return data[self.mark:].decode("utf-8", "replace") if len(data) >= self.mark else data.decode("utf-8", "replace")

    def step(self):
        self.mark = self._size()


def hud(g):
    try:
        return g.state.raw.get("netsync", {}).get("world", {}).get("dot", {}).get("hud")
    except Exception:                                                   # noqa: BLE001
        return None


def mapno(g):
    try:
        return g.state.raw.get("netsync", {}).get("world", {}).get("dot", {}).get("mapno")
    except Exception:                                                   # noqa: BLE001
        return None


def measure(g, log: Log, label: str) -> dict:
    """Open the full map (Select until WorldHUD says FullMap), keep its [Minimap] lines and a shot, then Select twice
    more (FullMap -> no minimap -> the minimap again) and keep the minimap's line."""
    log.step()
    states = [hud(g)]
    for _ in range(3):
        g.press("select")
        g.wait_frames(45)
        states.append(hud(g))
        if states[-1] == "FullMap":
            break
    if states[-1] != "FullMap":
        g.shot(label + "-not-open")
        raise HarnessError(f"{label}: the full map did not open (HUD states {states}, map {mapno(g)})")
    g.wait_frames(20)
    g.shot(label + "-full")
    text = log.since()
    full = [m.group(0) for m in FULL.finditer(text)]
    images = [m.group(0) for m in IMAGES.finditer(text)]
    log.step()
    g.press("select")                          # FullMap -> HUDNoMiniMap
    g.wait_frames(30)
    g.press("select")                          # HUDNoMiniMap -> HUD: the minimap shows, one line
    g.wait_frames(45)
    g.shot(label + "-mini")
    text = log.since()
    mini = [m.group(0) for m in MINI.finditer(text)]
    images += [m.group(0) for m in IMAGES.finditer(text)]
    r = {"label": label, "states": states, "hud_after": hud(g), "map": mapno(g), "full": full, "mini": mini,
         "images": images}
    judge(g, r)
    return r


def judge(g, r):
    """s177: the arrow on the dots' frame, and stock's point (the same line) still off it -- the calibration."""
    if len(r["full"]) != 1:
        g.check(False, f"{r['label']}: one [Minimap] full-map line", str(r["full"])[:300])
        return
    o = measure_lines.full_line(r["full"][0], r["images"])
    r["measured"] = o
    dx, dy = o["vs_dots"]
    g.check(abs(dx) <= ON_DOT and abs(dy) <= ON_DOT,
            f"{r['label']}: the arrow sits on the dots' frame (dx {dx:+.1f}, dy {dy:+.1f} screen px)",
            f"party {o['party']}, arrow {o['arrow']}, frame {o['dot_frame']}")
    if "stock_vs_dots" not in o:
        g.check(False, f"{r['label']}: the line says where stock would have drawn the arrow", r["full"][0][:200])
        return
    sx, sy = o["stock_vs_dots"]
    g.check(max(abs(sx), abs(sy)) > STOCK_OFF,
            f"{r['label']}: stock would have drawn it off the frame (dx {sx:+.1f}, dy {sy:+.1f}): the check can fail",
            f"stock {o['stock_arrow']}")


def walk_out_of_750(g):
    prior = g.key_prior(reach.BURMECIA)
    for attempt in range(3):
        try:
            g.calibrate_axes(hazards=[reach.EXIT21, reach.DOOR20], recalibrate=attempt > 0, prior=prior)
            break
        except HarnessError:
            if attempt == 2:
                raise
            g.wait_frames(90)
    g.walk_to(*reach.EXIT_GOAL, strict=False, halt_on_transition=True)
    g.wait_world(timeout=90)
    g.no_encounters()
    return g.world_settle()


def run(g):
    target = Path(g.game_path) / FOLDER / REL
    before = target.read_bytes() if target.exists() else None
    if before is not None and MARK.encode() in before:
        raise HarnessError(f"refusing: {target} still holds an earlier run's lab dots; put it back first")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((before or b"") + (b"" if not before or before.endswith(b"\n") else b"\n")
                       + lab_lines().encode("utf-8"))
    out = {"runs": []}
    try:
        log = Log(g)
        reach.run(g)                           # New Game -> 750 -> the world at scenario 4000 (map 0)
        g.no_encounters()
        g.wait_frames(60)
        g.check(mapno(g) == 0, "scenario 4000 shows map 0 (the Mist chart)", str(mapno(g)))
        r = measure(g, log, "c41-map0-a")
        out["runs"].append(r)
        g.check(len(r["full"]) == 1, "map 0: one [Minimap] full-map line", str(r["full"])[:300])
        g.check(len(r["mini"]) == 1, "map 0: one [Minimap] minimap line after Select back", str(r["mini"])[:300])
        g.send("hold right 40", "wait 30")
        g.send("hold up 40", "wait 30")
        g.world_settle()
        out["runs"].append(measure(g, log, "c41-map0-b"))

        # ---- map 1: the full world map, by a real world entry past scenario 5990 ----
        g.world_warp(reach.BURMECIA, scenario=reach.SCEN)
        g.wait_frames(45)
        g.poke(0, LATE & 0xFF)
        g.poke(1, LATE >> 8)
        walk_out_of_750(g)
        g.wait_frames(60)
        g.check(mapno(g) == 1, f"scenario {LATE} shows map 1 (the full world)", str(mapno(g)))
        r = measure(g, log, "c41-map1-a")
        out["runs"].append(r)
        g.check(len(r["full"]) == 1, "map 1: one [Minimap] full-map line", str(r["full"])[:300])
        g.teleport(*WEST_ISLAND)
        g.world_settle()
        g.wait_frames(30)
        out["runs"].append(measure(g, log, "c41-map1-b"))
        dots = [ln.count(":") for r in out["runs"] for ln in r["full"]]
        g.check(all("120:" in ln and "125:" in ln for r in out["runs"] for ln in r["full"]),
                "every opening drew the six lab dots", str(dots))
    finally:
        if before is None:
            if target.exists():
                target.unlink()
        else:
            target.write_bytes(before)
        g.check(not target.exists() if before is None else target.read_bytes() == before,
                "the live MapLocations.txt is back to its exact bytes", "")
        (g.run_dir / "c41_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
