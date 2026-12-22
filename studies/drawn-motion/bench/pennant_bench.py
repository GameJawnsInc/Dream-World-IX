"""RUNG 2: the Signal Tower's red pennant, moving, in a SCRATCH COPY of the room. The real tower (31713) is only read.

    py studies/drawn-motion/bench/pennant_bench.py                                   # write the copy
    py tools/deploy_field.py studies/drawn-motion/out/tower_pennant/tower_pennant.field.toml --id 30989
    py tools/play.py studies/drawn-motion/bench/pennant_bench.py                     # look at it in the game
    py studies/drawn-motion/bench/read_frames.py <the run's folder>                  # judge the frames

The copy (``out/``, ignored by git) is HG_TOWER as it stands on this branch with three changes and no other:
  * the plate is the one with the painted pennant patched out (preview_pennant.py, ``clean``);
  * one ``[[tile_animation]]`` row, the pennant's eight pictures;
  * ``[encounter]`` with rate 0: no random fights, but a room that can fight gets the kit's after-battle handler, which is
    what starts the loop again. The real tower has no fights, and so no handler.

The run takes frames from inside the engine, with the game slowed so that each picture stays up for many of them:
  entry    from the warp itself until the room has come up out of the black: is there ever more than one pennant, or none?
  loop     a long look: all eight pictures, in order, each for as long as the rate says
  reload   the room loaded again where the player stands, then the same look
  back     a fight, won, then frames from its result screen until the room has come up again; then the same look (after)
  speed    the same look at the game's own speed
Stock's own flags, for the timing, are the other script here: stock_flags.py.
"""
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY, ROOT = HERE.parent, HERE.parents[2]
TOWER = ROOT / "studies" / "aerie-campaign" / "HG_TOWER"
ROOM = STUDY / "out" / "tower_pennant"
FIELD, FIGHT = 30989, 67                                 # 67: a lone Goblin a new party can beat
SLOW = 0.2


def make():
    import subprocess
    shutil.rmtree(ROOM, ignore_errors=True)
    (ROOM / "art").mkdir(parents=True)
    subprocess.run([sys.executable, str(STUDY / "preview_pennant.py"), str(ROOM / "mock")], check=True,
                   stdout=subprocess.DEVNULL)
    pics = ROOM / "mock" / "pictures"
    scene = (TOWER / "hg_tower.scene.toml").read_text(encoding="utf-8")
    logic = (TOWER / "hg_tower.field.toml").read_text(encoding="utf-8")

    def swap(text, old, new):
        assert text.count(old) == 1, (old, text.count(old))
        return text.replace(old, new)
    scene = swap(scene, 'image = "art/plate.png"', 'image = "art/plate_nopennant.png"')
    logic = swap(logic, "id = 31713\n", f"id = {FIELD}\n")
    logic = swap(logic, 'name = "HG_TOWER"\n', f'name = "TEST{FIELD}"\n')
    logic += "\n[encounter]\nscene = 67\nfreq = 0\n\n" + (pics / "row.toml").read_text(encoding="utf-8")
    (ROOM / "tower_pennant.scene.toml").write_text(scene, encoding="utf-8")
    (ROOM / "tower_pennant.field.toml").write_text(logic, encoding="utf-8")
    shutil.copy(TOWER / "walkmesh.obj", ROOM)
    for p in [*TOWER.glob("art/front_*.png"), *TOWER.glob("art/light_*.png"), *pics.glob("*.png")]:
        shutil.copy(p, ROOM / "art")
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
    # a first visit, so the entry below is a warp from a quiet room and not New Game's own
    st = g.warp(FIELD)
    g.check(st.field_id == FIELD, "the scratch copy loads", f"field {st.field_id}")
    g.wait_control(timeout=60.0)
    g.wait_frames(120)
    g.shot("room")
    g.timescale(SLOW)
    try:
        look(g, "loop", 96)
        notes["entry"] = watch_in(g, "entry", first=[f"warp {FIELD} -1 -1"])
        g.check(notes["entry"]["first_lit"] is not None, "the room is seen coming up out of the black", str(notes["entry"]))
        g.wait_control(timeout=120.0)
        look(g, "reload", 72)
        g.timescale(1.0)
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
        look(g, "speed", 48, gap=1)                      # at the game's own speed, for a moving picture of it
    finally:
        g.timescale(1.0)
    print(json.dumps(notes))


if __name__ == "__main__":
    make()
