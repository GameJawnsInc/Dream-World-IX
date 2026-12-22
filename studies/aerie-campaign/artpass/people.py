"""PEOPLE IN THE PICTURE: a person at the height the game draws, stood all over a room's finished picture, so that a door
that is too low, a rail at the knee or a roof at the chin is SEEN before the room is walked.

    py studies/aerie-campaign/artpass/people.py --room shrine [--tag art] [--flat flat_art.png] [--raw] [--at x,n[,h] ...]
                                                              [--tall 530] [--wide 230]
    py studies/aerie-campaign/artpass/people.py --room all

The height is measured, not assumed: walk frames differenced against their plates put Freya (GEO_MAIN_F0_FRJ) at 510 to
552 to the point of her hat and Steiner (5489) at 498 to 530, in twelve rooms on all six cameras, so a person is PERSON
(530) and wide as Freya's cloak (WIDE, 230). Each figure is a flat stand-in facing the camera, cut by the render's own
depth pass where the picture stands in front of it. Green stands at a door's zone, blue at an arrival, orange at a
look-at's middle, white at an NPC, magenta where ``--at`` says (east, north, and the floor's height unless given).
``--raw`` draws them on the render itself (a test, before ``finish``). ``--tall`` and ``--wide`` are for another cast than Freya and
Steiner (``py tools/zone.py sizes vivi quina`` measures them). -> out/<key>/people.png.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "blockout"))
_argv, sys.argv = sys.argv, sys.argv[:1]
import hm  # noqa: E402

RM = hm.use_our_rooms()
sys.argv = _argv

def opt(name, default=None):
    return _argv[_argv.index(name) + 1] if name in _argv else default


PERSON, WIDE = float(opt("--tall", 530.0)), float(opt("--wide", 230.0))
# half-widths of a cloaked figure by height (fractions of WIDE / 2 and of PERSON): feet, hem, waist, shoulders, neck, brim, hat
SHAPE = [(0.0, 0.42), (0.10, 0.38), (0.13, 1.0), (0.36, 0.72), (0.58, 0.46), (0.64, 0.40), (0.67, 0.56), (0.80, 0.50), (0.86, 0.34), (1.0, 0.04)]
COL = {"door": (60, 220, 90), "arrival": (70, 150, 255), "event": (255, 160, 40), "npc": (255, 255, 255), "at": (255, 60, 220)}


def project(cam, x, n, up):
    f = cam["ff9"]
    pos, rt, vt, fw = (np.array(f[k], float) for k in ("pos", "right", "vertical", "forward"))
    rel = np.stack(np.broadcast_arrays(np.asarray(x, float) - pos[0], np.asarray(up, float) - pos[1], np.asarray(n, float) - pos[2]), -1)
    t = rel @ fw
    return cam["range"][0] / 2 + cam["proj"] * (rel @ rt) / t, cam["range"][1] / 2 - cam["proj"] * cam["k"] * (rel @ vt) / t, t


def figures(room, plan):
    out = []
    mid = lambda q: tuple(np.mean(np.asarray(q, float), 0)[:2])  # noqa: E731
    out += [("door", k, mid(q)) for k, q in plan.exits.items()]
    out += [("arrival", f"e{k}", a[0]) for k, a in plan.arrivals.items()]
    out += [("event", k, mid(q)) for k, q in plan.events.items()]
    out += [("npc", k, a[0]) for k, a in plan.npcs.items()]
    return [(kind, nm, float(p[0]), float(p[1]), None) for kind, nm, p in out]


def sheet(key):
    room = RM.Room(key)
    plan = room.plan().P
    cam = json.loads((room.out / "cam.json").read_text())
    tag = opt("--tag", "art")
    npz = np.load(room.out / f"render_{tag}.npz")
    flat = room.out / opt("--flat", f"flat_{tag}.png")
    if "--raw" in _argv or not flat.exists():
        img = Image.fromarray((np.clip(npz["rgb"][..., :3].astype(float), 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
    else:
        img = Image.open(flat).convert("RGB")
    W, H = cam["range"]
    s = max(1, int(round(1536 / 384)))                       # 4 picture pixels to a canvas pixel
    img = img.resize((W * s, H * s), Image.LANCZOS)
    z = npz["depth"].astype(float)
    if np.nanmedian(z) < 1000:
        z = z * 100.0
    z = np.asarray(Image.fromarray(z.astype(np.float32)).resize((W * s, H * s), Image.NEAREST))
    rows = figures(room, plan)
    for i, a in enumerate(_argv):
        if a == "--at":
            for spec in _argv[i + 1:]:
                if spec.startswith("--"):
                    break
                v = [float(t) for t in spec.split(",")]
                rows.append(("at", spec, v[0], v[1], v[2] if len(v) > 2 else None))
    rgb = np.asarray(img).astype(float)
    labels = []
    for kind, nm, x, n, h in rows:
        h = float(np.ravel(plan.height(np.array([x]), np.array([n])))[0]) if h is None else h
        ys = np.array([f for f, _ in SHAPE]) * PERSON + h
        half = np.array([w for _, w in SHAPE]) * WIDE / 2
        cl, r, t = project(cam, x - half, np.full(half.shape, n), ys)
        cr, _, _ = project(cam, x + half, np.full(half.shape, n), ys)
        poly = [(float(c) * s, float(q) * s) for c, q in zip(cl, r)] + [(float(c) * s, float(q) * s) for c, q in zip(cr[::-1], r[::-1])]
        m = Image.new("L", img.size, 0)
        ImageDraw.Draw(m).polygon(poly, fill=255)
        m = np.asarray(m) > 0
        seen = m & (z > float(np.mean(t)) - 25.0)
        c = np.array(COL[kind], float)
        rgb[seen] = rgb[seen] * 0.35 + c * 0.65
        hid = m & ~seen
        rgb[hid] = rgb[hid] * 0.8 + c * 0.2
        labels.append((poly[len(SHAPE) - 1], f"{nm}", tuple(int(v) for v in c)))
    out = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(out)
    for (px, py), t, c in labels:
        d.text((px + 5, py - 14), t, fill=c, stroke_width=2, stroke_fill=(0, 0, 0))
    out.save(room.out / "people.png")
    print(room.out / "people.png", out.size, len(rows), "people")


if __name__ == "__main__":
    k = opt("--room", "all")
    for key in (RM.ORDER if k == "all" else [k]):
        sheet(key)
