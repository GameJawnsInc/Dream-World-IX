"""Harness scenario: photograph the prop-transplant bench (field 31500) in the real engine.

    py tools/play.py studies/field-art-pastiche/bench_look.py --label pastiche-bench
"""
FIELD = 31500
BESIDE = (765, -894)  # a walkable point just in front of the transplanted barrel (canvas 95, 219)


def run(g):
    g.newgame()
    g.warp(FIELD)
    g.wait_frames(120)
    g.shot("01-arrival")
    if BESIDE:
        try:
            g.walk_to(*BESIDE, tolerance=80.0)
            g.settle()
        except Exception as e:  # noqa: BLE001 - the picture is the point; a short walk is not a failure
            print("walk_to stopped early:", e)
        g.wait_frames(30)
        g.shot("02-beside-the-barrel")
    st = g.state
    g.check(getattr(st, "field", None) == FIELD, "the bench field is the one on screen", f"field={getattr(st, 'field', None)}")
