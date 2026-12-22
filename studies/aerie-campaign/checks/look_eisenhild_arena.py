"""Look at Commander Eisenhild's arena in the game: the opening, the idle camera, two blows and what the stand-in does.

    py studies/aerie-campaign/checks/look_eisenhild_arena.py harmless   # deploy a copy that cannot kill a New Game's Zidane
    py tools/play.py studies/aerie-campaign/checks/look_eisenhild_arena.py
    py studies/aerie-campaign/checks/look_eisenhild_arena.py real       # HG_EISENHILD/battle.toml as committed

The battle is started from the Shrine (31706) by the harness: no scene in the room starts it yet. Frames go to the run's
shots folder, tiled into out/eisenhild_look.png.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ROOM, SCENE = 31706, 31721
HARMLESS = """
[[scene.enemy]]
slot = 0
type = 0
hp = 30000
level = 1
speed = 1
strength = 1
magic = 1
"""


def deploy(kind):
    s = (HERE.parent / "HG_EISENHILD" / "battle.toml").read_text(encoding="utf-8")
    dst = HERE.parent / "out" / "eisenhild_battle" / "project" / "battle.toml"
    if kind == "harmless":
        s += HARMLESS + "".join(f"\n[[battle_patch]]\nscene = {SCENE}\n" if i < 0 else f"\n[[battle_patch.attack]]\nindex = {i}\npower = 1\n" for i in range(-1, 9))
    dst.write_text(s, encoding="utf-8", newline="\n")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "deploy_battle.py"), str(dst)], text=True, capture_output=True)
    print(kind + ":", next((ln for ln in (r.stdout + r.stderr).splitlines() if "deployed" in ln or "rror" in ln), "?"))
    return r.returncode


def run(g):
    from PIL import Image
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 0 -1")
    g.wait_for(lambda s: s.field_id == ROOM and s.ui_state == "FieldHUD", timeout=60.0, what="the Shrine")
    g.wait_frames(60)
    g.start_battle(SCENE)
    shots = []

    def shoot(n, gap):
        for _ in range(n):
            if not g.state.in_battle:
                return
            shots.append(Path(str(g.shot(f"arena-{len(shots):02d}"))))
            g.wait_frames(gap)
    shoot(8, 25)
    for _ in range(2):
        try:
            g.wait_turn(timeout=60.0)
        except Exception as e:  # noqa: BLE001
            print("no turn:", e)
            break
        g.battle_act("Attack")
        shoot(8, 20)
    g.check(len(shots) >= 16, "the fight ran long enough to look at", f"{len(shots)} frames")
    ims = [Image.open(p).convert("RGB").resize((640, 360)) for p in shots]
    sheet = Image.new("RGB", (640 * 4, 360 * ((len(ims) + 3) // 4)))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 4) * 640, (i // 4) * 360))
    out = HERE / "out" / "eisenhild_look.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print("sheet:", out)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("harmless", "real"):
        raise SystemExit(__doc__)
    raise SystemExit(deploy(sys.argv[1]))
