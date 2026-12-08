"""THE NO-EMOJI CENSUS -- no emoji glyph in the GUI's own text (the no-emoji pass, mechanism lane M5).

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): a character Windows draws from Segoe UI Emoji paints
as a COLOUR BITMAP that ignores the app's ink -- unreadable on dark grounds, off-language everywhere. A native census
of the app's literals found exactly six such characters (U+26A0 the warning sign at ~84 output sites, U+23F9,
U+2328, U+2694; U+2699 and U+1F4CD only in docstrings). The cure is a picture through ``workspace/icons.py``
(``inline_img`` / ``widgets.state_mark`` / ``icons.mark_text_item``) or a word -- never another glyph.

Two censuses, ONE allow-list:

* STATIC (no Qt -- it runs on a CI machine without PySide6): every non-docstring string literal under
  ``workspace/`` and ``editor/`` (and the three modules whose strings the GUI shows: ``tests/_glyph_census.py``'s
  ``SCOPE_FILES``) is scanned; a character of the emoji class fails it, naming file:line. The class is every
  Unicode Emoji=Yes character (text-default ones included -- the measured six are all text-default) less a vetted,
  natively measured typography list, plus the emoji plane and VS16.
* NATIVE: every distinct non-ASCII character of those literals is drawn in TWO inks in the faces the app sheet
  gives a label (the body face and the mono register); one whose pixels do not follow the ink is a colour bitmap
  and fails -- the whole class, not a list. A child process on the native platform (offscreen has no colour font),
  skipped cleanly where none comes up; calibrated first on a known colour emoji and known plain glyphs, so a
  machine with no colour emoji face SKIPS rather than passing blind. It also re-measures the vetted typography.

THE ALLOW-LIST (:data:`ALLOWED`) names every site still there when the mechanisms landed -- each by its file, its
character AND its own source line, so a NEW site fails at once even in a file whose lane has removed others (a
count per file let a swap through). An entry whose site is gone FAILS too: the allowance is a ceiling each call-site
lane lowers in the same commit (delete your file's block), never a reserve. The integrator empties it.

The state mark's own call-site law rides here too (:data:`BARE_ALLOWED`): a ``setProperty("state", "warn")`` that
goes past ``widgets.set_state`` leaves a label warn-coloured with NO mark unless it already wears ``state_mark``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests import _glyph_census as gc

# (package-relative file, code point, the site's own source line -- gc.norm_line) -> one site allowed to remain until
# its call-site lane fixes it. A line holding two sites is listed twice. Escapes, never the characters: this file holds
# no glyph. Measured by gc.emoji_sites() at the mechanisms' head. Each lane DELETES its own file's block.
ALLOWED = (
    # ---- cli.py (4)
    ('cli.py', 0x26A0, 'print(f" \\u26a0 {info[\'degenerate_tris\']} DEGENERATE (zero-area) triangle(s) in the build -- harmless to "'),
    ('cli.py', 0x26A0, 'print(f" \\u26a0 this REPLACED the block\'s stock {args.part} mesh ({info[\'replaced_stock_tris\']} tris -- e.g. "'),
    ('cli.py', 0x26A0, 'print(f" \\u26a0 THIRD-PARTY BASE: the painted atlas derives from a loose override "'),
    ('cli.py', 0x26A0, 'help="stamp this RAW IDALL on the building mesh instead of encoding --topograph. \\u26a0 NEEDED to "'),
    # ---- editor/breadcrumb.py (1)
    ('editor/breadcrumb.py', 0x2694, 'GLYPH = {HUB: "\\u2302", JOURNEY: "\\u25c6", CAMPAIGN: "\\u25a3", FIELD: "\\u25cf", OBJECT: "\\u25b8", BATTLE: "\\u2694", SAVE: "\\u25c8"}'),
    # ---- editor/feedback.py (1)
    ('editor/feedback.py', 0x26A0, '_GLYPH = {OK: "\\u2713", WARN: "\\u26a0", ERROR: "\\u2715", RUNNING: "\\u2026"} # \\u2713 \\u26a0 \\u2715 \\u2026'),
    # ---- models/deployed.py (1)
    ('models/deployed.py', 0x26A0, 'body += " \\u26a0 no 3DModel line \\u2014 the id won\'t register"'),
    # ---- workspace/backdrop.py (4)
    ('workspace/backdrop.py', 0x26A0, 'tip += f"\\n\\u26a0 {warn}"'),
    ('workspace/backdrop.py', 0x26A0, 'tip = str(r.get("label") or "surface") + (f"\\n\\u26a0 {r[\'warn\']}" if r.get("warn") else "")'),
    ('workspace/backdrop.py', 0x26A0, 'tip = str(r.get("label") or "surface") + (f"\\n\\u26a0 {warn}" if warn else "")'),
    ('workspace/backdrop.py', 0x26A0, 'self._label(lab, ("\\u26a0 " if warn else "") + str(r.get("label") or ""),'),
    # ---- workspace/cutscenedoc.py (1)
    ('workspace/cutscenedoc.py', 0x26A0, 'self._stage_item(f"\\u26a0 {self._scene_words(w)}", v)'),
    # ---- workspace/cutscenescan.py (1)
    ('workspace/cutscenescan.py', 0x26A0, 'bits.append(f"\\u26a0 {n} staging problem{\'\' if n == 1 else \'s\'}")'),
    # ---- workspace/floorplandoc.py (2)
    ('workspace/floorplandoc.py', 0x26A0, '+ (f" \\xb7 \\u26a0 {why}" if why else ""))'),
    ('workspace/floorplandoc.py', 0x26A0, 'head += " \\xb7 \\u26a0 not composed yet \\u2014 Recompose to update the project"'),
    # ---- workspace/forms_qt.py (2)
    ('workspace/forms_qt.py', 0x26A0, 'note.setText(f"\\u26a0 {len(over)} line(s) may overflow the window \\u2014 verify in-game.")'),
    ('workspace/forms_qt.py', 0x26A0, 'n.setText(f"\\u26a0 {e}")'),
    # ---- workspace/mapview.py (2)
    ('workspace/mapview.py', 0x26A0, 'bits.append("\\u26a0 Not reachable from the entry field.")'),
    ('workspace/mapview.py', 0x26A0, 'bits.append("\\u26a0 Needs a Blender export.")'),
    # ---- workspace/palette.py (1)
    ('workspace/palette.py', 0x2328, 'row += f" \\u2328 {sc}"'),
    # ---- workspace/placedoc.py (2)
    ('workspace/placedoc.py', 0x26A0, 'self._refresh(f"{note} \\xb7 \\u26a0 {warn}" if warn else'),
    ('workspace/placedoc.py', 0x26A0, 'note += f" \\xb7 \\u26a0 {warned} with warnings (hover a marked zone)"'),
    # ---- workspace/shell.py (16)
    ('workspace/shell.py', 0x26A0, 'return "\\u26a0"'),
    ('workspace/shell.py', 0x26A0, '" \\u26a0 More than one change is under this test \\u2014 if it breaks, you will not know which edit "'),
    ('workspace/shell.py', 0x23F9, 'glyph = "\\u23f9"'),
    ('workspace/shell.py', 0x26A0, 'note = QLabel("\\u26a0 This is a BARE single-field journey: the base PARTY won\'t apply (it\'s injected into "'),
    ('workspace/shell.py', 0x26A0, 'return (f"\\u26a0 malformed entry (not a table) \\u2014 this {noun} row is written as a "'),
    ('workspace/shell.py', 0x26A0, 'f"\\u26a0 {reason}. Save a copy in a folder of your own to author edits."))'),
    ('workspace/shell.py', 0x26A0, 'hint.setText(f"\\u26a0 {e}")'),
    ('workspace/shell.py', 0x26A0, 'hint.setText(f"\\u26a0 {e}")'),
    ('workspace/shell.py', 0x26A0, 'f"\\u26a0 {reason}. Save a copy in a folder of your own to author edits."))'),
    ('workspace/shell.py', 0x26A0, 'hint.setText("\\u26a0 enter a whole number 1\\u201365535")'),
    ('workspace/shell.py', 0x26A0, 'hint.setText(f"\\u26a0 {e}")'),
    ('workspace/shell.py', 0x26A0, 'msg_hint.setText("\\u26a0 this routine has no instructions to anchor after \\u2014 use \'At start\'.")'),
    ('workspace/shell.py', 0x26A0, 'gi_hint.setText(f"\\u26a0 {ex}")'),
    ('workspace/shell.py', 0x26A0, 'gi_hint.setText(f"\\u26a0 {ex}")'),
    ('workspace/shell.py', 0x26A0, 'return f\'<span style="color:{self._derived(ink)};">\\u26a0 {s}</span>\''),
    ('workspace/shell.py', 0x26A0, 'glyph = {fb.OK: "\\u2713", fb.WARN: "\\u26a0", fb.ERROR: "\\u2715", fb.RUNNING: "\\u2026"}.get(verdict.level, "")'),
    # ---- workspace/tracedoc.py (37)
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {bad} above the horizon" if bad else "",'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {crossed}" if crossed else ""], warn=bool(bad or crossed))'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {fg_invalid} with an invalid contact" if fg_invalid else "",'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {plural(fg_unattached, \'PNG\')} missing" if fg_unattached else ""],'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {plural(rg_untargeted, \'door\')} without a target" if rg_untargeted else "",'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {warned} with law warnings" if warned else "",'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {rg_bad} hidden above the horizon" if rg_bad else "",'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 {ctx_hidden} of those cannot be drawn at this pitch" if ctx_hidden else ""],'),
    ('workspace/tracedoc.py', 0x26A0, '"\\u26a0 The last Generate could not save its session record."'),
    ('workspace/tracedoc.py', 0x26A0, '"\\u26a0 Changed since the last Generate."], warn=not self._stamped)'),
    ('workspace/tracedoc.py', 0x26A0, 'return (f"\\u26a0 pitch {float(wanted):g} is outside this slider (now {got:g}) \\u2014 a "'),
    ('workspace/tracedoc.py', 0x26A0, 'return f"\\u26a0 {crossed} \\u2014 Generate is held until it is fixed \\xb7 " if crossed else ""'),
    ('workspace/tracedoc.py', 0x26A0, 'warns = [f"\\u26a0 {crossed}"] if crossed else []'),
    ('workspace/tracedoc.py', 0x26A0, 'warns.append(f"\\u26a0 {bad} above the horizon (red)")'),
    ('workspace/tracedoc.py', 0x26A0, 'warns.append(f"\\u26a0 {fg_invalid} cut-out contact{\'\' if fg_invalid == 1 else \'s\'} "'),
    ('workspace/tracedoc.py', 0x26A0, 'warns.append(f"\\u26a0 {fg_unattached} PNG{\'\' if fg_unattached == 1 else \'s\'} "'),
    ('workspace/tracedoc.py', 0x26A0, 'warns.append(f"\\u26a0 {rg_untargeted} door{\'\' if rg_untargeted == 1 else \'s\'} "'),
    ('workspace/tracedoc.py', 0x26A0, 'warns.append(f"\\u26a0 {warned} with law warnings")'),
    ('workspace/tracedoc.py', 0x26A0, 'warns.append(f"\\u26a0 {rg_bad} zone{\'\' if rg_bad == 1 else \'s\'} above the "'),
    ('workspace/tracedoc.py', 0x26A0, 'stamp = (f"\\u26a0 {self._record_error}" if self._record_error else'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 Changed since the last Generate \\u2014 Regenerate {self._project[\'name\']} "'),
    ('workspace/tracedoc.py', 0x26A0, 'parts.append("\\u26a0 invalid contact")'),
    ('workspace/tracedoc.py', 0x26A0, 'parts.append(Path(f["image"]).name if f.get("image") else "\\u26a0 needs its PNG")'),
    ('workspace/tracedoc.py', 0x26A0, 'self._refresh(f"\\u26a0 No floor found \\u2014 {self._authors_words(e)}", "warn")'),
    ('workspace/tracedoc.py', 0x26A0, 'self._refresh(f"\\u26a0 No floor found \\u2014 could not read {self._image.name}: {e}", "warn")'),
    ('workspace/tracedoc.py', 0x26A0, 'said = f"\\u26a0 could not read the project\'s own doors and zones ({e}) \\xb7 "'),
    ('workspace/tracedoc.py', 0x26A0, 'return self._context_error + (f"\\u26a0 {hidden} of the project\'s own doors and zones cannot "'),
    ('workspace/tracedoc.py', 0x26A0, 'return (f"\\u26a0 fg{i}\'s PNG has no transparent pixels \\u2014 in the game it hides the actor "'),
    ('workspace/tracedoc.py', 0x26A0, 'self._refresh(f"\\u26a0 The floor cannot be built: {crossed}.", "error")'),
    ('workspace/tracedoc.py', 0x26A0, 'return f"\\u26a0 {\', \'.join(said)} \\xb7 " if said else ""'),
    ('workspace/tracedoc.py', 0x26A0, 'lead = (f"\\u26a0 the source photo {photo.name} is missing \\u2014 reopened from the project\'s "'),
    ('workspace/tracedoc.py', 0x26A0, 'lead = (f"\\u26a0 {photo.name} has a camera orientation tag that the kit now applies, and "'),
    ('workspace/tracedoc.py', 0x26A0, 'lead = (f"\\u26a0 {Path(path).name} is older than the field \\u2014 the last Generate could not "'),
    ('workspace/tracedoc.py', 0x26A0, 'drift += (f"\\u26a0 no field.toml is beside {Path(path).name}, so no field was built from it "'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 the field on disk was not built from {Path(path).name} \\u2014 the "'),
    ('workspace/tracedoc.py', 0x26A0, 'f"\\u26a0 the field on disk was built from a later session than "'),
    ('workspace/tracedoc.py', 0x26A0, 'return (f"\\u26a0 could not read {said} \\u2014 select it and attach its PNG again (Attach PNG\\u2026) "'),
    # ---- workspace/worlddoc.py (4)
    ('workspace/worlddoc.py', 0x26A0, 'bits.append(f"\\u26a0 Disc4 mirror {c.mirror} \\u2014 rerun world-mirror")'),
    ('workspace/worlddoc.py', 0x26A0, 'cap += (f". \\u26a0 {here} is not in FolderNames, so the game does not load it and neither does this "'),
    ('workspace/worlddoc.py', 0x26A0, 'return "Blank world \\u26a0 not registered yet (world-blank registers it)"'),
    ('workspace/worlddoc.py', 0x26A0, 'bits += f" \\u26a0 {st[\'folder\']} is not in FolderNames"'),
    # ---- workspace/worldforest.py (1)
    ('workspace/worldforest.py', 0x26A0, '"load it." + (f" \\u26a0 {src} changed since the draft was made ({len(stale)} files)."'),
    # ---- world/pointinfo.py (5)
    ('world/pointinfo.py', 0x26A0, 'lines.append("\\u26a0 Walkable sheets stacked here and the engine grounds you on the LOWER one "'),
    ('world/pointinfo.py', 0x26A0, 'lines.append("\\u26a0 Walkable sheets stacked here (the census\'s stacked-sheet defect): " +'),
    ('world/pointinfo.py', 0x26A0, 'lines.append(f"\\u26a0 {\', \'.join(o[\'missing\'])} {\'is\' if len(o[\'missing\']) == 1 else \'are\'} not in Memoria.ini\'s "'),
    ('world/pointinfo.py', 0x26A0, 'lines.append(f"\\u26a0 The game refuses {folder}\'s {part} ({why}) and draws stock here")'),
    ('world/pointinfo.py', 0x26A0, 'lines.append("\\u26a0 In game " + ", ".join(f"{part} comes from {who}" for part, who in o["hidden"]) +'),
)

# The bare state writes (gc.bare_state_writes) a call-site lane still owes: route each through widgets.set_state (or
# build the label with widgets.notice(kind=)), so its warning wears the mark. (file, the call unparsed) -- delete the
# entry with the fix.
BARE_ALLOWED = (
    ("workspace/forms_qt.py", "note.setProperty('state', 'warn')"),       # the dialogue preview's _LineNote
    ("workspace/shell.py", "note.setProperty('state', 'warn')"),           # the bare single-field journey note
    ("workspace/shell.py", "lbl.setProperty('state', 'warn')"),            # _warn_label
)
# ...and the ones that are RIGHT as they are, for good: the label already wears state_mark (its filter hears the bare
# write), or it is the mechanism itself, or it is not a label.
BARE_EXEMPT = (
    ("workspace/widgets.py", "lab.setProperty('state', kind)"),           # notice() -- installs state_mark next
    ("workspace/widgets.py", "label.setProperty('state', state)"),        # set_state itself (installs first)
    ("workspace/widgets.py", "btn.setProperty('state', state or '' if note[0] else '')"),   # a button, no label
    ("workspace/forms_qt.py", "n.setProperty('state', 'error')"),         # n is a widgets.notice: wears the mark
    ("workspace/shell.py", "self.banner.setProperty('state', {fb.OK: 'ok', fb.WARN: 'warn', fb.ERROR: 'error', "
                           "fb.RUNNING: 'running'}.get(verdict.level, 'running'))"),   # a ClampLabel: marked at birth
)

_KIT = Path(__file__).resolve().parents[1]           # ff9mapkit/ (the distribution dir)

# The 39 Emoji=Yes characters a native sweep (the census child's own two-ink measure, body + mono faces) found
# painting as COLOUR while the first static class (measured six + Emoji_Presentation + the plane) let them through --
# the media controls beside U+23F9, the heavy arrows, the tools beside U+2694. Each must be in the class now.
_COLOUR_HOLES = (
    0x23CF, 0x23ED, 0x23EE, 0x23EF, 0x23F1, 0x23F2, 0x23F8, 0x23FA, 0x25FB, 0x25FC, 0x2618, 0x261D, 0x267B, 0x267E,
    0x2692, 0x2695, 0x2696, 0x2697, 0x269B, 0x269C, 0x26A7, 0x26B0, 0x26B1, 0x26C8, 0x26CF, 0x26D1, 0x26D3, 0x26E9,
    0x26F0, 0x26F1, 0x26F4, 0x26F7, 0x26F8, 0x26F9, 0x270C, 0x270D, 0x2B05, 0x2B06, 0x2B07,
)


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
    d = "arrows \u2192 \u25b6 · \u2713 \u2691 are typography"
    e = "\U0001f600 and \u2705 and x\ufe0f"
    return (a, b, c, d, e,
            "on a continuation line \u2694", "\u23f8 \u2b05 \u267b")
'''


def test_the_scanner_reads_output_literals_and_skips_docstrings_and_comments(tmp_path):
    """The census's own teeth: a literal holding a measured character is found at its line -- plain, in an f-string
    part, and spelled as an escape -- while a module, attribute or function docstring and a comment are not output.
    A default-emoji-presentation character, VS16 and a text-default Emoji=Yes pictograph are refused; typographic
    glyphs (arrows, the play triangle, the middle dot, the tick, the flag) are not."""
    p = tmp_path / "probe.py"
    p.write_text(_PROBE_SRC, encoding="utf-8")
    got = [(s.line, s.cp) for s in gc.emoji_sites([p])]
    assert sorted(got) == sorted([
        (9, 0x26A0),                                  # a = ...
        (10, 0x26A0), (10, 0x2328),                   # the f-string's parts
        (11, 0x26A0),                                 # the escape (the literal's own line)
        (13, 0x1F600), (13, 0x2705), (13, 0xFE0F),    # emoji presentation + VS16
        (15, 0x2694), (15, 0x23F8), (15, 0x2B05), (15, 0x267B),   # a continuation line; text-default Emoji=Yes
    ]), got
    every = {s.cp for s in gc.literal_sites([p])}
    assert {0x2192, 0x25B6, 0x00B7, 0x2713, 0x2691} <= every      # the native census reads them...
    assert not any(gc.is_emoji_class(cp) for cp in (0x2192, 0x25B6, 0x00B7, 0x2713, 0x2691))   # ...the static one passes them
    first = gc.emoji_sites([p])[0]
    assert str(first).endswith(":9 U+26A0 WARNING SIGN")                    # file:line, named
    assert first.src == gc.norm_line('    a = "\u26a0 a literal"') == 'a = "\\u26a0 a literal"'   # keyed by its line


def test_the_emoji_class_is_unicodes_emoji_less_the_vetted_typography():
    """The static class: the measured six, Emoji_Presentation, the plane, VS16 -- and every Emoji=Yes character that
    is not vetted typography, which is what closes the 39 text-default holes measured painting as colour."""
    for cp in gc.MEASURED:
        assert gc.is_emoji_class(cp), f"U+{cp:04X}"
    for cp in (0x231A, 0x23F3, 0x2614, 0x26A1, 0x2705, 0x274C, 0x2B50, 0x1F004, 0x1F389, 0x1F600, 0x1FAFF, 0xFE0F):
        assert gc.is_emoji_class(cp), f"U+{cp:04X}"
    holes = [f"U+{cp:04X} {gc.char_name(cp)}" for cp in _COLOUR_HOLES if not gc.is_emoji_class(cp)]
    assert not holes, "measured painting as colour, yet outside the static class: " + ", ".join(holes)
    every = [cp for lo, hi in gc.EMOJI_BMP for cp in range(lo, hi + 1)]
    assert all(gc.is_emoji_class(cp) for cp in every if cp not in gc.TYPOGRAPHY)
    assert gc.TYPOGRAPHY <= set(every), "a vetted typography entry that is not Emoji=Yes is not an exemption"
    for cp in (0x2192, 0x2190, 0x25B6, 0x25B8, 0x00B7, 0x2022, 0x2713, 0x2715, 0x2717, 0x2691, 0x270E, 0xFF0B,
               0x2212, 0x2026, 0x00D7, 0xFE0E, 0x00A9, 0x2194, 0x25AA, 0x25C0):
        assert not gc.is_emoji_class(cp), f"U+{cp:04X} is typography that follows the ink"


def test_a_new_site_fails_the_allowance_naming_its_line_and_a_swap_cannot_hide():
    """``over_allowance`` -- the comparison both censuses make -- keys on file, character AND the site's own line: a
    site the list does not name fails, named, even where an allowed one in the same file was removed (the swap a
    count per file let through); ``stale`` names an entry whose site is gone."""
    S = gc.Site
    a, b, c = (S("workspace/x.py", 3, 0x26A0, "x = 'A'"), S("workspace/x.py", 9, 0x26A0, "y = 'B'"),
               S("workspace/y.py", 1, 0x2328, "z = 'C'"))
    allowed = [a.key(), b.key(), c.key()]
    assert gc.over_allowance([a, b, c], allowed) == [] and gc.stale([a, b, c], allowed) == []
    new = S("workspace/x.py", 40, 0x26A0, "brand_new = 'D'")
    bad = gc.over_allowance([a, new, c], allowed)                # b fixed, a new site added: same count per file
    assert len(bad) == 1 and bad[0].startswith("workspace/x.py:40 U+26A0 WARNING SIGN"), bad
    assert gc.stale([a, new, c], allowed) == [
        "workspace/x.py: U+26A0 allowed 1, 0 left -- delete the entry \"y = 'B'\""]
    twice = [a.key(), a.key()]                                   # a line holding two sites is listed twice
    assert gc.over_allowance([a, a], twice) == [] and gc.over_allowance([a, a], [a.key()]) != []


def test_the_allow_lists_are_well_formed():
    """Every key is a real in-scope file and an emoji-class character -- a typo'd key would allow nothing and say
    nothing; and every bare-write entry names a real file."""
    scope = {gc._rel(p) for p in gc.scope_paths()}
    for f, cp, src in ALLOWED:
        assert f in scope, f"{f} is not in the census's scope"
        assert gc.is_emoji_class(cp), f"{f}: U+{cp:04X} is not in the emoji class"
        assert src == gc.norm_line(src), f"{f}: {src!r} is not a normalised line"
    for f, _src in BARE_ALLOWED + BARE_EXEMPT:
        assert f in scope, f"{f} is not in the census's scope"
    assert not set(BARE_ALLOWED) & set(BARE_EXEMPT)


# ============================================================================ the STATIC census
def test_no_new_emoji_glyph_in_the_guis_own_text():
    """THE STATIC CENSUS: every output literal of the GUI's scope, no Qt. A site the allow-list does not name fails,
    named; so does an allow-list entry whose site is gone (lower the ceiling in the commit that fixes it)."""
    sites = gc.emoji_sites()
    bad = gc.over_allowance(sites, ALLOWED)
    assert not bad, ("an emoji-class character in the GUI's own text paints as a colour bitmap that ignores the "
                     "ink (memory feedback-no-emoji-glyphs-svg-icons). Use icons.inline_img (rich text), "
                     "widgets.state_mark (a plain-text status line), icons.mark_text_item (canvas text), or a word:\n"
                     + "\n".join(bad))
    gone = gc.stale(sites, ALLOWED)
    assert not gone, ("the no-emoji allow-list names sites that are fixed -- delete these entries from "
                      "tests/test_gui_no_emoji.py ALLOWED in the same commit:\n" + "\n".join(gone))


def test_every_warning_state_write_goes_through_set_state():
    """THE STATE MARK's CALL-SITE LAW: ``widgets.set_state`` puts the mark on every QLabel it is called on, so a
    ``setProperty("state", "warn"/"error")`` that goes past it leaves a colour-only warning -- unless the label wears
    state_mark already. Each such write is a lane's debt (BARE_ALLOWED) or right for a stated reason (BARE_EXEMPT)."""
    writes = gc.bare_state_writes()
    known = list(BARE_ALLOWED) + list(BARE_EXEMPT)
    new = [str(w) for w in writes if w.key() not in known]
    assert not new, ("a state write past widgets.set_state -- its label turns warn/error with no mark. Use "
                     "widgets.set_state(label, state) (or widgets.notice(kind=)):\n" + "\n".join(new))
    seen = {w.key() for w in writes}
    gone = [f"{f}: {src}" for f, src in known if (f, src) not in seen]
    assert not gone, "these bare-write entries are fixed -- delete them:\n" + "\n".join(gone)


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
calib = {"emoji": colour("\U0001F600"), "plain": [colour(c) for c in ("A", "\u2192", "\u2713", "\u25b6")]}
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
    point -- and its sites are held to the same allow-list as the static census. The vetted typography the static
    class exempts is measured with them: an exemption that paints as colour here is not typography."""
    sites = gc.literal_sites()
    cps = sorted({s.cp for s in sites} | set(gc.TYPOGRAPHY))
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
    typo = sorted(cp for cp in flagged if cp in gc.TYPOGRAPHY)
    assert not typo, ("vetted as typography, yet it paints as colour here -- take it out of "
                      "tests/_glyph_census.py TYPOGRAPHY: " + ", ".join(f"U+{cp:04X} {gc.char_name(cp)}" for cp in typo))
    # The static class must contain what this machine sees: a flagged character outside it is a new member (add it
    # to gc.MEASURED) -- the CI-only static census would let it ship.
    unknown = sorted(cp for cp in flagged if not gc.is_emoji_class(cp))
    assert not unknown, ("a character outside the static census's class paints as colour natively -- add it to "
                         "tests/_glyph_census.py MEASURED: " + ", ".join(f"U+{cp:04X} {gc.char_name(cp)}"
                                                                         for cp in unknown))
