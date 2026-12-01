r"""THE OWNER'S BLIND HANDEDNESS CHECK (viewing plan R3) -- five frames of a cast, each beside its mirror.

    py studies\summon-viewing-export\chirality.py make  [--ef 227] [--frames 180,220,260,300,380]
    py studies\summon-viewing-export\chirality.py reveal --picks X,Y,?,X,Y

``make`` renders the frames of the WRITTEN cast through its own camera in Blender 5.1
(``blender_cast_render.py``), and lays each beside its left-right mirror in a random order, labelled X and Y,
into one sheet PNG. The order is drawn from the OS's randomness and sealed in ``answer.json`` beside the
sheet, which this script does not print. The owner watches the cast in the game (frame f is f/15 s after
the summon's effect starts) and picks, for each pair, the side that matches -- or ``?`` when it cannot
tell. ``reveal`` reads the picks against the seal: every pick on the unmirrored side confirms the view
frame's handedness (five frames: a guess confirms 1 time in 32); a ``?`` makes the check INCONCLUSIVE, never
confirmed; ANY pick on the mirror means STOP -- the frame is one function (``summons/view/frame.py``), fix
it and re-run the R2-R3 gates.

``make`` refuses a frame the written cast does not show the creature on (its flight scale is 0), and one
whose render is too close to its own mirror to tell apart (mean difference under 5/255 per channel;
measured on Bahamut: empty frames 0.3-0.4, drawn frames 12-46).

    py studies\summon-viewing-export\chirality.py stills --run <harness run> [--frames 220,260,300]
    py studies\summon-viewing-export\chirality.py reveal --set stills --picks X,?,Y

``stills`` is the same check against STILLS instead of a live watch. Watching it live proved too weak:
Bahamut spins, and each frame is on screen for a fraction of a second, so the owner could call only 2 of 5
rows, both at low confidence. It reads a harness run's screenshots (``tools/play.py``: ``*.shots.json``
plus ``shots/``) and puts each frame's in-game moment above the render and its mirror, in a fresh random
order. The moment is the three shots nearest ``t0 + f/15`` that lie inside the frame's own camera shot.
``t0`` (when the effect starts, in the run's clock) is FITTED FROM CAMERA CUTS: the run's probe log
(``sfxmeshprobe.log``) records the game camera on every effect frame, so a cut has an exact frame; in the
screenshots a cut is a sudden scene change between two consecutive shots. ``t0`` is where the clean cuts
land on the largest changes. Neither the renders nor a mirror enter the fit, so it cannot lean towards
either answer. (A first fit correlated the renders with the shots directly. On the R3 run it landed
0.47 s late, on stills after a cut, with a margin of 7%. The cut fit lands its five clearest cuts on
scene changes ranked 1, 8, 9, 11 and 20 of 165.)
A frame whose camera shot holds no still is refused: a still from the next shot shows another angle, and
that row would have no right answer.

``--controls`` adds a CONTROL row per frame (or per ``--control-frames`` frame) whose stills are
themselves mirrored. A viewer that really compares must pick the other tile there. It implies
``--shuffle`` and ``--mask-hud``: in order, or with the HUD's mirrored text, a control is labelled.
- A control of a real row's frame is that row's TWIN: the same candidates in the same places, with
  mirrored stills. An honest viewer's letter therefore flips within the pair. A viewer who always
  picks X, or always picks the original render, gives one letter twice and fails one of the two rows.
  A twin is not an independent judgment: a viewer can spot it and invert the answer.
- A control of a frame that is NOT a real row is an independent judgment.
- The odds printed are counted over DISTINCT frames: 1 in 2^frames, never 2^rows.
``--seal`` writes the answer elsewhere, so a viewer working beside the sheet cannot stumble on it. A set
is rewritten whole: its rows, and any old seal beside it, are cleared first. ``reveal --set NAME`` reads
that set's seal and refuses a set that was sealed elsewhere. A failed control voids a confirmation
(UNCALIBRATED); any real row on the mirror is still STOP.

The viewer must not see ``efNNN/renders`` (the unmirrored originals: matching a tile to its file gives
the answer without the stills) or a revealed ``make`` sheet of the same frames. Hand over only the
set's sheet or its ``rows/``.

THE AGENT PANEL (R3): five independent agents blind-picked an 8-row set (frames 180/220/260/300 plus
their twins, shuffled, HUD masked). All five agreed on every row, and every row matched the export. A
separate image-forensics pass found no cue that tells the original from the flipped tile.

Everything here is derived from a stock container and the owner's own screenshots, and stays local: the
sheet and the seal are written under C:\gd\SCRATCH (never the repo).
"""
from __future__ import annotations

import argparse
import json
import secrets
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "ff9mapkit"))
import ff9mapkit  # noqa: E402

assert Path(ff9mapkit.__file__).resolve().is_relative_to(_REPO), ff9mapkit.__file__

OUT = Path(r"C:\gd\SCRATCH\summon-transplant\viewing-probe\chirality")
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe")
GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY IX")
#: a render closer than this to its own mirror (mean abs difference per channel, of 255) cannot be told apart
MIN_MIRROR_DIFF = 5.0
#: effect frames per second: frame f is f/15 s after the effect starts
FPS = 15.0
#: the in-game shots are 16:9 and the renders 4:3 -- the PSX frame is the centred 4:3 of the wide shot
#: (measured on the R3 run: the creature's extent in a centred crop matches the render's within a few %)
#: scene change between two shots is measured at this size, after a blur
FIT_SIZE = (96, 72)
FIT_BLUR = 6
#: the battle HUD (names, HP, MP, ATB) sits in the bottom part of the frame; --mask-hud covers this fraction
HUD_BAND = 0.24
#: one effect frame's camera step is a CUT past either bound: the view rotation (largest matrix entry
#: change, of 1.0) or the view translation (world units). Measured on ef227: a smooth step's median is
#: 0.002 / 48, its 90th percentile 0.064 / 859; the cuts are 0.84-1.90 or 15000-34000.
CUT_ROT, CUT_TRANS = 0.8, 10000.0
#: ...and fast motion past these lower bounds; a cut with fast motion within 3 frames is not CLEAN (the
#: picture keeps changing, so the cut cannot be placed in one shot interval)
JUMP_ROT, JUMP_TRANS = 0.25, 1500.0
#: the fit needs this many clean cuts. It refuses when any OTHER peak of the score, however near, reaches
#: FIT_MAX_RUNNER_UP of the best, and when the best plateau is wider than one shot interval: then the
#: cuts do not pin the start to one interval.
FIT_MIN_CUTS = 3
FIT_MAX_RUNNER_UP = 0.95


def make(ef: int, frames, glb=None) -> int:
    from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageStat
    from ff9mapkit.summons.view import cast
    if glb is None:
        cap_path, _cap, _r = cast.capture_effect(ef, game=GAME, out=OUT / ("ef%03d_capture" % ef))
        glb = cast.export_cast(cap_path)["glb"]
    work = OUT / ("ef%03d" % ef)
    renders = work / "renders"
    cp = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                         str(Path(__file__).with_name("blender_cast_render.py")), "--", str(glb), str(renders),
                         ",".join(str(f) for f in frames), str(_REPO / "ff9mapkit" / "blender")],
                        capture_output=True, text=True, timeout=1800)
    if cp.returncode != 0:
        print("Blender failed:", (cp.stderr or cp.stdout)[-800:])
        return 1
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate_creature as GC
    W = GC.Written(glb)
    for f in frames:
        if f not in W.key_of or not W.shown(W.key_of[f]):
            print("refused: the cast does not show the creature on frame %d" % f)
            return 2
        img = Image.open(renders / ("frame_%04d.png" % f)).convert("RGB")
        diff = sum(ImageStat.Stat(ImageChops.difference(img, ImageOps.mirror(img))).mean) / 3
        if diff < MIN_MIRROR_DIFF:
            print("refused: frame %d is too close to its own mirror (%.1f/255) to tell them apart" % (f, diff))
            return 2
    tiles, answer = [], {}
    for f in frames:
        img = Image.open(renders / ("frame_%04d.png" % f)).convert("RGB")
        mirror = ImageOps.mirror(img)
        true_side = "X" if secrets.randbelow(2) == 0 else "Y"
        x, y = (img, mirror) if true_side == "X" else (mirror, img)
        answer[str(f)] = true_side
        w, h = img.size
        tile = Image.new("RGB", (2 * w + 30, h + 50), (24, 24, 28))
        tile.paste(x, (0, 50))
        tile.paste(y, (w + 30, 50))
        d = ImageDraw.Draw(tile)
        d.text((10, 10), "frame %d  (%.1f s into the effect)" % (f, f / 15.0), fill=(230, 230, 230))
        d.text((w // 2, 30), "X", fill=(255, 220, 120))
        d.text((w + 30 + w // 2, 30), "Y", fill=(255, 220, 120))
        tiles.append(tile)
    sheet = Image.new("RGB", (tiles[0].width, sum(t.height for t in tiles) + 20 * (len(tiles) - 1)), (12, 12, 14))
    yy = 0
    for t in tiles:
        sheet.paste(t, (0, yy))
        yy += t.height + 20
    sheet_path = work / ("ef%03d_handedness_sheet.png" % ef)
    sheet.save(sheet_path)
    (work / "answer.json").write_text(json.dumps({"ef": ef, "frames": frames, "unmirrored_side": answer}),
                                      encoding="utf-8")
    print("sheet:", sheet_path)
    print("sealed answer:", work / "answer.json", "(not printed)")
    return 0


def crop43(img):
    """The centred 4:3 part of a wide in-game shot (the PSX frame); a 4:3 or narrower image is returned whole."""
    w, h = img.size
    cw = h * 4 // 3
    if cw >= w:
        return img
    x0 = (w - cw) // 2
    return img.crop((x0, 0, x0 + cw, h))


def _vec(img):
    """A blurred, downscaled, zero-mean, unit-length grey vector: what a scene change is measured on."""
    import numpy as np
    from PIL import Image, ImageFilter
    g = img.convert("L").filter(ImageFilter.GaussianBlur(FIT_BLUR)).resize(FIT_SIZE, Image.BILINEAR)
    a = np.asarray(g, dtype=np.float64).ravel()
    a = a - a.mean()
    n = float(np.linalg.norm(a))
    return a / n if n > 0 else a


def scene_change(u, v) -> float:
    """How much the scene changed between two shots' vectors: 1 - correlation, in [0, 2].

    A UNIFORM shot (a white flash, a black fade) has no structure to correlate, so a pair holding one
    scores 0, as no evidence: before this, two black frames scored 1.0, a full change."""
    import numpy as np
    if not np.any(u) or not np.any(v):
        return 0.0
    return 1.0 - float(u @ v)


def load_shots(run: Path):
    """A harness run's screenshots as ``[(t, name, 4:3 image)]`` in time order (``tools/play.py`` layout)."""
    from PIL import Image
    run = Path(run)
    found = sorted(run.glob("*.shots.json"))
    if len(found) != 1:
        raise SystemExit("expected one *.shots.json in %s, found %d" % (run, len(found)))
    rows = json.loads(found[0].read_text(encoding="utf-8"))["shots"]
    out = []
    for r in rows:
        with Image.open(run / "shots" / r["name"]) as im:
            out.append((float(r["t"]), r["name"], crop43(im.convert("RGB"))))
    out.sort(key=lambda x: x[0])
    if not out:
        raise SystemExit("no shots in %s" % found[0])
    return out


def nearest_shots(shots, t: float, k: int = 3):
    """The ``k`` shots nearest time ``t``, in time order."""
    order = sorted(range(len(shots)), key=lambda j: (abs(shots[j][0] - t), j))[:k]
    return [shots[j] for j in sorted(order)]


def load_camera(run: Path, ef: int) -> dict:
    """The game camera on every effect frame of ``ef``, from the run's probe log: ``{frame: 12 ints}``.

    A ``PSXCAM`` row is ``PSXCAM,effectId,frame,m00..m22,tx,ty,tz,...`` (rotation in 1/4096); the first row
    of a frame is kept (the log repeats a frame once per draw pass, identically).
    """
    log = Path(run) / "sfxmeshprobe.log"
    if not log.exists():
        raise SystemExit("no probe log in %s: the timing fit needs the run's camera (sfxmeshprobe.log)" % run)
    cam = {}
    with open(log, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith("PSXCAM,"):
                continue
            p = line.rstrip("\r\n").split(",")
            if int(p[1]) != ef:
                continue
            cam.setdefault(int(p[2]), [int(x) for x in p[3:15]])
    if not cam:
        raise SystemExit("the probe log in %s has no camera rows for effect %d" % (run, ef))
    return cam


def camera_cuts(cam: dict):
    """``(clean, every)``: the frames where the camera CUTS (the step INTO that frame), and the clean ones.

    A step is measured only between consecutive recorded frames. A cut is CLEAN when no other fast step
    (``JUMP_*``) lies within 3 frames of it.
    """
    fs = sorted(cam)
    steps = {}
    for a, b in zip(fs, fs[1:]):
        if b - a > 3:
            continue                                    # a gap in the log: no step can be measured
        va, vb = cam[a], cam[b]
        rot = max(abs(x - y) for x, y in zip(va[:9], vb[:9])) / 4096.0
        trans = sum((x - y) ** 2 for x, y in zip(va[9:12], vb[9:12])) ** 0.5
        steps[b] = (rot, trans)
    every = [f for f, (r, t) in sorted(steps.items()) if r > CUT_ROT or t > CUT_TRANS]
    fast = {f for f, (r, t) in steps.items() if r > JUMP_ROT or t > JUMP_TRANS}
    clean = [f for f in every if not any(g in fast for g in range(f - 3, f + 4) if g != f)]
    return clean, every


def fit_cuts(cuts, shots, step: float = 0.01, span=None, fps: float = FPS) -> dict:
    """When the effect starts, in the run's clock, from the camera's clean CUTS.

    A cut at frame c happens at ``t0 + c/fps``, which falls between two consecutive shots; their
    ``scene_change`` is what that cut scores. ``t0`` is the middle of the plateau that maximises the sum.
    The renders do not enter, so the fit cannot favour either handedness. Returns ``t0``, the plateau, its
    score, the best OTHER peak (``runner_up``, any distance), the median shot interval, and each cut's
    interval. ``ambiguous`` names why the fit does not pin the start, or is None.
    """
    import bisect
    import numpy as np
    if len(cuts) < 1 or len(shots) < 2:
        raise ValueError("the fit needs cuts and at least two shots")
    times = [s[0] for s in shots]
    vecs = [_vec(s[2]) for s in shots]
    change = [scene_change(vecs[i], vecs[i + 1]) for i in range(len(shots) - 1)]

    def interval(t):
        i = bisect.bisect_left(times, t)                # times[i-1] < t <= times[i]
        return i - 1 if 1 <= i < len(times) else None

    if span is None:
        span = (times[0] - cuts[-1] / fps, times[-1] - cuts[0] / fps)
    n = int(round((span[1] - span[0]) / step)) + 1
    grid = np.array([span[0] + i * step for i in range(max(n, 1))])
    scores = np.array([sum(change[i] for i in (interval(t0 + c / fps) for c in cuts) if i is not None)
                       for t0 in grid])
    best = float(scores.max())
    # the score is a step function of t0: split it into runs of equal score; a PEAK is a run both of whose
    # neighbours score lower (an edge counts as lower)
    runs, s = [], 0
    for i in range(1, len(grid) + 1):
        if i == len(grid) or abs(scores[i] - scores[s]) > 1e-9:
            runs.append((s, i - 1, float(scores[s])))
            s = i
    peaks = [r for k, r in enumerate(runs)
             if (k == 0 or runs[k - 1][2] < r[2]) and (k == len(runs) - 1 or runs[k + 1][2] < r[2])]
    top = next(r for r in peaks if r[2] >= best - 1e-9)        # the first plateau holding the maximum
    lo, hi = float(grid[top[0]]), float(grid[top[1]])
    t0 = (lo + hi) / 2
    others = [r[2] for r in peaks if r is not top]
    runner_up = max(others) if others else None
    spacing = float(np.median(np.diff(times)))
    if best <= 0:
        ambiguous = "no clean cut lands on a scene change"
    elif runner_up is not None and runner_up >= best * FIT_MAX_RUNNER_UP:
        ambiguous = ("another start scores %.3f, within %d%% of the best %.3f"
                     % (runner_up, round(100 * (1 - FIT_MAX_RUNNER_UP)), best))
    elif hi - lo > spacing:
        ambiguous = "the best start spans %.2f s, more than one shot interval (%.2f s)" % (hi - lo, spacing)
    else:
        ambiguous = None
    detail = []
    for c in cuts:
        i = interval(t0 + c / fps)
        detail.append({"cut": c, "between": None if i is None else (shots[i][1], shots[i + 1][1]),
                       "change": None if i is None else round(change[i], 3)})
    return {"t0": round(t0, 4), "plateau": (round(lo, 4), round(hi, 4)), "score": best,
            "runner_up": runner_up, "spacing": spacing, "ambiguous": ambiguous, "cuts": detail}


def moment_shots(shots, f: int, t0: float, every_cut, k: int = 3, fps: float = FPS):
    """The ``k`` shots nearest frame ``f``'s time that lie in ITS camera shot (between the cuts around it),
    in time order; fewer when the camera shot is short, NONE when it holds no shot (the caller refuses:
    a still from the next camera shot shows another angle, and the row would have no right answer)."""
    before = [c for c in every_cut if c <= f]
    after = [c for c in every_cut if c > f]
    a = t0 + (before[-1] / fps if before else float("-inf"))
    b = t0 + (after[0] / fps if after else float("inf"))
    inside = [s for s in shots if a < s[0] < b]
    return nearest_shots(inside, t0 + f / fps, k=k) if inside else []


def row_labels(i: int, f: int, times, t0: float, shuffle: bool):
    """A row's title and caption. A shuffled set names neither the frame nor the times: either would pair a
    control with its real row, a cue that is not the creature."""
    q = "which of X, Y matches?"
    if shuffle:
        return "row %d" % i, "in game, three moments around it -- " + q
    return ("frame %d  (%.1f s into the effect)" % (f, f / FPS),
            "in game, three moments around it (%s s into the effect) -- %s"
            % (" / ".join("%.2f" % (t - t0) for t in times), q))


def _tile_row(stills, x_img, y_img, title, sub, mask_hud=False):
    """One row: the in-game moment (three stills) above the X and Y candidates."""
    from PIL import Image, ImageDraw
    sw, sh, cw, ch, gap = 320, 240, 480, 360, 20
    width = max(3 * sw + 2 * gap, 2 * cw + gap)
    row = Image.new("RGB", (width, 30 + sh + 40 + ch + 10), (24, 24, 28))
    d = ImageDraw.Draw(row)
    d.text((10, 8), title, fill=(230, 230, 230))
    for i, (t, _name, im) in enumerate(stills):
        im = im.resize((sw, sh))
        if mask_hud:
            band = int(round(sh * (1 - HUD_BAND)))
            ImageDraw.Draw(im).rectangle((0, band, sw, sh), fill=(0, 0, 0))
        row.paste(im, (i * (sw + gap), 30))
    d.text((10, 30 + sh + 6), sub, fill=(180, 180, 190))
    y0 = 30 + sh + 40
    row.paste(x_img.resize((cw, ch)), (0, y0))
    row.paste(y_img.resize((cw, ch)), (cw + gap, y0))
    d.text((cw // 2, y0 - 16), "X", fill=(255, 220, 120))
    d.text((cw + gap + cw // 2, y0 - 16), "Y", fill=(255, 220, 120))
    return row


def stills(ef: int, run: Path, frames, name: str = None, controls: bool = False, shuffle: bool = False,
           mask_hud: bool = False, seal: Path = None, renders: Path = None, rng=None,
           control_frames=None) -> int:
    """Lay each frame's in-game stills above its render and the render's mirror; seal the order.

    ``controls`` adds a control row per frame of ``control_frames`` (default: ``frames``, as twins) and
    forces ``shuffle`` and ``mask_hud``; see the module docstring.
    """
    from PIL import Image, ImageChops, ImageOps, ImageStat
    rng = rng or secrets.SystemRandom()
    frames = list(frames)
    control_frames = list(control_frames) if control_frames is not None else (list(frames) if controls else [])
    if control_frames and not controls:
        controls = True
    if controls and not (shuffle and mask_hud):
        print("controls: forcing --shuffle and --mask-hud (in order, or with the HUD's mirrored text, a "
              "control row is labelled)")
        shuffle = mask_hud = True
    if len(set(frames)) != len(frames) or len(set(control_frames)) != len(control_frames):
        print("refused: a frame is listed twice")
        return 2
    renders = Path(renders) if renders else OUT / ("ef%03d" % ef) / "renders"
    imgs = {}
    for f in sorted(set(frames) | set(control_frames)):
        p = renders / ("frame_%04d.png" % f)
        if not p.exists():
            print("refused: no render of frame %d in %s (run `make` first)" % (f, renders))
            return 2
        with Image.open(p) as im:
            imgs[f] = im.convert("RGB")
        diff = sum(ImageStat.Stat(ImageChops.difference(imgs[f], ImageOps.mirror(imgs[f]))).mean) / 3
        if diff < MIN_MIRROR_DIFF:
            print("refused: frame %d is too close to its own mirror (%.1f/255) to tell them apart" % (f, diff))
            return 2
    shots = load_shots(run)
    clean, every = camera_cuts(load_camera(run, ef))
    if len(clean) < FIT_MIN_CUTS:
        print("refused: the camera has %d clean cuts; the timing fit needs %d" % (len(clean), FIT_MIN_CUTS))
        return 2
    fit = fit_cuts(clean, shots)
    print("timing: the effect starts at t0 = %.2f s of the run (plateau %.2f-%.2f, %d clean cuts, score "
          "%.3f, best other peak %s)" % (fit["t0"], fit["plateau"][0], fit["plateau"][1], len(clean), fit["score"],
                                         "%.3f" % fit["runner_up"] if fit["runner_up"] is not None else "none"))
    if fit["ambiguous"]:
        print("refused: the timing fit is ambiguous -- %s" % fit["ambiguous"])
        return 2
    moments = {f: moment_shots(shots, f, fit["t0"], every) for f in sorted(set(frames) | set(control_frames))}
    empty = [f for f, near in moments.items() if not near]
    if empty:
        print("refused: no still lies inside the camera shot of frame%s %s (a still from the next shot "
              "shows another angle)" % ("s" if len(empty) > 1 else "", ", ".join(map(str, empty))))
        return 2
    plan = [(f, False) for f in frames] + [(f, True) for f in control_frames]
    if shuffle:
        rng.shuffle(plan)
    # each real row's side is drawn once; a TWIN control (same frame) keeps it, so an honest viewer's letter
    # flips within the pair and a fixed-letter or original-favouring viewer fails one of the two
    side_of = {f: ("X" if rng.randrange(2) == 0 else "Y") for f in sorted(set(frames) | set(control_frames))}
    work = OUT / (name or ("ef%03d_stills" % ef))
    (work / "rows").mkdir(parents=True, exist_ok=True)
    # a set is rewritten whole: nothing of an earlier run of this name may be judged against this sheet
    for old in list((work / "rows").glob("row_*.png")) + [work / "answer.json", work / "seal.txt"]:
        if old.exists():
            old.unlink()
    rows, tiles = [], []
    for i, (f, ctrl) in enumerate(plan, 1):
        near = moments[f]
        moment = [(s[0], s[1], ImageOps.mirror(s[2]) if ctrl else s[2]) for s in near]
        img, mirror = imgs[f], ImageOps.mirror(imgs[f])
        true_side = side_of[f]
        x, y = (img, mirror) if true_side == "X" else (mirror, img)
        title, sub = row_labels(i, f, [s[0] for s in near], fit["t0"], shuffle)
        tile = _tile_row(moment, x, y, title, sub, mask_hud=mask_hud)
        tile.save(work / "rows" / ("row_%d.png" % i))
        tiles.append(tile)
        rows.append({"row": i, "frame": f, "control": ctrl, "twin": ctrl and f in frames,
                     "unmirrored_side": true_side, "shots": [s[1] for s in near]})
    sheet = Image.new("RGB", (tiles[0].width, sum(t.height for t in tiles) + 20 * (len(tiles) - 1)), (12, 12, 14))
    yy = 0
    for t in tiles:
        sheet.paste(t, (0, yy))
        yy += t.height + 20
    sheet_path = work / ("ef%03d_stills_sheet.png" % ef)
    sheet.save(sheet_path)
    seal_path = Path(seal) if seal else work / "answer.json"
    seal_path.parent.mkdir(parents=True, exist_ok=True)
    seal_path.write_text(json.dumps({"ef": ef, "set": work.name, "run": str(run), "t0": fit["t0"],
                                     "plateau": fit["plateau"], "clean_cuts": clean, "rows": rows}),
                         encoding="utf-8")
    if seal:
        (work / "seal.txt").write_text("sealed elsewhere; reveal with --seal\n", encoding="utf-8")
    print("sheet:", sheet_path, "(%d rows; one file per row in %s)" % (len(rows), work / "rows"))
    print("sealed answer:", seal_path, "(not printed)")
    print("hand the viewer only the sheet or rows/ -- never %s (the original renders)" % renders)
    return 0


def judge_rows(seal: dict, picks) -> dict:
    """Read row picks against a row seal (``stills``). Pure: no printing, no files.

    A REAL row confirms when the pick is the unmirrored side. A CONTROL row's stills are mirrored, so a
    viewer who really compares picks the OTHER tile there; picking the unmirrored side fails the control.
    ``chance`` is how often a guesser passes: 1 in 2^(DISTINCT frames), since a twin control can be
    answered by inverting its real row and is not an independent judgment.
    """
    rows = seal["rows"]
    if len(picks) != len(rows) or any(p not in ("X", "Y", "?") for p in picks):
        raise ValueError("one pick per row, each X, Y or ?: %d rows, picks %s" % (len(rows), list(picks)))
    out = []
    for r, p in zip(rows, picks):
        if p == "?":
            out.append({"row": r["row"], "frame": r["frame"], "control": r["control"], "says": None})
            continue
        on_render = p == r["unmirrored_side"]
        # does this pick agree with "the export is right-handed"?
        agrees = on_render if not r["control"] else not on_render
        out.append({"row": r["row"], "frame": r["frame"], "control": r["control"], "says": agrees})
    real = [o["says"] for o in out if not o["control"]]
    ctrl = [o["says"] for o in out if o["control"]]
    decided = [o["says"] for o in out if o["says"] is not None]
    if any(v is False for v in real):
        verdict = "STOP"
    elif any(v is False for v in ctrl):
        verdict = "UNCALIBRATED"
    elif any(v is None for v in real + ctrl):
        verdict = "INCONCLUSIVE"
    else:
        verdict = "CONFIRMED"
    return {"rows": out, "verdict": verdict, "all_inverted": bool(decided) and not any(decided),
            "chance": 2 ** len({o["frame"] for o in out})}


def reveal(ef: int, picks, set_name: str = None, seal_path: Path = None) -> int:
    if set_name or seal_path:
        if not seal_path and (OUT / set_name / "seal.txt").exists():
            print("refused: set %s was sealed elsewhere -- reveal it with --seal" % set_name)
            return 2
        seal_path = Path(seal_path) if seal_path else OUT / set_name / "answer.json"
        seal = json.loads(seal_path.read_text(encoding="utf-8"))
        try:
            j = judge_rows(seal, [p.strip().upper() for p in picks])
        except ValueError as e:
            print(e)
            return 2
        for o in j["rows"]:
            kind = "control" if o["control"] else "frame"
            what = ("cannot tell" if o["says"] is None else
                    ("as expected" if o["says"] else "FAILED -- the viewer missed a known answer") if o["control"]
                    else ("the cast (unmirrored)" if o["says"] else "THE MIRROR"))
            print("row %d (%s %d): %s" % (o["row"], kind, o["frame"], what))
        v = j["verdict"]
        if v == "STOP":
            print("STOP: a pick matched the mirror -- fix summons/view/frame.py and re-run the R2-R3 gates"
                  + ("; EVERY pick, controls too, says the export is mirrored" if j["all_inverted"] else ""))
            return 1
        if v == "UNCALIBRATED":
            print("UNCALIBRATED: a control failed -- the viewer missed a row whose answer is known, so the "
                  "real rows do not stand")
            return 4
        if v == "INCONCLUSIVE":
            print("INCONCLUSIVE: not every row could be told -- the handedness is NOT confirmed")
            return 3
        print("HANDEDNESS CONFIRMED on %d rows (%d distinct frames): the view frame matches the game (a guess "
              "passes 1 time in %d)" % (len(j["rows"]), len({o["frame"] for o in j["rows"]}), j["chance"]))
        return 0
    seal = json.loads((OUT / ("ef%03d" % ef) / "answer.json").read_text(encoding="utf-8"))
    frames = seal["frames"]
    picks = [p.strip().upper() for p in picks]
    if len(picks) != len(frames) or any(p not in ("X", "Y", "?") for p in picks):
        print("one pick per frame, each X, Y or ?: %d frames, picks %s" % (len(frames), picks))
        return 2
    verdicts = []
    for f, p in zip(frames, picks):
        v = None if p == "?" else p == seal["unmirrored_side"][str(f)]
        verdicts.append(v)
        print("frame %d: picked %s -> %s" % (f, p, "cannot tell" if v is None else
                                            "the cast (unmirrored)" if v else "THE MIRROR"))
    if any(v is False for v in verdicts):
        print("STOP: a pick matched the mirror -- fix summons/view/frame.py and re-run the R2-R3 gates")
        return 1
    if any(v is None for v in verdicts):
        print("INCONCLUSIVE: not every frame could be told -- the handedness is NOT confirmed")
        return 3
    print("HANDEDNESS CONFIRMED on %d frames: the view frame matches the game" % len(frames))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--ef", type=int, default=227)
    m.add_argument("--frames", default="180,220,260,300,380")
    m.add_argument("--glb", default=None, help="an already written cast .glb (default: capture + export)")
    s = sub.add_parser("stills")
    s.add_argument("--ef", type=int, default=227)
    s.add_argument("--run", required=True, help="a tools/play.py run folder (*.shots.json + shots/)")
    s.add_argument("--frames", default="220,260,300")
    s.add_argument("--name", default=None, help="the set's folder under the chirality root (default efNNN_stills)")
    s.add_argument("--controls", action="store_true",
                   help="add a mirrored-stills control row per frame (a twin); implies --shuffle --mask-hud")
    s.add_argument("--control-frames", default=None,
                   help="control rows from these frames instead (independent when not in --frames)")
    s.add_argument("--shuffle", action="store_true", help="mix the row order (rows are titled 'row N')")
    s.add_argument("--mask-hud", action="store_true", help="cover the battle HUD band in every still")
    s.add_argument("--seal", default=None, help="write the answer here instead of beside the sheet")
    r = sub.add_parser("reveal")
    r.add_argument("--ef", type=int, default=227)
    r.add_argument("--picks", required=True, help="X, Y or ? (cannot tell) per frame, comma separated")
    r.add_argument("--set", default=None, help="a stills set's folder name (default: the make sheet)")
    r.add_argument("--seal", default=None, help="a seal written elsewhere with stills --seal")
    a = ap.parse_args(argv)
    if a.cmd == "make":
        return make(a.ef, [int(x) for x in a.frames.split(",")], a.glb)
    if a.cmd == "stills":
        return stills(a.ef, Path(a.run), [int(x) for x in a.frames.split(",")], name=a.name,
                      controls=a.controls, shuffle=a.shuffle, mask_hud=a.mask_hud, seal=a.seal,
                      control_frames=([int(x) for x in a.control_frames.split(",")]
                                      if a.control_frames else None))
    return reveal(a.ef, [p.strip() for p in a.picks.split(",")], set_name=a.set, seal_path=a.seal)


if __name__ == "__main__":
    sys.exit(main())
