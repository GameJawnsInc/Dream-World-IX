"""The Spur Gate's doors, opened and shut in a SCRATCH COPY of the room (30989). The real room is not touched.

    py studies/drawn-motion/bench/gate_bench.py                                      # write the copy
    py tools/deploy_field.py studies/drawn-motion/out/gate_door/gate_door.field.toml --id 30989 --name TEST30989
    py tools/play.py studies/drawn-motion/bench/gate_bench.py                        # play it
    py studies/drawn-motion/bench/read_gate.py <the run's folder>                    # judge the frames

The copy (``out/``, ignored by git) is HG_GATE with another id, the gate's two rows, and ``[encounter]`` with rate 0: no
random fights, but a room that can fight gets the kit's after-battle handler, which has to draw the door again. Here the
gate is a TOGGLE a player presses, so that one run sees it open and shut. How it opens in the real room is the owner's to say.

The run: arrive (shut); walk at it (the floor stops him); press (it opens); load the room again (open); a fight (open when
the room comes back); press (it shuts), walk at it again; load the room again (shut); press, and walk through into the Yard.
Frames are taken from inside the engine with the game slowed, so that each picture stays up for several of them.
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY, ROOT = HERE.parent, HERE.parents[2]
GATE = ROOT / "studies" / "aerie-campaign" / "HG_GATE"
ROOM = STUDY / "out" / "gate_door"
COPY, FIGHT, YARD, FLAG = 30989, 67, 31711, 10481          # 67: a lone Goblin; the flag: the second of the room's own block
SLOW = 0.2
STAND, NORTH = (250.0, -60.0), 112.0                       # before the gate, inside its press zone; where the shut floor ends

ROWS = '''
[[flag]]
name = "gate_open"
index = {flag}

[[tile_animation]]
name = "gate"
images = ["art/gate_0.png", "art/gate_1.png", "art/gate_2.png", "art/gate_3.png"]
position = {position}
size = {size}
z = {z}

[[mechanism]]
name = "gate"
flag = "gate_open"
mode = "toggle"
zone = [[120, -160], [380, -160], [380, 100], [120, 100]]
bubble = true
sfx = 633
anim = [{{ name = "gate", speed = 128, settle = "hidden" }}]
show = [{leaves}]
open = {{ zone = [[80, 112], [420, 112], [420, 600], [80, 600]] }}

[encounter]
scene = {fight}
freq = 0
'''


def make():
    import re
    import subprocess
    sys.path.insert(0, str(GATE.parent / "artpass"))
    shutil.rmtree(ROOM, ignore_errors=True)
    shutil.copytree(GATE / "art", ROOM / "art")
    said = subprocess.run([sys.executable, str(GATE.parent / "artpass" / "gate_leaves.py"), "--into", str(ROOM / "art")],
                          capture_output=True, text=True, check=True).stdout
    row = dict(re.findall(r"^(position|size|z) = (.+)$", said, re.M))
    scene = (GATE / "hg_gate.scene.toml").read_text(encoding="utf-8")
    logic = (GATE / "hg_gate.field.toml").read_text(encoding="utf-8")
    for old, new in (("id = 31710\n", f"id = {COPY}\n"), ('name = "HG_GATE"\n', f'name = "TEST{COPY}"\n')):
        assert logic.count(old) == 1, old
        logic = logic.replace(old, new)
    leaves = ", ".join(f'"{m}"' for m in re.findall(r'image = "(art/front_leaves__\d+\.png)"', scene))
    logic += ROWS.format(flag=FLAG, fight=FIGHT, leaves=leaves, **row)
    (ROOM / "gate_door.scene.toml").write_text(scene, encoding="utf-8")
    (ROOM / "gate_door.field.toml").write_text(logic, encoding="utf-8")
    shutil.copy(GATE / "walkmesh.obj", ROOM)
    print(said + str(ROOM / "gate_door.field.toml"))


# ------------------------------------------------------------------------------------------------ in the game

def run(g):
    sys.path[:0] = [str(HERE), str(GATE.parent / "blockout")]
    from pennant_bench import watch_in
    notes = {}

    def at():
        st = g.state
        return round(st.player_x, 1), round(st.player_z, 1)

    def go():
        g.walk_to(*STAND, tolerance=30.0)
        g.wait_frames(10)

    def push(what, through):
        """Hold up at the gate for two seconds: does the floor let him through?"""
        go()
        g.walk("up", 120)
        g.wait_frames(5)
        notes[what] = at()
        g.check((notes[what][1] > NORTH) == through, f"{what}: the floor {'lets him through' if through else 'stops him'}",
                f"at {notes[what]}, the shut floor ends at z {NORTH:.0f}")

    def press(tag):
        go()
        g.timescale(SLOW)
        try:
            for k in range(0, 48, 12):
                steps = ["press confirm 2"] if not k else []
                g.send(*steps, *[s for i in range(k, k + 12) for s in (f"shot {tag}-{i:03d}", "wait 1")], timeout=120.0)
        finally:
            g.timescale(1.0)
        g.wait_control(timeout=30.0)

    def enter(tag):
        g.timescale(SLOW)
        try:
            notes[tag] = watch_in(g, tag, first=[f"warp {COPY} 0 -1"])
        finally:
            g.timescale(1.0)
        g.wait_control(timeout=60.0)
        g.shot(f"room_{tag}")

    g.newgame()
    st = g.warp(COPY, entrance=0)
    g.check(st.field_id == COPY, "the copy loads", f"field {st.field_id}")
    g.wait_frames(90)
    g.shot("room")
    push("shut", False)
    g.shot("at_the_shut_gate")
    press("opening")
    g.shot("open")
    enter("entry_open")

    g.start_battle(FIGHT)
    notes["fight"] = g.fight(finish=False)
    for _ in range(400):
        if not g.state.in_battle:
            break
        g.send("press confirm 2", "wait 3")
    g.timescale(SLOW)
    try:
        notes["back"] = watch_in(g, "back", most=96)       # the black before it can be too short to be caught
    finally:
        g.timescale(1.0)
    g.wait_control(timeout=60.0)

    press("closing")
    push("shut again", False)
    enter("entry_shut")
    push("shut on a later visit", False)
    press("again")
    go()
    g.send("hold up 150", "wait 152")
    st = g.wait_for(lambda s: s.field_id == YARD, timeout=30.0, what="the Drill Yard, through the open gate")
    g.check(st.field_id == YARD, "through the open gate into the Drill Yard", f"field {st.field_id}")
    print(json.dumps(notes))


if __name__ == "__main__":
    make()
