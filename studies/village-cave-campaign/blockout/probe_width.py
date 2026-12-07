"""Two in-game checks after the first walk of Hollowmere.

    py tools/play.py studies/village-cave-campaign/blockout/probe_width.py

1  THE INN'S COUNTER NPCS. They stand on walkmesh islands now (plans/inn.py, planlib.Plan.island). Read the
   live object positions the engine publishes and check the Innkeeper and the Shopkeeper are where the plan
   put them, not reset onto the open floor.
2  THE FIRST-ENTRY WIDTH. Hypothesis: on the first entry into a 384-wide custom room after a room of another
   width, the engine sizes the widescreen view from the PREVIOUS room's BG camera
   (NarrowMapList.MapWidth's custom-id fallback reads EventEngine.fieldmap.GetCurrentBgCamera() during the
   load), so the background sits 7 field px off the characters; a second entry reads the right camera.
   Frames: square -> lane at +1 s, +3 s, +6 s and after a short walk; then lane -> lane (second entry).
   And the same for the reverse: lane -> square (wide after narrow), then square -> square.
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rooms as RM  # noqa: E402

OUT = RM.OUT / "probe_width.json"
INN, SQUARE, LANE = 31603, 31600, 31601
COUNTER_NPCS = {"Innkeeper": (-523, -77), "Shopkeeper": (925, -560)}


def settle(g):
    try:
        g.wait_control(timeout=10.0)
    except Exception:                                  # noqa: BLE001 -- the square's once-only narration
        g.watch_cutscene(timeout=60.0, choices="default")


def run(g):
    rep = {"inn": {}, "frames": []}
    g.newgame()
    g.no_encounters(True)

    # ---- 1: the inn
    g.warp(INN, entrance=1)
    g.wait_frames(180)
    settle(g)
    objs = g.state.objects or []
    rep["inn"]["objects"] = [{k: o.get(k) for k in ("uid", "sid", "x", "z", "shown")} for o in objs]
    for name, (px, pz) in COUNTER_NPCS.items():
        best = min((math.hypot(o["x"] - px, o["z"] - pz) for o in objs if o.get("x") is not None), default=1e9)
        g.check(best <= 40, f"inn: an actor stands at the {name}'s spot", f"nearest {best:.0f} from ({px},{pz})")
        rep["inn"][name] = round(best, 1)
    rep["inn"]["shot"] = str(g.shot("inn-counters"))

    # ---- 2: the width on a first entry vs a second
    def frames(tag, waits=(60, 120, 180)):
        for w in waits:
            g.wait_frames(w)
            rep["frames"].append({"tag": f"{tag}+{w}", "field": g.state.field_id, "shot": str(g.shot(f"{tag}-{w}"))})

    g.warp(SQUARE, entrance=0)
    settle(g)
    g.warp(LANE, entrance=0)                           # first entry, from the wide square
    settle(g)
    frames("lane-first")
    g.walk("left", 40)
    frames("lane-first-walked", (30,))
    g.warp(LANE, entrance=0)                           # second entry, from the lane itself
    settle(g)
    frames("lane-second", (60,))
    g.warp(SQUARE, entrance=0)                         # wide after narrow
    settle(g)
    frames("square-first", (60, 180))
    g.warp(SQUARE, entrance=0)
    settle(g)
    frames("square-second", (60,))

    OUT.parent.mkdir(parents=True, exist_ok=True)      # out/ is gitignored: absent in a fresh worktree
    OUT.write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
