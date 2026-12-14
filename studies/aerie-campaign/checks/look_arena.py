"""Look at the Stormroc's arena in the game: frames of the fight's opening camera and its first turns.

    py tools/play.py studies/aerie-campaign/checks/look_arena.py

Deploy a harmless copy of the fight first (in out/stormroc_battle/project/battle.toml: strength = 1, magic = 1,
speed = 1 and the three attack powers 1; her HP as it is), so a New Game's pair is still standing while the camera
goes round; copy HG_STORMROC/battle.toml back and deploy again afterwards. Nobody is given a command: the frames are
the opening sweep, the idle camera and whatever she does. Shots arena-00.png ... in the run's shots folder, tiled
into out/arena_look.png.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _scene  # noqa: E402
import play_s08  # noqa: E402

ROOM, N = 31708, 16


def run(g):
    from PIL import Image
    g.newgame()
    g.no_encounters(True)
    g.send(f"warp {ROOM} 1 -1")
    g.wait_for(lambda s: s.field_id == ROOM, timeout=60.0, what="the Roost")
    epoch = g.state.battle_epoch
    report = {}
    for i, marker in enumerate(play_s08.LINES, 1):
        _scene.page(g, marker, f"look-s08-{i:02d}", report)
    g.wait_for(lambda s: s.in_battle and s.battle_epoch != epoch, timeout=60.0, what="the fight")
    shots = []
    for i in range(N):
        g.wait_frames(18 if i < 8 else 60)
        if not g.state.in_battle:
            break
        shots.append(Path(str(g.shot(f"arena-{i:02d}"))))
    g.check(len(shots) == N, "the fight is still on for every frame", f"{len(shots)} of {N}")
    ims = [Image.open(p).convert("RGB").resize((640, 360)) for p in shots]
    sheet = Image.new("RGB", (640 * 4, 360 * ((len(ims) + 3) // 4)))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % 4) * 640, (i // 4) * 360))
    out = HERE / "out" / "arena_look.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print("sheet:", out)
