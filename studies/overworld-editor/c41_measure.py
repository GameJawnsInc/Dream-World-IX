"""Rung C41: read ``c41_lab.json`` (the engine's [Minimap] lines) and say where the party arrow is drawn against the
dots' own frame and against the registered art.

    py studies/overworld-editor/c41_measure.py <run dir or c41_lab.json>

For each full-map opening:

- the DOT FRAME: every dot drawn is ``(vx, vy) -> screen centre``; the engine places them at
  ``12.5 + vx * mx, -12.5 - vy * my + H`` under one parent, so screen x is linear in vx and screen y in vy. Fitted by
  least squares (the residual says how exact that is).
- where the party SHOULD be in that frame: its table pixel from the dots' own scale (map 1: ``x * 240/1536,
  -z * 200/1280``, which every stock dot fits to a median 0.3; map 0: ``mapdots.MIST_FIT``, the fit to the 26 stock
  Mist-chart dots), through the fitted frame.
- where the art says it should be: the registered art frame (``navimap.WORLD_MAP_ART_FRAME`` /
  ``MIST_MAP_ART_FRAME``) on the map image's own screen rect.

and the arrow's centre minus each, in screen pixels and in the map image's own pixels (1273 wide). Screen y is
bottom-up, so a positive dy is NORTH and a negative dx is WEST.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ff9mapkit"))
from ff9mapkit.world import mapdots, navimap  # noqa: E402

NUM = r"(-?\d+(?:\.\d+)?)"
PT = rf"\({NUM}, {NUM}\)"
FULL = re.compile(rf"full map (\d): party at world {PT}; arrow centre {PT}, pivot {PT}; cone pivot {PT}; "
                  rf"cursor pivot {PT}; map widget (.+?) \((\d+)x(\d+), rect {PT}-{PT}\); scale {PT}; "
                  rf"screen (\d+)x(\d+); (?:stock arrow {PT}; )?dots(.*)")
DOT = re.compile(rf"(\d+):(-?\d+),(-?\d+)={PT}")
MINI = re.compile(rf"minimap (-?\d+): party at world {PT}; arrow centre {PT}, pivot {PT}; cone pivot {PT}; "
                  rf"minimap widget (.+?) \((\d+)x(\d+), rect {PT}-{PT}\); sprite (.+?) '([^']*)' \((\d+)x(\d+), "
                  rf"rect {PT}-{PT}\)")
IMG = re.compile(rf" ([^\[;]+?) \[(\w+) (\d+)x(\d+)(?:, texture (\S*) (\d+)x(\d+))?\] {PT}-{PT};")


def table_px(mapno: int, x: float, z: float) -> tuple[float, float]:
    if mapno == 1:
        sx, sy = mapdots.FULL_MAP_SCALE
        return x * sx, -z * sy
    (ax, bx), (ay, by) = mapdots.MIST_FIT
    return ax * x + bx, ay * -z + by


def art_px(mapno: int, x: float, z: float, rect) -> tuple[float, float]:
    """The party on the registered art, in SCREEN pixels: ``rect`` = the image's screen rect (x0, y0, x1, y1)."""
    fx, fy, fw, fh = navimap.WORLD_MAP_ART_FRAME if mapno == 1 else navimap.MIST_MAP_ART_FRAME
    u, t = x / 1536.0, -z / 1280.0
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    return x0 + (fx + u * fw) * w, y1 - (fy + t * fh) * h          # image y runs down from the top edge (y1)


def fit(dots):
    v = np.array([(d[1], d[2]) for d in dots], float)
    s = np.array([(d[3], d[4]) for d in dots], float)
    ax = np.polyfit(v[:, 0], s[:, 0], 1)
    ay = np.polyfit(v[:, 1], s[:, 1], 1)
    res = np.hypot(np.polyval(ax, v[:, 0]) - s[:, 0], np.polyval(ay, v[:, 1]) - s[:, 1])
    return ax, ay, float(res.max())


def full_line(line: str, images: list[str]) -> dict:
    m = FULL.search(line)
    if not m:
        raise ValueError("not a full-map line: " + line[:120])
    g = [float(v) if re.fullmatch(r"-?\d+(?:\.\d+)?", v or "") else v for v in m.groups()]
    mapno = int(g[0])
    x, z = g[1], g[2]
    arrow, pivot = (g[3], g[4]), (g[5], g[6])
    dots = [(int(d.group(1)), int(d.group(2)), int(d.group(3)), float(d.group(4)), float(d.group(5)))
            for d in DOT.finditer(m.group(len(m.groups())))]
    ax, ay, worst = fit(dots)
    tx, ty = table_px(mapno, x, z)
    want = (float(np.polyval(ax, tx)), float(np.polyval(ay, ty)))
    out = {"map": mapno, "party": (x, z), "arrow": arrow, "pivot": pivot, "dots": len(dots), "fit_worst_px": worst,
           "scale_px_per_table": (float(ax[0]), float(ay[0])), "dot_frame": want,
           "vs_dots": (arrow[0] - want[0], arrow[1] - want[1]), "widget": (g[11], g[12], g[13]),
           "screen": (g[20], g[21])}
    if g[22] is not None:                        # s177's line also says where stock would have drawn the arrow
        out["stock_arrow"] = (g[22], g[23])
        out["stock_vs_dots"] = (g[22] - want[0], g[23] - want[1])
    # the map image: the UI2DSprite "Full Map" (its texture carries no name in the log)
    for ln in images:
        if not ln.startswith(f"[Minimap] full map {mapno} images:"):
            continue
        for im in IMG.finditer(ln):
            if im.group(1).strip() == "Full Map":
                rect = tuple(float(im.group(k)) for k in (8, 9, 10, 11))
                ax_ = art_px(mapno, x, z, rect)
                per_px = (rect[2] - rect[0]) / 1273.0
                out.update(image=im.group(1), image_rect=rect, art=ax_,
                           vs_art=(arrow[0] - ax_[0], arrow[1] - ax_[1]),
                           vs_art_image_px=((arrow[0] - ax_[0]) / per_px, (arrow[1] - ax_[1]) / per_px),
                           dot_frame_vs_art=(want[0] - ax_[0], want[1] - ax_[1]))
    return out


def main(path: str) -> int:
    p = Path(path)
    if p.is_dir():
        p = p / "c41_lab.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    for r in data["runs"]:
        for line in r["full"]:
            o = full_line(line, r.get("images") or [])
            print(f"{r['label']}: map {o['map']}, party ({o['party'][0]:.0f}, {o['party'][1]:.0f}), {o['dots']} dots "
                  f"(frame fit worst {o['fit_worst_px']:.2f}px, {o['scale_px_per_table'][0]:.3f} px per table px)")
            dx, dy = o["vs_dots"]
            print(f"   arrow vs the dots' frame: dx {dx:+.1f}  dy {dy:+.1f} screen px")
            if "stock_vs_dots" in o:
                sx_, sy_ = o["stock_vs_dots"]
                print(f"   stock's arrow would be:   dx {sx_:+.1f}  dy {sy_:+.1f} screen px")
            if "vs_art" in o:
                ax_, ay_ = o["vs_art"]
                ix, iy = o["vs_art_image_px"]
                fx, fy = o["dot_frame_vs_art"]
                print(f"   arrow vs the art:         dx {ax_:+.1f}  dy {ay_:+.1f} screen px "
                      f"({ix:+.1f}, {iy:+.1f} image px); dot frame vs art {fx:+.1f}, {fy:+.1f}")
        for line in r["mini"]:
            print(f"   minimap: {line[:220]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
