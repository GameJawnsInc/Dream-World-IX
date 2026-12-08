"""THE NO-EMOJI CENSUS -- no emoji glyph in the GUI's own text (the no-emoji pass, mechanism lane M5).

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): a character Windows draws from Segoe UI Emoji paints
as a COLOUR BITMAP that ignores the app's ink -- unreadable on dark grounds, off-language everywhere. A native census
of the app's literals found exactly six such characters (U+26A0 the warning sign at ~84 output sites, U+23F9,
U+2328, U+2694; U+2699 and U+1F4CD only in docstrings). The cure is a picture through ``workspace/icons.py``
(``inline_img`` / ``widgets.state_mark`` / ``icons.mark_text_item``) or a word -- never another glyph.

Two censuses, ONE allow-list:

* STATIC (no Qt -- it runs on a CI machine without PySide6): every non-docstring string literal under
  ``workspace/`` and ``editor/`` (and the three modules whose strings the GUI shows: ``tests/_glyph_census.py``'s
  ``SCOPE_FILES``) is scanned; a character in the measured set or a Unicode default-emoji-presentation range fails
  it, naming file:line.
* NATIVE: every distinct non-ASCII character of those literals is drawn in TWO inks in the faces the app sheet
  gives a label (the body face and the mono register); one whose pixels do not follow the ink is a colour bitmap
  and fails -- the whole class, not a list. A child process on the native platform (offscreen has no colour font),
  skipped cleanly where none comes up; calibrated first on a known colour emoji and known plain glyphs, so a
  machine with no colour emoji face SKIPS rather than passing blind.

THE ALLOW-LIST (:data:`ALLOWED`) names every site still there when the mechanisms landed, keyed per file and
character with a count: a NEW site fails at once, while the counted ones wait for their call-site lane. A lane
holds its own files to zero with ``tests._glyph_census.emoji_sites([...]) == []``; the integrator empties the list.
An allowance larger than what is left is reported as a warning (a lane fixed sites: lower its count).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

from tests import _glyph_census as gc

# (package-relative file, code point) -> sites allowed to remain until their call-site lane fixes them.
# Code points, never the characters: this file holds no glyph. Measured by gc.emoji_sites() at the mechanisms' head.
ALLOWED = {
    ("cli.py", 0x26A0): 4,                          # three job prints (reach the Output console) + one --help line
    ("editor/breadcrumb.py", 0x2694): 1,            # GLYPH[BATTLE]
    ("editor/feedback.py", 0x26A0): 1,              # _GLYPH[WARN]
    ("models/deployed.py", 0x26A0): 1,              # describe(): a mint with no 3DModel line
    ("world/pointinfo.py", 0x26A0): 5,              # point_info lines
    ("workspace/backdrop.py", 0x26A0): 4,           # the region-label site is the M3 demonstration (mark="warn")
    ("workspace/cutscenedoc.py", 0x26A0): 1,
    ("workspace/cutscenescan.py", 0x26A0): 1,
    ("workspace/floorplandoc.py", 0x26A0): 2,
    ("workspace/forms_qt.py", 0x26A0): 2,
    ("workspace/mapview.py", 0x26A0): 2,
    ("workspace/palette.py", 0x2328): 1,            # the Ctrl-K palette's shortcut column
    ("workspace/placedoc.py", 0x26A0): 2,
    ("workspace/shell.py", 0x23F9): 1,              # the Jobs menu row's stopped mark
    ("workspace/shell.py", 0x26A0): 15,
    ("workspace/tracedoc.py", 0x26A0): 37,
    ("workspace/worlddoc.py", 0x26A0): 4,
    ("workspace/worldforest.py", 0x26A0): 1,
}

_KIT = Path(__file__).resolve().parents[1]           # ff9mapkit/ (the distribution dir)


def _stale(sites):
    t = gc.tally(sites)
    return [f"{f}: U+{cp:04X} allowed {n}, {t.get((f, cp), 0)} left" for (f, cp), n in sorted(ALLOWED.items())
            if t.get((f, cp), 0) < n]


# ============================================================================ the scanner (its own teeth)
_PROBE_SRC = '''"""Module docstring: \u26a0 is not output here."""
X = 1
"""An attribute docstring: \u26a0 still not output."""


def f(warn):
    """A function docstring: \u26a0."""
    # a comment: \u26a0
    a = "\u26a0 a literal"
    b = f"\u26a0 {warn} and \u2328"
    c = "\\u26a0 spelled as an escape"
    d = "arrows → ▶ · ✓ ⚑ are typography"
    e = "\U0001f600 and \u2705 and x\ufe0f"
    return (a, b, c, d, e,
            "on a continuation line \u2694")
'''


def test_the_scanner_reads_output_literals_and_skips_docstrings_and_comments(tmp_path):
    """The census's own teeth: a literal holding a measured character is found at its line -- plain, in an f-string
    part, and spelled as an escape -- while a module, attribute or function docstring and a comment are not output.
    A default-emoji-presentation character and VS16 are refused; typographic glyphs (arrows, the play triangle, the
    middle dot, the tick, the flag) are not."""
    p = tmp_path / "probe.py"
    p.write_text(_PROBE_SRC, encoding="utf-8")
    got = [(s.line, s.cp) for s in gc.emoji_sites([p])]
    assert sorted(got) == sorted([
        (9, 0x26A0),                                  # a = ...
        (10, 0x26A0), (10, 0x2328),                   # the f-string's parts
        (11, 0x26A0),                                 # the escape (the literal's own line)
        (13, 0x1F600), (13, 0x2705), (13, 0xFE0F),    # emoji presentation + VS16
        (15, 0x2694),                                 # a continuation line: the character's OWN line
    ]), got
    every = {s.cp for s in gc.literal_sites([p])}
    assert {0x2192, 0x25B6, 0x00B7, 0x2713, 0x2691} <= every      # the native census reads them...
    assert not any(gc.is_emoji_class(cp) for cp in (0x2192, 0x25B6, 0x00B7, 0x2713, 0x2691))   # ...the static one passes them
    assert str(gc.emoji_sites([p])[0]).endswith(":9 U+26A0 WARNING SIGN")        # file:line, named


def test_the_emoji_class_is_the_measured_set_plus_unicodes_emoji_presentation():
    for cp in gc.MEASURED:
        assert gc.is_emoji_class(cp), f"U+{cp:04X}"
    for cp in (0x231A, 0x23F3, 0x2614, 0x26A1, 0x2705, 0x274C, 0x2B50, 0x1F004, 0x1F389, 0x1F600, 0x1FAFF, 0xFE0F):
        assert gc.is_emoji_class(cp), f"U+{cp:04X}"
    for cp in (0x2192, 0x2190, 0x25B6, 0x25B8, 0x00B7, 0x2022, 0x2713, 0x2715, 0x2717, 0x2691, 0x270E, 0xFF0B,
               0x2212, 0x2026, 0x00D7, 0xFE0E):
        assert not gc.is_emoji_class(cp), f"U+{cp:04X} is typography that follows the ink"


def test_a_new_site_fails_the_allowance_naming_its_lines():
    """``over_allowance`` -- the comparison both censuses make -- fails a key over its count and names every line."""
    S = gc.Site
    sites = [S("workspace/x.py", 3, 0x26A0), S("workspace/x.py", 9, 0x26A0), S("workspace/y.py", 1, 0x2328)]
    bad = gc.over_allowance(sites, {("workspace/x.py", 0x26A0): 1, ("workspace/y.py", 0x2328): 1})
    assert bad == ["workspace/x.py: U+26A0 WARNING SIGN x2 (allowed 1) at line 3, 9"]
    assert gc.over_allowance(sites, {("workspace/x.py", 0x26A0): 2, ("workspace/y.py", 0x2328): 1}) == []


def test_the_allow_list_is_well_formed():
    """Every key is a real in-scope file and an emoji-class character, with a positive count -- a typo'd key would
    allow nothing and say nothing."""
    scope = {gc._rel(p) for p in gc.scope_paths()}
    for (f, cp), n in ALLOWED.items():
        assert f in scope, f"{f} is not in the census's scope"
        assert gc.is_emoji_class(cp), f"{f}: U+{cp:04X} is not in the emoji class"
        assert isinstance(n, int) and n > 0, f"{f}: U+{cp:04X} has count {n!r}"


# ============================================================================ the STATIC census
def test_no_new_emoji_glyph_in_the_guis_own_text():
    """THE STATIC CENSUS: every output literal of the GUI's scope, no Qt. A site past its allowance fails, named."""
    sites = gc.emoji_sites()
    bad = gc.over_allowance(sites, ALLOWED)
    assert not bad, ("an emoji-class character in the GUI's own text paints as a colour bitmap that ignores the "
                     "ink (memory feedback-no-emoji-glyphs-svg-icons). Use icons.inline_img (rich text), "
                     "widgets.state_mark (a plain-text status line), icons.mark_text_item (canvas text), or a word:\n"
                     + "\n".join(bad))
    stale = _stale(sites)
    if stale:
        warnings.warn("the no-emoji allow-list grants more than is left -- lower these counts: " + "; ".join(stale),
                      stacklevel=1)


# ============================================================================ the NATIVE census
_CHILD = r'''
import json, os, sys, tempfile
from pathlib import Path
os.environ.pop("QT_QPA_PLATFORM", None)
TMP = Path(sys.argv[1])
for var in ("TEMP", "TMP"):
    os.environ[var] = str(TMP)
tempfile.tempdir = None
os.environ["LOCALAPPDATA"] = str(TMP / "localappdata")
sys.path.insert(0, os.getcwd())
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit.editor import theme
from ff9mapkit.workspace import style

cps = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))

# The faces the app sheet gives a label: the body face and the mono register (read off polished labels, so a
# sheet that changes its faces moves the census with it).
host = QWidget()
host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
host.setStyleSheet(style.qss(theme.derive(dict(theme.THEMES["dark"]))))
lay = QVBoxLayout(host)
body, mono = QLabel("x", host), QLabel("x", host)
mono.setProperty("mono", True)
for w in (body, mono):
    lay.addWidget(w)
host.show()
app.processEvents()
FACES = {"body": body.font().families(), "mono": mono.font().families()}
INKS = ((220, 30, 30), (30, 70, 220))
PX = 32


def ignored(ch, families, ink):
    """(ink pixels, pixels whose colour is not the ink) of ``ch`` drawn alone in ``ink``."""
    f = QFont()
    f.setFamilies(families)
    f.setPixelSize(PX)
    f.setStyleStrategy(QFont.StyleStrategy.NoSubpixelAntialias)
    img = QImage(PX * 3, PX * 2, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setFont(f)
    p.setPen(QColor(*ink))
    p.drawText(QRectF(0, 0, img.width(), img.height()), Qt.AlignmentFlag.AlignCenter, ch)
    p.end()
    n = off = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() < 96:
                continue
            n += 1
            if abs(c.red() - ink[0]) + abs(c.green() - ink[1]) + abs(c.blue() - ink[2]) > 96:
                off += 1
    return n, off


def colour(ch):
    """The faces in which ``ch``'s pixels ignore the ink (in either ink): a colour bitmap."""
    bad = []
    for face, fams in FACES.items():
        for ink in INKS:
            n, off = ignored(ch, fams, ink)
            if off > max(3, 0.05 * n):
                bad.append(face)
                break
    return bad


# CALIBRATE THE INSTRUMENT: a known colour emoji must read as colour, known typography as ink -- else this machine
# cannot see the class and the census must not pass blind.
calib = {"emoji": colour("\U0001F600"), "plain": [colour(c) for c in ("A", "→", "✓", "▶")]}
flagged = {}
for cp in cps:
    got = colour(chr(cp))
    if got:
        flagged[cp] = got
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "faces": FACES,
                  "calib": calib, "flagged": flagged}))
'''


def _native(code, *args, timeout=600):
    """Run ``code`` in a child on the NATIVE platform, cwd the kit, TEMP inside the test's tmp folder. Skips where no
    native Qt platform comes up (or no native font database)."""
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    import ff9mapkit
    pkg_root = Path(ff9mapkit.__file__).resolve().parent.parent
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "-c", code, *map(str, args)], capture_output=True, timeout=timeout,
                       env=env, cwd=str(pkg_root))
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    err = r.stderr.decode("utf-8", "replace")[-1500:]
    if "QT-PLATFORM-UP" not in lines:
        pytest.skip(f"no native Qt platform here: {err}")
    assert r.returncode == 0, f"the measuring child crashed AFTER Qt came up:\n{err}"
    out = json.loads(lines[-1])
    if out["platform"] in ("offscreen", "minimal"):
        pytest.skip(f"no native font database ({out['platform']})")
    assert Path(out["file"]).resolve().is_relative_to(pkg_root)
    return out


def test_no_gui_character_paints_as_a_colour_bitmap_natively(tmp_path):
    """THE NATIVE CENSUS: every distinct non-ASCII character of the GUI's output literals, drawn alone in two inks in
    the app's body face and its mono register. Any whose pixels ignore the ink is a colour bitmap -- whatever its code
    point -- and its sites are held to the same allow-list as the static census."""
    sites = gc.literal_sites()
    cps = sorted({s.cp for s in sites})
    src = tmp_path / "cps.json"
    src.write_text(json.dumps(cps), encoding="utf-8")
    out = _native(_CHILD, tmp_path, src)
    if not out["calib"]["emoji"]:
        pytest.skip(f"no colour emoji face on this machine: the census cannot see the class ({out['faces']})")
    assert not any(out["calib"]["plain"]), f"the instrument reads plain typography as colour: {out['calib']}"
    flagged = {int(k): v for k, v in out["flagged"].items()}
    bad = gc.over_allowance([s for s in sites if s.cp in flagged], ALLOWED)
    assert not bad, ("these characters paint as a COLOUR BITMAP natively (their pixels ignore the ink) -- use an "
                     "icons.py picture or a word:\n" + "\n".join(bad))
    # The measured set is what this machine sees: every flagged character is one the allow-list already knows to be
    # in the class (a character the static census cannot see is a new member -- add it to gc.MEASURED).
    unknown = sorted(cp for cp in flagged if not gc.is_emoji_class(cp))
    assert not unknown, ("a character outside the static census's class paints as colour natively -- add it to "
                         "tests/_glyph_census.py MEASURED: " + ", ".join(f"U+{cp:04X} {gc.char_name(cp)}"
                                                                         for cp in unknown))
