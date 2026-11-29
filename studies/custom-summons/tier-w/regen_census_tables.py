r"""REGENERATE THE KIT'S CENSUS TABLES from the headless censuses on disk.

    py regen_census_tables.py             # say what would change, table by table; write nothing
    py regen_census_tables.py --write     # rewrite the table blocks and their count constants

Three kit modules carry a CACHE OF A MEASUREMENT, each pinned row for row by a gate here:

    summons/draw_census.py    _READ_ROWS, _READ_CLUT_ROWS, _COVERED_RANGES,     screen_gates.py   C2
                              _DEEP_RANGES
    summons/render_target.py  _ROUTE_ROWS, _TARGET_ROWS, _FEED_ROWS             render_target_gates.py R1
                              _FEED_CLUT_ROWS                                   drawn_gates.py    D1
                              _CENSUS_RANGES (checked, never rewritten)         render_target_gates.py R1
    summons/scroll_blit.py    _TILE_ROWS                                        scroll_blit_gates.py S7
                              _REFRESH_ROWS                                     scroll_blit_gates.py S8

A table and its gate must not be derived two ways, so this script derives nothing itself: it calls the
function each gate compares against (``screen_gates.census``, ``render_target_gates.rederive``,
``drawn_gates.rederive``, ``scroll_blit_gates.executed_copies`` / ``measured_refresh``) and writes what
it returns.  The censuses it reads are the ones those gates read -- ``census_dirs.CURRENT``, one folder
per roll of the effect programs' dice -- so "which census" is decided in one place, and every table is
the union over the rolls (``census_dirs.union``).

It rewrites the ROWS and the integer COUNT constants asserted against them at import.  It does not touch
prose: a docstring or message that quotes a count or a frame number is a human's to re-read, and the
kit's own tests and the gates are what catch a stale one.

Reads `C:\gd\SCRATCH\summon-format` ONLY.  Writes the three kit modules, and only with ``--write``.
"""
from __future__ import annotations

import ast
import os
import re
import sys
from typing import Dict, List, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import screen_gates as SG                                        # noqa: E402  (sets up sys.path)
import drawn_gates as DG                                         # noqa: E402
import render_target_gates as RG                                 # noqa: E402
import scroll_blit_gates as BG                                   # noqa: E402

_REPO = os.path.normpath(os.path.join(_HERE, "..", "..", ".."))
_KIT = os.path.join(_REPO, "ff9mapkit", "ff9mapkit", "summons")
WIDTH = 104


def _lit(v) -> str:
    """One value as the tables spell it: integers bare, strings double-quoted, tuples in parentheses."""
    if isinstance(v, str):
        return '"%s"' % v
    if isinstance(v, tuple):
        return "(%s)" % (", ".join(_lit(x) for x in v) + ("," if len(v) == 1 else ""))
    return "%d" % v


def _pack(rows: Sequence[tuple], per: int = 0) -> List[str]:
    """The rows as source lines: ``per`` to a line, or (``per`` 0) as many as fit in :data:`WIDTH`."""
    cells = [_lit(tuple(r)) + "," for r in rows]
    if per:
        return ["    " + " ".join(cells[i:i + per]) for i in range(0, len(cells), per)]
    out, line = [], "   "
    for c in cells:
        if line.strip() and len(line) + 1 + len(c) > WIDTH:
            out.append(line)
            line = "   "
        line += " " + c
    if line.strip():
        out.append(line)
    return out


def _ranges(ids) -> List[Tuple[int, int]]:
    out: List[list] = []
    for i in sorted(ids):
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return [tuple(r) for r in out]


def measure() -> Dict[str, Dict[str, object]]:
    """``{kit module: {"blocks": {table: source lines}, "ints": {constant: value}, "dicts": {...}}}``."""
    sdoc, reads, read_cluts, _feeds = SG.census()
    covered = _ranges(int(e[2:]) for e, r in sdoc["rows"].items() if "error" not in r)
    deep = _ranges(SG.OPEN)
    rdoc, route, target, feed, _unported = RG.rederive()
    _fdoc, _ffeed, feed_clut = DG.rederive()
    _c, _d, _s, _h, flip, _ok, _left = BG.executed_copies()
    _stale, refresh = BG.measured_refresh()
    tiles = [k + t for k in sorted(flip) for t in flip[k]]
    refresh_rows = [k + v for k, v in sorted(refresh.items())]
    pairs = sum(len(bs) for bs in BG.SB.SCROLL_BLITS.values())
    kinds = {k: sum(1 for r in route if r[3] == k) for k in ("GENERATED", "BLUR", "BACKGROUND", "IMAGE")}
    census_ranges = _ranges(int(e[2:]) for e in rdoc["rows"])
    return {
        "draw_census.py": {
            "blocks": {"_READ_ROWS": _pack(reads, 3), "_READ_CLUT_ROWS": _pack(read_cluts, 3),
                       "_COVERED_RANGES": _pack(covered, 8), "_DEEP_RANGES": _pack(deep, 8)},
            "ints": {"READ_ROWS": len(reads), "READ_CLUT_ROWS": len(read_cluts)}},
        "render_target.py": {
            "blocks": {"_ROUTE_ROWS": _pack(route), "_TARGET_ROWS": _pack(target),
                       "_FEED_ROWS": _pack(feed), "_FEED_CLUT_ROWS": _pack(feed_clut, 2)},
            "same": {"_CENSUS_RANGES": census_ranges},
            "ints": {"ROUTE_ROWS": len(route), "TARGET_CONTAINERS": len(target), "FEED_ROWS": len(feed),
                     "FEED_CLUT_ROWS": len(feed_clut)},
            "dicts": {"KIND_COUNTS": kinds}},
        "scroll_blit.py": {
            "blocks": {"_TILE_ROWS": _pack(tiles), "_REFRESH_ROWS": _pack(refresh_rows, 1)},
            "pairs": {"FLIPBOOK_PAIRS, FLIPBOOK_TILES": (len(flip), len(tiles)),
                      "REFRESH_FRESH, REFRESH_MIXED, REFRESH_STALE": (
                          pairs - len(refresh),
                          sum(1 for v in refresh.values() if v[0] == "MIXED"),
                          sum(1 for v in refresh.values() if v[0] == "READ_STALE"))}},
    }


def _block(src: List[str], name: str) -> Tuple[int, int]:
    """``(first row line, the closing-parenthesis line)`` of ``NAME[: type] = (`` ... ``)``."""
    head = re.compile(r"^%s(: [^=]+)? = \($" % re.escape(name))
    a = next(i for i, ln in enumerate(src) if head.match(ln))
    b = next(i for i in range(a + 1, len(src)) if src[i] == ")")
    return a + 1, b


def _rows_of(lines: Sequence[str]) -> List[str]:
    """The rows of a block, one string each, whatever the line packing."""
    return re.findall(r"\((?:[^()]|\([^()]*\))*\)", " ".join(lines))


def apply(src: List[str], spec: Dict[str, object], notes: List[str]) -> List[str]:
    for name, new in spec.get("blocks", {}).items():
        a, b = _block(src, name)
        old = src[a:b]
        if old != new:
            ro, rn = _rows_of(old), _rows_of(new)
            notes.append("%-18s %5d -> %5d rows; %d row(s) gone, %d new (by value)"
                         % (name, len(ro), len(rn), len(set(ro) - set(rn)), len(set(rn) - set(ro))))
            src[a:b] = new
    for name, want in spec.get("same", {}).items():
        # a table a re-census cannot move (the corpus's ids): checked, never rewritten
        head = re.compile(r"^%s = (\(\(.*)$" % re.escape(name))
        a = next(i for i, ln in enumerate(src) if head.match(ln))
        b = next(i for i in range(a, len(src)) if src[i].rstrip().endswith("))"))
        have = ast.literal_eval(" ".join([head.match(src[a]).group(1)] + [ln.strip() for ln in src[a + 1:b + 1]]))
        if list(have) != list(want):
            notes.append("%-18s DIFFERS from the census's ids and is NOT rewritten: %r" % (name, want))
    for name, val in spec.get("ints", {}).items():
        pat = re.compile(r"^%s = (\d+)$" % re.escape(name))
        i = next(i for i, ln in enumerate(src) if pat.match(ln))
        was = int(pat.match(src[i]).group(1))
        if was != val:
            notes.append("%-18s %d -> %d" % (name, was, val))
            src[i] = "%s = %d" % (name, val)
    for name, val in spec.get("dicts", {}).items():
        pat = re.compile(r"^%s = (\{.*\})$" % re.escape(name))
        i = next(i for i, ln in enumerate(src) if pat.match(ln))
        new = "%s = {%s}" % (name, ", ".join('"%s": %d' % kv for kv in val.items()))
        if src[i] != new:
            notes.append("%-18s %s -> %s" % (name, pat.match(src[i]).group(1), new.split(" = ")[1]))
            src[i] = new
    for name, val in spec.get("pairs", {}).items():
        pat = re.compile(r"^%s = (.*)$" % re.escape(name))
        i = next(i for i, ln in enumerate(src) if pat.match(ln))
        new = "%s = %s" % (name, ", ".join("%d" % v for v in val))
        if src[i] != new:
            notes.append("%-18s %s -> %s" % (name, pat.match(src[i]).group(1), new.split(" = ")[1]))
            src[i] = new
    return src


def main(argv=None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    write = "--write" in args
    import census_dirs as CD
    for kind in ("SCREEN", "ROUTES", "FEEDS", "STALE"):
        print("censuses: %-6s %d roll(s), roll 0 %s" % (kind, len(CD.CURRENT[kind]), CD.CURRENT[kind][0]))
    moved = 0
    for mod, spec in measure().items():
        path = os.path.join(_KIT, mod)
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
        nl = "\r\n" if "\r\n" in text else "\n"
        src = text.replace("\r\n", "\n").split("\n")
        notes: List[str] = []
        out = apply(list(src), spec, notes)
        print("%s: %s" % (mod, "unchanged" if not notes else "%d table(s) / constant(s) move" % len(notes)))
        for n in notes:
            print("   " + n)
        moved += len(notes)
        if write and out != src:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(nl.join(out))
    print("%s" % ("written" if write and moved else "nothing to write" if not moved
                  else "NOT written (pass --write)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
