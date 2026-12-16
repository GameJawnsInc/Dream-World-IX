"""Rung C40's lab: a mod's own fights on its land (memoria-patch s176), in game, by the harness.

Run as ``py tools/play.py studies/overworld-editor/c40_lab.py``. It writes a LAB Encounters.txt into the live
FF9CustomMap-world folder (refusing if one is there), reaches the world map by the stock route (c27_reach), teleports
onto the drawn island of the "Waystation" (13 grass cells on blocks (1..2, 1..2), area 14: the safe road, no stock
fight on its ground) and walks to and fro on its north band. It judges by the
battle the harness publishes (its scene id) and by the engine's own lines in Memoria.log (s176 logs every set it
reads, every walk onto or off a set's land with the rate it rolls at, every fight it starts and the song it picks).

Phases, all on that island:

1. The load: the set is read (13 cells, scene 306 = Evil Forest's Goblin / Fang, topograph 0, rate 0); a line with no
   cells and one with scene 0 are refused in words.
2. Rate 0: a long walk (WALK_QUIET units) starts no battle, and the log says the party walked onto the set at rate 0.
3. The file taken out, the world entered again (field 750 and out): the same walk starts no battle and s176 logs nothing -- the
   island is the safe road again, so the fights come from the file alone.
4. Rate 255, the world entered again: walking starts a battle, and it is scene 306 (a field battle: no world fights it and no
   BattlePatch names it, so the game has no song for it and s176 picks one, logged; the lab checks first that
   no loaded folder's BattlePatch names it). The fight is played out and the party
   comes back to the world map.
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

FOLDER = "FF9CustomMap-world"
REL = Path("StreamingAssets/Data/World/Encounters.txt")
START = (124.0, -92.0)                  # the island's north band (cell (3, 2)): it is a U open to the south,
                                        # its arms 16-24u wide; the beacon stands at its west end
SCENE = 306                             # Evil Forest's Goblin / Fang: a field battle, in no world fight and no
                                        # folder's BattlePatch (run 2 used 67, which a BattlePatch gives Music 0:
                                        # the game found its song, so s176 rightly picked none)
CELLS = "2:3-4;3:2-5;4:2-5;5:2-4"       # world-fights' land for (106, -106): 13 cells
WALK_QUIET = 900.0                      # units walked where no battle may start
WALK_FIGHT = 1500.0                     # the most walked waiting for one


def lab_file(rate: int) -> str:
    return ("# C40 LAB FILE (studies/overworld-editor/c40_lab.py) -- removed when the lab ends\n"
            f"Encounter lab-island [Cells={CELLS}] [Scenes={SCENE}] [Topographs=0] [Rate={rate}]\n"
            f"Encounter lab-nocells [Scenes={SCENE}]\n"
            "Encounter lab-badscene [Cells=0:0] [Scenes=0]\n")


SET_READ = re.compile(r"\[Encounters\] set '([^']+)': (\d+) cells, scenes ([\d,]+) \(pattern (\d)\), topographs ([^,]+), "
                      r"rate ([^,\s]+)")
ONTO = re.compile(r"\[Encounters\] onto '([^']+)': rate (\d+)")
FIGHT = re.compile(r"\[Encounters\] '([^']+)' at cell \((\d+), (\d+)\) on topograph (\d+): a fight from scenes ([\d,]+)")
SONG = re.compile(r"\[Encounters\] '([^']+)': battle (\d+) plays song (\d+) \(([^)]*)\)")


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


def reenter(g):
    """A real world entry (re-reads the file): field 750 at scenario 4000, then c27_reach's walk to its world exit
    (the C39 lab's route; an in-place reload is not used: after s170's the HUD ignores Select)."""
    g.no_encounters()
    g.world_warp(reach.BURMECIA, scenario=reach.SCEN)
    g.wait_frames(45)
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


def onto_island(g):
    g.teleport(*START)
    g.world_settle()
    g.wait_frames(20)
    g.no_encounters(False)


def patrol(g, distance: float) -> dict:
    """Walk to and fro on the island until ``distance`` units are walked or the party leaves the world map (a
    battle): bursts of up then down (camera-relative), switching to left / right when a pair moves nothing (a cliff
    lip). The island is too narrow for world_face's probes. Returns ``{"walked", "bursts", "left_world",
    "last"}``; every burst's distance is the wrapped world delta the harness publishes."""
    import math
    walked, bursts, pair, still = 0.0, 0, 0, 0
    pairs = (("up", "down"), ("left", "right"))
    prev = g.world_settle()
    while walked < distance:
        for button in pairs[pair]:
            g.send(f"hold {button} 24", "wait 26")
            now = g.world_settle()
            bursts += 1
            if not now.on_world or now.world_x is None:
                return {"walked": round(walked, 1), "bursts": bursts, "left_world": True,
                        "last": (prev.world_x, prev.world_z)}
            dx, dz = g.world_delta(prev.world_pos, now.world_pos)
            step = math.hypot(dx, dz)
            walked += step
            still = still + 1 if step < 1.0 else 0
            prev = now
        if still >= 2:
            pair, still = 1 - pair, 0
            if bursts > 40 and walked < 10.0:
                raise HarnessError(f"patrol: the party is not moving ({bursts} bursts, {walked:.1f}u)")
    return {"walked": round(walked, 1), "bursts": bursts, "left_world": False, "last": (prev.world_x, prev.world_z)}


def run(g):
    target = Path(g.game_path) / FOLDER / REL
    if target.exists():
        raise HarnessError(f"refusing: {target} already exists (the lab writes and then deletes its own)")
    made = [d for d in reversed(target.parents) if not d.exists() and Path(g.game_path) in d.parents]
    target.parent.mkdir(parents=True, exist_ok=True)
    patched = set()                            # the calibration: a BattlePatch Music line would answer first
    for bp in Path(g.game_path).glob("*/BattlePatch.txt"):
        patched |= {int(m) for m in re.findall(r"^Battle:\s*(\d+)", bp.read_text(encoding="utf-8", errors="replace"),
                                                re.M)}
    if SCENE in patched:
        raise HarnessError(f"scene {SCENE} has a BattlePatch entry: the song check could not fail. Pick another")
    target.write_text(lab_file(0), encoding="utf-8")
    out = {}
    try:
        log = Log(g)
        reach.run(g)                           # New Game -> 750 -> the world map (encounters off)
        text = log.since()
        sets = {m.group(1): m.groups() for m in SET_READ.finditer(text)}
        out["read"] = sets
        g.check(list(sets) == ["lab-island"] and sets["lab-island"][1:6] == ("13", f"{SCENE},{SCENE},{SCENE},{SCENE}", "1", "0", "0"),
                f"the world load read lab-island: 13 cells, scene {SCENE} in every slot, topograph 0, rate 0", str(sets))
        g.check("it needs [Cells=...]" in text and "cannot read `[Scenes=0]`" in text,
                "the line with no cells and the one with scene 0 were refused in words", "")

        # ---- rate 0: no battle on the set's land ----
        onto_island(g)
        st = g.state
        out["start"] = {"world": st.world_id, "at": (st.world_x, st.world_z)}
        log.step()
        quiet = patrol(g, WALK_QUIET)
        text = log.since()
        out["rate0"] = {"walk": quiet, "onto": ONTO.findall(text), "fights": FIGHT.findall(text)}
        g.check(not quiet["left_world"] and not FIGHT.findall(text),
                f"rate 0: {quiet['walked']:.0f} units walked on the set's land, no battle", str(quiet["last"]))
        g.check(("lab-island", "0") in ONTO.findall(text), "the log says the party walked onto lab-island at rate 0",
                str(ONTO.findall(text)))

        # ---- the file taken out: the safe road again ----
        target.unlink()
        log.step()
        reenter(g)
        onto_island(g)
        safe = patrol(g, WALK_QUIET)
        text = log.since()
        out["no_file"] = {"walk": safe, "lines": [ln for ln in text.splitlines() if "[Encounters]" in ln]}
        g.check(not safe["left_world"] and not out["no_file"]["lines"],
                f"no file: {safe['walked']:.0f} units walked, no battle and no [Encounters] line (the safe road)",
                str(out["no_file"]["lines"][:3]))

        # ---- rate 255: the island's own fight ----
        target.write_text(lab_file(255), encoding="utf-8")
        log.step()
        reenter(g)
        text = log.since()
        g.check(any(m[0] == "lab-island" and m[5] == "255" for m in SET_READ.findall(text)),
                "the next world entry read lab-island again, now at rate 255", str(SET_READ.findall(text)))
        onto_island(g)
        log.step()
        before = g.state.battle_epoch
        fight_walk = patrol(g, WALK_FIGHT)
        out["rate255"] = {"walk": fight_walk}
        g.check(fight_walk["left_world"], f"rate 255: a battle started after {fight_walk['walked']:.0f} units",
                str(fight_walk["last"]))
        st = g.wait_battle(timeout=90, after_epoch=before)
        g.shot("c40-battle")
        text = log.since()
        out["rate255"].update({"scene": st.battle.get("scene"), "fights": FIGHT.findall(text),
                               "songs": SONG.findall(text), "onto": ONTO.findall(text)})
        g.check(st.battle.get("scene") == SCENE, f"the battle is the set's own scene {SCENE}",
                str(st.battle.get("scene")))
        g.check(any(f[0] == "lab-island" and f[3] == "0" for f in FIGHT.findall(text)),
                "s176 logged the fight it started on lab-island, on topograph 0", str(FIGHT.findall(text)))
        g.check(any(s[0] == "lab-island" and s[1] == str(SCENE) for s in SONG.findall(text)),
                "s176 picked the battle's song (the world's table has none for a field battle)",
                str(SONG.findall(text)))
        try:
            out["rate255"]["result"] = g.fight(timeout=300, max_turns=80)
            out["rate255"]["after"] = g.leave_battle()
            g.wait_world(timeout=120)
            back = g.world_settle()
            out["rate255"]["back"] = {"world": back.world_id, "at": (back.world_x, back.world_z)}
            g.check(back.on_world, "after the fight the party is back on the world map",
                    str(out["rate255"]["back"]))
        except HarnessError as e:              # the fight's outcome is not this rung's claim; record it
            out["rate255"]["fight_error"] = str(e)
            g.note(f"the fight did not end on the world map: {e}")
    finally:
        if target.exists():
            target.unlink()
        for d in reversed(made):
            try:
                d.rmdir()
            except OSError:
                pass
        (g.run_dir / "c40_lab.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
