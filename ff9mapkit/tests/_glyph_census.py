"""THE NO-EMOJI CENSUS's scanner -- stdlib only (it runs on a CI machine without PySide6).

THE RULE (memory feedback-no-emoji-glyphs-svg-icons): no emoji glyphs in the GUI. A character Windows draws from
Segoe UI Emoji paints as a COLOUR BITMAP that ignores the app's ink -- unreadable on dark grounds and off-language
everywhere. A picture goes through ``workspace/icons.py`` (``inline_img`` for rich text, ``widgets.state_mark``
for a plain-text status line, ``icons.mark_text_item`` for canvas text); inline text that cannot hold a picture
uses a WORD.

What this module reads: every STRING LITERAL the GUI can show -- the two GUI packages whole (``workspace/``,
``editor/``) and the three modules whose strings the GUI shows (:data:`SCOPE_FILES`). A literal that is the whole
of an expression statement (a docstring, an attribute docstring, a bare string) is not output and is skipped;
comments never reach the AST. Everything else counts, conservatively: a dict key or a comparison operand is still
a glyph someone may print.

Two questions, two functions:

* :func:`emoji_sites` -- the STATIC census: every character in the measured set (:data:`MEASURED`, the six a
  native census found in the app's literals) or in a Unicode default-EMOJI-presentation range, or the emoji
  variation selector U+FE0F. No Qt: a pure read of the source.
* :func:`literal_sites` -- every non-ASCII character of those literals, for the NATIVE census
  (tests/test_gui_no_emoji.py renders each distinct one in two inks and fails on any whose pixels ignore the ink
  -- the whole class, whatever its code point).

A call-site lane holds its own files to zero with one line::

    from tests import _glyph_census as gc
    assert gc.emoji_sites(["workspace/tracedoc.py"]) == []

Paths are package-relative (``workspace/x.py``) or absolute; a :class:`Site`'s ``file`` is always the
package-relative posix form, which is what the allow-list keys on.
"""

from __future__ import annotations

import ast
import unicodedata
from collections import Counter
from pathlib import Path
from typing import NamedTuple

PKG = Path(__file__).resolve().parents[1] / "ff9mapkit"        # the package root (ff9mapkit/ff9mapkit)

SCOPE_DIRS = ("workspace", "editor")
SCOPE_FILES = (
    "world/pointinfo.py",       # the World tab's point readout (worlddoc spends pointinfo.point_info)
    "models/deployed.py",       # the Models tab's deployed list (modelsdoc spends deployed.describe)
    "cli.py",                   # its prints reach the Output console whenever the Workspace runs a job
)

# The six characters a native two-ink census found painting as a colour bitmap in the app's literals (Windows,
# Qt 6.11, Segoe UI / Cascadia Code). Each has DEFAULT TEXT presentation in Unicode -- so no range below
# catches them, which is exactly why they shipped. Code points, never the characters: this file holds no glyph.
MEASURED = {
    0x26A0: "WARNING SIGN",
    0x23F9: "BLACK SQUARE FOR STOP",
    0x2328: "KEYBOARD",
    0x2694: "CROSSED SWORDS",
    0x2699: "GEAR",
    0x1F4CD: "ROUND PUSHPIN",
}

# Unicode's Emoji_Presentation=Yes code points in the BMP (emoji-data.txt), inclusive ranges.
EMOJI_PRESENTATION_BMP = (
    (0x231A, 0x231B), (0x23E9, 0x23EC), (0x23F0, 0x23F0), (0x23F3, 0x23F3), (0x25FD, 0x25FE),
    (0x2614, 0x2615), (0x2648, 0x2653), (0x267F, 0x267F), (0x2693, 0x2693), (0x26A1, 0x26A1),
    (0x26AA, 0x26AB), (0x26BD, 0x26BE), (0x26C4, 0x26C5), (0x26CE, 0x26CE), (0x26D4, 0x26D4),
    (0x26EA, 0x26EA), (0x26F2, 0x26F3), (0x26F5, 0x26F5), (0x26FA, 0x26FA), (0x26FD, 0x26FD),
    (0x2705, 0x2705), (0x270A, 0x270B), (0x2728, 0x2728), (0x274C, 0x274C), (0x274E, 0x274E),
    (0x2753, 0x2755), (0x2757, 0x2757), (0x2795, 0x2797), (0x27B0, 0x27B0), (0x27BF, 0x27BF),
    (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55),
)
EMOJI_PLANE = (0x1F000, 0x1FAFF)         # the supplementary emoji blocks, mahjong tiles to symbols-extended-A
VS16 = 0xFE0F                            # VARIATION SELECTOR-16: forces emoji presentation on what precedes it


def is_emoji_class(cp: int) -> bool:
    """True for a code point the static census refuses: measured, default-emoji presentation, or VS16."""
    if cp in MEASURED or cp == VS16 or EMOJI_PLANE[0] <= cp <= EMOJI_PLANE[1]:
        return True
    return any(lo <= cp <= hi for lo, hi in EMOJI_PRESENTATION_BMP)


def char_name(cp: int) -> str:
    return MEASURED.get(cp) or unicodedata.name(chr(cp), "?")


class Site(NamedTuple):
    file: str          # package-relative posix path
    line: int          # the source line the character is on (the literal's first line if spelled as an escape)
    cp: int            # the code point

    def __str__(self):
        return f"{self.file}:{self.line} U+{self.cp:04X} {char_name(self.cp)}"


def scope_paths() -> list[Path]:
    """Every file the census reads, sorted."""
    out = []
    for d in SCOPE_DIRS:
        out.extend(sorted((PKG / d).rglob("*.py")))
    out.extend(PKG / f for f in SCOPE_FILES)
    return out


def _resolve(paths) -> list[Path]:
    if paths is None:
        return scope_paths()
    if isinstance(paths, (str, Path)):
        paths = [paths]
    out = []
    for p in paths:
        p = Path(p)
        out.append(p if p.is_absolute() else PKG / p)
    return out


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PKG.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _output_literals(tree):
    """Every ``str`` constant that is not the whole of an expression statement (docstrings, bare strings)."""
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                skip.add(id(node.value))
            elif isinstance(node.value, ast.JoinedStr):
                skip.update(id(n) for n in ast.walk(node.value) if isinstance(n, ast.Constant))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
            yield node


def _segment(lines_b, node):
    """The literal's own source text (col offsets are UTF-8 BYTE offsets), or None."""
    try:
        a, b = node.lineno - 1, node.end_lineno - 1
        if a == b:
            raw = lines_b[a][node.col_offset:node.end_col_offset]
        else:
            raw = lines_b[a][node.col_offset:] + b"".join(lines_b[a + 1:b]) + lines_b[b][:node.end_col_offset]
        return raw.decode("utf-8")
    except (AttributeError, IndexError, TypeError, UnicodeDecodeError):
        return None


def _lines_of(lines_b, node, ch) -> list[int]:
    """The source line of each occurrence of ``ch`` in the literal, in order."""
    n = node.value.count(ch)
    seg = _segment(lines_b, node)
    if seg is not None and seg.count(ch) == n:
        out, at = [], 0
        for _ in range(n):
            i = seg.index(ch, at)
            out.append(node.lineno + seg.count("\n", 0, i))
            at = i + 1
        return out
    return [node.lineno] * n                       # spelled as an escape: the literal's own line


def literal_sites(paths=None, *, keep=lambda cp: cp > 0x7F) -> list[Site]:
    """Every character of every output literal in ``paths`` (default: the whole scope) for which ``keep``
    holds -- by default, every non-ASCII one -- one :class:`Site` per occurrence."""
    sites = []
    for path in _resolve(paths):
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        lines_b = src.encode("utf-8").splitlines(keepends=True)
        rel = _rel(path)
        for node in _output_literals(tree):
            hits = sorted({c for c in node.value if keep(ord(c))})
            for ch in hits:
                for line in _lines_of(lines_b, node, ch):
                    sites.append(Site(rel, line, ord(ch)))
    sites.sort()
    return sites


def emoji_sites(paths=None) -> list[Site]:
    """The STATIC census: every occurrence of an emoji-class character (:func:`is_emoji_class`) in the output
    literals of ``paths`` (default: the whole scope)."""
    return literal_sites(paths, keep=is_emoji_class)


def tally(sites) -> Counter:
    """``{(file, code point): occurrences}`` -- the allow-list's key."""
    return Counter((s.file, s.cp) for s in sites)


def over_allowance(sites, allowed) -> list[str]:
    """One line per (file, character) that has MORE sites than ``allowed`` grants, naming every site of it --
    a new site fails at once, while the ones the allow-list still names wait for their lane."""
    t = tally(sites)
    out = []
    for key in sorted(t):
        if t[key] > allowed.get(key, 0):
            where = ", ".join(str(s.line) for s in sites if (s.file, s.cp) == key)
            out.append(f"{key[0]}: U+{key[1]:04X} {char_name(key[1])} x{t[key]} (allowed {allowed.get(key, 0)}) "
                       f"at line {where}")
    return out
