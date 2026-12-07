"""Photograph Pond Lane's art pass in the real game: the picture, and the front pieces doing their job.

    py tools/play.py studies/village-cave-campaign/artpass/probe_lane.py

New Game, warp to Pond Lane (31601), a frame at the default spawn; then along the walkable floor (the harness
walks straight lines, so each trip is a list of waypoints round the pond and the Herbalist):
    lane-jetty   out along the jetty to just short of the Fisher (he and the mooring posts, front piece 12)
    lane-yard    the Elder's yard, below the porch (arrival 2's spot)
    lane-fence   up the side path, behind the garden's north fence (front piece 11 drawn over Zidane)
The doorstep itself is the warp to the Elder's house, so the porch piece (10) is seen only on the way in.
"""
import math

TRIPS = {
    "lane-jetty": [(-640, -1060), (-650, -1250), (-650, -1600)],
    "lane-yard": [(-650, -1250), (-700, -980), (-820, -640), (-520, -250)],
    "lane-fence": [(-820, -640), (-700, -980), (-250, -1060), (150, -1110), (330, -920), (420, -500), (600, -330),
                   (1000, -250)],
}


def run(g):
    g.newgame()
    g.no_encounters(True)
    g.warp(31601, entrance=0)
    g.wait_frames(90)
    g.check(g.state.field_id == 31601, "Pond Lane is up", f"field {g.state.field_id}")
    g.shot("lane-spawn")
    for name, points in TRIPS.items():
        for (x, z) in points:
            try:
                g.walk_to(x, z, tolerance=60.0, max_bursts=40)
            except Exception as err:                     # noqa: BLE001 -- a frame is still worth having
                g._log(f"{name}: walk to ({x}, {z}) ended: {err!r}")
        g.wait_frames(30)
        st = g.state
        x, z = points[-1]
        px, _py, pz = st.pos
        near = px is not None and math.hypot(px - x, pz - z) <= 90.0
        g.check(st.field_id == 31601 and near, f"{name}: stood at ({x}, {z}) on Pond Lane",
                f"field {st.field_id} at {st.pos}")
        g.shot(name)
