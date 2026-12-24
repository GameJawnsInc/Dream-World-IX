"""A walk through the field in both nights, as a film: what play.py draws, somebody in it, and the field's own tune.

    python3 film.py                         -> out/counterpane.mp4 (1280 x 720, 30 pictures a second, one of the game's ticks each)
    python3 film.py --still 6 21.5 48       -> out/film_*.png, single pictures out of it (seconds)
    python3 film.py --list                  what happens when

The people are the cloth dolls of puppets.py, not the game's models, and the words are on the film's own labels, not in the game's
windows. All else is the field: its layers, films, lights, words, places, the scenes' ways and times from the logic file, and the
tune, which begins again when the room is loaded again, as it does there.
"""
from __future__ import annotations

import argparse
import subprocess
from multiprocessing import get_context

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage
from skimage.graph import route_through_array

import floor
import layout as L
import play
import spots

FPS = 30
SIZE = (1280, 720)
SCALE = SIZE[0] / L.WINDOW[0]
SPEED = 34                                                      # world units a tick; the game's own walk is 30
STRIDE = 330                                                    # world units a round of the eight walking pictures
STAB = .85                                                      # how much of its way the view keeps each tick (Memoria's CameraStabilizer)
CELL = 4                                                        # the way is looked for on every 4th point of the floor's grid
WHO = {"Mage": 104, "Quina": 80, "Other": 56}                   # how near one gets to them, with the 96 of whoever comes


class Ground:
    """Ways from one place to another that somebody could walk: over the floor, round the hats, round the people."""

    def __init__(self):
        x, z, mid, _ = floor.region()
        self.x, self.z, self.mid = x[::CELL], z[::CELL], mid[::CELL, ::CELL].astype(bool)
        self.g = float(self.x[1] - self.x[0])

    def way(self, a, b, night, avoid=()):
        m = self.mid.copy()
        X, Z = np.meshgrid(self.x, self.z)
        for n, _, col, T, _, when, _ in spots.PEOPLE:
            if when in (None, night):
                p = spots.ground(col, T)
                m &= np.hypot(X - p[0], Z - p[1]) > WHO[n] + 96
        if night:
            p = spots.ground(spots.PEOPLE[0][2], spots.PEOPLE[0][3])
            m &= np.hypot(X - p[0], Z - p[1]) > 118 + 80
        for c, T, r in avoid:
            p = spots.ground(c, T)
            m &= np.hypot(X - p[0], Z - p[1]) > r
        d = ndimage.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] * self.g
        cost = np.where(m, 1 + 3 * np.exp(-d / 70), 1e6)
        at = lambda p: (int(round((p[1] - self.z[0]) / self.g)), int(round((p[0] - self.x[0]) / self.g)))        # noqa: E731
        i, j = at(a), at(b)
        for q, p in ((i, a), (j, b)):
            assert self.mid[q], f"nobody can stand at {p}"
        way, _ = route_through_array(cost, i, j, fully_connected=True, geometric=True)
        p = np.array([(self.x[c], self.z[r]) for r, c in way], float)
        p[0], p[-1] = a, b
        k = 9
        q = np.pad(p, ((k * 3, k * 3), (0, 0)), mode="edge")
        q = np.stack([ndimage.gaussian_filter1d(q[:, i], k) for i in (0, 1)], 1)[k * 3:-k * 3]
        q[0], q[-1] = a, b
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        return q, s


def facing(dx, dz):
    return int(round(np.arctan2(-dx, -dz) / (2 * np.pi) * 256)) % 256


class Story:
    def __init__(self, field, ground):
        self.f, self.g = field, ground
        self.shots, self.notes = [], []
        self.tick, self.night, self.shut, self.song = 0, 0, None, 0
        self.cast = 0                                            # who is there goes by the night in which the room was loaded
        self.p, self.face, self.eye, self.far = None, 0, None, 0.0
        self.black = self.white = 0.0

    def note(self, text):
        self.notes.append((len(self.shots) / FPS, text))

    def target(self, p=None):
        p = self.p if p is None else p
        return np.array(self.f.view(p[0], float(L.height(p[0], p[1])), p[1]))

    def shot(self, kind="s", step=None, say=None, follow=True, me=True):
        if follow:
            self.eye = self.eye * STAB + self.target() * (1 - STAB)
        self.shots.append(dict(tick=self.tick, view=tuple(self.eye), night=self.night, cast=self.cast, shut=self.shut, me=(*self.p, self.face, kind, step) if me else None,
                               say=say, black=self.black, white=self.white, song=self.song))
        self.tick += 1
        self.song += 1

    def enter(self, col, T, face=0):
        """The room is loaded: its clock and its tune begin."""
        self.tick = self.song = 0
        self.cast = self.night
        self.p, self.face = spots.ground(col, T), face
        self.eye = self.target()

    def stay(self, n, face=None, kind="s", say=None, until=None, **kw):
        """``until``: (round, tick in it): go on standing till the field's clock is there."""
        if face is not None:
            self.face = face
        if until:
            n = max(n, (until[1] - self.tick) % until[0])
        for k in range(n):
            w = None if say is None else (*say, min(1, (k + 1) / 5, (n - k) / 5))
            self.shot(kind, say=w, **kw)

    def go(self, col, T, speed=SPEED, avoid=()):
        way, s = self.g.way(self.p, spots.ground(col, T), self.night, avoid)
        n = max(1, int(round(s[-1] / speed)))
        at = np.linspace(0, 1, n + 1)[1:]
        for i, a in enumerate(at):
            d = a * s[-1]
            p = [np.interp(d, s, way[:, 0]), np.interp(d, s, way[:, 1])]
            q = [np.interp(min(s[-1], d + 90), s, way[:, 0]), np.interp(min(s[-1], d + 90), s, way[:, 1])]
            if np.hypot(q[0] - p[0], q[1] - p[1]) > 30:
                self.face = facing(q[0] - p[0], q[1] - p[1])
            self.p, self.far = p, self.far + s[-1] / n
            self.shot("w", int(self.far / STRIDE * 8) % 8)

    def pan(self, mark, frames, me=True):
        """The way of a scene's camera step: from where the view is to the mark, slow at both ends."""
        a = self.eye.copy()
        b = self.target(spots.ground(*next(m[1:] for m in spots.MARKS if m[0] == mark)))
        for k in range(frames):
            self.eye = a + (b - a) * (.5 - .5 * np.cos(np.pi * (k + 1) / frames))
            self.shot(me=me, follow=False)


def tell(s):
    """The whole film. Every line is the field's own (counterpane.field.toml)."""
    f = s.f
    s.note("he wakes up on the bed; a sheep goes over the moon")
    s.enter(spots.SPAWN["col"], spots.SPAWN["T"], 0)
    s.black = 1.0
    for k in range(34):
        s.black = 1 - (k + 1) / 34
        s.shot()
    s.stay(26)
    s.stay(74, say=("dreamer", "", "(I don't remember going to bed...)"))
    s.stay(8)
    s.note("down the quilt and into the hats")
    s.go(662, -30)
    s.stay(6, 204)
    s.stay(104, 204, say=("mage", "Black Mage", "They never answer.\nI say good morning anyway."))
    s.stay(6)
    s.note("past the needle, to the cook at the thimble")
    s.go(1262, -20)
    s.stay(6, 224)
    s.stay(128, 224, say=("cook", "Quina", "This soup have little stars in it!\nI drink whole thing, then I know\nwhat they taste like."))
    s.note("the hole: somebody is walking on another quilt, far below, and looks up")
    s.go(1383, -40, avoid=[(1386, -170, 150)])
    s.stay(20, 0)
    s.stay(60, 0, until=(360, 92))
    s.stay(100, 0, say=("dreamer", "", "Far below, somebody is walking\non another one. They stop, and look up."))
    s.note("up to the hand that holds the road")
    s.go(1596, 10)
    s.stay(64, 128, "u")
    s.note("down again, where the road comes undone into the eye")
    s.go(1884, 60)
    s.stay(20, 160, "u", until=(480, 330))
    s.stay(108, 160, "u", say=("under", "", "There is an eye behind the sky.\nIt is only pretending not to look at you."))
    s.note("the last bed")
    s.go(2112, -200)
    s.stay(10, 164)
    s.stay(104, 164, say=("dreamer", "", "Somebody small is asleep here.\nThere is room for one more."))
    s.note("he lies down: the eye shuts, everything goes to sleep")
    for k in range(3):                                           # eye_sleep, 32 of 256 a tick: 8 ticks a picture
        s.shut = k + 1
        s.stay(8, 164)
    s.night = 1
    s.stay(14, 164)
    for k in range(24):
        s.white = (k + 1) / 24
        s.shot()
    s.stay(6)
    s.note("the room again, asleep; the one he left behind stands there, and the view goes all the way back")
    s.enter(spots.BESIDE["col"], spots.BESIDE["T"], spots.BESIDE["face"])
    s.shut = None
    for k in range(26):
        s.white = 1 - (k + 1) / 26
        s.shot(me=False, follow=False)
    s.stay(34, me=False, follow=False)
    s.pan("the_crest", 100, me=False)
    s.p, s.face = spots.ground(spots.SPAWN["col"], spots.SPAWN["T"]), 0
    s.pan("the_hats", 160)
    s.stay(15, follow=False)
    s.pan("first_bed", 120)
    s.stay(12)
    s.stay(74, say=("dreamer", "", "(I don't remember waking up...)"))
    s.note("where the mage stood there is one hat more")
    s.go(664, -40)
    s.stay(14, 204)
    s.stay(74, 204, say=("dreamer", "", "Um... Good morning."))
    s.stay(40, 204)
    n = 60
    for k in range(n):
        s.black = min(1, (k + 1) / (n - 8))
        s.shot()
    s.note("end")
    return s


# ------------------------------------------------------------------- the labels: a piece of cloth with a seam round it
def font(name, size):
    p = L.OUT / "fonts" / name
    try:
        return ImageFont.truetype(str(p), size)
    except OSError:
        return ImageFont.load_default(size)


_labels = {}


def label(who, text):
    if (who, text) not in _labels:
        k = SIZE[1] / 720
        F, N = font("text.ttf", round(27 * k)), font("name.ttf", round(21 * k))
        lines = text.split("\n")
        up = round(36 * k)
        d = ImageDraw.Draw(Image.new("L", (8, 8)))
        w = max([d.textlength(t, F) for t in lines] + [d.textlength(who, N)])
        head = round(30 * k) if who else 0
        px, py = round(30 * k), round(22 * k)
        W, H = int(w) + 2 * px, up * len(lines) + head + 2 * py - round(4 * k)
        m = round(16 * k)
        im = Image.new("RGBA", (W + 2 * m, H + 2 * m))
        sh = Image.new("L", im.size)
        ImageDraw.Draw(sh).rounded_rectangle((m, m + 5 * k, m + W, m + H + 5 * k), 13 * k, fill=150)
        im.paste((14, 8, 40, 255), mask=sh.filter(ImageFilter.GaussianBlur(7 * k)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((m, m, m + W, m + H), 13 * k, fill=(250, 240, 218, 255))
        # the seam: dashes along the edge
        q = 8 * k
        x0, y0, x1, y1 = m + q, m + q, m + W - q, m + H - q
        for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            n = max(1, int(np.hypot(bx - ax, by - ay) // (15 * k)))
            for i in range(n):
                a, b = (i + .2) / n, (i + .8) / n
                d.line((ax + (bx - ax) * a, ay + (by - ay) * a, ax + (bx - ax) * b, ay + (by - ay) * b), fill=(122, 88, 190, 255), width=max(2, round(2.4 * k)))
        y = m + py - 4 * k
        if who:
            d.text((m + px, y), who, font=N, fill=(196, 28, 58, 255))
            y += head
        for t in lines:
            d.text((m + px, y), t, font=F, fill=(40, 24, 88, 255))
            y += up
        a = np.asarray(im, np.float32) / 255
        a[..., :3] *= a[..., 3:]
        _labels[who, text] = a
    return _labels[who, text]


def over(out, a, x, y, k):
    H, W = out.shape[:2]
    x, y = int(round(np.clip(x, 6, W - a.shape[1] - 6))), int(round(np.clip(y, 6, H - a.shape[0] - 6)))
    o = out[y:y + a.shape[0], x:x + a.shape[1]]
    o *= 1 - a[..., 3:] * k
    o += a[..., :3] * k


HEAD = {"dreamer": 350, "mage": 480, "cook": 455}


def picture(f, s):
    folk = play.people(f, s["cast"], None if s["me"] is None else s["me"][:2], 0 if s["me"] is None else s["me"][2],
                       **({} if s["me"] is None else dict(kind=s["me"][3], step=s["me"][4])))
    im = f.draw(*s["view"], s["tick"], s["night"], folk, shut=s["shut"])
    if s["white"]:
        im = im * (1 - s["white"]) + s["white"]
    if s["say"]:
        kind, who, text, k = s["say"]
        a = label(who, text)
        if kind in ("dreamer", "under"):
            x, z = s["me"][:2]
        else:
            x, z = spots.ground(*next(p[2:4] for p in spots.PEOPLE if p[1] == {"mage": "black_mage", "cook": "quina"}[kind]))
        y = float(L.height(x, z))
        c, r, _ = (float(v) for v in L.canvas(x, y + (HEAD[kind] if kind != "under" else 0), z))
        over(im, a, (c - s["view"][0]) * SCALE - a.shape[1] / 2, (r - s["view"][1]) * SCALE + (14 if kind == "under" else -a.shape[0] - 6), k)
    if s["black"]:
        im = im * (1 - s["black"])
    out = np.zeros((SIZE[1], SIZE[0], 3), np.uint8)
    a = play.eight(im)[:SIZE[1], :SIZE[0]]
    out[:a.shape[0], :a.shape[1]] = a
    return out


FIELD, SHOTS = None, None


def part(job):
    n, a, b = job
    dst = L.OUT / f"film_part{n}.mkv"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE[0]}x{SIZE[1]}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "ultrafast", "-crf", "6", "-pix_fmt", "yuv444p", "-threads", "1", str(dst)], stdin=subprocess.PIPE)
    for s in SHOTS[a:b]:
        p.stdin.write(picture(FIELD, s).tobytes())
    p.stdin.close()
    return dst, p.wait()


def sound(shots, path):
    """The tune as the game would play it: from its beginning each time the room is loaded, then round and round."""
    import music
    from scipy.io import wavfile
    _, y = wavfile.read(L.OUT / "music.wav")
    y = y.astype(np.float32) / 32768
    per = music.SR // FPS
    n = len(shots) * per
    at = np.repeat([s["song"] for s in shots], per) * per + np.tile(np.arange(per), len(shots))
    a, b = music.LOOP
    at = np.where(at >= b, a + (at - a) % (b - a), at)
    loud = np.interp(np.arange(n) / per, np.arange(len(shots)), [(1 - s["black"]) * (1 - s["white"]) for s in shots])
    k = np.arange(n) / per
    first = next(i for i in range(1, len(shots)) if shots[i]["song"] == 0)
    loud = np.where((k >= first) & (k < first + 40), 1, loud)                          # the new beginning is quiet by itself
    loud[:int(.03 * music.SR)] *= np.linspace(0, 1, int(.03 * music.SR))
    wavfile.write(path, music.SR, (y[at] * np.maximum(loud, np.where(k < 40, .999, 0))[:, None] * 32767).astype("<i2"))


def main():
    global FIELD, SHOTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--still", type=float, nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--crf", default="25")
    a = ap.parse_args()
    FIELD = play.Field(SCALE if not a.list else .25)
    s = tell(Story(FIELD, Ground()))
    SHOTS = s.shots
    for t, text in s.notes:
        print(f"{t:6.1f}  {text}")
    if a.list:
        return
    if a.still:
        for t in a.still:
            Image.fromarray(picture(FIELD, SHOTS[min(len(SHOTS) - 1, round(t * FPS))])).save(L.OUT / f"film_{t:05.1f}.png")
        return
    cut = np.linspace(0, len(SHOTS), a.jobs * 3 + 1).astype(int)
    with get_context("fork").Pool(a.jobs) as pool:
        parts = pool.map(part, [(i, *cut[i:i + 2]) for i in range(len(cut) - 1)], chunksize=1)
    assert all(rc == 0 for _, rc in parts)
    (L.OUT / "film_parts.txt").write_text("".join(f"file '{p}'\n" for p, _ in parts))
    sound(SHOTS, L.OUT / "film.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(L.OUT / "film_parts.txt"), "-i", str(L.OUT / "film.wav"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", a.crf, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                    "-map_metadata", "-1", "-shortest", str(L.OUT / "counterpane.mp4")], check=True)
    for p, _ in parts:
        p.unlink()
    print(f"{len(SHOTS)} pictures, {len(SHOTS) / FPS:.1f} s, {(L.OUT / 'counterpane.mp4').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
