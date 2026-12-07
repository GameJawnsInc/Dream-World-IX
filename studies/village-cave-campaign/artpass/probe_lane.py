"""Photograph Pond Lane's art pass in the real game: the picture, and the front pieces doing their job.

    py tools/play.py studies/village-cave-campaign/artpass/probe_lane.py

New Game, warp to Pond Lane (31601), and a frame at the default spawn; then walk onto the jetty's tip (behind
the mooring posts, front piece 12) and up onto the Elder's doorstep (under the porch and the hat's brim,
front piece 10), a frame at each. The frames land in the run's shots/ folder.
"""


def run(g):
    g.newgame()
    g.no_encounters(True)
    g.warp(31601, entrance=0)
    g.wait_frames(90)
    g.shot("lane-spawn")
    for name, (x, z) in (("lane-jetty", (-650, -1800)), ("lane-porch", (-520, 230)), ("lane-garden", (560, -560))):
        try:
            g.walk_to(x, z, tolerance=70.0, max_bursts=40)
        except Exception as err:                         # noqa: BLE001 -- a frame is still worth having
            g._log(f"walk to {name} ended: {err!r}")
        g.wait_frames(30)
        g.shot(name)
        g.walk_to(150, -1110, tolerance=90.0, max_bursts=40)
