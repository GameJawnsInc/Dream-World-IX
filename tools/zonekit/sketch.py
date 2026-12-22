"""Every room of a plan as plain blocks, to scale, through its own camera, with the game's window marked.

    py tools/zone.py sketch studies/<zone> [KEY ...] [--png FILE]        out/sketch.png: all rooms on one sheet

It needs no Blender, no ground plan and no blockout: numbers are enough. It answers where things stand, how big they are beside
a person, and how much of the canvas the game shows from one spot, on the day the plan is written. It is not a blockout
and says nothing about the look. (The first zone planned with these skills drew itself this way by hand, on trial; this is
that drawing code, made to serve any zone.)

Without more, a room is its floor (the starting floor of ``zone.py rooms``, or once there is a ground plan its own, with its doors in
blue, its look-ats in yellow and its people), a post for every [[show]] row, as tall as the row says and with its name, and the
leader on the first spot it must be seen from. Gray is where nothing is planned yet.
``studies/<zone>/sketch.py`` may say more, with one function a room, named by its key; ``p`` is a ``Picture``:

    def street(p):
        p.box(-3000, -1000, -200, 5000, 0, 1250, "#7c564a")      # west, east, south, north, foot, top, color
        p.stairs(880, 1700, -930, -380, 0, 450, 8, "#8b8f88")
        p.person(300, 60)                                         # somebody beside the leader
        p.stand = (0, -650, 0)                                    # where the player is; the game's window follows

    def stair__high_water(p): ...                                 # a second picture of the room ``stair``
    def leader(p, east, north, up): ...                           # who walks here, drawn your own way (else a blue figure)

A function draws the whole room: call ``p.floor()`` for the plain floor. ``p.posts()`` puts the [[show]] rows over it, to see
that the blocks and the rows agree. Points are (east, north, up), the plans' order; colors are "#rrggbb". A whole zone drawn
so: studies/zone-planning/trials/glasswick/sketch.py.
"""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

from . import checks as C
from . import registry as R
from . import views as V

FINE = 2                                                # drawn this many times larger, then reduced
FLOORS = {"high": (-1400, 700), "cave": (-1500, 400)}    # south and north end of a starting floor; the others -1500 to 300 (scaffold.plan_py)
GROUND = {"exterior": "#a59a86", "interior": "#8d7c6d", "cave": "#74685f"}


def rgb(color):
    import numpy as np
    if isinstance(color, str):
        return np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], float) / 255.0
    return np.asarray(color, float)


class Picture:
    """One room's canvas: a depth buffer behind the room's camera, a light, and the blocks put into it."""

    def __init__(self, zone, key, ambient=0.5, sunlit=0.6):
        import numpy as np
        row = zone.rooms[key]
        self.zone, self.key, self.eye = zone, key, V.Eye(zone.cameras[row["camera"]])
        self.w, self.h = (int(v) * FINE for v in self.eye.range)
        self.rgb, self.depth, self.who = np.zeros((self.h, self.w, 3)), np.zeros((self.h, self.w)), np.zeros((self.h, self.w), int)      # depth: 1 / distance
        self.n, self.ambient, self.sunlit, self.lamps, self.haze, self.words, self.stand = 0, ambient, sunlit, [], None, [], None
        sun = np.array(zone.sun or (0.55, 0.30, -0.78), float)
        self.sun = sun / np.linalg.norm(sun)
        self.rgb[:] = rgb("#6f7371")
        if row["kind"] == "exterior":
            self.sky("#a9c2cf", "#e6e9e4")
        else:
            self.ambient, self.sunlit = 0.75, 0.15

    # ---- light and air
    def sky(self, top, low):
        """The sky from the top of the canvas down to the horizon (the usual cameras show none). Before anything else is drawn."""
        import numpy as np
        rows = np.arange(self.h) / FINE
        t = np.clip(rows / max(self.eye.horizon, 1.0), 0, 1)[:, None, None]
        # a few rows past the horizon, for the ground one draws ends short of it
        self.rgb[:] = np.where(((rows < self.eye.horizon + 5) & (self.eye.horizon > 0))[:, None, None], rgb(top) * (1 - t) + rgb(low) * t, self.rgb)

    def dark(self, ambient=0.12):
        """A room lit by its lamps alone, and black where nothing is drawn: call it first, then ``lamp``."""
        self.ambient, self.sunlit = ambient, 0.0
        self.rgb[self.depth == 0] = 0.03

    def lamp(self, at, color="#ff9a35", power=1.5, reach=500.0):
        """A light at (east, north, up) for all that is drawn after it; ``reach`` is where it has fallen to half."""
        self.lamps.append((at, rgb(color), power, reach))

    def _lit(self, base, pos, normal):
        import numpy as np
        light = np.full(pos.shape, self.ambient) + self.sunlit * max(0.0, -float(normal @ self.sun))
        for at, color, power, reach in self.lamps:
            to = np.asarray(at, float) - pos
            far = np.linalg.norm(to, axis=-1)
            facing = 0.45 + 0.55 * np.clip((to @ normal) / np.maximum(far, 1.0), 0, 1)
            light = light + (power * facing / (1.0 + (far / reach) ** 2))[..., None] * color
        return base * light

    # ---- the one way onto the canvas
    def _tri(self, tri):
        import numpy as np
        s = np.array([self.eye._px(p[0], p[2], p[1]) for p in tri])
        x, y, w = s[:, 0] * FINE, s[:, 1] * FINE, 1.0 / s[:, 2]
        x0, x1 = max(math.floor(x.min()), 0), min(math.ceil(x.max()) + 1, self.w)
        y0, y1 = max(math.floor(y.min()), 0), min(math.ceil(y.max()) + 1, self.h)
        area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        if x0 >= x1 or y0 >= y1 or abs(area) < 1e-9:
            return None
        px, py = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        a = ((x[1] - px) * (y[2] - py) - (x[2] - px) * (y[1] - py)) / area
        b = ((x[2] - px) * (y[0] - py) - (x[0] - px) * (y[2] - py)) / area
        c = 1.0 - a - b
        inside = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
        if not inside.any():
            return None
        near = np.where(inside, a * w[0] + b * w[1] + c * w[2], 1.0)
        pos = (a * w[0])[..., None] * tri[0] + (b * w[1])[..., None] * tri[1] + (c * w[2])[..., None] * tri[2]
        return (slice(y0, y1), slice(x0, x1)), inside, near, pos / near[..., None]

    def _tris(self, pts, nearest=250.0):
        """The polygon as triangles on the canvas, cut off where it comes nearer to the camera than ``nearest``."""
        import numpy as np
        pts, ring = [tuple(float(v) for v in p) for p in pts], []
        d = [self.eye._px(p[0], p[2], p[1])[2] - nearest for p in pts]
        for i, p in enumerate(pts):
            q, a, b = pts[(i + 1) % len(pts)], d[i], d[(i + 1) % len(pts)]
            if a >= 0:
                ring.append(p)
            if (a >= 0) != (b >= 0):
                ring.append(tuple(p[k] + (q[k] - p[k]) * a / (a - b) for k in range(3)))
        for i in range(1, len(ring) - 1):
            got = self._tri(np.array([ring[0], ring[i], ring[i + 1]]))
            if got is not None:
                yield got

    def face(self, pts, color, glow=False, new=True):
        """A flat, convex polygon. ``color`` may be a function of the positions (an array of (east, north, up)) that gives colors."""
        import numpy as np
        self.n += new
        a, b, c = (np.array(p, float) for p in pts[:3])
        normal = np.cross(b - a, c - a)
        normal = normal / (np.linalg.norm(normal) or 1.0)
        normal = -normal if normal @ np.array(self.eye.forward) > 0 else normal
        for box, inside, near, pos in self._tris(pts):
            seen = inside & (near > self.depth[box])
            base = color(pos) if callable(color) else np.broadcast_to(rgb(color), pos.shape)
            col = base if glow else self._lit(base, pos, normal)
            if self.haze is not None and not glow:              # (color, the distance at which two thirds of a thing is haze)
                t = (1.0 - np.exp(-1.0 / near / self.haze[1]))[..., None]
                col = col * (1 - t) + rgb(self.haze[0]) * t
            for buf, val in ((self.rgb, col), (self.depth, near), (self.who, np.full(near.shape, self.n))):
                buf[box][seen] = val[seen]

    # ---- blocks
    def flat(self, west, east, south, north, up, color):
        self.face([(west, south, up), (east, south, up), (east, north, up), (west, north, up)], color)

    def prism(self, ground, foot, top, color, lid=None):
        """Walls round the points ``ground`` [(east, north), ...], and a lid (convex)."""
        for (a, b), (c, d) in zip(ground, [*ground[1:], ground[0]]):
            self.face([(a, b, foot), (c, d, foot), (c, d, top), (a, b, top)], color)
        self.face([(a, b, top) for a, b in ground], color if lid is None else lid)

    def box(self, west, east, south, north, foot, top, color, lid=None):
        self.prism([(west, south), (east, south), (east, north), (west, north)], foot, top, color, lid)

    def stairs(self, a, b, south, north, foot, top, steps, color):
        """Steps that climb from east ``a`` to east ``b``."""
        for i in range(steps):
            p, q = a + (b - a) * i / steps, a + (b - a) * (i + 1) / steps
            self.box(min(p, q), max(p, q), south, north, foot, foot + (top - foot) * (i + 1) / steps, color)

    def drum(self, east, north, low, high, foot, top, color, arc=(0, 360), lid=None, sides=40):
        """A round thing, ``low`` its radius at the foot and ``high`` at the top. ``arc`` in degrees, 0 east, 90 north."""
        self.n += 1
        t = [math.radians(arc[0] + (arc[1] - arc[0]) * i / sides) for i in range(sides + 1)]
        for a, b in zip(t, t[1:]):
            self.face([(east + r * math.cos(v), north + r * math.sin(v), up) for r, v, up in ((low, a, foot), (low, b, foot), (high, b, top), (high, a, top))], color, new=False)
        if lid is not None and high > 0:
            self.face([(east + high * math.cos(a), north + high * math.sin(a), top) for a in t[:-1]], lid)

    def dome(self, east, north, radius, foot, high, color, arc=(0, 360), glow=False, sides=36, rings=8):
        self.n += 1
        t = [math.radians(arc[0] + (arc[1] - arc[0]) * i / sides) for i in range(sides + 1)]
        f = [math.pi / 2 * i / rings for i in range(rings + 1)]

        def at(a, e):
            return east + radius * math.cos(e) * math.cos(a), north + radius * math.cos(e) * math.sin(a), foot + high * math.sin(e)
        for a, b in zip(t, t[1:]):
            for d, e in zip(f, f[1:]):
                self.face([at(a, d), at(b, d), at(b, e), at(a, e)], color, glow, new=False)

    def disc(self, east, north, radius, up, color, squash=1.0, glow=False):
        """A round patch on the ground; ``squash`` below 1 makes it shallower from south to north."""
        t = [2 * math.pi * i / 32 for i in range(32)]
        self.face([(east + radius * math.cos(a), north + radius * squash * math.sin(a), up) for a in t], color, glow)

    def card(self, east, north, up, shape, color, glow=False):
        """A flat figure that faces south: ``shape`` is [(east, up), ...] from its foot."""
        self.face([(east + a, north, up + b) for a, b in shape], color, glow)

    def person(self, east, north, up=0.0, color="#6d7a72", high=None):
        """Somebody standing. ``high`` is the zone's ``person`` unless you say another (``zone.py sizes`` knows)."""
        k = (high or self.zone.person) / 100.0
        self.card(east, north, up, [(-24 * k, 0), (24 * k, 0), (15 * k, 76 * k), (-15 * k, 76 * k)], color)
        self.card(east, north - 1, up, [(-10 * k, 74 * k), (10 * k, 74 * k), (10 * k, 100 * k), (-10 * k, 100 * k)], "#c9a48c")

    def glow(self, at, color, size, power=0.7, sunk=False):
        """Light one sees and not only light that is cast: a soft disc ``size`` across; ``sunk`` shows through what stands before it."""
        import numpy as np
        c, r, d = self.eye._px(at[0], at[2], at[1])
        if d <= 0:
            return
        rad = max(size / 2 * self.eye.rows(at, 100.0) / 100.0, 2.2) * FINE
        x0, x1 = int(max(c * FINE - 3 * rad, 0)), int(min(c * FINE + 3 * rad, self.w))
        y0, y1 = int(max(r * FINE - 3 * rad, 0)), int(min(r * FINE + 3 * rad, self.h))
        if x0 >= x1 or y0 >= y1:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1]
        g = np.exp(-((xx - c * FINE) ** 2 + (yy - r * FINE) ** 2) / (0.5 * rad * rad)) * power
        g = g if sunk else g * (self.depth[y0:y1, x0:x1] < 1.0 / max(d - 60.0, 1.0))
        self.rgb[y0:y1, x0:x1] = 1 - (1 - np.clip(self.rgb[y0:y1, x0:x1], 0, 1)) * (1 - np.clip(g[..., None] * rgb(color), 0, 1))

    def water(self, pts, color="#2f6670", clear=900.0, least=0.45):
        """A sheet of water over what is drawn already: the more of it one looks through, the less one sees."""
        import numpy as np
        for box, inside, near, _pos in self._tris(pts):
            seen = inside & (near > self.depth[box])
            under = 1.0 / np.maximum(self.depth[box], 1e-7) - 1.0 / np.maximum(near, 1e-9)
            a = np.clip(1.0 - np.exp(-under / clear), least, 0.97)[..., None]
            self.rgb[box][seen] = (self.rgb[box] * (1 - a) + rgb(color) * a)[seen]
            self.who[box][seen] = 0

    def text(self, at, words, color="#141414"):
        """A word or two in the picture, middle at (east, north, up)."""
        self.words.append((at, words, color))

    # ---- what the plan itself says
    def floor(self, color=None):
        """The room's plain floor: its walkmesh once it has a ground plan, else the floor a new room starts with."""
        row = self.zone.rooms[self.key]
        color, plan = color or GROUND.get(row["kind"], "#8d7c6d"), _plan(self.zone, self.key)
        if plan is None:
            half, (south, north) = 1600 if self.zone.wide(self.key) else 800, FLOORS.get(row["camera"], (-1500, 300))
            return self.flat(-half, half, south, north, float((*_first_spot(self.zone, self.key), 0.0)[2]), color)
        v, t, _loops = plan.walkmesh()
        up = plan.floor_height(v[:, 0], v[:, 1])
        self.n += 1
        for tri in t:
            self.face([(v[i][0], v[i][1], up[i]) for i in tri], color, new=False)
        for quads, mark in ((plan.events, "#d9c36a"), (plan.exits, "#6f9fc4")):
            for quad in quads.values():
                h = max(float(plan.floor_height(x, n)[0]) for x, n in quad)
                self.face([(x, n, h + 3.0) for x, n in quad], mark)

    def people(self):
        """Everybody the ground plan has standing here."""
        plan = _plan(self.zone, self.key)
        for name, (at, _face) in (plan.npcs if plan is not None else {}).items():
            h = float(plan.floor_height(*at)[0])
            self.person(at[0], at[1], h)
            self.text((at[0], at[1], h + self.zone.person + 50.0), name.replace("_", " "), "#ffffff")

    def shows(self):
        return [s for s in self.zone.shows if s.get("room") == self.key and s.get("at")]

    def posts(self, color="#c2514a"):
        """Every [[show]] row of the room as a post with its name."""
        for s in self.shows():
            e, n, up = (*(float(v) for v in s["at"]), 0.0)[:3]
            high = float(s.get("high") or 60.0)
            half = min(max(high * 0.12, 25.0), 120.0)
            self.box(e - half, e + half, n - half, n + half, up, up + high, color)
            self.text((e, n - half, up + high + 45.0), str(s.get("what", "?")).split(",")[0], "#ffffff")

    def leader(self, own=None):
        """The leader, where the picture is looked at from."""
        spot = self.stand or _first_spot(self.zone, self.key)
        self.stand = tuple(float(v) for v in (*spot, 0.0)[:3])
        if own is None:
            self.person(*self.stand, color="#3f62a8")
        else:
            own(self, *self.stand)

    def plain(self):
        self.floor()
        self.people()
        self.posts()

    # ---- out
    def image(self):
        """The finished canvas at the game's size: what the game does not show from ``stand`` is dimmed."""
        import numpy as np
        from PIL import Image, ImageDraw
        img, edge = np.clip(self.rgb, 0, 1), np.zeros((self.h, self.w), bool)
        for a, b in ((np.s_[:, 1:], np.s_[:, :-1]), (np.s_[1:], np.s_[:-1])):       # thin ink between two blocks
            edge[a] |= (self.who[a] != self.who[b]) & (self.who[a] * self.who[b] > 0)
        img[edge] *= 0.72
        out = Image.fromarray((img ** (1 / 1.12) * 255).astype(np.uint8)).resize((self.w // FINE, self.h // FINE), Image.LANCZOS)
        if self.stand is not None and self.eye.at(self.stand) is not None:
            left, top = (int(v) for v in self.eye.window(self.stand))
            box = (left, top, left + int(min(V.WINDOW[0], self.eye.range[0])) - 1, top + int(V.WINDOW[1]) - 1)
            seen = out.crop((box[0], box[1], box[2] + 1, box[3] + 1))
            out = out.point(lambda v: int(v * 0.52 + 14))
            out.paste(seen, box[:2])
            ImageDraw.Draw(out).rectangle(box, outline=(255, 255, 255))
        d, taken = ImageDraw.Draw(out), []
        for at, words, color in self.words:
            p = self.eye.at(at)
            if p is None:
                continue
            half = d.textlength(words, font=_font(10)) / 2 + 2
            x, y = min(max(p[0], half), out.width - half), p[1]
            while any(abs(x - a) < half + b and abs(y - c) < 12 for a, b, c in taken):          # two names on one line: the later one goes up
                y -= 12
            taken.append((x, half, y))
            d.text((x, y), words, fill=color, font=_font(10), anchor="mm", stroke_width=1 if color == "#ffffff" else 0, stroke_fill="#202020")
        return out


def _font(size):
    from PIL import ImageFont
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _plan(zone, key):
    if not zone.file(key, "plan").is_file():
        return None
    return C.load_plan(zone, key)


def _first_spot(zone, key):
    """Where the player stands to look: the first place of the room's first [[show]] row, else where a warp puts them."""
    plan = _plan(zone, key)
    for s in zone.shows:
        if s.get("room") == key:
            try:
                return C._spot(plan, key, C._places(s.get("from"))[0])
            except ValueError:                                  # a named spot, and no plan yet
                pass
    south, _north = FLOORS.get(zone.rooms[key]["camera"], (-1500, 300))
    return C._spot(plan, key, "arrival 0") if plan is not None and 0 in plan.arrivals else (0.0, south + 1000.0, 0.0)


def _own(zone):
    """The functions of the zone's own sketch.py, by name."""
    path = zone.dir / "sketch.py"
    if not path.is_file():
        return {}
    spec = importlib.util.spec_from_file_location(f"zone_sketch_{zone.slug.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {name: fn for name, fn in vars(mod).items() if callable(fn) and getattr(fn, "__module__", None) == spec.name}


def scenes(zone, own=None):
    """[(a room's key, what the picture shows, the function that draws it or None)], in the order of the rooms."""
    got = {}
    for name, fn in (_own(zone) if own is None else own).items():
        key, _, more = name.partition("__")
        if key in zone.rooms:
            got.setdefault(key, []).append((more.replace("_", " "), fn))
    return [(key, more, fn) for key in zone.order for more, fn in got.get(key, [("", None)])]


def picture(zone, key, fn=None, leader=None):
    p = Picture(zone, key)
    (fn or Picture.plain)(p)
    p.leader(leader)
    return p


def draw(zone, keys=(), png=None):
    """Write the sheet. Returns its path."""
    from PIL import Image, ImageDraw
    for k in keys:
        if k not in zone.rooms:
            raise R.ZoneError(f"no room is called {k}: one of {', '.join(zone.order)}")
    cells, own = [], _own(zone)
    for key, more, fn in scenes(zone, own):
        if keys and key not in keys:
            continue
        r = zone.rooms[key]
        if r["camera"] not in zone.cameras:
            raise R.ZoneError(f"{key}: no camera is called {r['camera']}")
        note = f"{r['camera']}, {zone.cameras[r['camera']]['pitch']:.0f} degrees; {r.get('leader') or 'nobody'} leads"
        said = more or (f"after {r['from']}" if r.get("state_of") and r.get("from") else "")    # a later state has its base's title
        cells.append((picture(zone, key, fn, own.get("leader")).image(), r["title"] + (f" ({said})" if said else ""), note))
    rows, wide = [[]], 0
    for c in cells:                                             # as many side by side as two wide canvases
        if rows[-1] and wide + c[0].width > 1536:
            rows.append([])
            wide = 0
        rows[-1].append(c)
        wide += c[0].width
    gap, head = 10, 40
    sheet = Image.new("RGB", (max(sum(c[0].width + gap for c in row) for row in rows) + gap,
                              sum(max(c[0].height for c in row) + head + gap for row in rows) + gap), (24, 26, 30))
    d, y = ImageDraw.Draw(sheet), gap
    for row in rows:
        x = gap
        for img, title, note in row:
            d.text((x, y + 3), title, fill=(240, 240, 236), font=_font(15))
            d.text((x, y + 22), note, fill=(160, 168, 172), font=_font(12))
            sheet.paste(img, (x, y + head))
            x += img.width + gap
        y += max(c[0].height for c in row) + head + gap
    out = Path(png) if png else zone.dir / "out" / "sketch.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    return out
