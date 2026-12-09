"""CHECK 3 in the game: a low camera (6 deg, distance 9000, fov 22: low_room 31733) and a high one (48 deg, high_room 31734).

    py tools/play.py studies/aerie-campaign/checks/check_angles.py

In each room the player walks to the four corners of the floor (150 in from the walkmesh's edge) and the middle,
and a frame is taken at each. The picture is numbered row bands with the walkmesh outline in yellow, so each
frame shows whether his feet stand inside the painted outline at that corner -- the projection the kit painted
against agreeing with the one the engine draws with -- and which canvas rows the view shows.

Writes out/check_angles.json (gitignored).
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out" / "check_angles.json"
ROOMS = {
    "low": (31733, [(0, -3000), (-600, -1650), (600, -1650), (600, -4350), (-600, -4350)]),
    "high": (31734, [(0, -1100), (-1050, -250), (1050, -250), (1050, -1950), (-1050, -1950)]),
}


def run(g):
    report = {}
    g.newgame()
    g.no_encounters(True)
    for tag, (fid, spots) in ROOMS.items():
        g.warp(fid)
        g.wait_frames(60)
        rows = []
        for i, (x, z) in enumerate(spots):
            if i:
                try:
                    g.walk_to(x, z, tolerance=80.0, max_bursts=40)
                except Exception as err:                        # noqa: BLE001 -- a short walk is still a reading
                    g._log(f"{tag} walk to {(x, z)}: {err!r}")
            g.wait_frames(45)
            st = g.state
            at = (st.player_x, st.player_z)
            off = None if at[0] is None else round(((at[0] - x) ** 2 + (at[1] - z) ** 2) ** 0.5)
            rows.append({"goal": [x, z], "at": at, "off": off, "shot": str(g.shot(f"{tag}-{i}"))})
            g.check(off is not None and off <= 120, f"{tag}: reached spot {i} {(x, z)}", f"at {at}, off {off}")
        report[tag] = rows
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
