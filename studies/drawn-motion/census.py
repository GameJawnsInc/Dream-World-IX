"""How the stock game's drawn background motion is really built, measured from YOUR install (read-only; it prints and
writes numbers and names, never art).

    cd ff9mapkit
    py ../studies/drawn-motion/census.py --self-test          # no install needed
    py ../studies/drawn-motion/census.py 704 302 1418         # these fields, in full
    py ../studies/drawn-motion/census.py --all --out ../studies/drawn-motion/census.tsv

One row per tile animation: how many pictures, how long each is held, how big the patch is (game pixels), how deep, how
it is blended, and what the field's script does with it. ``kind`` is read from the script's own ops:

    loop      0x5F/0x65 with the Loop flag set (0x64, 16); ``pingpong`` when the Palindrome flag is set too (32)
    once      played (0x65, or 0x5F with 0x60), never looped: doors, switches, melting ice
    still     started by 0x5F alone: with no Loop flag the engine never steps it, so it is a picture, not a motion
    selector  only ever set to a frame (0xE7)
    unused    no op names it by a plain number (an op whose animation index is computed is counted in ``computed``)

``computed`` is the number of tile-animation ops in the field whose index is an expression: a row can be driven by one.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ff9mapkit"))
from ff9mapkit.eb import disasm as D  # noqa: E402
from ff9mapkit.eb.model import EbScript  # noqa: E402
from ff9mapkit.scene import bgs  # noqa: E402

RUN, ACTIVATE, SPEED, PAUSE, FLAGS, RUN_EX, FRAME = 0x5F, 0x60, 0x61, 0x63, 0x64, 0x65, 0xE7
ANIM_OPS = (RUN, ACTIVATE, SPEED, PAUSE, FLAGS, RUN_EX, FRAME)
SCROLL_OPS = (0x5C, 0xE4)
LOOP, PALINDROME = 16, 32
COLS = ("field", "name", "anim", "kind", "pictures", "holds", "rates", "ranges", "x", "y", "w", "h", "depth", "blend",
        "hidden_at_load", "camera", "run_in_entry0", "computed", "scroll_ops")


def signed(v, bits):
    return v - (1 << bits) if isinstance(v, int) and v >= 1 << (bits - 1) else v


def script_ops(eb: bytes):
    """[(entry, tag, op, args)] for every tile-animation and tile-scroll op. A computed operand is None."""
    s, out = EbScript.from_bytes(eb), []
    for e in s.entries:
        for f in getattr(e, "funcs", ()) or ():
            for i in D.iter_code(eb, f.abs_start, f.abs_end):
                if i.op in ANIM_OPS or i.op in SCROLL_OPS:
                    out.append((e.index, f.tag, i.op, [None if x else a for a, x in zip(i.args, i.arg_is_expr)]))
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
        out.append(dict(zip(COLS, (
            field, name, a, kind, len(frames), ",".join(str(v) for _t, v in frames),
            ",".join(str(signed(o[3][1], 16)) for o in mine if o[2] == SPEED) or "256*",
            " ".join(f"{o[3][1]}-{o[3][2]}" for o in mine if o[2] == RUN_EX) or "-",
            box[0], box[1], box[2] - box[0], box[3] - box[1],
            f"{min(depth)}-{max(depth)}" if depth else "-", "+".join(sorted(blend)) or "-",
            sum(1 for t, _v in frames if t not in shown), first.camNdx if first else "-",
            int(any(o[0] == 0 for o in mine if o[2] in (RUN, RUN_EX))), computed, scrolls))))
    return out


def read_field(fid, game=None):
    from ff9mapkit import extract
    _p, folder, roles, env = extract.find_field(str(fid), game=game)
    return folder, extract._raw_bytes(env.container[roles["bgs"]].read()), extract.extract_event_script(str(fid), game=game)


def summary(all_rows):
    print("\nkind      rows  fields  pictures (min / middle / max)   rates seen (most used first; 256* = never set)")
    for kind in ("loop", "pingpong", "once", "still", "selector", "unused"):
        r = [x for x in all_rows if x["kind"] == kind]
        if r:
            n = sorted(x["pictures"] for x in r)
            rate = Counter(v for x in r for v in x["rates"].split(","))
            print(f"{kind:<9}{len(r):>5}{len({x['field'] for x in r}):>8}  {n[0]:>4} / {n[len(n) // 2]} / {n[-1]:<18}"
                  + "  ".join(f"{k} ({c})" for k, c in rate.most_common(8)))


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
    print("self-test:", "PASS" if not bad else f"FAIL (got, wanted): {bad}")
    return not bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", type=int)
    ap.add_argument("--all", action="store_true", help="every real field")
    ap.add_argument("--out", type=Path, help="also write the rows as a .tsv")
    ap.add_argument("--game", help="the game folder, if it is not found by itself")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    if a.all:
        from ff9mapkit import extract
        a.ids = sorted(extract.ID_TO_EVT)
    if not a.ids:
        ap.error("name some field ids, or --all")
    got, failed = [], []
    for fid in a.ids:
        try:
            name, scene, eb = read_field(fid, a.game)
            got += rows(fid, name, scene, eb)
            if eb is None:
                failed.append((fid, "no script found: its rows say 'unused'"))
        except Exception as ex:                          # one unreadable field must not end a run over all of them
            failed.append((fid, f"{type(ex).__name__}: {ex}"))
    lines = ["\t".join(COLS)] + ["\t".join(str(r[c]) for c in COLS) for r in got]
    if a.out:
        a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not a.all:
        print("\n".join(lines))
    summary(got)
    print(f"\n{len(a.ids)} fields asked, {len(a.ids) - len({f for f, _ in failed})} read, {len(got)} animations")
    for f in failed[:20]:
        print("  not read:", *f)
    if len(failed) > 20:
        print(f"  ... and {len(failed) - 20} more")


if __name__ == "__main__":
    main()
