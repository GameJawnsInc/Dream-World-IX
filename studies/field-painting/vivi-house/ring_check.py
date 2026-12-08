"""Photograph the outside (31520) at two fixed spots, for a before/after look at its front pieces' edges.

    py tools/play.py studies/field-painting/vivi-house/ring_check.py

New Game, warp to the spawn at the foot of the path (the camera sits low, over the fence), a frame; then
warp to entrance 1 below the door (the camera sits high, under the birch), a frame. Nothing is walked or
pressed, so two runs put the camera in the same place and their frames differ only where the art does.
The harness closes the game when the run ends.

Why: the fence and the birch were cut opaque along the frame's edge and clear along the other, and the
engine samples each layer's PNG with wrap mode REPEAT, so each drew a 1-px line down its far edge (the
Hollowmere art pass proved the mechanism in the game). Run this before and after giving the pieces a clear
ring, then compare the two runs' frames with ``ring_diff.py``. Run it at 1920x1080 (``play1080.py``): at the
harness's 1280x720 the fence's line falls between pixel centres and both runs' frames match there.
"""

FIELD = 31520
SPOTS = (("spawn", None), ("door", 1))       # (frame name, arrival entrance; None = the [player] spawn)


def run(g, field=FIELD):
    g.newgame()
    for name, entrance in SPOTS:
        st = g.warp(field, entrance=entrance)
        g.check(st.field_id == field, f"arrived at Vivi's house ({name})", f"field {st.field_id}")
        g.wait_control(timeout=60.0)
        g.wait_frames(180)                       # the entry fade and the camera's settle
        st = g.state
        g.check(bool(st.control), f"standing at the {name} with control", f"at ({st.player_x}, {st.player_z})")
        g.shot(f"vivi-{name}")
