"""How the stock game's drawn background motion is really built, measured from YOUR install. It only reads the game.

    py studies/drawn-motion/census.py --self-test          # no install needed
    py studies/drawn-motion/census.py --all                # every field: census.tsv, and the pictures page
    py studies/drawn-motion/census.py 704 302 1418         # just these fields, printed

``census.tsv`` is numbers and names. ``out/index.html`` shows every loop and every play-once animation moving in its
place in the room, so a person can say which are flags and which are doors. THOSE PICTURES ARE THE GAME'S ART: ``out/``
is ignored by git and stays on your PC.

One row per tile animation: how many pictures, how long each is held, how big the patch is (game pixels), how deep, how
it is blended, and what the field's script does with it. ``kind`` is read from the script's own ops:

    loop      0x5F/0x65 with the Loop flag set (0x64, 16); ``pingpong`` when the Palindrome flag is set too (32)
    once      played (0x65, or 0x5F with 0x60), never looped: doors, switches, melting ice
    still     started by 0x5F alone: with no Loop flag the engine never steps it, so it is a picture, not a motion
    selector  only ever set to a frame (0xE7)
    unused    no op names it by a plain number (an op whose animation index is computed is counted in ``computed``)

``starts`` is each function that touches the animation and its ops in order: ``e0t0:5F,64,61`` is entry 0's Main_Init with
the three ops the kit's ``[[tile_animation]]`` sends. ``skippable`` is 1 when a jump or a switch in the function can pass
over one of its starts (the script asks something first). ``begins`` is the picture each 0x5F arms it at; ``0*`` when only
0x60 starts it, which keeps the picture the scene loaded on (0). ``computed`` is the number of tile-animation ops in the
field whose index is an expression: a row can be driven by one.

It reads the game AS IT SHIPPED (``stock_only``): a mod's repainted art is left out, and a room that ships one scene for
each language (field 800) is read from its US one.
"""
import argparse
import html
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ff9mapkit"))
from ff9mapkit.eb import disasm as D  # noqa: E402
from ff9mapkit.eb.model import EbScript  # noqa: E402
from ff9mapkit.scene import bgs  # noqa: E402

RUN, ACTIVATE, SPEED, PAUSE, FLAGS, RUN_EX, RESET, FRAME = 0x5F, 0x60, 0x61, 0x63, 0x64, 0x65, 0xCA, 0xE7
ANIM_OPS = (RUN, ACTIVATE, SPEED, PAUSE, FLAGS, RUN_EX, RESET, FRAME)
KIT_START = "5F,64,61"                                   # content.tile_animation: what [[tile_animation]] sends
SAME_START = "60,64,61"                                  # the same loop: 0x60 turns it on where it is, on picture 0
SCROLL_OPS = (0x5C, 0xE4)
LOOP, PALINDROME = 16, 32
COLS = ("field", "name", "anim", "kind", "pictures", "holds", "rates", "ranges", "x", "y", "w", "h", "depth", "blend",
        "hidden_at_load", "camera", "run_in_entry0", "computed", "scroll_ops", "overlays", "starts", "skippable", "begins")
HERE = Path(__file__).resolve().parent


def signed(v, bits):
    return v - (1 << bits) if isinstance(v, int) and v >= 1 << (bits - 1) else v


def script_ops(eb: bytes):
    """[(entry, tag, op, args, skippable)] for every tile-animation and tile-scroll op. A computed operand is None."""
    s, out = EbScript.from_bytes(eb), []
    for e in s.entries:
        for f in getattr(e, "funcs", ()) or ():
            reach = f.abs_start                          # the furthest any jump so far lands: ops before it can be skipped
            for i in D.iter_code(eb, f.abs_start, f.abs_end):
                if i.op in ANIM_OPS or i.op in SCROLL_OPS:
                    out.append((e.index, f.tag, i.op, [None if x else a for a, x in zip(i.args, i.arg_is_expr)],
                                i.off < reach))
                lands = ([D.jump_target(i)] if i.op in D.JUMP_OPS else
                         [c.target for c in D.decode_switch(i).edges] if D.decode_switch(i) else [])
                reach = max([reach] + [t for t in lands if t is not None and t <= f.abs_end])
    return out


def rows(field, name, scene: bytes, eb: bytes | None):
    """The census rows of one field, as dicts (COLS)."""
    h, ovs = bgs.parse_overlays(scene)
    bgs.resolve_sprites(scene, ovs, 2048, 40)            # tile positions only: the atlas layout is not used
    shown = bgs.overlays_visible_at_load(scene)
    ops = script_ops(eb) if eb else []
    computed = sum(1 for o in ops if o[2] in ANIM_OPS and o[3][0] is None)
    scrolls = sum(1 for o in ops if o[2] in SCROLL_OPS)
    out = []
    for a, frames in enumerate(bgs.parse_anim_frames(scene)):
        mine = [o for o in ops if o[2] in ANIM_OPS and o[3][0] == a]
        by = Counter(o[2] for o in mine)
        flags = 0
        for o in mine:
            if o[2] == FLAGS and o[3][1] is not None:
                flags |= o[3][1]
        if by[RUN] or by[RUN_EX] or by[ACTIVATE]:
            kind = ("pingpong" if flags & LOOP and flags & PALINDROME else "loop" if flags & LOOP
                    else "once" if by[RUN_EX] or by[ACTIVATE] else "still")
        else:
            kind = "selector" if by[FRAME] else "unused"
        box, depth, blend = None, set(), Counter()
        for t, _hold in frames:
            if t >= len(ovs):
                continue
            o = ovs[t]
            for sp in o.sprites:
                x, y = h.bounds[2] + o.orgX + sp.offX, h.bounds[3] + o.orgY + sp.offY
                b = (x, y, x + bgs.TILE, y + bgs.TILE)
                box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
                depth.add(h.bounds[0] + o.orgZ + sp.depth)
                blend[f"abr{sp.alpha}" if sp.trans else "opaque"] += 1
        box = box or (0, 0, 0, 0)
        first = ovs[frames[0][0]] if frames and frames[0][0] < len(ovs) else None
        where = {}
        for o in mine:
            where.setdefault(f"e{o[0]}t{o[1]}", []).append(f"{o[2]:02X}")
        out.append(dict(zip(COLS, (
            field, name, a, kind, len(frames), ",".join(str(v) for _t, v in frames),
            ",".join(str(signed(o[3][1], 16)) for o in mine if o[2] == SPEED) or "256*",
            " ".join(f"{o[3][1]}-{o[3][2]}" for o in mine if o[2] == RUN_EX) or "-",
            box[0], box[1], box[2] - box[0], box[3] - box[1],
            f"{min(depth)}-{max(depth)}" if depth else "-", "+".join(sorted(blend)) or "-",
            sum(1 for t, _v in frames if t not in shown), first.camNdx if first else "-",
            int(any(o[0] == 0 for o in mine if o[2] in (RUN, RUN_EX))), computed, scrolls,
            len({t for t, _v in frames}), " ".join(f"{k}:{','.join(v)}" for k, v in where.items()) or "-",
            int(any(o[4] for o in mine if o[2] in (RUN, RUN_EX, ACTIVATE))),
            ",".join(str(o[3][1]) for o in mine if o[2] == RUN) or ("0*" if by[ACTIVATE] and not by[RUN_EX] else "-")))))
        lit = lambda op, k: [o[3][k] for o in mine if o[2] == op and o[3][k] is not None]  # noqa: E731
        ex = [o[3][1:3] for o in mine if o[2] == RUN_EX and None not in o[3][1:3]]
        out[-1]["_play"] = dict(frames=frames, flags=flags, start=(lit(RUN, 1) or [0])[0],
                                rate=signed((lit(SPEED, 1) or [256])[0], 16), play=ex[0] if ex else None)
    return out


# ------------------------------------------------------------------------------------------------ the pictures page

def ticks(play, limit=600):
    """The picture (an index into the frame list) on screen at each tick, for one whole turn: ``FieldMap.BgAnimationService``
    at normal speed. A loop ends where it is back where it began; a played range ends on its last picture."""
    holds, rate, n = [v for _t, v in play["frames"]], play["rate"], len(play["frames"])
    cur, loop, seen, out = play["start"] << 8, bool(play["flags"] & LOOP), {}, []
    if play["play"]:
        a, b = play["play"]
        cur, rate = a << 8, -rate if (rate > 0 and b < a) or (rate < 0 and b > a) else rate
        if b < n:
            holds[b] = -1
    count = 0
    while len(out) < limit and 0 <= cur >> 8 < n:
        if (cur, count, rate) in seen:                   # one whole turn: keep it, without the run-up
            return out[seen[(cur, count, rate)]:]
        seen[(cur, count, rate)] = len(out)
        k = cur >> 8
        out.append(k)
        if holds[k] < 0:                                 # the end of a played range
            return out
        count += 1
        if count < holds[k]:
            continue
        count, cur = 0, cur + rate
        if not 0 <= cur >> 8 < n:
            back = bool(play["flags"] & PALINDROME)
            cur = ((n - 1) if (cur > 0) == back else 0) << 8
            rate = -rate if back else rate
            if not loop:
                return out
    return out


def blend(base, im, at, sprite):
    """Lay one overlay on the picture the way its shader does (Abr 0 average, 1 add, 2 subtract, 3 add a quarter)."""
    from PIL import Image, ImageChops
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    layer.paste(im, at)
    rgb, alpha = layer.convert("RGB"), layer.getchannel("A")
    if sprite.trans:
        mode = min(3, sprite.alpha)
        rgb = (Image.blend(base, rgb, 0.5) if mode == 0 else ImageChops.subtract(base, rgb) if mode == 2
               else ImageChops.add(base, rgb.point(lambda v: v // 4) if mode == 3 else rgb))
    base.paste(rgb, (0, 0), alpha)


def write_gif(path, row, scene, art, around=32, widest=360):
    """One animation, moving, in its place in the room. The moving patch is drawn last, so anything the game shows in front
    of it is missing here."""
    from PIL import Image
    ovs, provider, f = art[:3]
    h = bgs.parse_header(scene)
    x0, y0 = row["x"] - around, row["y"] - around
    size = ((row["w"] + 2 * around) * f, (row["h"] + 2 * around) * f)
    at = lambda o: ((h.bounds[2] + o.orgX - x0) * f, (h.bounds[3] + o.orgY - y0) * f)  # noqa: E731
    moving = {t for t, _v in row["_play"]["frames"]}
    room = Image.new("RGB", size, (40, 40, 40))
    shown = bgs.overlays_visible_at_load(scene) - moving
    still = [(i, o) for i, o in enumerate(ovs) if i in shown and o.sprites and o.camNdx == row["camera"]]
    for i, o in sorted(still, key=lambda io: -(io[1].curZ + io[1].orgZ)):
        im = provider(i)
        if im is not None:
            blend(room, im, at(o), o.sprites[0])
    small = min(1, widest / size[0], widest / size[1])
    pics = {}
    order = ticks(row["_play"]) or [0]
    for k in set(order):
        t = row["_play"]["frames"][k][0]
        pic = room.copy()
        im = provider(t) if t < len(ovs) and ovs[t].sprites else None
        if im is not None:
            blend(pic, im, at(ovs[t]), ovs[t].sprites[0])
        pics[k] = pic.resize((max(1, round(size[0] * small)), max(1, round(size[1] * small))), Image.LANCZOS)
    runs = []                                            # [picture, ticks]
    for k in order:
        if runs and runs[-1][0] == k:
            runs[-1][1] += 1
        else:
            runs.append([k, 1])
    if row["kind"] == "once":
        runs[-1][1] += 30                                # rest a second on the last picture before it starts over
    done, times = 0, []
    for _k, n in runs:                                   # 30 ticks a second in GIF hundredths, without drifting
        times.append(10 * (round((done + n) * 10 / 3) - round(done * 10 / 3)))
        done += n
    pal = [pics[k].quantize(128) for k, _n in runs]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=times, loop=0, disposal=1, optimize=False)


def write_page(out, shown):
    card = ("<figure data-id='{field}#{anim}'><img loading=lazy src='{gif}'><figcaption><b>{field} #{anim}</b> {name}<br>{kind}, {pictures} pictures, "
            "rate {rates}<br>{w} x {h} px, depth {depth}, {blend}</figcaption></figure>")
    body = []
    for kind, title in (("loop", "Loops"), ("pingpong", "Loops, back and forth"), ("once", "Played once: doors and others")):
        some = [r for r in shown if r["kind"] == kind]
        body.append(f"<h2>{title} ({len(some)})</h2><section>" + "".join(
            card.format(**{k: html.escape(str(v)) for k, v in r.items()}) for r in some) + "</section>")
    (out / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Stock tile animations</title><style>body{background:#1b1b1b;color:#ddd;"
        "font:14px system-ui;margin:24px}section{display:flex;flex-wrap:wrap;gap:16px}figure{margin:0;width:260px}"
        "img{max-width:260px;max-height:260px;display:block;margin-bottom:4px}figure{cursor:pointer;padding:6px;border:2px solid "
        "transparent}.flag{border-color:#e05050}.door{border-color:#50a0e0}#pick{position:sticky;top:0;background:#1b1b1b;"
        "padding:8px 0;user-select:all;white-space:pre-wrap}</style><h1>Stock tile animations</h1>"
        "<p>Click a picture once if it is a flag or cloth (red), twice if it is a door (blue), three times to clear it. Then "
        "copy the two lines below. These pictures are the game's art: keep them on this PC.</p>"
        "<div id=pick>flags:\ndoors:</div>" + "".join(body) +
        "<script>const all=[...document.querySelectorAll('figure')],of=c=>all.filter(f=>f.className==c).map(f=>f.dataset.id)"
        ".join(' ');for(const f of all)f.onclick=()=>{f.className={'':'flag',flag:'door',door:''}[f.className];"
        "document.getElementById('pick').textContent='flags: '+of('flag')+'\\ndoors: '+of('door')}</script>",
        encoding="utf-8")


def stock_only(extract):
    """Read the game as it shipped, the same way every time. The kit's readers prefer a mod's repainted atlas (Moguri), and
    ``find_field`` takes a room's ``_uk`` scene or its plain one, whichever the bundle happens to list last."""
    find = extract.find_field

    def plain_scene(*args, **kw):
        path, folder, roles, env = find(*args, **kw)
        plain = f"/{folder}.bgs.bytes"
        roles["bgs"] = next((k for k in env.container if k.lower().endswith(plain)), roles.get("bgs"))
        return path, folder, {k: v for k, v in roles.items() if v}, env
    extract.find_field = plain_scene
    extract._mod_field_atlas = lambda *_a, **_k: None
    extract._active_tilesize = lambda *_a, **_k: 32      # the game's own atlases: 2 art pixels a game pixel


def read_field(fid, game=None):
    from ff9mapkit import extract
    _p, folder, roles, env = extract.find_field(str(fid), game=game)
    return folder, extract._raw_bytes(env.container[roles["bgs"]].read()), extract.extract_event_script(str(fid), game=game)


def like_the_kit(row, starts_with=(KIT_START,)):
    """Every function that starts this loop sends exactly the kit's three ops for it, in the kit's order."""
    starts = [w.split(":")[1] for w in row["starts"].split() if "5F" in w or "65" in w or ("60" in w and SAME_START in starts_with)]
    return bool(starts) and all(v in starts_with for v in starts)


def summary(all_rows):
    print("\nkind      rows  fields  pictures (min / middle / max)   rates seen (most used first; 256* = never set)")
    for kind in ("loop", "pingpong", "once", "still", "selector", "unused"):
        r = [x for x in all_rows if x["kind"] == kind]
        if r:
            n = sorted(x["pictures"] for x in r)
            rate = Counter(v for x in r for v in x["rates"].split(","))
            print(f"{kind:<9}{len(r):>5}{len({x['field'] for x in r}):>8}  {n[0]:>4} / {n[len(n) // 2]} / {n[-1]:<18}"
                  + "  ".join(f"{k} ({c})" for k, c in rate.most_common(8)))
    loops = [r for r in all_rows if r["kind"] in ("loop", "pingpong")]
    if loops:
        def count(what, some):
            print(f"  {what:<58}{len(some):>5} of {len(loops)}")
        print("\nloops, against what [[tile_animation]] does")
        count("started by exactly its three ops, in its order", [r for r in loops if like_the_kit(r)])
        count("the same, or with 0x60 for 0x5F (the same effect)", [r for r in loops if like_the_kit(r, (KIT_START, SAME_START))])
        count("begun on picture 0", [r for r in loops if set(r["begins"].split(",")) <= {"0", "0*"}])
        count("at rate 128 and no other", [r for r in loops if set(r["rates"].split(",")) == {"128"}])
        count("every picture held one tick (no picture held longer)", [r for r in loops if set(r["holds"].split(",")) <= {"0", "1"}
                                                                  and ",63" not in r["starts"] and ":63" not in r["starts"]])
        count("a picture used twice in one loop", [r for r in loops if r["overlays"] < r["pictures"]])
        count("more than one rate", [r for r in loops if len(set(r["rates"].split(","))) > 1])
        count("started in Main_Init", [r for r in loops if "e0t0:" in r["starts"]])
        count("a start the script can skip", [r for r in loops if r["skippable"]])
        orders = Counter(w.split(":")[1] for r in loops for w in r["starts"].split() if "5F" in w or "65" in w)
        print("  orders seen: " + "   ".join(f"{k} ({c})" for k, c in orders.most_common(6)))


def self_test():
    """A scene and a script built here, with known answers: proves the reading, not anything about the stock game."""
    import struct
    pics = 3                                             # overlays 1-3 are one animation's pictures, overlay 0 the plate
    ov, an, fr = 52, 52 + 4 * 56, 52 + 4 * 56 + 16
    cam_off = fr + 2 * pics
    prm, loc = cam_off + 52, cam_off + 52 + 8 * 4
    head = struct.pack("<6H4I12h", 0, 0, 1, 4, 0, 1, an, ov, 0, cam_off, *([0] * 12))
    overlays = b""
    for k in range(4):
        overlays += bgs._OVERLAY.pack((2 if k < 2 else 0) | (99 << 8) | (100 << 20), 16, 16, 40, 24, 40, 24, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
                                      1 << 16, loc + 4 * k, prm + 8 * k, 0, 0)[:56]
    anim = struct.pack("<IIhHI", pics << 8, 0, 256, 0, fr)
    frames = b"".join(struct.pack("<Bb", 1 + k, h) for k, h in enumerate((1, 1, 4)))
    sprites = struct.pack("<II", 0, 0) * 4 + struct.pack("<I", 7 | (8 << 12) | (16 << 22)) * 4
    scene = head + overlays + anim + frames + bytes(52) + sprites
    r = rows(1, "TEST", scene, None)[0]
    want = {"kind": "unused", "pictures": 3, "holds": "1,1,4", "x": 56, "y": 32, "w": 16, "h": 16, "blend": "opaque",
            "hidden_at_load": 2, "depth": "107-107"}
    bad = {k: (r[k], v) for k, v in want.items() if r[k] != v}
    # the script half reads real bytes: one entry, written with the kit's own encoder
    from ff9mapkit.eb import opcodes as O
    from ff9mapkit.eb.model import pack_entry

    def script(*code):
        body = pack_entry(0, [(0, b"".join(code) + O.RETURN)])
        head = bytearray(0x80)
        head[0:2], head[3] = b"EV", 1
        return bytes(head) + struct.pack("<HHBBH", 8, len(body), 0, 0, 0) + body
    five = b"\x7d\x05\x00\x7f"                          # an operand written as an expression (the constant 5)
    cases = [((O.encode(RUN, 0, 0), O.encode(FLAGS, 0, 16), O.encode(SPEED, 0, 128)), "loop", "128", 0),
             ((O.encode(RUN, 0, 0), O.encode(FLAGS, 0, 48)), "pingpong", "256*", 0),
             ((O.encode(RUN_EX, 0, 2, 0), O.encode(SPEED, 0, -80)), "once", "-80", 0),
             ((O.encode(RUN, 0, 0),), "still", "256*", 0),
             ((O.encode(FRAME, 0, 1),), "selector", "256*", 0),
             ((O.encode(RUN, five, 0, arg_flags=1), O.encode(0x5C, 1, 1, 8, 0)), "unused", "256*", 1)]
    for code, kind, rate, comp in cases:
        g = rows(1, "TEST", scene, script(*code))[0]
        if (g["kind"], g["rates"], g["computed"]) != (kind, rate, comp):
            bad[kind] = ((g["kind"], g["rates"], g["computed"]), (kind, rate, comp))
    # the order of the ops, and a start behind a question
    g = rows(1, "TEST", scene, script(*cases[0][0]))[0]
    ask = script(b"\x05\x7d\x01\x00\x7f", b"\x02" + struct.pack("<H", 4), O.encode(RUN, 0, 0), O.encode(FLAGS, 0, 16))
    k = rows(1, "TEST", scene, ask)[0]
    if (g["starts"], g["skippable"], like_the_kit(g), k["starts"], k["skippable"], like_the_kit(k)) != (
            "e0t0:5F,64,61", 0, True, "e0t0:5F,64", 1, False):
        bad["starts"] = (g["starts"], g["skippable"], k["starts"], k["skippable"])
    on = rows(1, "TEST", scene, script(O.encode(ACTIVATE, 0, 1), O.encode(FLAGS, 0, 16), O.encode(SPEED, 0, 128)))[0]
    if (g["begins"], on["kind"], on["begins"], like_the_kit(on), like_the_kit(on, (KIT_START, SAME_START))) != (
            "0", "loop", "0*", False, True):
        bad["0x60"] = (g["begins"], on["kind"], on["begins"], like_the_kit(on))
    # one turn, picture by picture (the third is held 4 ticks)
    want = {"loop": [0, 0, 1, 1] + [2] * 8, "once": [2, 2, 2, 2, 1, 0], "pingpong": [0, 1, 2, 2, 2, 2, 2, 2, 2, 2, 1, 0]}
    for (code, kind, _r, _c) in cases[:3]:
        play = rows(1, "TEST", scene, script(*code))[0]["_play"]
        t = ticks(dict(play, rate=256) if kind == "once" else play)
        if t != want[kind]:
            bad[f"ticks {kind}"] = (t, want[kind])
    print("self-test:", "PASS" if not bad else f"FAIL (got, wanted): {bad}")
    return not bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", type=int)
    ap.add_argument("--all", action="store_true", help="every real field; writes census.tsv and the pictures page here")
    ap.add_argument("--out", type=Path, help="where to write the rows (.tsv)")
    ap.add_argument("--pictures", type=Path, help="where to write the pictures page (a folder)")
    ap.add_argument("--no-pictures", action="store_true", help="numbers only")
    ap.add_argument("--game", help="the game folder, if it is not found by itself")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    from ff9mapkit import extract
    stock_only(extract)
    if a.all:
        a.ids, a.out = sorted(extract.ID_TO_EVT), a.out or HERE / "census.tsv"
        a.pictures = a.pictures or HERE / "out"
    if not a.ids:
        ap.error("name some field ids, or --all")
    if a.no_pictures:
        a.pictures = None
    if a.pictures:
        a.pictures.mkdir(parents=True, exist_ok=True)

    def bundle(fid):                                     # fields of one game file together: each file is read once
        try:
            return extract.resolve_field(str(fid), a.game)[1]
        except (FileNotFoundError, ValueError):
            return ""
    extract.build_field_index(a.game)                    # a missing game folder says so here, once
    got, failed, undrawn = [], [], []
    try:
        for n, fid in enumerate(sorted(a.ids, key=lambda f: (bundle(f), f)), 1):
            print(f"  {n}/{len(a.ids)}  field {fid}      ", end="\r", file=sys.stderr, flush=True)
            try:
                name, scene, eb = read_field(fid, a.game)
                mine = rows(fid, name, scene, eb)
                got += mine
                if eb is None:
                    failed.append((fid, "no script found: its rows say 'unused'"))
            except Exception as ex:                      # one unreadable field must not end a run over all of them
                failed.append((fid, f"{type(ex).__name__}: {ex}"))
                continue
            moving = [r for r in mine if r["kind"] in ("loop", "pingpong", "once") and r["w"]]
            if not (a.pictures and moving):
                continue
            try:
                art = extract._overlay_art(str(fid), game=a.game)
                for r in moving if art else ():
                    r["gif"] = f"{fid}_{r['anim']}.gif"
                    write_gif(a.pictures / r["gif"], r, scene, art)
                if not art:
                    undrawn.append((fid, "no art could be read"))
            except Exception as ex:
                undrawn.append((fid, f"{type(ex).__name__}: {ex}"))
    except KeyboardInterrupt:
        print("\nstopped early: writing what was read so far")
    got.sort(key=lambda r: (r["field"], r["anim"]))
    lines = ["\t".join(COLS)] + ["\t".join(str(r[c]) for c in COLS) for r in got]
    if a.out:
        a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    if not a.all:
        print("\n".join(lines))
    summary(got)
    print(f"\n{len(a.ids)} fields asked, {len({r['field'] for r in got})} have tile animations, {len(got)} animations")
    for what, some in (("not read", failed), ("not drawn", undrawn)):
        for f in some[:20]:
            print(f"  {what}:", *f)
        if len(some) > 20:
            print(f"  ... and {len(some) - 20} more {what}")
    if a.out:
        print(f"\nnumbers:  {a.out}")
    if a.pictures:
        write_page(a.pictures, [r for r in got if r.get("gif") and (a.pictures / r["gif"]).is_file()])
        print(f"pictures: {a.pictures / 'index.html'}   (the game's art: keep it on this PC)")


if __name__ == "__main__":
    main()
