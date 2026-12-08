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

* :func:`emoji_sites` -- the STATIC census: every character of the emoji class (:func:`is_emoji_class`). No Qt: a
  pure read of the source.
* :func:`literal_sites` -- every non-ASCII character of those literals, for the NATIVE census
  (tests/test_gui_no_emoji.py renders each distinct one in two inks and fails on any whose pixels ignore the ink
  -- the whole class, whatever its code point).

And one for the state mark's call-site law: :func:`bare_state_writes` -- every ``setProperty("state", ...)`` that
can write "warn" / "error" past ``widgets.set_state`` (which is what puts the mark on a label).

A call-site lane holds its own files to zero with one line::

    from tests import _glyph_census as gc
    assert gc.emoji_sites(["workspace/tracedoc.py"]) == []

Paths are package-relative (``workspace/x.py``) or absolute; a :class:`Site`'s ``file`` is always the
package-relative posix form. The allow-lists key on (file, code point, the site's own SOURCE LINE) -- never a
count per file, which let a new site in through the room an old one left (a swap passed).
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
# Qt 6.11, Segoe UI / Cascadia Code). Code points, never the characters: this file holds no glyph.
MEASURED = {
    0x26A0: "WARNING SIGN",
    0x23F9: "BLACK SQUARE FOR STOP",
    0x2328: "KEYBOARD",
    0x2694: "CROSSED SWORDS",
    0x2699: "GEAR",
    0x1F4CD: "ROUND PUSHPIN",
}

# Unicode's Emoji_Presentation=Yes code points in the BMP (emoji-data.txt), inclusive ranges: emoji by DEFAULT.
EMOJI_PRESENTATION_BMP = (
    (0x231A, 0x231B), (0x23E9, 0x23EC), (0x23F0, 0x23F0), (0x23F3, 0x23F3), (0x25FD, 0x25FE),
    (0x2614, 0x2615), (0x2648, 0x2653), (0x267F, 0x267F), (0x2693, 0x2693), (0x26A1, 0x26A1),
    (0x26AA, 0x26AB), (0x26BD, 0x26BE), (0x26C4, 0x26C5), (0x26CE, 0x26CE), (0x26D4, 0x26D4),
    (0x26EA, 0x26EA), (0x26F2, 0x26F3), (0x26F5, 0x26F5), (0x26FA, 0x26FA), (0x26FD, 0x26FD),
    (0x2705, 0x2705), (0x270A, 0x270B), (0x2728, 0x2728), (0x274C, 0x274C), (0x274E, 0x274E),
    (0x2753, 0x2755), (0x2757, 0x2757), (0x2795, 0x2797), (0x27B0, 0x27B0), (0x27BF, 0x27BF),
    (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55),
)

# Unicode's Emoji=Yes code points in the BMP, past ASCII (Unicode 15.1, read from the platform ICU's
# u_hasBinaryProperty(UCHAR_EMOJI)): every character Unicode says MAY be drawn as an emoji, including the
# text-DEFAULT ones. The measured six are all text-default -- no presentation range catches them, which is why
# they shipped -- and a native sweep of this whole set in the app's body and mono faces found 104 that paint as
# colour on Windows, 39 of them outside the presentation ranges (the media controls beside U+23F9, the heavy
# arrows U+2B05-2B07, U+267B, U+2692-2697, U+26F0 ...). So the static class is THIS set, less the vetted
# typography below.
EMOJI_BMP = (
    (0x00A9, 0x00A9), (0x00AE, 0x00AE), (0x203C, 0x203C), (0x2049, 0x2049), (0x2122, 0x2122),
    (0x2139, 0x2139), (0x2194, 0x2199), (0x21A9, 0x21AA), (0x231A, 0x231B), (0x2328, 0x2328),
    (0x23CF, 0x23CF), (0x23E9, 0x23F3), (0x23F8, 0x23FA), (0x24C2, 0x24C2), (0x25AA, 0x25AB),
    (0x25B6, 0x25B6), (0x25C0, 0x25C0), (0x25FB, 0x25FE), (0x2600, 0x2604), (0x260E, 0x260E),
    (0x2611, 0x2611), (0x2614, 0x2615), (0x2618, 0x2618), (0x261D, 0x261D), (0x2620, 0x2620),
    (0x2622, 0x2623), (0x2626, 0x2626), (0x262A, 0x262A), (0x262E, 0x262F), (0x2638, 0x263A),
    (0x2640, 0x2640), (0x2642, 0x2642), (0x2648, 0x2653), (0x265F, 0x2660), (0x2663, 0x2663),
    (0x2665, 0x2666), (0x2668, 0x2668), (0x267B, 0x267B), (0x267E, 0x267F), (0x2692, 0x2697),
    (0x2699, 0x2699), (0x269B, 0x269C), (0x26A0, 0x26A1), (0x26A7, 0x26A7), (0x26AA, 0x26AB),
    (0x26B0, 0x26B1), (0x26BD, 0x26BE), (0x26C4, 0x26C5), (0x26C8, 0x26C8), (0x26CE, 0x26CF),
    (0x26D1, 0x26D1), (0x26D3, 0x26D4), (0x26E9, 0x26EA), (0x26F0, 0x26F5), (0x26F7, 0x26FA),
    (0x26FD, 0x26FD), (0x2702, 0x2702), (0x2705, 0x2705), (0x2708, 0x270D), (0x270F, 0x270F),
    (0x2712, 0x2712), (0x2714, 0x2714), (0x2716, 0x2716), (0x271D, 0x271D), (0x2721, 0x2721),
    (0x2728, 0x2728), (0x2733, 0x2734), (0x2744, 0x2744), (0x2747, 0x2747), (0x274C, 0x274C),
    (0x274E, 0x274E), (0x2753, 0x2755), (0x2757, 0x2757), (0x2763, 0x2764), (0x2795, 0x2797),
    (0x27A1, 0x27A1), (0x27B0, 0x27B0), (0x27BF, 0x27BF), (0x2934, 0x2935), (0x2B05, 0x2B07),
    (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55), (0x3030, 0x3030), (0x303D, 0x303D),
    (0x3297, 0x3297), (0x3299, 0x3299),
)

# THE VETTED TYPOGRAPHY: Emoji=Yes characters that are TEXT symbols (arrows, marks, the card suits, the legal
# signs) and were MEASURED to follow the ink in the app's body and mono faces (the native census re-measures every
# one of them: tests/test_gui_no_emoji.py). Everything else Emoji=Yes is refused -- the mono-measured pictographs
# too (a sun, a telephone, a pencil): a picture goes through icons.py, whatever the font does with it today. To
# use a new symbol: measure it (the native census does), and add it here only if it is typography.
TYPOGRAPHY = frozenset({
    0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139,          # (c) (R) !! !? TM (i)
    0x2194, 0x2195, 0x2196, 0x2197, 0x2198, 0x2199,          # the thin arrows
    0x21A9, 0x21AA, 0x2934, 0x2935, 0x27A1,                  # hook arrows, curved arrows, the black right arrow
    0x25AA, 0x25AB, 0x25B6, 0x25C0,                          # small squares, the play / reverse triangles
    0x2660, 0x2663, 0x2665, 0x2666,                          # the card suits
    0x2714, 0x2716, 0x3030,                                  # heavy check, heavy multiplication x, wavy dash
})

EMOJI_PLANE = (0x1F000, 0x1FAFF)         # the supplementary emoji blocks, mahjong tiles to symbols-extended-A
VS16 = 0xFE0F                            # VARIATION SELECTOR-16: forces emoji presentation on what precedes it


def _in(cp, ranges) -> bool:
    return any(lo <= cp <= hi for lo, hi in ranges)


def is_emoji_class(cp: int) -> bool:
    """True for a code point the static census refuses: measured; emoji by default (presentation, the emoji
    plane); VS16; or ANY Emoji=Yes BMP character that is not vetted typography."""
    if cp in MEASURED or cp == VS16 or EMOJI_PLANE[0] <= cp <= EMOJI_PLANE[1]:
        return True
    if _in(cp, EMOJI_PRESENTATION_BMP):
        return True
    return _in(cp, EMOJI_BMP) and cp not in TYPOGRAPHY


def char_name(cp: int) -> str:
    return MEASURED.get(cp) or unicodedata.name(chr(cp), "?")


def norm_line(text: str) -> str:
    """A source line as an allow-list keys it: whitespace collapsed, every non-ASCII character escaped (so the
    allow-list itself holds no glyph). Stable when the line moves; changed when the line is edited."""
    return " ".join(text.split()).encode("ascii", "backslashreplace").decode("ascii")


class Site(NamedTuple):
    file: str          # package-relative posix path
    line: int          # the source line the character is on (the literal's first line if spelled as an escape)
    cp: int            # the code point
    src: str = ""      # that source line, normalised (norm_line): the allow-list's key, with file and cp

    def key(self):
        return (self.file, self.cp, self.src)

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
        text_lines = src.splitlines()
        rel = _rel(path)
        for node in _output_literals(tree):
            hits = sorted({c for c in node.value if keep(ord(c))})
            for ch in hits:
                for line in _lines_of(lines_b, node, ch):
                    own = text_lines[line - 1] if 0 < line <= len(text_lines) else ""
                    sites.append(Site(rel, line, ord(ch), norm_line(own)))
    sites.sort()
    return sites


def emoji_sites(paths=None) -> list[Site]:
    """The STATIC census: every occurrence of an emoji-class character (:func:`is_emoji_class`) in the output
    literals of ``paths`` (default: the whole scope)."""
    return literal_sites(paths, keep=is_emoji_class)


def tally(sites) -> Counter:
    """``{(file, code point, source line): occurrences}`` -- the allow-list's key."""
    return Counter(s.key() for s in sites)


def _allowance(allowed) -> Counter:
    """An allow-list as a Counter of keys: a mapping key -> count, or an iterable of keys (a repeat allows two)."""
    if isinstance(allowed, Counter):
        return allowed
    if isinstance(allowed, dict):
        return Counter(allowed)
    return Counter(tuple(k) for k in allowed)


def over_allowance(sites, allowed) -> list[str]:
    """One line per site the allow-list does not name -- keyed on its file, character AND its own source line, so a
    new site fails at once even where an old one was removed (a count per file let a swap through), while every
    site the list still names waits for its lane."""
    left = _allowance(allowed).copy()
    out = []
    for s in sorted(sites, key=lambda s: (s.file, s.line, s.cp)):
        if left[s.key()] > 0:
            left[s.key()] -= 1
        else:
            out.append(f"{s}   (not in the allow-list: {s.src})")
    return out


def stale(sites, allowed) -> list[str]:
    """One line per allow-list entry with no site left to name: a lane fixed it, so the entry goes -- the allowance
    is a ceiling each lane LOWERS in the same commit, never a reserve a new site can spend."""
    t = tally(sites)
    out = []
    for key, n in sorted(_allowance(allowed).items()):
        if t.get(key, 0) < n:
            f, cp, src = key
            out.append(f"{f}: U+{cp:04X} allowed {n}, {t.get(key, 0)} left -- delete the entry {src!r}")
    return out


# ================================================================== THE STATE MARK's call-site law
class StateWrite(NamedTuple):
    file: str          # package-relative posix path
    line: int
    src: str           # the call, unparsed (formatting- and comment-free): the allow-list's key, with file

    def key(self):
        return (self.file, self.src)

    def __str__(self):
        return f"{self.file}:{self.line} {self.src}"


_UNMARKED_STATES = {"", "ok", "update", "running", "info"}


def _constants(node):
    """The constant values ``node`` can take, or None when one branch is not a constant."""
    if isinstance(node, ast.Constant):
        return {node.value}
    if isinstance(node, ast.IfExp):
        a, b = _constants(node.body), _constants(node.orelse)
        return None if a is None or b is None else a | b
    return None


def bare_state_writes(paths=None) -> list[StateWrite]:
    """Every ``<x>.setProperty("state", V)`` in ``paths`` (default: the census's scope) whose ``V`` can be a
    marked state -- "warn" / "error", or any expression that is not a constant from the unmarked states. Such a
    write goes PAST ``widgets.set_state``, so a label that does not already wear ``state_mark`` turns warn-coloured
    with no mark: a colour-only warning (WCAG 1.4.1), the defect set_state's install exists to end."""
    out = []
    for path in _resolve(paths):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        rel = _rel(path)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "setProperty" and len(node.args) >= 2):
                continue
            k = node.args[0]
            if not (isinstance(k, ast.Constant) and k.value == "state"):
                continue
            vals = _constants(node.args[1])
            if vals is not None and vals <= _UNMARKED_STATES:
                continue
            out.append(StateWrite(rel, node.lineno, ast.unparse(node)))
    out.sort()
    return out
