"""A room's moving flags, looked at in the real room (the Signal Tower, 31713), or in a SCRATCH COPY of it that can have a fight.

    py tools/play.py studies/drawn-motion/bench/pennant_bench.py                     # the real tower, deployed as usual
    py studies/drawn-motion/bench/read_frames.py <the run's folder>                  # judge the frames

    PENNANT_FIELD=31711 PENNANT_ENTRANCE=3 py tools/play.py studies/drawn-motion/bench/pennant_bench.py      # the Drill Yard, from the
    py studies/drawn-motion/bench/read_frames.py <the run's folder> --room HG_YARD                           # tower's path: its flags in view

    py studies/drawn-motion/bench/pennant_bench.py                                   # write the copy
    py tools/deploy_field.py studies/drawn-motion/out/tower_pennant/tower_pennant.field.toml --id 30989
    PENNANT_FIELD=30989 py tools/play.py studies/drawn-motion/bench/pennant_bench.py # the copy, with the fight

The copy (``out/``, ignored by git) is HG_TOWER with another id and one more block, ``[encounter]`` with rate 0: no random
fights, but a room that can fight gets the kit's after-battle handler, which is what starts the loop again. The real tower
has no fights, and so no handler and no ``back`` or ``after`` below. (Rung 2 used a copy to try the pennant before the tower
had it; since rung 3 the pennant is the tower's own.)

The run takes frames from inside the engine, with the game slowed so that each picture stays up for many of them:
  entry    from the warp itself until the room has come up out of the black: is there ever more than one pennant, or none?
  loop     a long look: all eight pictures, in order, each for as long as the rate says
  reload   the room loaded again where the player stands, then the same look
  back     a fight, won, then frames from its result screen until the room has come up again; then the same look (after)
  speed    the same look at the game's own speed
Stock's own flags, for the timing, are the other script here: stock_flags.py.
"""
import json
import os
import shutil
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY, ROOT = HERE.parent, HERE.parents[2]
TOWER = ROOT / "studies" / "aerie-campaign" / "HG_TOWER"
ROOM = STUDY / "out" / "tower_pennant"
COPY, FIGHT = 30989, 67                                  # 67: a lone Goblin a new party can beat
FIELD = int(os.environ.get("PENNANT_FIELD", 31713))
ENTRANCE = int(os.environ.get("PENNANT_ENTRANCE", -1))   # -1: where the room puts a player who comes from nowhere
SLOW = 0.2


def make():
    shutil.rmtree(ROOM, ignore_errors=True)
    shutil.copytree(TOWER / "art", ROOM / "art")
    scene = (TOWER / "hg_tower.scene.toml").read_text(encoding="utf-8")
    logic = (TOWER / "hg_tower.field.toml").read_text(encoding="utf-8")

    def swap(text, old, new):
        assert text.count(old) == 1, (old, text.count(old))
        return text.replace(old, new)
    logic = swap(logic, "id = 31713\n", f"id = {COPY}\n")
    logic = swap(logic, 'name = "HG_TOWER"\n', f'name = "TEST{COPY}"\n')
    logic += f"\n[encounter]\nscene = {FIGHT}\nfreq = 0\n"
    (ROOM / "tower_pennant.scene.toml").write_text(scene, encoding="utf-8")
    (ROOM / "tower_pennant.field.toml").write_text(logic, encoding="utf-8")
    shutil.copy(TOWER / "walkmesh.obj", ROOM)
    print(ROOM / "tower_pennant.field.toml")


# ------------------------------------------------------------------------------------------------ in the game

def look(g, tag, n, gap=1, first=()):
    """``n`` frames ``gap`` game frames apart, in requests of a dozen so the agent paces them, not this script."""
    done = 0
    while done < n:
        steps = list(first) if not done else []
        for k in range(done, min(n, done + 12)):
            steps += [f"shot {tag}-{k:03d}", f"wait {gap}"]
        g.send(*steps, timeout=120.0)
        done = min(n, done + 12)


def lit(g, tag, k):
    """Is this frame of the series anything but black?"""
    import numpy as np
    from PIL import Image
    path = g.channel.shots / f"{tag}-{k:03d}.png"
    for _ in range(100):
        try:
            return float(np.asarray(Image.open(path).convert("L")).mean()) > 3
        except (OSError, SyntaxError):                   # still being written
            time.sleep(0.05)
    raise RuntimeError(f"{path} never became readable")


def watch_in(g, tag, first=(), most=480, more=36):
    """Frames from now until the room has come up out of the black, and ``more`` after that. Returns how many."""
    done, dark, seen = 0, False, None
    while done < most and (seen is None or done < seen + more):
        steps = list(first) if not done else []
        for k in range(done, done + 12):
            steps += [f"shot {tag}-{k:03d}", "wait 1"]
        g.send(*steps, timeout=120.0)
        for k in range(done, done + 12):
            up = lit(g, tag, k)
            dark = dark or not up
            if dark and up and seen is None:
                seen = k
        done += 12
    return {"frames": done, "first_lit": seen}


def run(g):
    g.newgame()
    notes = {}
    # a first visit, so the entry below is a warp from a quiet room and not New Game's own. Not g.warp: that waits for control,
    # and a room may open on a story scene (the Offering Shrine's S06), which is paged through here
    g._check_field_id(FIELD, "warp", True)
    g.send(f"warp {FIELD} {ENTRANCE} -1")
    st = g.wait_for(lambda s: s.field_id == FIELD, timeout=60.0, what=f"field {FIELD} to load")
    g.check(st.field_id == FIELD, "the room loads", f"field {st.field_id}")
    notes["scene"] = list(g.watch_cutscene(timeout=120.0))
    g.wait_frames(120)
    g.shot("room")
    g.timescale(SLOW)
    try:
        look(g, "loop", 96)
        notes["entry"] = watch_in(g, "entry", first=[f"warp {FIELD} {ENTRANCE} -1"])
        g.check(notes["entry"]["first_lit"] is not None, "the room is seen coming up out of the black", str(notes["entry"]))
        again = g.watch_cutscene(timeout=120.0)
        g.check(not again, "the opening scene does not play again on the second visit", str(list(again)))
        look(g, "reload", 72)
        g.timescale(1.0)
        if FIELD == COPY:
            fight(g, notes)
        look(g, "speed", 48, gap=1)                      # at the game's own speed, for a moving picture of it
    finally:
        g.timescale(1.0)
    print(json.dumps(notes))


def fight(g, notes):
    """A fight, won, and the room coming back; then the same look."""
    g.start_battle(FIGHT)
    notes["fight"] = g.fight(finish=False)
    for _ in range(400):                             # through the result pages, and stop the moment the fight is gone
        if not g.state.in_battle:
            break
        g.send("press confirm 2", "wait 3")
    g.timescale(SLOW)
    notes["left"] = {"in_battle": g.state.in_battle, "ui": g.state.ui_state}
    notes["back"] = watch_in(g, "back")
    g.check(notes["back"]["first_lit"] is not None and not notes["left"]["in_battle"],
            "the room is seen coming back out of the black after the fight", str({**notes["left"], **notes["back"]}))
    g.wait_control(timeout=120.0)
    st = g.state
    g.check(st.field_id == FIELD and not st.in_battle, "back in the room after the fight", f"field {st.field_id}")
    look(g, "after", 72)
    g.timescale(1.0)


if __name__ == "__main__":
    make()
