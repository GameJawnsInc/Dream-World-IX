"""The ground plan of the room inside Vivi's house. The render and the walkmesh both read it.

Coordinates are (east, north) in FF9 world units, the room's centre at the origin, the door due south
(toward the camera). It is the same round hut as outside, drawn bigger inside than out, as FF9 does.

    py studies/field-painting/vivi-house/plan_room.py        # draws out/interior/plan.png
"""
import math

import numpy as np

ZC = -650.0                        # the room's centre is at world (0, ZC): it puts the floor mid-picture
R_FLOOR = 900.0                    # inner face of the wall
WALL_H = 880.0                     # as outside
DOOR_HALF = 175.0                  # half the doorway's width
STEP_OUT = 1200.0                  # how far south the doorstep runs (the exit zone is on it)
HUB = (0.0, -160.0)                # every walkable point can be seen from here

# What stands on the floor. kind "disc": (x, n, radius). kind "box": (x, n, half-length, half-width, the
# direction of its length in degrees: 0 = east, 90 = north).
THINGS = {
    "stove":     ("disc", -585.0, 505.0, 150.0),
    "hearth":    ("disc", -585.0, 505.0, 235.0),
    "bookshelf": ("box", -205.0, 765.0, 185.0, 60.0, 15.0),
    "table":     ("disc", 185.0, 640.0, 165.0),
    "bed":       ("box", 610.0, 215.0, 300.0, 165.0, 112.0),
    "chest":     ("box", 640.0, -235.0, 115.0, 80.0, 70.0),
    "tub":       ("disc", -700.0, -90.0, 120.0),
    "pot":       ("disc", -600.0, -520.0, 95.0),
}
BLOCKS = ("hearth", "bookshelf", "table", "bed", "chest", "tub", "pot")   # what the walkmesh goes round
RUG = (0.0, 60.0, 330.0)
STOOL = (10.0, 470.0, 62.0)        # tucked under the table's near side; walked round, like the table

ARRIVE = (0.0, -700.0)             # just inside the door
VIVI = (-150.0, 215.0)             # by the rug, between the stove and the table
# The way out: a zone across the doorstep, outside the wall. A walker's centre stops 80 units short of the
# walkmesh's end, so the zone starts well north of it. Outer edge first: that is the way one walks out.
EXIT = [(-DOOR_HALF, -STEP_OUT), (DOOR_HALF, -STEP_OUT), (DOOR_HALF, -965.0), (-DOOR_HALF, -965.0)]


def world(p):
    """Room coordinates (east, north) -> FF9 world (x, z)."""
    return (float(p[0]), float(p[1]) + ZC)


def box_corners(t):
    _k, x, n, hl, hw, deg = t
    a = math.radians(deg)
    L, W = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    c = np.array([x, n])
    return np.array([c + L * hl + W * hw, c - L * hl + W * hw, c - L * hl - W * hw, c + L * hl - W * hw])


def blocked(p, margin=0.0):
    """True where the floor is taken: outside the wall, or under a piece of furniture."""
    p = np.asarray(p, float)
    if math.hypot(p[0], p[1]) > R_FLOOR - 12 - margin:
        return True
    things = [THINGS[k] for k in BLOCKS] + [("disc",) + STOOL]
    for t in things:
        if t[0] == "disc":
            if math.hypot(p[0] - t[1], p[1] - t[2]) < t[3] + margin:
                return True
        else:
            a = math.radians(t[5])
            d = p - np.array([t[1], t[2]])
            u, v = d[0] * math.cos(a) + d[1] * math.sin(a), -d[0] * math.sin(a) + d[1] * math.cos(a)
            if abs(u) < t[3] + margin and abs(v) < t[4] + margin:
                return True
    return False


def walk_rim(step_deg=5.0, margin=14.0):
    """The edge of the walkable floor as seen from HUB, counter-clockwise, starting and ending on the door
    jambs. The engine keeps a walker's centre 80 units inside this edge, so it runs right up to things."""
    hub = np.array(HUB)
    jr, jl = np.array([DOOR_HALF, -R_FLOOR + 14]), np.array([-DOOR_HALF, -R_FLOOR + 14])
    a0 = math.degrees(math.atan2(jr[1] - hub[1], jr[0] - hub[0]))
    a1 = math.degrees(math.atan2(jl[1] - hub[1], jl[0] - hub[0])) + 360.0
    rim = [jr]
    n = int(round((a1 - a0) / step_deg))
    for i in range(1, n):
        a = math.radians(a0 + (a1 - a0) * i / n)
        d = np.array([math.cos(a), math.sin(a)])
        r = 20.0
        while r < 2000 and not blocked(hub + d * (r + 10), margin):
            r += 10.0
        rim.append(r)
    # an opening along the rim: a pocket too narrow to stand in (between the table and the bed, say) is
    # closed off, so the edge is one a walker slides along and never wedges in
    from scipy import ndimage
    rr = ndimage.grey_opening(np.array(rim[1:], float), size=5, mode="nearest")
    pts = [jr] + [hub + np.array([math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                                  math.sin(math.radians(a0 + (a1 - a0) * i / n))]) * rr[i - 1] for i in range(1, n)]
    pts.append(jl)
    return np.array(pts)


def walkmesh():
    """``(vertices (n, 2), triangles)``: a fan from HUB round the rim, plus the doorstep beyond the jambs."""
    rim = walk_rim()
    v = [np.array(HUB)] + list(rim)
    tris = [(0, i, i + 1) for i in range(1, len(rim))]
    jr, jl = 1, len(rim)
    tris.append((0, jl, jr))                                  # the wedge between the hub and the doorway
    v += [np.array([DOOR_HALF, -STEP_OUT]), np.array([-DOOR_HALF, -STEP_OUT])]
    sr, sl = len(v) - 2, len(v) - 1
    tris += [(jr, jl, sl), (jr, sl, sr)]
    return np.array(v), tris


def main():
    from pathlib import Path

    from PIL import Image, ImageDraw
    out = Path(__file__).resolve().parent / "out" / "interior"
    out.mkdir(parents=True, exist_ok=True)
    s, half = 0.38, 1250
    def px(p):
        return ((p[0] + half) * s, (half - p[1]) * s)
    im = Image.new("RGB", (int(2 * half * s), int(2 * half * s)), (30, 28, 26))
    dr = ImageDraw.Draw(im)
    dr.ellipse([px((-R_FLOOR, R_FLOOR)), px((R_FLOOR, -R_FLOOR))], outline=(150, 120, 90), width=3)
    v, tris = walkmesh()
    for t in tris:
        dr.polygon([px(v[i]) for i in t], outline=(90, 150, 90), fill=(40, 70, 40))
    for name, t in THINGS.items():
        col = (200, 150, 100)
        if t[0] == "disc":
            dr.ellipse([px((t[1] - t[3], t[2] + t[3])), px((t[1] + t[3], t[2] - t[3]))], outline=col, width=2)
        else:
            dr.polygon([px(c) for c in box_corners(t)], outline=col)
        dr.text(px((t[1] - 60, t[2] + 10)), name, fill=(240, 230, 210))
    dr.ellipse([px((RUG[0] - RUG[2], RUG[1] + RUG[2])), px((RUG[0] + RUG[2], RUG[1] - RUG[2]))], outline=(170, 90, 90))
    dr.polygon([px(p) for p in EXIT], outline=(255, 120, 60))
    for p, c in ((ARRIVE, (90, 210, 255)), (VIVI, (255, 235, 90)), (HUB, (255, 255, 255))):
        dr.ellipse([px((p[0] - 80, p[1] + 80)), px((p[0] + 80, p[1] - 80))], outline=c)
    im.save(out / "plan.png")
    print("wrote", out / "plan.png", "walkmesh", len(v), "vertices", len(tris), "triangles")


if __name__ == "__main__":
    main()
