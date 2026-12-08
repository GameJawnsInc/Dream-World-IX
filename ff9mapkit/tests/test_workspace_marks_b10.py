"""Fences for the no-emoji pass's MECHANISM lane (M1-M4): the four ways the GUI shows a pictogram without an emoji.

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): a character Windows draws from Segoe UI Emoji (the
warning sign U+26A0 above all) paints as a COLOUR BITMAP that ignores the app's ink. These mechanisms are what the
call-site lanes spend instead (tests/test_gui_no_emoji.py holds the sites that are left):

* M1 -- ``icons.inline_img(name, ink, widget)``: THE way a rich-text sink shows a pictogram -- an ``<img>`` of an SVG
  shape, the capitals' band of the widget's own font (so it follows the CALIBRE dial), at the widget's device
  ratio, bottom-aligned so the line never grows, in the caller's ink.
* M2 -- ``widgets.state_mark(label)``: a PLAIN-TEXT status line / notice / hint shows the alert-warn / alert-error mark
  before its first line, driven by the ``state`` the app already sets; wrapped lines hang under the words; the hint
  counts it; the accessible description says Warning / Problem. ``widgets.notice`` and ``widgets.LineNote`` spend it.
* M3 -- ``icons.mark_text_item(item, name)`` (spent by ``backdrop._label(mark=)``; the demonstration site is the
  Trace/Editor canvas's warned ZONE label): a mark beside a canvas label, in the label's own ink, sized from its
  font, ignoring the view's zoom like the label, moving and hiding with it.
* M4 -- ``style.CONSOLE_FAMILIES``: the Output console (and the find highlights over it) draws with a monochrome
  symbol face ahead of the OS emoji fallback, so a job's printed warning sign paints in the console's ink.

WHAT RUNS WHERE. Colour is font-independent, so the colour proofs (an icon present in the ink, no pixel deaf to the
ink, a live theme switch re-tinting) run offscreen, in-process. Geometry (size following the dial at 100/125/150,
centring on the text line, hanging lines), the device ratio and the console's font FALLBACK are native facts: a child
on the native platform measures them (offscreen stubs the font DB), skipped cleanly where none comes up.

"DEAF" is the two-ink measure: the same surface drawn in two inks over the same ground; a pixel that is ink in both
and the SAME colour in both ignored the ink -- what a colour bitmap does and an SVG mark cannot. Calibrated: a fixed
colour picture (offscreen) and the U+26A0 glyph itself (natively) must read as deaf.

Nothing touches the developer's machine: every game lookup lands on an empty tmp folder with the fall-through
closed, prefs are pinned to tmp, the native children run with TEMP and LOCALAPPDATA inside the test's tmp folder.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QPoint, QRect                                  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPixmap                         # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget  # noqa: E402

from ff9mapkit import prefs                                               # noqa: E402
from ff9mapkit.editor.theme import THEMES, derive                         # noqa: E402
from ff9mapkit.workspace import icons, style, widgets                     # noqa: E402

_A, _B = "#dc1e1e", "#1e46dc"                    # two inks far apart: red, blue


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL (tests/test_worldforest.py's _no_real_install): the game is an EMPTY tmp folder, made
    first; the fall-through (user config, registry, Steam, the default path) is closed; the deploy probes answer "no
    game" and the revert cache is a tmp folder; prefs live in tmp."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path_factory.mktemp("game")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    prefs_dir = tmp_path_factory.mktemp("prefs")
    monkeypatch.setattr(prefs, "_path", lambda: prefs_dir / "prefs.json")
    return game


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW's teardown half: widgets die here, never in a forced GC pass mid-test."""
    yield
    qt_drain()


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


# ------------------------------------------------------------------------------------------------ helpers
def _pal(name="dark", **over):
    p = dict(derive(dict(THEMES[name])))
    p.update(over)                               # an already-derived palette passes derive() untouched
    return p


def _host(pal, scale=100, width=320):
    h = QWidget()
    h.setStyleSheet(style.qss(pal, "comfortable", scale))
    QVBoxLayout(h)
    h.setFixedWidth(width)
    return h


def _pump(n=4):
    for _ in range(n):
        QApplication.processEvents()


def _shown(h):
    h.show()
    _pump()
    return h


def _grab_in(host, w):
    """``w``'s pixels as drawn inside ``host`` (its ground included)."""
    img = host.grab(QRect(w.mapTo(host, QPoint(0, 0)), w.size())).toImage()
    return img.convertToFormat(QImage.Format.Format_RGB32)


def _dist(c, hexcol):
    q = QColor(hexcol)
    return abs(c.red() - q.red()) + abs(c.green() - q.green()) + abs(c.blue() - q.blue())


def _box(img, x0, x1, y0=0, y1=None):
    """Device-pixel box of the image, clamped (inputs are device px)."""
    y1 = img.height() if y1 is None else y1
    return (max(0, int(x0)), min(img.width(), int(x1)), max(0, int(y0)), min(img.height(), int(y1)))


def _near(img, box, ink, tol=60):
    x0, x1, y0, y1 = box
    return sum(1 for y in range(y0, y1) for x in range(x0, x1) if _dist(img.pixelColor(x, y), ink) <= tol)


def _deaf(a, b, box, ground, tol=24):
    """Pixels that are ink in BOTH renders (far from the ground) and the same colour in both: deaf to the ink."""
    x0, x1, y0, y1 = box
    n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
            if _dist(ca, ground) > 60 and _dist(cb, ground) > 60 and \
                    abs(ca.red() - cb.red()) + abs(ca.green() - cb.green()) + abs(ca.blue() - cb.blue()) <= tol:
                n += 1
    return n


def _ground(img):
    return img.pixelColor(img.width() - 1, img.height() - 1).name()


# ============================================================================================ M2 (offscreen)
def _notice(pal, kind="warn", text="Three doors have no target", width=320, scale=100):
    h = _host(pal, scale, width)
    n = widgets.notice(text, kind=kind)
    h.layout().addWidget(n)
    _shown(h)
    return h, n


def _mark_cols(n, img, ink=None):
    """The device columns of a label's mark box, [0, px) -- after proving the label HAS a mark there: its room is
    reserved and (given the ink) the air between the box and the words holds none of it. Without that, the WORDS
    drawn at x=0 would pass any colour check on these columns."""
    d = img.devicePixelRatio()
    px, room = icons.text_icon_px(n.font()), widgets.mark_room(n)
    assert room > px, f"no mark room on {n.text()!r} (room {room}, mark {px})"
    if ink is not None:
        air = _box(img, (px + 1) * d, (room - 1) * d)
        assert _near(img, air, ink, tol=90) == 0, "ink in the mark's air: the words do not start right of the mark"
    return _box(img, 0, px * d)


def test_a_warn_notice_wears_the_mark_in_its_words_ink_and_says_warning(app):
    """M2: ``notice(kind="warn")`` reserves the mark's room as a left contents margin (px + gap, from its own font),
    paints alert-warn there in the ink its words wear (the sheet's warn_text), and says "Warning" to a screen reader.
    The words carry no glyph."""
    pal = _pal()
    h, n = _notice(pal)
    px = icons.text_icon_px(n.font())
    room = widgets.mark_room(n)
    assert room == px + icons.text_icon_gap(px) and n.contentsMargins().left() == room
    assert n.accessibleDescription() == "Warning"
    img = _grab_in(h, n)
    assert _near(img, _mark_cols(n, img), pal["warn_text"]) >= 12, "no alert mark in warn_text before the words"
    assert n.palette().color(n.foregroundRole()).name() == pal["warn_text"].lower()


def test_the_mark_follows_the_state_and_clears_with_it(app):
    """M2: the STATE drives it -- error swaps in alert-error in error_text and says "Problem"; "" clears the room,
    the picture and the description; a bare ``setProperty`` (no repolish) is heard too; a plain notice wears none."""
    pal = _pal()
    h, n = _notice(pal)
    widgets.set_state(n, "error")
    _pump()
    img = _grab_in(h, n)
    cols = _mark_cols(n, img)
    assert n.accessibleDescription() == "Problem"
    assert _near(img, cols, pal["error_text"]) >= 12 and _near(img, cols, pal["warn_text"], tol=30) == 0
    widgets.set_state(n, "")
    _pump()
    img = _grab_in(h, n)
    assert widgets.mark_room(n) == 0 and n.contentsMargins().left() == 0 and n.accessibleDescription() == ""
    full = _box(img, 0, img.width())
    assert _near(img, full, pal["error_text"], tol=30) == 0 and _near(img, full, pal["warn_text"], tol=30) == 0
    n.setProperty("state", "warn")
    assert widgets.mark_room(n) > 0, "a bare setProperty('state') went unheard"
    _, plain = _notice(pal, kind="")
    assert widgets.mark_room(plain) == 0 and plain.accessibleDescription() == ""


def test_a_live_theme_switch_retints_the_mark(app):
    """M2: the mark reads the label's ink at PAINT time, so a new sheet (a live theme switch) re-tints it with the
    words -- nothing to re-run."""
    dark, light = _pal("dark"), _pal("light")
    assert _dist(QColor(dark["warn_text"]), light["warn_text"]) > 90, "premise: the two warn inks differ"
    h, n = _notice(dark)
    img = _grab_in(h, n)
    assert _near(img, _mark_cols(n, img, dark["warn_text"]), dark["warn_text"]) >= 12
    h.setStyleSheet(style.qss(light, "comfortable", 100))
    _pump()
    img = _grab_in(h, n)
    cols = _mark_cols(n, img, light["warn_text"])
    assert _near(img, cols, light["warn_text"]) >= 12 and _near(img, cols, dark["warn_text"], tol=30) == 0


def test_no_pixel_of_the_mark_is_deaf_to_the_ink(app):
    """M2: two sheets that differ ONLY in warn_text: every mark pixel follows it (none deaf). Calibrated: a fixed-colour
    picture in the same place reads as deaf."""
    pa, pb = _pal(warn_text=_A), _pal(warn_text=_B)
    ha, na = _notice(pa)
    hb, nb = _notice(pb)
    ia, ib = _grab_in(ha, na), _grab_in(hb, nb)
    cols = _mark_cols(na, ia, _A)
    _mark_cols(nb, ib, _B)
    assert _near(ia, cols, _A) >= 12 and _near(ib, cols, _B) >= 12
    assert _deaf(ia, ib, cols, _ground(ia)) == 0
    # calibration: a picture that ignores the ink (a fixed amber shape) is deaf by this measure
    shots = []
    for p in (pa, pb):
        h = _host(p)
        lab = QLabel()
        lab.setPixmap(icons.pixmap("alert-warn", "#e0a000", 18, dpr=1.0))
        h.layout().addWidget(lab)
        _shown(h)
        shots.append(_grab_in(h, lab))
    assert _deaf(shots[0], shots[1], _box(shots[0], 0, shots[0].width()), _ground(shots[0])) >= 12


def test_the_mark_paints_on_a_labels_own_sheet_ground_inside_its_border(app):
    """M2 on a label whose SHEET paints a ground and a border (role="banner": surface fill, a 4px warn stripe, padding).
    The mark is painted before the label's own paint, which is only safe because the sheet's ground is drawn earlier
    still (WA_StyledBackground) and QFrame's paint draws only the border -- fenced here, so a label whose paint covers
    its contents would show up as a missing mark. The mark sits inside border + padding, never on the stripe, and in
    the ink the banner's WORDS get (the banner rule's own text ink out-ranks the state's: the mark follows the words)."""
    pal = _pal()
    h = _host(pal, width=420)
    marked, twin = QLabel("Lint: two warnings in this field"), QLabel("Lint: two warnings in this field")
    for lab in (marked, twin):
        lab.setProperty("role", "banner")
        h.layout().addWidget(lab)
    widgets.state_mark(marked)
    for lab in (marked, twin):
        widgets.set_state(lab, "warn")
    _shown(h)
    room, px = widgets.mark_room(marked), icons.text_icon_px(marked.font())
    left = marked.contentsRect().left() - room                 # border + padding: where the mark box starts
    assert left == twin.contentsRect().left() and left >= 4, (left, twin.contentsRect().left())
    shots = [_grab_in(h, lab) for lab in (marked, twin)]
    d = shots[0].devicePixelRatio()
    ink = marked.palette().color(marked.foregroundRole()).name()
    # the twin's words start at T (the frame's auto-indent included); the marked words start one room later, and
    # the mark is everything of the marked label's ink between the padding and those words
    t0 = min(x for y in range(shots[1].height()) for x in range(int(left * d), shots[1].width())
             if _dist(shots[1].pixelColor(x, y), ink) <= 60)
    box = _box(shots[0], left * d, t0 + (room - 1) * d)
    assert _near(shots[0], box, ink, tol=90) >= 8, "the banner's own paint covered the mark"
    assert _near(shots[1], _box(shots[1], left * d, t0), ink, tol=90) == 0, "premise: the twin draws nothing there"
    assert px < room


def test_the_room_survives_a_re_polish_and_keeps_a_callers_own_margins(app):
    """M2: the room is a DELTA on the left contents margin. QFrame re-derives contents margins from the frame width on
    every sheet change -- measured to keep the delta -- and a caller's own margins stand through set and clear."""
    pal = _pal()
    h = _host(pal)
    marked, twin = QLabel("words"), QLabel("words")
    for lab in (marked, twin):
        lab.setContentsMargins(5, 1, 2, 3)
        h.layout().addWidget(lab)
    widgets.state_mark(marked)
    for lab in (marked, twin):
        widgets.set_state(lab, "warn")
    _shown(h)
    room = widgets.mark_room(marked)
    assert room > 0 and widgets.mark_room(twin) == 0, "state_mark is opt-in: set_state alone draws nothing"

    def edges(lab):
        m = lab.contentsMargins()
        return m.left(), m.top(), m.right(), m.bottom()
    assert edges(marked) == (5 + room, 1, 2, 3) and edges(twin) == (5, 1, 2, 3)
    h.setStyleSheet(style.qss(pal) + "\nQLabel { border: 2px solid #808080; padding: 3px; }")
    _pump()
    em, et = edges(marked), edges(twin)
    assert et[0] > 5, "premise: the frame moved the margins"
    assert em[0] - et[0] == widgets.mark_room(marked) and em[1:] == et[1:]
    widgets.set_state(marked, "")
    _pump()
    assert edges(marked) == edges(twin)


def test_the_hint_counts_the_mark_and_wrapped_lines_hang_under_the_words(app):
    """M2: the size hint includes the mark (LineNote's one-line hint is exactly the room wider), and a wrapped label is
    as tall as its words wrapped in the width LEFT of the mark -- the lines hang under the words."""
    pal = _pal()
    h = _host(pal, width=600)
    a, b = widgets.LineNote("One line of status words"), widgets.LineNote("One line of status words")
    long_ = "Doors without a target are dropped by the build " * 3
    n, twin = widgets.notice(long_, kind="warn"), QLabel(long_)
    twin.setProperty("role", "notice")
    twin.setWordWrap(True)
    for w in (a, b, n, twin):
        h.layout().addWidget(w)
    widgets.set_state(a, "warn")
    _shown(h)
    room = widgets.mark_room(a)
    assert room > 0 and a.sizeHint().width() - b.sizeHint().width() == room
    for width in (180, 260, 400):
        assert n.heightForWidth(width) == twin.heightForWidth(width - widgets.mark_room(n)), width


def test_a_marked_elide_label_elides_beside_its_mark(app):
    """M2: an ElideLabel that wears the mark elides its words into the width the mark leaves, and hints the mark."""
    pal = _pal()
    h = _host(pal, width=400)
    lab = widgets.ElideLabel("a long status line that cannot possibly fit in the narrow width given here",
                             role="caption")
    plain = widgets.ElideLabel(lab.fullText(), role="caption")
    widgets.state_mark(lab)
    for w in (lab, plain):                       # parented, NOT laid out: the width below is the test's own
        w.setParent(h)
    _shown(h)
    widgets.set_state(lab, "warn")
    _pump()
    room = widgets.mark_room(lab)
    assert room > 0 and lab.sizeHint().width() - plain.sizeHint().width() == room
    lab.resize(150, lab.height())
    _pump()
    shown = lab.text()
    assert shown.endswith("…") and lab.fontMetrics().horizontalAdvance(shown) + room + 2 <= 150


def test_a_callers_own_description_stands(app):
    """M2: the mark writes only its own description -- one the caller set stands through set and clear (and a label
    with none gets the mark's word, the premise)."""
    lab, bare = QLabel("words"), QLabel("words")
    lab.setAccessibleDescription("The save the job reads")
    for w in (lab, bare):
        widgets.state_mark(w)
        widgets.set_state(w, "warn")
    assert bare.accessibleDescription() == "Warning"
    assert lab.accessibleDescription() == "The save the job reads"
    widgets.set_state(lab, "")
    assert lab.accessibleDescription() == "The save the job reads"


def test_notice_and_linenote_spend_the_mark(app):
    """M2's call sites: every ``widgets.notice`` and every ``widgets.LineNote`` wears it by construction (Trace's
    Generate status is a LineNote driven by set_state; the read-only banners are warn notices)."""
    for lab in (widgets.notice("x", kind="warn"), widgets.LineNote("x")):
        widgets.set_state(lab, "warn")
        assert widgets.mark_room(lab) > 0, type(lab).__name__
    assert widgets.mark_room(widgets.notice("x", kind="error")) > 0


# ============================================================================================ M1 (offscreen)
_TAG = re.compile(r'<img src="data:image/png;base64,([A-Za-z0-9+/=]+)" width="(\d+)" height="(\d+)" '
                  r'style="vertical-align: bottom">')


def _decode(tag):
    m = _TAG.fullmatch(tag)
    assert m, tag[:120]
    img = QImage()
    assert img.loadFromData(base64.b64decode(m.group(1)), "PNG")
    return img, int(m.group(2)), int(m.group(3))


def test_inline_img_is_the_capitals_band_at_the_widgets_ratio_in_the_callers_ink(app):
    """M1: the tag is the capitals' band (text_icon_px of the widget's polished font), bottom-aligned, its PNG rendered
    at the widget's device ratio, every opaque pixel the caller's ink -- and a new ink is a new render (a re-tint)."""
    pal = _pal()
    h = _host(pal)
    lab = QLabel()
    lab.setProperty("role", "notice")
    h.layout().addWidget(lab)
    _shown(h)
    for ink in (_A, _B):
        img, w, hh = _decode(icons.inline_img("alert-warn", ink, lab))
        px = icons.text_icon_px(lab.font())
        assert w == hh == px
        d = lab.devicePixelRatioF()
        assert (img.width(), img.height()) == (round(px * d), round(px * d))
        opaque = [img.pixelColor(x, y) for y in range(img.height()) for x in range(img.width())
                  if img.pixelColor(x, y).alpha() >= 200]
        assert len(opaque) >= 12 and all(_dist(c, ink) <= 12 for c in opaque), ink


def test_inline_img_shows_in_a_rich_label_and_follows_the_ink(app):
    """M1 in its sink: a rich-text QLabel shows the shape in the caller's ink; two inks, nothing deaf."""
    pal = _pal()
    shots = []
    for ink in (_A, _B):
        h = _host(pal)
        lab = QLabel()
        lab.setProperty("role", "notice")
        h.layout().addWidget(lab)
        _shown(h)
        lab.setText(f"Doors {icons.inline_img('alert-warn', ink, lab)} without a target")
        _pump()
        shots.append(_grab_in(h, lab))
    a, b = shots
    full = _box(a, 0, a.width())
    assert _near(a, full, _A) >= 12 and _near(b, full, _B) >= 12
    xs = [x for y in range(a.height()) for x in range(a.width()) if _dist(a.pixelColor(x, y), _A) <= 60]
    box = _box(a, min(xs), max(xs) + 1)
    assert _deaf(a, b, box, _ground(a)) == 0, "a pixel of the inline picture ignores the ink"


def test_inline_img_follows_the_dial(app):
    """M1: the box is read off the widget's font after polish, so it grows with each CALIBRE rung (native numbers:
    the native child)."""
    pal = _pal()
    got = []
    for scale in (100, 125, 150):
        h = _host(pal, scale)
        lab = QLabel()
        lab.setProperty("role", "notice")
        h.layout().addWidget(lab)
        _shown(h)
        _img, w, _hh = _decode(icons.inline_img("alert-warn", _A, lab))
        assert w == icons.text_icon_px(lab.font())
        got.append(w)
    assert got[0] < got[1] < got[2], got


# ============================================================================================ M3 (offscreen)
_WARN_ROW = {"i": 0, "quad": [(-200.0, 900.0), (200.0, 900.0), (200.0, 1300.0), (-200.0, 1300.0)],
             "label": "zone0", "kind": "event", "warn": "over-trigger ~31% -- fires outside the outline"}
_PLAIN_ROW = {"i": 1, "quad": [(-200.0, 1500.0), (200.0, 1500.0), (200.0, 1900.0), (-200.0, 1900.0)],
              "label": "zone1", "kind": "event", "warn": None}


def _canvas(theme="dark", scale=100):
    from ff9mapkit.scene import guide
    from ff9mapkit.workspace.backdrop import BackdropCanvas
    c = BackdropCanvas(THEMES[theme], scale=scale)
    pm = QPixmap(384, 448)
    pm.fill(QColor("#7a7a7a"))
    c.set_backdrop(pm, guide.make_camera(26.0, 3000.0, fov_x_deg=42.0))
    c.resize(500, 560)
    c.show()
    _pump()
    c.set_regions([dict(_WARN_ROW), dict(_PLAIN_ROW)])
    _pump()
    return c


def _marks(c):
    return [k for k in c._kids if isinstance(k, icons.TextItemMark)]      # the retained wrappers: no parentItem()


def _label_of(c, words):
    return next(lab for lab in c._labels if lab["text"].text() == words)


def _vp_rect(c, item, rect=None):
    """An item's rect in VIEWPORT px (it ignores the view's transform through its anchor)."""
    r = item.boundingRect() if rect is None else rect
    return item.deviceTransform(c.viewportTransform()).mapRect(r)


def _vp_img(c):
    return c.viewport().grab().toImage().convertToFormat(QImage.Format.Format_RGB32)


def _dev_box(img, r):
    d = img.devicePixelRatio()
    return _box(img, r.left() * d, r.right() * d + 1, r.top() * d, r.bottom() * d + 1)


def test_a_warned_zone_label_wears_the_mark_not_a_glyph(app):
    """M3 at its demonstration site: the warned zone's label is its plain name with alert-warn BESIDE it -- left of
    the words, on the same plate, in the label's ink (warn_text); the unwarned zone wears none."""
    c = _canvas()
    marks = _marks(c)
    assert len(marks) == 1 and marks[0].name() == "alert-warn"
    lab = _label_of(c, "zone0")
    assert all("\u26a0" not in x["text"].text() for x in c._labels)
    t, m = lab["text"], marks[0]
    assert m.ink() == t.brush().color().name() == derive(dict(THEMES["dark"]))["warn_text"].lower()
    mr, tr, pr = _vp_rect(c, m), _vp_rect(c, t), _vp_rect(c, lab["plate"])
    assert mr.right() <= tr.left() + 0.5, "the mark sits left of the words"
    assert pr.contains(mr) and pr.contains(tr.adjusted(0, 0, -1, 0)), "the plate holds the mark and the words"
    assert lab["lead"] == m.room() > 0
    img = _vp_img(c)
    assert _near(img, _dev_box(img, mr), m.ink(), tol=120) >= 8, "no mark pixels in the label's ink"


def test_the_canvas_mark_follows_its_labels_ink(app):
    """M3: the mark reads its label's brush at paint time -- two inks, every mark pixel follows, none deaf."""
    c = _canvas()
    m = _marks(c)[0]
    t = _label_of(c, "zone0")["text"]
    shots = []
    for ink in (_A, _B):
        t.setBrush(QColor(ink))
        c.viewport().update()
        _pump()
        shots.append(_vp_img(c))
    box = _dev_box(shots[0], _vp_rect(c, m))
    assert _near(shots[0], box, _A, tol=120) >= 8 and _near(shots[1], box, _B, tol=120) >= 8
    assert _deaf(shots[0], shots[1], box, _ground(shots[0])) == 0


def test_the_canvas_mark_hides_and_moves_with_its_label_and_ignores_the_zoom(app):
    """M3: a child of the words -- hidden with them, moved with them -- and the view's zoom changes neither its size nor
    the words' (ItemIgnoresTransformations through the anchor)."""
    c = _canvas()
    m = _marks(c)[0]
    lab = _label_of(c, "zone0")
    t = lab["text"]
    before_m, before_t = _vp_rect(c, m), _vp_rect(c, t)
    c.scale(2.0, 2.0)
    _pump()
    after_m, after_t = _vp_rect(c, m), _vp_rect(c, t)
    assert (round(after_m.width(), 3), round(after_m.height(), 3)) == (round(before_m.width(), 3),
                                                                       round(before_m.height(), 3))
    assert (round(after_t.width(), 3), round(after_t.height(), 3)) == (round(before_t.width(), 3),
                                                                       round(before_t.height(), 3))
    p0 = m.scenePos()
    t.moveBy(7.0, 5.0)
    moved = m.scenePos() - p0
    assert abs(moved.x() - 7.0) < 1e-6 and abs(moved.y() - 5.0) < 1e-6, moved
    t.setVisible(False)
    assert not m.isVisible()
    _pump()
    img = _vp_img(c)
    assert _near(img, _dev_box(img, _vp_rect(c, m)), m.ink(), tol=30) == 0


def test_a_live_theme_switch_retints_the_canvas_mark(app):
    """M3: the canvas re-draws on ``retheme``; the warned label's mark comes back in the NEW warn_text."""
    c = _canvas("dark")
    c.retheme(THEMES["light"])
    _pump()
    m = _marks(c)[0]
    light = derive(dict(THEMES["light"]))["warn_text"].lower()
    assert m.ink() == light
    img = _vp_img(c)
    assert _near(img, _dev_box(img, _vp_rect(c, m)), light, tol=120) >= 8


def test_the_canvas_mark_follows_the_canvas_dial(app):
    """M3: the mark is sized from its label's font, so the canvas's own text dial (set_scale) grows it."""
    got = []
    for scale in (100, 125, 150):
        c = _canvas(scale=scale)
        m = _marks(c)[0]
        t = _label_of(c, "zone0")["text"]
        assert m.boundingRect().height() == icons.text_icon_px(t.font())
        got.append(m.boundingRect().height())
    assert got[0] < got[1] < got[2], got


# ============================================================================================ M4 (offscreen)
def test_the_real_console_draws_with_the_symbol_net(app):
    """M4's call site: the REAL Output console's font is the sheet's text-well rule -- its own face and size first,
    the monochrome symbol face ahead of the emoji fallback -- and the find highlights set colours only (no face)."""
    from ff9mapkit.workspace import shell
    pal = THEMES["dark"]
    shell._apply_app_theme(app, pal)
    w = shell.Workspace(pal)
    w.show()
    w._toggle_console(True)
    _pump()
    fams = w.output.font().families()
    assert fams == list(style.CONSOLE_FAMILIES), fams
    assert fams[:2] == ["Cascadia Code", "Consolas"] and fams.index("Segoe UI Symbol") < fams.index("monospace")
    assert w.output.font().pixelSize() == style.type_px("type_mono", w._text_scale)
    w._log("  \u26a0 3 degenerate triangles")
    w._find_bar.open_for("\u26a0")
    _pump()
    sels = w.output.extraSelections()
    assert sels and all(not s.format.fontFamilies() for s in sels), "a find tier sets a face of its own"
    w._find_bar.close_bar()
    w.hide()


# ============================================================================================ the native child
_CHILD_PINS = r'''
import json, os, sys, tempfile
from pathlib import Path
os.environ.pop("QT_QPA_PLATFORM", None)
TMP = Path(sys.argv[1])
for var in ("TEMP", "TMP"):
    os.environ[var] = str(TMP)
tempfile.tempdir = None
os.environ["LOCALAPPDATA"] = str(TMP / "localappdata")
(TMP / "game").mkdir(exist_ok=True)
os.environ["FF9_GAME_PATH"] = str(TMP / "game")
for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
    os.environ.pop(var, None)
os.environ["FF9MAPKIT_NO_THUMBS"] = "1"
sys.path.insert(0, os.getcwd())
from ff9mapkit import config
config._read_user_config = lambda: {}
for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
    setattr(config, probe, lambda: [])
from ff9mapkit.editor import jobs
jobs.detect_game_mod = lambda repo_root=None: None
jobs.detect_deploy_target = lambda repo_root=None: ("FF9CustomMap", None)
(TMP / "scroll_out").mkdir(exist_ok=True)
jobs.scroll_out_dir = lambda repo_root: TMP / "scroll_out"
'''

# The pixel tools every child shares.
_CHILD_TOOLS = r'''
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QImage, QPixmap, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
import ff9mapkit
from ff9mapkit.editor.theme import THEMES, derive
from ff9mapkit.workspace import icons, style, widgets
A, B = "#dc1e1e", "#1e46dc"


def settle(n=6):
    for _ in range(n):
        QApplication.processEvents()


def fmx(font):
    """The font's own metrics, as the native font DB reports them."""
    fm = QFontMetricsF(font)
    return {"h": fm.height(), "cap": fm.capHeight(), "desc": fm.descent(), "asc": fm.ascent()}


def pal(name="dark", **over):
    p = dict(derive(dict(THEMES[name])))
    p.update(over)
    return p


def host(p, scale=100, width=None):
    h = QWidget()
    h.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    h.setStyleSheet(style.qss(p, "comfortable", scale))
    QVBoxLayout(h)
    if width:
        h.setFixedWidth(width)
    return h


def grab_in(h, w):
    img = h.grab(QRect(w.mapTo(h, QPoint(0, 0)), w.size())).toImage()
    return img.convertToFormat(QImage.Format.Format_RGB32)


def dist(c, hexcol):
    q = QColor(hexcol)
    return abs(c.red() - q.red()) + abs(c.green() - q.green()) + abs(c.blue() - q.blue())


def bbox(img, pred, x0=0, x1=None, y0=0, y1=None):
    x1 = img.width() if x1 is None else min(img.width(), x1)
    y1 = img.height() if y1 is None else min(img.height(), y1)
    xs, ys = [], []
    for y in range(max(0, y0), y1):
        for x in range(max(0, x0), x1):
            if pred(img.pixelColor(x, y)):
                xs.append(x)
                ys.append(y)
    return [min(xs), min(ys), max(xs), max(ys)] if xs else None


def deaf(a, b, box, ground, tol=24):
    """Pixels that are ink in both renders (far from every ground) and the same colour in both."""
    grounds = [ground] if isinstance(ground, str) else list(ground)
    x0, y0, x1, y1 = box
    n = 0
    for y in range(max(0, y0), min(a.height(), y1 + 1)):
        for x in range(max(0, x0), min(a.width(), x1 + 1)):
            ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
            if all(dist(ca, g) > 60 and dist(cb, g) > 60 for g in grounds) and \
                    abs(ca.red() - cb.red()) + abs(ca.green() - cb.green()) + abs(ca.blue() - cb.blue()) <= tol:
                n += 1
    return n


def near(img, box, ink, tol=60):
    x0, y0, x1, y1 = box
    return sum(1 for y in range(max(0, y0), min(img.height(), y1 + 1))
               for x in range(max(0, x0), min(img.width(), x1 + 1)) if dist(img.pixelColor(x, y), ink) <= tol)


def line_runs(img, pred, x0, x1):
    """Runs of rows holding a pixel that satisfies pred in columns [x0, x1): [(top, bottom)]."""
    rows = [y for y in range(img.height()) if any(pred(img.pixelColor(x, y)) for x in range(x0, min(x1, img.width())))]
    runs = []
    for y in rows:
        if runs and y == runs[-1][1] + 1:
            runs[-1][1] = y
        else:
            runs.append([y, y])
    return runs


def min_x(img, pred, y0, y1, x0=0):
    xs = [x for y in range(y0, y1 + 1) for x in range(x0, img.width()) if pred(img.pixelColor(x, y))]
    return min(xs) if xs else None


def canvas(theme, scale, ink_override=None):
    from ff9mapkit.scene import guide
    from ff9mapkit.workspace.backdrop import BackdropCanvas
    c = BackdropCanvas(THEMES[theme], scale=scale)
    c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    pm = QPixmap(384, 448)
    pm.fill(QColor("#7a7a7a"))
    c.set_backdrop(pm, guide.make_camera(26.0, 3000.0, fov_x_deg=42.0))
    c.resize(500, 560)
    c.show()
    settle()
    c.set_regions([{"i": 0, "quad": [(-200.0, 900.0), (200.0, 900.0), (200.0, 1300.0), (-200.0, 1300.0)],
                    "label": "zone0", "kind": "event", "warn": "over-trigger"}])
    settle()
    m = [k for k in c._kids if isinstance(k, icons.TextItemMark)][0]
    t = next(lab for lab in c._labels if lab["text"].text() == "zone0")["text"]
    return c, m, t
'''

_MEASURE_CHILD = _CHILD_PINS + r'''
import importlib.util
from types import SimpleNamespace
spec = importlib.util.spec_from_file_location("gui_snap", str(Path(os.getcwd()).parent / "tools" / "gui_snap.py"))
gs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gs)                      # native or nothing: it refuses offscreen
print("QT-PLATFORM-UP", flush=True)
''' + _CHILD_TOOLS + r'''
out = {"platform": QApplication.instance().platformName(), "file": ff9mapkit.__file__}
P = pal()
TEXT = P["text"]


def is_ink(hexcol, tol=90):
    return lambda c: dist(c, hexcol) <= tol


# -------- M1: the inline picture in a rich label, per CALIBRE rung
m1 = {}
for scale in (100, 125, 150):
    h = host(P, scale)
    plain, rich = QLabel("HHHH HHHH"), QLabel()
    for lab in (plain, rich):
        lab.setProperty("role", "notice")
        h.layout().addWidget(lab)
    h.show()
    settle()
    rich.setText("HHHH " + icons.inline_img("alert-warn", A, rich) + " HHHH")
    settle()
    img = grab_in(h, rich)
    d = img.devicePixelRatio()
    ic = bbox(img, is_ink(A))
    caps = bbox(img, is_ink(TEXT))
    m1[scale] = {"px": icons.text_icon_px(rich.font()), "fm": fmx(rich.font()), "d": d,
                 "icon": [v / d for v in ic] if ic else None, "caps": [v / d for v in caps] if caps else None,
                 "hint_rich": rich.sizeHint().height(), "hint_plain": plain.sizeHint().height()}
    h.deleteLater()
out["m1"] = m1

# -------- M2: a wrapping warn notice, per rung; then two inks, and the calibration (the glyph itself)
m2 = {}
for scale in (100, 125, 150):
    h = host(P, scale, width=round(300 * scale / 100))
    n = widgets.notice("HHHH HHHH HHHH HHHH HHHH HHHH HHHH HHHH HHHH HHHH HHHH HHHH", kind="warn")
    h.layout().addWidget(n)
    h.show()
    settle()
    img = grab_in(h, n)
    d = img.devicePixelRatio()
    room, px = widgets.mark_room(n), icons.text_icon_px(n.font())
    ink = is_ink(P["warn_text"])
    mark = bbox(img, ink, 0, int(px * d) + 1)
    runs = line_runs(img, ink, int(room * d) - 1, img.width())
    lines = [[a / d, b / d, (min_x(img, ink, a, b, int(px * d) + 1) or 0) / d] for a, b in runs]
    m2[scale] = {"px": px, "fm": fmx(n.font()), "room": room, "d": d,
                 "mark": [v / d for v in mark] if mark else None, "lines": lines}
    h.deleteLater()
out["m2"] = m2

shots = []
for ink_ in (A, B):
    h = host(pal(warn_text=ink_), 100, width=300)
    n = widgets.notice("HHHH warning words", kind="warn")
    h.layout().addWidget(n)
    h.show()
    settle()
    shots.append((grab_in(h, n), icons.text_icon_px(n.font()), widgets.mark_room(n)))
(ia, px, room), (ib, _px, _room) = shots
d = ia.devicePixelRatio()
box = [0, 0, int(px * d), ia.height() - 1]
ground = ia.pixelColor(ia.width() - 1, ia.height() - 1).name()
out["m2_two_inks"] = {"deaf": deaf(ia, ib, box, ground), "near_a": near(ia, box, A), "near_b": near(ib, box, B),
                      "room": room, "px": px,
                      "air_a": near(ia, [int((px + 1) * d), 0, int((room - 1) * d) - 1, ia.height() - 1], A, 90)}
cal = []
for ink_ in (A, B):                              # THE INSTRUMENT: the glyph the mark replaces, in the same inks
    h = host(pal(warn_text=ink_), 100, width=300)
    lab = QLabel("\u26a0 HHHH")
    lab.setProperty("role", "notice")
    lab.setProperty("state", "warn")
    h.layout().addWidget(lab)
    h.show()
    settle()
    cal.append(grab_in(h, lab))
gl = int(QFontMetricsF(lab.font()).horizontalAdvance("\u26a0") * cal[0].devicePixelRatio()) + 1
out["m2_calibration_deaf"] = deaf(cal[0], cal[1], [0, 0, gl, cal[0].height() - 1],
                                  cal[0].pixelColor(cal[0].width() - 1, cal[0].height() - 1).name())

# -------- M3: the canvas mark per canvas dial rung
m3 = {}
for scale in (100, 125, 150):
    c, m, t = canvas("dark", scale)
    r = m.deviceTransform(c.viewportTransform()).mapRect(m.boundingRect())
    img = c.viewport().grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    d = img.devicePixelRatio()
    box = [int(r.left() * d), int(r.top() * d), int(r.right() * d), int(r.bottom() * d)]
    ib = bbox(img, is_ink(m.ink()), box[0], box[2] + 1, box[1], box[3] + 1)
    m3[scale] = {"px": icons.text_icon_px(t.font()), "fm": fmx(t.font()),
                 "box_h": r.height(), "ink_h": (ib[3] - ib[1] + 1) / d if ib else 0,
                 "near": near(img, box, m.ink())}
    c.deleteLater()
out["m3"] = m3

# -------- M4: the REAL console (gui_snap's pinned Workspace), a job's printed glyphs, two inks, the find tier
ctx = gs._Ctx(SimpleNamespace(theme="dark", scale=100, guided="guided", width=1280, height=850,
                              out=str(TMP / "snaps")))
win = gs._make_win(ctx)
win._toggle_console(True)
gs._settle()
con = win.output
con.clear()
SYMS = "".join(chr(cp) for cp in (0x26A0, 0x23F9, 0x2328, 0x2694, 0x2699))
win._log("  " + SYMS + "  HHHH")
gs._settle()
doc = con.document()
at = doc.toPlainText().index(SYMS)


def span(a, b, pad=2):
    """Viewport rect of document positions [a, b): their advance, the line's height (+ pad rows for an overflow)."""
    c1, c2 = QTextCursor(doc), QTextCursor(doc)
    c1.setPosition(a)
    c2.setPosition(b)
    r1, r2 = con.cursorRect(c1), con.cursorRect(c2)
    return QRect(r1.left(), r1.top() - pad, r2.left() - r1.left(), r1.height() + 2 * pad)


def shot():
    gs._settle()
    return con.viewport().grab().toImage().convertToFormat(QImage.Format.Format_RGB32)


def ink_all(ink):
    cur = QTextCursor(doc)
    cur.select(QTextCursor.SelectionType.Document)
    f = QTextCharFormat()
    f.setForeground(QColor(ink))
    cur.mergeCharFormat(f)
    return shot()


def dev(img, r):
    d = img.devicePixelRatio()
    return [int(r.left() * d), int(r.top() * d), int((r.left() + r.width()) * d), int((r.top() + r.height()) * d)]


region = span(at, at + len(SYMS))
ia, ib = ink_all(A), ink_all(B)
ground = derive(dict(win.pal))["log_bg"]
box = dev(ia, region)
m4 = {"families": con.font().families(), "pixel": con.font().pixelSize(), "mono_px": style.type_px("type_mono", 100),
      "deaf": deaf(ia, ib, box, ground), "near_a": near(ia, box, A), "near_b": near(ib, box, B)}
con.setStyleSheet('QPlainTextEdit { font-family: "Cascadia Code", "Consolas", monospace; }')   # the PRE-net order
gs._settle()
ca, cb = ink_all(A), ink_all(B)
m4["calibration_deaf"] = deaf(ca, cb, dev(ca, span(at, at + len(SYMS))), ground)
con.setStyleSheet("")
gs._settle()
win._find_bar.open_for(chr(0x26A0))
gs._settle()
p = derive(dict(win.pal))
fr = span(at, at + 1, pad=0)                     # inside the highlight: its ground is the accent
win._find_bar.retheme(dict(p, accent_fg=A, find_fg=A))
fa = shot()
win._find_bar.retheme(dict(p, accent_fg=B, find_fg=B))
fb = shot()
fbox = dev(fa, fr)
m4["find_deaf"] = deaf(fa, fb, fbox, [p["accent"], p["log_bg"]])
m4["find_near_a"] = near(fa, fbox, A)
win.retheme(gs.pick_palette("light"))            # a LIVE theme switch: the loud tier re-tints over the glyph
lp = derive(dict(gs.pick_palette("light")))
fl = shot()
m4["find_light_near"] = near(fl, dev(fl, fr), lp["accent_fg"])
m4["find_light_accent"] = lp["accent_fg"]
out["m4"] = m4
gs._close(win)
print(json.dumps(out))
'''

# THE DEVICE RATIO: the same marks under QT_SCALE_FACTOR=2 -- each must be drawn from a render AT the ratio it lands on.
_DPR_CHILD = _CHILD_PINS + r'''
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
''' + _CHILD_TOOLS + r'''
import base64, re
out = {"platform": app.platformName(), "file": ff9mapkit.__file__}
P = pal()
h = host(P, 100, width=300)
n = widgets.notice("HHHH warning words", kind="warn")
rich = QLabel()
h.layout().addWidget(n)
h.layout().addWidget(rich)
h.show()
settle()
icons._PIX_CACHE.clear()
grab_in(h, n)
d2 = n.devicePixelRatioF()
px2 = icons.text_icon_px(n.font())
out["m2"] = {"dpr": d2, "keys": [[k[0], k[1], k[2], k[3]] for k in icons._PIX_CACHE],
             "want": ["alert-warn", P["warn_text"].lower(), px2, d2]}
tag = icons.inline_img("alert-warn", A, rich)
m = re.search(r'base64,([^"]+)" width="(\d+)"', tag)
img = QImage()
img.loadFromData(base64.b64decode(m.group(1)), "PNG")
out["m1"] = {"dpr": rich.devicePixelRatioF(), "png": [img.width(), img.height()], "px": int(m.group(2))}
icons._PIX_CACHE.clear()
c, mk, t = canvas("dark", 100)
c.viewport().grab()
out["m3"] = {"dpr": c.viewport().devicePixelRatioF(), "keys": [[k[0], k[1], k[2], k[3]] for k in icons._PIX_CACHE],
             "want": ["alert-warn", mk.ink(), icons.text_icon_px(t.font())]}
print(json.dumps(out))
'''


def _native(code, tmp, *, env_extra=None, timeout=600):
    """Run ``code`` in a child on the NATIVE platform (offscreen stubs the font DB), cwd the kit, TEMP inside the
    test's tmp folder. Skips where no native Qt platform comes up."""
    import ff9mapkit
    pkg_root = Path(ff9mapkit.__file__).resolve().parent.parent
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, "-c", code, str(tmp)], capture_output=True, timeout=timeout, env=env,
                       cwd=str(pkg_root))
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    err = r.stderr.decode("utf-8", "replace")[-2000:]
    if "QT-PLATFORM-UP" not in lines:
        pytest.skip(f"no native Qt platform here: {err}")
    assert r.returncode == 0, f"the measuring child crashed AFTER Qt came up:\n{err}"
    got = json.loads(lines[-1])
    if got["platform"] in ("offscreen", "minimal"):
        pytest.skip(f"no native font database ({got['platform']})")
    assert Path(got["file"]).resolve().is_relative_to(pkg_root)
    return got


@pytest.fixture(scope="module")
def native(tmp_path_factory):
    """ONE native child measures M1-M4 (the owner's PC is shared: one process, one Workspace)."""
    return _native(_MEASURE_CHILD, tmp_path_factory.mktemp("native"))


def _ratio(lo, hi):
    return hi / lo


def _band_px(fm):
    """The capitals' band of a font's REAL metrics (the child read them natively): capHeight plus a descent above
    and below, capped at the line -- the number the marks must be, recomputed here, not read back from the kit."""
    return max(8, min(int(fm["h"]), round(fm["cap"] + 2 * fm["desc"])))


def test_m1_natively_the_box_centres_on_the_capitals_and_follows_the_dial(native):
    """M1, real fonts: the box is the capitals' band (shorter than the line, so the line never grows: rich hint ==
    plain hint), the shape sits on the capitals' centre, and it grows with the dial -- the numbers read from the
    font's own metrics, not constants."""
    m1 = {int(k): v for k, v in native["m1"].items()}
    for s, v in m1.items():
        ic, caps = v["icon"], v["caps"]
        assert ic and caps, f"{s}%: no picture in the caller's ink beside the words {v}"
        assert v["px"] == _band_px(v["fm"]), (s, v)
        assert v["hint_rich"] == v["hint_plain"], f"{s}%: the picture grew the line {v}"
        off = (ic[1] + ic[3]) / 2 - (caps[1] + caps[3]) / 2
        assert abs(off) <= max(1.0, 0.05 * v["px"]), f"{s}%: {off:+.2f}px off the capitals' centre {v}"
    assert m1[100]["px"] < m1[125]["px"] < m1[150]["px"]
    ih = {s: v["icon"][3] - v["icon"][1] for s, v in m1.items()}
    assert 1.15 <= _ratio(ih[100], ih[125]) <= 1.4 and 1.3 <= _ratio(ih[100], ih[150]) <= 1.7, ih


def test_m2_natively_the_mark_centres_on_the_first_line_and_the_lines_hang(native):
    """M2, real fonts: the mark sits on the first line's capitals, every wrapped line starts at the same x right of the
    room (under the words, never under the mark), and the mark grows with the dial."""
    m2 = {int(k): v for k, v in native["m2"].items()}
    for s, v in m2.items():
        assert v["mark"], f"{s}%: no mark painted"
        assert v["px"] == _band_px(v["fm"]) and len(v["lines"]) >= 2, (s, v)
        first = v["lines"][0]
        off = (v["mark"][1] + v["mark"][3]) / 2 - (first[0] + first[1]) / 2
        assert abs(off) <= max(1.0, 0.05 * v["px"]), f"{s}%: the mark is {off:+.2f}px off the first line {v}"
        starts = [ln[2] for ln in v["lines"]]
        assert max(starts) - min(starts) <= 1.0 and min(starts) >= v["room"] - 1, f"{s}%: lines do not hang {v}"
        assert v["mark"][2] < v["room"], f"{s}%: the mark spills into the words {v}"
    assert m2[100]["px"] < m2[125]["px"] < m2[150]["px"]
    mh = {s: v["mark"][3] - v["mark"][1] for s, v in m2.items()}
    assert 1.15 <= _ratio(mh[100], mh[125]) <= 1.4 and 1.3 <= _ratio(mh[100], mh[150]) <= 1.7, mh


def test_m2_natively_no_mark_pixel_is_deaf_and_the_glyph_it_replaces_is(native):
    """M2, real fonts: two warn inks, every mark pixel follows (deaf 0) -- calibrated: the U+26A0 glyph in the same two
    inks reads as deaf, so the measure can see the defect natively."""
    t = native["m2_two_inks"]
    assert t["room"] > t["px"] and t["air_a"] == 0, f"no mark there: the words start at x=0 {t}"
    assert t["near_a"] >= 12 and t["near_b"] >= 12 and t["deaf"] == 0, t
    assert native["m2_calibration_deaf"] >= 12, native["m2_calibration_deaf"]


def test_m3_natively_the_canvas_mark_follows_the_canvas_dial(native):
    m3 = {int(k): v for k, v in native["m3"].items()}
    for s, v in m3.items():
        assert v["px"] == _band_px(v["fm"]) and v["box_h"] == v["px"] and v["near"] >= 8, (s, v)
    assert m3[100]["px"] < m3[125]["px"] < m3[150]["px"]
    assert 1.3 <= _ratio(m3[100]["ink_h"], m3[150]["ink_h"]) <= 1.7, m3


def test_m4_natively_a_printed_warning_sign_paints_in_the_consoles_ink(native):
    """M4, the real console: a job's printed U+26A0 U+23F9 U+2328 U+2694 U+2699, coloured two ways, follow the ink in
    every pixel -- calibrated: the same line under the console's PRE-net family order is deaf (colour bitmaps). The
    console keeps its own face and size; the find highlight over the glyph follows its ink too, and a live theme
    switch re-tints it."""
    m = native["m4"]
    assert m["families"] == list(style.CONSOLE_FAMILIES) and m["pixel"] == m["mono_px"], m
    assert m["near_a"] >= 20 and m["near_b"] >= 20 and m["deaf"] == 0, m
    assert m["calibration_deaf"] >= 40, f"the instrument cannot see the colour glyphs: {m}"
    assert m["find_near_a"] >= 6 and m["find_deaf"] == 0, m
    assert m["find_light_near"] >= 6, m


def test_the_marks_render_at_the_device_ratio_they_land_on(tmp_path):
    """DPR-exact, natively under QT_SCALE_FACTOR=2: M1's PNG is px x ratio physical pixels; M2 and M3 paint from a
    render keyed at the ratio of the device they are drawn on (never a 1x render scaled up)."""
    got = _native(_DPR_CHILD, tmp_path, env_extra={"QT_SCALE_FACTOR": "2"})
    m1, m2, m3 = got["m1"], got["m2"], got["m3"]
    assert m1["dpr"] >= 2 and m1["png"] == [round(m1["px"] * m1["dpr"])] * 2, m1
    assert m2["dpr"] >= 2 and any(k[:3] == m2["want"][:3] and abs(k[3] - m2["want"][3]) < 0.01
                                  for k in m2["keys"]), m2
    assert m3["dpr"] >= 2 and any(k[:3] == m3["want"] and abs(k[3] - m3["dpr"]) < 0.01 for k in m3["keys"]), m3
