#!/usr/bin/env python3
"""Compare a painting in progress with its brief: the mechanical check, not an artistic one.

    py studies/field-painting/check.py <flattened.png> <project>/<name>.field.toml

``flattened.png`` is the whole picture exported at canvas size (what brief.py printed, 4 canvas pixels
per game pixel), with the guide layers hidden and the light layers on. It prints each measured number
beside the band the mood rooms span and the band most of the game sits in, and writes
``<project>/paint_brief/check_sheet.png``: your picture and the first mood room side by side at game
size, in colour, in value only, and cut to three values.

A number inside the band means the picture is not unlike the game in that one respect. It does not
mean the picture is good.

With no install (a cloud lane), give the brief's numbers-only targets instead of the brief (brief.py
``--export-targets``; it carries the game-wide bands of out/style.json too):

    py studies/field-painting/check.py <flattened.png> --targets targets.json [--out DIR]

The table is the same. check_last.json goes to ``--out`` (default: the picture's folder), and the side-by-side
sheet is drawn only where the first mood room's art can be read, which needs the install.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
import paintlib as P
from brief import TARGETS_KIND
from PIL import Image, ImageDraw, ImageFont

ROWS = [("v02", "darkest value", 1), ("v10", "shadow value", 1), ("v25", "lower-quarter value", 1),
        ("v50", "middle value", 1), ("v75", "upper-quarter value", 1), ("v90", "light value", 1),
        ("v98", "brightest value", 1), ("dark_share", "% of picture below value 10", 100),
        ("bright_share", "% of picture above value 80", 100), ("s50", "saturation, typical", 1),
        ("s90", "saturation, strongest tenth", 1), ("warm_share", "% warm hues", 100),
        ("temp_light", "R minus B in the lights", 1), ("temp_shadow", "R minus B in the shadows", 1),
        ("step_mean", "value step between game pixels", 1), ("hard_edge_share", "% hard steps", 100),
        ("flat_share", "% flat 4x4 blocks", 100), ("pixel_detail", "detail at one game pixel", 1),
        ("fine_detail", "detail finer than a game pixel", 1)]
ADVICE = {
    ("v50", "low"): "the whole picture is darker than the mood rooms",
    ("v50", "high"): "the whole picture is lighter than the mood rooms; real rooms are darker than they feel",
    ("v02", "high"): "nothing reaches black; push the deepest gaps and corners down",
    ("v10", "high"): "the shadows are too light",
    ("v98", "low"): "nothing is bright; the lit spots need a higher top value",
    ("v98", "high"): "the lights are near white; the game rarely goes that far outside a window or a lamp",
    ("dark_share", "low"): "too little of the picture is in deep shadow",
    ("bright_share", "high"): "too much of the picture is near white",
    ("s50", "high"): "the picture is more saturated than the mood rooms",
    ("s50", "low"): "the picture is greyer than the mood rooms",
    ("step_mean", "low"): "too smooth at game size: surfaces lack their grain, joints and breaks",
    ("step_mean", "high"): "too busy at game size: detail is fighting the light",
    ("hard_edge_share", "low"): "too few hard edges at game size: forms are not separated",
    ("flat_share", "high"): "large areas are flat: no surface pattern, or it is too faint to survive at game size",
    ("flat_share", "low"): "nothing rests: the game leaves quiet areas",
    ("pixel_detail", "low"): "little survives at one game pixel: detail is too fine or too faint",
    ("fine_detail", "low"): "soft against the installed art when seen at full size",
    ("fine_detail", "high"): "sharper or noisier than the installed art at full size",
}


def three_values(v, lo, hi):
    out = np.full(v.shape, 128, np.uint8)
    out[v < lo] = 20
    out[v >= hi] = 235
    return out


def sheet(mine, mood, path, lo, hi):
    """Six panels at game size, doubled: colour, value only, three values; yours above the mood room."""
    def panels(rgb):
        v = P.value(rgb)
        g = (v * 2.55).clip(0, 255).astype(np.uint8)
        t = three_values(v, lo, hi)
        ims = [Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB"), Image.fromarray(g, "L").convert("RGB"),
               Image.fromarray(t, "L").convert("RGB")]
        return [i.resize((i.width * 2, i.height * 2), Image.NEAREST) for i in ims]
    a, b = panels(mine), panels(mood)
    W = max(sum(i.width for i in a), sum(i.width for i in b)) + 16
    H = a[0].height + b[0].height + 60
    out = Image.new("RGB", (W, H), (28, 28, 28))
    dr = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        f = ImageFont.load_default()
    for row, (ims, label) in enumerate(((a, "yours, at game size"), (b, "mood room, at game size"))):
        y = 22 if row == 0 else a[0].height + 52
        dr.text((6, y - 18), label + ":  colour   |   value only   |   three values", fill=(235, 235, 235), font=f)
        x = 4
        for im in ims:
            out.paste(im, (x, y))
            x += im.width + 4
    out.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("picture")
    ap.add_argument("field", nargs="?")
    ap.add_argument("--brief", default=None)
    ap.add_argument("--targets", default=None, metavar="JSON",
                    help="brief.py --export-targets' numbers, in place of the brief (no install needed)")
    ap.add_argument("--out", default=None, help="with --targets: where check_last.json (and the sheet) go; "
                                                "default the picture's folder")
    a = ap.parse_args(argv)
    if a.targets:
        brief = json.loads(Path(a.targets).read_text(encoding="utf-8"))
        if brief.get("kind") != TARGETS_KIND or not brief.get("targets"):
            raise SystemExit(f"{a.targets} is not a targets file (brief.py --export-targets writes one)")
        bdir = Path(a.out) if a.out else Path(a.picture).resolve().parent
        bdir.mkdir(parents=True, exist_ok=True)
    else:
        if not (a.brief or a.field):
            ap.error("give the field.toml (its paint_brief/), --brief DIR, or --targets JSON")
        bdir = Path(a.brief) if a.brief else Path(a.field).resolve().parent / "paint_brief"
        brief = json.loads((bdir / "brief.json").read_text(encoding="utf-8"))
    k = brief["game_pixel"]
    im = Image.open(a.picture)
    full = np.asarray(im.convert("RGBA") if "A" in im.getbands() else im.convert("RGB"))
    cw, ch = brief["canvas"]
    if (full.shape[1], full.shape[0]) == (cw // k, ch // k):
        print("note: the picture is at game size, not canvas size; the finer-than-a-pixel row is skipped")
        k = 1
    elif (full.shape[1], full.shape[0]) != (cw, ch):
        print(f"note: the picture is {full.shape[1]} x {full.shape[0]} but the canvas is {cw} x {ch}; "
              f"reading it as {k} canvas pixels per game pixel anyway")
    rgb, mask = P.to_game_size(full, k)
    st = P.picture_stats(rgb, mask)
    if k > 1:
        st["fine_detail"] = P.fine_detail(full[..., :3], k)
    if full.shape[2] == 4:
        al = full[..., 3]
        soft = float(((al > 12) & (al < 243)).mean())
        if (al < 250).mean() > 0.002:
            print(f"transparent pixels: {(al < 128).mean() * 100:.1f}% of the canvas; "
                  f"half-transparent (soft edge): {soft * 100:.2f}%")
    tg = brief.get("targets", {})
    print(f"\n{'':34s}{'yours':>8s}   {'mood rooms':>15s}   {'most of the game':>17s}")
    notes = []
    for key, label, mul in ROWS:
        if key not in st or key not in tg:
            continue
        v = st[key] * mul
        mood, game = tg[key].get("mood"), tg[key].get("game")
        span = (mood[1] - mood[0]) if mood else 0
        slack = max(0.15 * span, 0.08 * abs(mood[1]) if mood else 0, 0.5 / mul)   # a mood band of 3 rooms is narrow
        side = None
        if mood and st[key] < mood[0] - slack:
            side = "low"
        elif mood and st[key] > mood[1] + slack:
            side = "high"
        out_game = game and not (game[0] <= st[key] <= game[1])
        mark = "" if side is None else ("  <- " + side + (", and outside the game's band" if out_game else ""))
        ms = f"{mood[0] * mul:6.1f} - {mood[1] * mul:5.1f}" if mood else "      -      "
        gs = f"{game[0] * mul:6.1f} - {game[1] * mul:5.1f}" if game else "      -      "
        print(f"  {label:32s}{v:8.1f}   {ms:>15s}   {gs:>17s}{mark}")
        if side and (key, side) in ADVICE:
            notes.append(ADVICE[(key, side)])
    if notes:
        print("\nwhat the marked rows usually mean:")
        for n in dict.fromkeys(notes):
            print("  -", n)
    else:
        print("\nno row is outside the mood rooms' band")
    # the side-by-side sheet: the mood room's own art, so only where the install is
    if brief.get("mood"):
        m = brief["mood"][0]
        try:
            f = P.load_room(m["folder"])
            _plate, lit, _mask, _light = P.room_arrays(f, 0)
        except Exception as e:                           # noqa: BLE001
            if not a.targets:
                raise
            print(f"\nno side-by-side sheet: {m['folder']}'s art cannot be read here ({type(e).__name__}); "
                  "it needs the game install")
        else:
            sheet(rgb, lit, bdir / "check_sheet.png", m["v25"], m["v75"])
            print(f"\nside by side: {bdir / 'check_sheet.png'}")
    (bdir / "check_last.json").write_text(json.dumps({k2: v for k2, v in st.items() if k2 != "palette"}, indent=1),
                                          encoding="utf-8")


if __name__ == "__main__":
    main()
