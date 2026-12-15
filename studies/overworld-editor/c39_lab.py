"""Rung C39's lab: custom dots on the world map (memoria-patch s175), in game, by the harness.

Run as ``py tools/play.py studies/overworld-editor/c39_lab.py``. It writes a LAB MapLocations.txt into the live
FF9CustomMap-world folder (refusing if one is there), reaches the world map by the stock route (c27_reach: scenario
4000, so the disc-1 Mist chart, map 0), and judges each opening of the full map by the HUD's own state (published by
the harness as ``netsync.world.dot.hud``) and the engine's own lines in Memoria.log (s175 logs every custom dot it
reads and every one the full map draws). The file's lines:

- 60: the live "Waystation" landmark (nameplate case 61, so location 60), Position only: the full-map dot from the
  default scale, no Mist-chart dot, shown once its stock discovery bit (736 + 60 = 796, byte 99 mask 16) is set.
- 61: a point on the Mist continent with an explicit Mist-chart dot, always shown (a condition that holds).
- 100: past the stock 64, always shown; its label must fall back to "?" (no name table entry that far).
- 300 and a line with no Position: refused with a warning each, nothing drawn.

Steps. MAP 0: open -> 61 and 100 drawn, 60 not (no Mist dot, and its bit is unset); reload the world in place (the
file is read again on every world load). MAP 1, by a real world entry: set 60's bit, enter field 750
from the world map, switch the story to scenario 6000 there, walk back out -> the full world map -> 60, 61 and 100
drawn, 60 labelled with the landmark's name; a shot beside the Waystation, for the arrow against the dot. Clear the
bit and reopen (no reload: the condition is read at each opening) -> 60 gone. Take the file out, enter and leave field 750,
open -> no custom dot read or drawn. The file is removed in every case (finally).

(Run 1 found that the first world load of a session reads the name table before the game has loaded it, so the
LOAD line's label is '?' there; the draw line's label is the one the player sees. Runs 1-2 found that after s170's
in-place world reload the HUD ignores Select (the full map never opens), with or without a scenario change, so map 1
and the removal are judged at real world entries, by walking out of field 750; the reload's Select is recorded as an
observation.)"""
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

FOLDER = "FF9CustomMap-world"
REL = Path("StreamingAssets/Data/World/MapLocations.txt")
NEAR_WAYSTATION = (100.0, -118.0)       # on the drawn island, beside the beacon at (106, -106)
BIT_BYTE, BIT_MASK = 99, 16             # navi bit 796 = location 60's discovery bit
LATE = 6000                             # a scenario past 5990: the full world map (map 1)
LAB_FILE = """# C39 LAB FILE (studies/overworld-editor/c39_lab.py) -- removed when the lab ends
Location 60 [Position=106,-106]
Location 61 [Position=1100,-800] [Map0=123,82] [Condition=1 == 1]
Location 100 [Position=1200,-600] [Map0=150,28] [Condition=1 == 1]
Location 300 [Position=1,-1]
Location 62 [Map1=5,5]
"""
DREW = re.compile(r"\[MapLocations\] full map (\d): drew dot (\d+) '([^']*)' at \((-?\d+), (-?\d+)\)")
READ = re.compile(r"\[MapLocations\] dot (\d+) '([^']*)' at world")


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
    """WorldHUD's state ("HUD", "HUDNoMiniMap", "FullMap", ...) as the harness publishes it, or None."""
    try:
        return g.state.raw.get("netsync", {}).get("world", {}).get("dot", {}).get("hud")
    except Exception:                                                   # noqa: BLE001
        return None


def mapno(g):
    try:
        return g.state.raw.get("netsync", {}).get("world", {}).get("dot", {}).get("mapno")
    except Exception:                                                   # noqa: BLE001
        return None


def open_full_map(g, log: Log, label: str) -> dict:
    """Press Select until WorldHUD says FullMap (stock cycles minimap -> full map -> no minimap), then read the
    custom dots s175 says it drew at that opening: ``{id: (map, label, vx, vy)}``. Closes the map again."""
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
    g.shot(label)
    drawn = {int(m.group(2)): (int(m.group(1)), m.group(3), int(m.group(4)), int(m.group(5)))
             for m in DREW.finditer(log.since())}
    g.press("select")                          # FullMap -> HUDNoMiniMap
    g.wait_frames(30)
    return drawn


def walk_out_of_750(g):
    """c27_reach's walk from field 750 to its world exit (axes calibrated on the field, then the exit region)."""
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
    if target.exists():
        raise HarnessError(f"refusing: {target} already exists (the lab writes and then deletes its own)")
    made = [d for d in reversed(target.parents) if not d.exists() and Path(g.game_path) in d.parents]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(LAB_FILE, encoding="utf-8")
    out = {}
    try:
        log = Log(g)
        reach.run(g)                           # New Game -> 750 -> the world at scenario 4000 (map 0)
        text = log.since()
        read = {int(m.group(1)): m.group(2) for m in READ.finditer(text)}
        out["read"] = read
        g.check(sorted(read) == [60, 61, 100], "the world load read dots 60, 61 and 100", str(read))
        g.check("the id must be 0-254" in text and "it needs [Position=x,z]" in text,
                "the two bad lines were refused in words", "")

        # ---- map 0: the disc-1 Mist chart ----
        m0 = open_full_map(g, log, "c39-map0")
        out["map0"] = m0
        g.check(mapno(g) == 0, "scenario 4000 shows map 0 (the Mist chart)", str(mapno(g)))
        g.check(set(m0) == {61, 100} and all(v[0] == 0 for v in m0.values()),
                "map 0: 61 and 100 drawn, 60 not (no Mist-chart dot, bit unset)", str(m0))
        g.check(m0.get(61, (0, 0, 0, 0))[2:] == (123, 82), "dot 61 sits at its Mist-chart pixel", str(m0.get(61)))
        g.check(m0.get(100, (0, "", 0, 0))[1] == "?", "dot 100 (past the name table) is labelled '?'", str(m0.get(100)))

        log.step()
        g.world_reload()
        g.world_settle()
        g.wait_frames(60)
        reread = {int(m.group(1)) for m in READ.finditer(log.since())}
        g.check(reread == {60, 61, 100}, "a world reload reads the file again", str(sorted(reread)))
        try:                                   # an OBSERVATION, not a check (runs 1-2): after s170's in-place reload
            m0b = open_full_map(g, log, "c39-map0-after-reload")   # Select has not opened the full map, with or
        except HarnessError as e:              # without a scenario change -- s170's, not this patch's
            m0b = {"error": str(e)}
        out["select_after_reload"] = m0b
        g.note(f"after an in-place world reload, Select -> {m0b}")

        # ---- map 1: the full world map, by a real world entry past scenario 5990 ----
        g.poke(BIT_BYTE, BIT_MASK)             # the Waystation counts as found
        g.world_warp(reach.BURMECIA, scenario=reach.SCEN)
        g.wait_frames(45)
        g.poke(0, LATE & 0xFF)
        g.poke(1, LATE >> 8)
        st = walk_out_of_750(g)
        out["late_world"] = {"world": st.world_id, "scenario": st.scenario}
        g.wait_frames(60)
        m1 = open_full_map(g, log, "c39-map1")
        out["map1"] = m1
        g.check(mapno(g) == 1, f"scenario {LATE} shows map 1 (the full world)", str(mapno(g)))
        g.check(set(m1) == {60, 61, 100} and all(v[0] == 1 for v in m1.values()),
                "map 1: 60, 61 and 100 drawn", str(m1))
        g.check(m1.get(60, (0, "", 0, 0))[1:] == ("Waystation", 17, 17),
                "dot 60 is labelled 'Waystation' at the default full-map pixel (17, 17)", str(m1.get(60)))

        g.teleport(*NEAR_WAYSTATION)
        g.world_settle()
        g.wait_frames(30)
        out["at_waystation"] = open_full_map(g, log, "c39-map1-at-waystation")

        g.poke(BIT_BYTE, 0)                    # not found again: read at the next opening, no reload
        m2 = open_full_map(g, log, "c39-map1-bit-cleared")
        out["bit_cleared"] = m2
        g.check(set(m2) == {61, 100}, "with its bit cleared dot 60 is gone at the next opening", str(m2))

        # ---- the file taken out: judged at a real world entry (scenario 4000, the Mist chart, where 61 and 100
        # would show if anything still held them) ----
        target.unlink()
        g.world_warp(reach.BURMECIA, scenario=reach.SCEN)
        g.wait_frames(45)
        log.step()
        walk_out_of_750(g)
        g.wait_frames(60)
        gone_read = [ln for ln in log.since().splitlines() if "[MapLocations]" in ln]
        gone_drawn = open_full_map(g, log, "c39-file-removed")
        out["after_removal"] = {"read": gone_read, "drawn": gone_drawn, "map": mapno(g)}
        g.check(not gone_read and gone_drawn == {}, "with the file gone, no custom dot is read or drawn",
                str(out["after_removal"]))
    finally:
        if target.exists():
            target.unlink()
        for d in reversed(made):
            try:
                d.rmdir()
            except OSError:
                pass
        (g.run_dir / "c39_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
