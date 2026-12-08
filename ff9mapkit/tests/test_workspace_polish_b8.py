"""Polish fences, batch 8 (GUI audit, lane polish): the leftovers batches 6 and 7 deferred.

* Y1 -- the breadcrumb link (#crumbLink) and the version chip's update state wrote the raw ``accent`` as
  TEXT: 2.47:1 on nord's panel, under the 4.5 text floor. They now write ``accent_text``, the accent's text
  rung (``theme.derive``, the ``*_text`` rule): it clears 4.5 on every ground in every palette, read from
  the palette, from the sheet's own rules and from the rendered pixels.
* Y2 -- the checkbox / radio / checkable-list-row box was a bare 18px at every text-dial setting. It grows
  with the dial now (``style.indicator_box``: 18 -> 28 px at 150%, even, so a radio stays a circle), the
  tick is drawn at the box's size, the >= 24 px target row holds, and an option's caption follows its
  radio's TEXT column, which moves with the box (``widgets.OptionCaption``, measured from the control).
* Y3 -- ``kv()`` named its value label after its KEY (a screen reader said "game" for the game path and
  never the path), and ``status_chip()`` copied its first text into the name, frozen. The kv labels name
  themselves by their live text; a status chip's "<kind>: <text>" name follows every setText and kind change
  (``widgets.StatusChip``), at the World tab's chip call site too. Read through ``QAccessible``.
* Y4 -- the stage's chips (the edit compass, the zoom hint): their font was a dead ``setFont`` the app
  sheet out-ranked, so they drew at BODY size and took the names' tiers; they are the caption rung now, in
  their own object-name rule. And a resize (a split drag) moved the chips against the names without the
  label pass re-running, leaving names under a chip with a tier free -- the pass now re-runs on resize.
* Y5 -- a Behavior ladder row painted the PAGE colour behind each glued pair ('-> verb', 'AND cond'): the
  box was a bare QWidget, which the app sheet's universal QWidget rule paints. It wears the house's one
  transparent-container rule now (``widgets.TRANSPARENT``, exact-class), on the card's own ground.

Offscreen for colour and for geometry the sheet pins in px (a sub-control box, a margin read back from the
style); the one claim about label tiers that needs real fonts runs in a native child. Nothing reads this
machine: the install lookup answers "no game" (the shape of tests/test_worldforest.py's pin), prefs are the
root conftest's pin, every widget is drained by qt_drain.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt                                                # noqa: E402
from PySide6.QtGui import QAccessible                                        # noqa: E402
from PySide6.QtWidgets import (QApplication, QCheckBox, QLabel, QListWidget,  # noqa: E402
                               QListWidgetItem, QRadioButton, QStatusBar, QStyle,
                               QStyleOptionButton, QToolButton, QVBoxLayout, QWidget)

from ff9mapkit import config                                                 # noqa: E402
from ff9mapkit.editor import breadcrumb as bc                                # noqa: E402
from ff9mapkit.editor import theme                                           # noqa: E402
from ff9mapkit.editor.theme import _contrast, derive, pick_palette           # noqa: E402
from ff9mapkit.workspace import behaviorscan, shell, style, widgets          # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_behaviordoc import demo_raw                                        # noqa: E402

_TEXT = 4.5                                           # WCAG 1.4.3, normal text
_MODES = list(theme.THEMES)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup answers "no game" (tests/test_worldforest.py's pin)."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


def test_no_test_here_finds_the_real_install():
    with pytest.raises(config.ConfigError):
        config.find_game_path()


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW: every widget a test built is parked by qt_drain, never left to a GC pass."""
    yield
    for w in QApplication.topLevelWidgets():
        t = getattr(w, "_poll", None)                  # the Co-op tab's 2 s status poll
        if t is not None:
            try:
                t.stop()
            except RuntimeError:
                pass
    qt_drain()


@pytest.fixture
def host(app):
    """A shown host carrying the REAL sheet at a dial setting, the way the app carries it (inherited). Held
    for the test's life (a dropped wrapper deletes the host and every child under test)."""
    made = []

    def _host(mode="mist", scale=100, *children, size=(420, 0)):
        h = QWidget()
        made.append(h)
        h.setStyleSheet(style.qss(pick_palette(mode), scale=scale))
        lay = QVBoxLayout(h)
        for w in children:
            lay.addWidget(w)
        h.resize(size[0], size[1] or 80 + 60 * len(children))
        h.show()
        app.processEvents()
        return h
    return _host


def _name(w) -> str:
    """What a screen reader asks for: the QAccessible NAME (a label with no name of its own reads its text)."""
    iface = QAccessible.queryAccessibleInterface(w)
    return "" if iface is None else (iface.text(QAccessible.Text.Name) or "")


def _rules(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [([s.strip() for s in sel.split(",")], body) for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css)]


def _decl(css, selector, prop):
    """The value the LAST rule naming ``selector`` gives ``prop`` (a ``background`` shorthand included)."""
    val = None
    for sels, body in _rules(css):
        if selector not in sels:
            continue
        for m in re.finditer(r"(?:^|;)\s*" + re.escape(prop) + r"\s*:\s*([^;]+)", body):
            val = m.group(1).strip()
    return val


def _inks(img, rect=None):
    rect = rect or img.rect()
    return {img.pixelColor(x, y).name() for x in range(rect.left(), rect.right() + 1)
            for y in range(rect.top(), rect.bottom() + 1)}


# =================================================================== Y1: the accent as TEXT
@pytest.mark.parametrize("mode", _MODES)
def test_the_accents_text_rung_clears_the_text_floor_on_every_ground(mode):
    """The token itself, from the palette: on the page, a panel and a card. Where the raw accent already
    clears (mist, dracula) it is the accent, unchanged -- the rung moves only what was sub-AA."""
    pal = theme.THEMES[mode]
    d = derive(dict(pal))
    for g in ("bg", "surface", "surface_2"):
        r = _contrast(d["accent_text"], d[g])
        assert r >= _TEXT, f"{mode}: accent_text {d['accent_text']} on {g} {d[g]} is {r:.2f}"
    if all(_contrast(pal["accent"], d[g]) >= _TEXT for g in ("bg", "surface", "surface_2")):
        assert d["accent_text"] == pal["accent"], f"{mode}: the rung moved an accent that already read"


_INKED_TEXT = (                                       # (the rule writing the words, the rule painting the ground)
    ('QPushButton#crumbLink', 'QWidget#crumbRow'),
    ('QToolButton#modeChip[state="update"]', 'QStatusBar'),
)


@pytest.mark.parametrize("mode", _MODES)
def test_the_crumb_link_and_the_update_chip_read_on_their_own_ground(mode):
    """Read from the sheet the palette renders: each rule's ink against the ground the widget is drawn on
    (the crumb row, the status bar). The raw accent measured 2.47 on nord's crumb row and status bar."""
    css = style.qss(theme.THEMES[mode])
    low = []
    for ink_sel, ground_sel in _INKED_TEXT:
        ink, ground = _decl(css, ink_sel, "color"), _decl(css, ground_sel, "background")
        assert ink and ink.startswith("#") and ground and ground.startswith("#"), (ink_sel, ink, ground)
        r = _contrast(ink, ground)
        if r < _TEXT:
            low.append(f"{ink_sel} {ink} on {ground_sel} {ground}: {r:.2f}")
    assert not low, f"{mode}: accent text below the {_TEXT} floor:\n" + "\n".join(low)


@pytest.mark.parametrize("mode", ["nord", "solarized-dark", "light"])
def test_a_rendered_crumb_link_wears_the_text_rung(app, mode):
    """A property is not a rendered colour: a real BreadcrumbBar on the crumb row, under the sheet. Its link
    -- the words and the type icon beside them -- paints the text rung and not one pixel of the raw accent
    (three palettes where the two differ)."""
    d = derive(dict(theme.THEMES[mode]))
    assert d["accent_text"] != d["accent"], "calibration: a palette where the rung moved"
    row = QWidget()
    row.setObjectName("crumbRow")
    row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    row.setStyleSheet(style.qss(theme.THEMES[mode]))
    lay = QVBoxLayout(row)
    bar = shell.BreadcrumbBar(theme.THEMES[mode])
    bar.set([bc.Crumb(bc.CAMPAIGN, "Stolen Ember", "@campaign"), bc.Crumb(bc.FIELD, "GLADE", "GLADE")])
    lay.addWidget(bar)
    row.resize(420, 60)
    row.show()
    app.processEvents()
    link = next(b for b in bar.findChildren(QWidget) if b.objectName() == "crumbLink" and b.isVisible())
    link.clearFocus()
    app.processEvents()
    inks = _inks(link.grab().toImage())
    assert d["accent_text"] in inks, f"{mode}: the crumb link paints none of the text rung"
    assert d["accent"] not in inks, f"{mode}: the crumb link still paints the raw accent"
    ground = row.grab().toImage().pixelColor(2, 2).name()
    assert ground == d["surface"], f"calibration: the crumb row is {ground}"
    assert _contrast(d["accent_text"], ground) >= _TEXT


@pytest.mark.parametrize("mode", ["nord", "solarized-dark"])
def test_a_rendered_update_chip_wears_the_text_rung(app, mode):
    """The version chip in its update state, on a real status bar under the sheet."""
    d = derive(dict(theme.THEMES[mode]))
    h = QWidget()
    h.setStyleSheet(style.qss(theme.THEMES[mode]))
    lay = QVBoxLayout(h)
    sb = QStatusBar()
    chip = QToolButton()
    chip.setObjectName("modeChip")
    chip.setText("v1.0  ·  update ▸")
    chip.setProperty("state", "update")
    sb.addPermanentWidget(chip)
    lay.addWidget(sb)
    h.resize(360, 60)
    h.show()
    app.processEvents()
    chip.clearFocus()                                  # the window hands focus to its one Tab stop: the FOCUS
    app.processEvents()                                # state (text ink + ring) is not the state under test
    assert not chip.hasFocus()
    inks = _inks(chip.grab().toImage())
    assert d["accent_text"] in inks and d["accent"] not in inks, f"{mode}: the update chip's ink is not the rung"
    assert sb.grab().toImage().pixelColor(4, sb.height() // 2).name() == d["surface"], "calibration: the bar"


# =================================================================== Y2: the box follows the dial
_SCALES = (100, 110, 125, 150)


def _indicator(control):
    opt = QStyleOptionButton()
    control.initStyleOption(opt)
    se = (QStyle.SubElement.SE_RadioButtonIndicator if isinstance(control, QRadioButton)
          else QStyle.SubElement.SE_CheckBoxIndicator)
    return control.style().subElementRect(se, opt, control)


@pytest.mark.parametrize("scale", _SCALES)
def test_the_box_grows_with_the_text_dial_and_keeps_the_target_row(host, scale):
    """Read back from Qt: the box the sheet gives a checkbox and a radio at each dial rung is the scaled box
    (plus its 1px border a side), it grows as the text does, and the clickable row stays >= 24px
    (WCAG 2.5.8) -- the box plus the control's 3px padding top and bottom."""
    cb, rb = QCheckBox("Option"), QRadioButton("Choice")
    host("mist", scale, cb, rb)
    box = style.indicator_box(scale)
    assert box >= 18 and abs(box - 18 * scale / 100) <= 1, f"{scale}%: a {box}px box is not the dial's"
    assert box % 2 == 0, "an odd box rounds a radio into a squircle"
    for c in (cb, rb):
        r = _indicator(c)
        assert (r.width(), r.height()) == (box + 2, box + 2), f"{scale}%: {type(c).__name__} box {r.width()}px"
        assert c.sizeHint().height() >= max(24, box + 2 + 2 * 3), f"{scale}%: the row is {c.sizeHint().height()}"
    if scale > 100:
        k = style.type_px("type_body", scale) / style.type_px("type_body", 100)
        assert box > style.indicator_box(100) and box / 18 == pytest.approx(k, abs=0.1), (
            f"{scale}%: the box grew {box / 18:.2f}x, the text {k:.2f}x")


@pytest.mark.parametrize("scale", _SCALES)
def test_a_radio_stays_a_circle_and_the_tick_fills_the_box(scale):
    css = style.qss(theme.MIST, scale=scale)
    box = style.indicator_box(scale)
    assert _decl(css, "QRadioButton::indicator", "width") == f"{box}px"
    assert _decl(css, "QRadioButton::indicator", "border-radius") == f"{box // 2}px", "the circle is half the box"
    url = re.search(r"QCheckBox::indicator:checked \{[^}]*image: url\(([^)]+)\)", css).group(1)
    svg = open(url, encoding="utf-8").read()
    assert f'width="{box - 2}"' in svg and f'height="{box - 2}"' in svg, "the tick is not drawn at the box's size"


def test_the_sheet_at_100_is_the_one_that_shipped():
    """At 100% the box is the 18px batch 7 fenced: the dial may only ever GROW it."""
    css = style.qss(theme.MIST)
    for sel in ("QCheckBox::indicator", "QRadioButton::indicator", "QListView::indicator"):
        assert _decl(css, sel, "width") == "18px" and _decl(css, sel, "height") == "18px", sel
    assert _decl(css, "QRadioButton::indicator", "border-radius") == "9px"


@pytest.mark.parametrize("scale", [100, 150])
def test_a_checkable_list_rows_box_grows_too(host, scale):
    """The same rule draws a list row's box (the region pickers, Save as prefab): measured from the
    rendered ring on the row's middle line -- its two vertical edges are the box plus its border."""
    d = derive(dict(theme.MIST))
    lw = QListWidget()
    it = QListWidgetItem("a region")
    it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
    it.setCheckState(Qt.CheckState.Unchecked)
    lw.addItem(it)
    host("mist", scale, lw, size=(420, 160))
    img = lw.viewport().grab().toImage()
    r = lw.visualItemRect(it)
    y = r.center().y()
    box = style.indicator_box(scale)
    xs = [x for x in range(r.left(), r.left() + box + 24) if img.pixelColor(x, y).name() == d["muted"]]
    assert xs, "calibration: no ring on the row"
    assert max(xs) - min(xs) + 1 == box + 2, f"{scale}%: the list box is {max(xs) - min(xs) + 1}px wide"


@pytest.mark.parametrize("kind", [QRadioButton, QCheckBox])
def test_an_options_caption_follows_its_controls_text_column(host, app, kind):
    """``widgets.option``: the consequence caption sits on the control's TEXT column, measured from the
    control at 100% (OPT_INDENT, 30px) -- and still there once the dial re-renders the sheet at 150%,
    where the bigger box moves the column right. A fixed 30px left the caption 10px under the box."""
    from PySide6.QtWidgets import QVBoxLayout as _V
    card = QWidget()
    lay = _V(card)
    rb = kind("Test slot 4003")
    widgets.option(rb, "Quick and reversible.", lay)
    h = host("mist", 100, card)
    cap = rb.description_label
    assert isinstance(cap, widgets.OptionCaption)
    col = widgets.option_indent(rb)
    assert col == widgets.OPT_INDENT, f"calibration: the 100% column is {col}"
    assert cap.contentsMargins().left() == col
    h.setStyleSheet(style.qss(pick_palette("mist"), scale=150))          # the dial, as the shell turns it
    app.processEvents()
    col150 = widgets.option_indent(rb)
    assert col150 > col, f"calibration: the 150% column did not move ({col150})"
    assert cap.contentsMargins().left() == col150, (
        f"the caption sits at {cap.contentsMargins().left()}px, the radio's words at {col150}px")
    assert cap.x() + cap.contentsMargins().left() == rb.x() + col150


def test_the_build_tabs_hand_built_caption_follows_its_radio_too(app, tmp_path):
    """The one caption built outside ``option()`` (Build to a folder: its radio is a field label) is an
    OptionCaption on that radio."""
    from ff9mapkit.workspace.builddoc import BuildDoc
    import inspect
    src = inspect.getsource(BuildDoc)
    assert "OPT_INDENT" not in src, "a caption is still pinned at the 100% column"
    assert "OptionCaption(self.rb_other" in src


# =================================================================== Y3: names that follow the text
def test_a_kv_value_is_named_by_its_live_text(app):
    """The value label sets no name of its own: a screen reader hears the value, and hears it change."""
    host = QWidget()
    lay = QVBoxLayout(host)
    val = widgets.kv("game", lay, widest="engine", mono=True)
    val.setText(r"C:\Games\FINAL FANTASY IX")
    assert val.accessibleName() == "", "the value still carries a name of its own, so a change is not announced"
    assert _name(val) == r"C:\Games\FINAL FANTASY IX", f"the value is spoken as {_name(val)!r}"
    val.setText("NOT FOUND — run Setup & health first")
    assert _name(val) == "NOT FOUND — run Setup & health first"
    assert _name(val.key_label) == "game" and val.key_label.accessibleName() == ""


def test_the_coop_tabs_this_pc_rows_say_their_values(app, tmp_path):
    """The call site: the Co-op tab's "This PC" rows (built by kv) on a machine with no game -- each value
    is spoken as what it says, not as its key."""
    from ff9mapkit.workspace.coopdoc import CoopDoc
    c = CoopDoc(pick_palette("dark"), tmp_path / "kit", run=lambda *a, **k: True)
    c._poll.stop()
    assert c.lbl_game.text().startswith("NOT FOUND"), "calibration: the no-game answer"
    for lab in (c.lbl_game, c.lbl_engine, c.lbl_session, c.lbl_bridge):
        assert _name(lab) == lab.text(), f"{lab.key_label.text()!r} is spoken as {_name(lab)!r}, says {lab.text()!r}"
    c.close()


def test_a_status_chip_keeps_its_kind_and_its_words_current(app):
    chip = widgets.status_chip("2 issues", "warn")
    assert isinstance(chip, widgets.StatusChip) and chip.property("role") == "chip"
    assert _name(chip) == "warn: 2 issues"
    chip.setText("3 issues")
    assert _name(chip) == "warn: 3 issues", "a re-said chip still announces its birth words"
    chip.setProperty("kind", "crit")
    assert _name(chip) == "crit: 3 issues", "a bare kind change left the name behind"
    chip.set_status("all clear", "good")
    assert (_name(chip), chip.property("kind")) == ("good: all clear", "good")
    empty = widgets.status_chip("", "info")
    assert _name(empty) == ""
    empty.setText("free site")
    assert _name(empty) == "info: free site", "a chip born empty never says its kind"


def test_the_world_tabs_selection_chip_speaks_its_status(app, tmp_path):
    """The call site that hand-rebuilt the name beside every setText (WorldDoc._set_chip) now spends the
    chip's own ``set_status``: the words, the tint and the spoken name move together."""
    from ff9mapkit.workspace.worlddoc import WorldDoc

    def _raise(explicit=None):
        raise config.ConfigError("no game in a test")

    doc = WorldDoc(pick_palette("dark"), game_path_fn=_raise)
    assert isinstance(doc.sel_chip, widgets.StatusChip)
    doc._set_chip("stale: run world-mirror", "warn")
    assert (_name(doc.sel_chip), doc.sel_chip.property("kind")) == ("warn: stale: run world-mirror", "warn")
    doc._set_chip("current", "good")
    assert _name(doc.sel_chip) == "good: current"
    doc.close()


# =================================================================== Y4: the stage's chips
def _stage(app, cls, raw, scale, size=(711, 236), mode="mist"):
    """A stage inside a host that carries the app's sheet (the chips' font comes from it)."""
    pal = pick_palette(mode)
    h = QWidget()
    h.setStyleSheet(style.qss(pal, scale=scale))
    lay = QVBoxLayout(h)
    lay.setContentsMargins(0, 0, 0, 0)
    c = cls(pal, scale=scale)
    lay.addWidget(c)
    h.resize(*size)
    h.show()
    app.processEvents()
    return h, c


@pytest.mark.parametrize("scale", [100, 150])
@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_the_stage_chips_are_the_caption_rung_not_body(app, scale, which):
    """Under the app's sheet (which out-ranked the old setFont), each chip's font is the caption rung at the
    dial -- the size of the stage's own names -- not the body rung the sheet's QWidget rule gives."""
    from ff9mapkit.workspace.behaviordoc import StageCanvas
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    _h, c = _stage(app, StageCanvas if which == "behavior" else CutsceneStage, demo_raw(), scale)
    cap, body = style.type_px("type_caption", scale), style.type_px("type_body", scale)
    assert cap < body, "calibration"
    for ch in (c._hint, c._compass, c._coords):
        ch.ensurePolished()
        assert ch.font().pixelSize() == cap, f"{which} {scale}%: {ch.text()[:14]!r} is {ch.font().pixelSize()}px"


def _label_boxes(c):
    out = []
    for lab in c._labels:
        b = c.mapFromScene(lab["anchor"].pos())
        p = lab["item"].pos()
        out.append((round(b.x() + p.x(), 1), round(b.y() + p.y(), 1)))
    return out


def test_a_resize_lets_the_names_renegotiate_against_the_chips(app):
    """A resize (the author drags the split) moves the corner chips against the names: the pass re-runs, so
    the names stand where a fresh pass at the new size puts them. Before, a name kept the tier it took at
    the old size -- under the compass or the zoom hint with a tier free (natively: 150% and 300%)."""
    from ff9mapkit.workspace.behaviordoc import StageCanvas
    raw = demo_raw()
    h, c = _stage(app, StageCanvas, raw, 150, size=(629, 181))
    c.set_edit(True)
    c.set_model(behaviorscan.stage_model(raw), behaviorscan.cast_model(raw)["units"][0]["name"], refit=True,
                handles=behaviorscan.stage_handles(raw))
    app.processEvents()
    c._fit()
    before = _label_boxes(c)
    moved = False
    for size in ((629, 222), (700, 400), (937, 477), (629, 181)):   # taller, roomier, bigger, back
        h.resize(*size)
        app.processEvents()
        after = [(t["item"].pos().x(), t["item"].pos().y()) for t in c._labels]
        c._decollide_labels()                                        # a fresh pass at this size
        fresh = [(t["item"].pos().x(), t["item"].pos().y()) for t in c._labels]
        assert after == fresh, f"at {size} the names kept tiers a fresh pass would not give them"
        moved = moved or _label_boxes(c) != before
    assert moved, "calibration: no resize here changed where a name stands"


_NATIVE_RESIZE_CHILD = r'''
import json, sys
from PySide6.QtCore import QRectF, Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
sys.path.insert(0, "tests")
from ff9mapkit.editor import theme
from ff9mapkit.workspace import behaviorscan as BS, style
from ff9mapkit.workspace.behaviordoc import StageCanvas
from ff9mapkit.workspace.shell import _apply_app_theme
from test_behaviordoc import demo_raw
pal = theme.pick_palette("mist")
_apply_app_theme(app, pal)
knot = {"player": {"spawn": [0, -400]},
        "npc": [{"name": f"guard_{i}", "pos": [100 + 40 * i, 100 + 30 * (i % 3)]} for i in range(8)],
        "behavior": {"unit": [{"npc": f"guard_{i}", "hp": 1, "branch": [{"do": {"hold_post": True}}]}
                              for i in range(8)]}}
edge = {"player": {"spawn": [0, 1500]}, "npc": [{"name": "sentry", "pos": [0, 3000]}],
        "behavior": {"unit": [{"npc": "sentry", "hp": 1, "branch": [
            {"do": {"patrol": [[0, 0], [0, 40], [40, 40]]}}]}]}}


def free_tier(c, lab, chips, vw, vh):
    gap = c._k(2)
    ground = []
    for a, r in c._markers:
        p = c.mapFromScene(a.pos())
        ground.append(QRectF(p.x() - r - gap, p.y() - r - gap, 2 * (r + gap), 2 * (r + gap)))
    for o in c._labels:
        if o is not lab:
            b = c.mapFromScene(o["anchor"].pos())
            br = o["item"].boundingRect()
            ground.append(QRectF(b.x() + o["item"].pos().x(), b.y() + o["item"].pos().y(), br.width(), br.height()))
    b = c.mapFromScene(lab["anchor"].pos())
    br = lab["item"].boundingRect()
    for dx, dy in c._label_tiers(lab, b.x(), br.width(), br.height(), vw):
        box = QRectF(b.x() + dx, b.y() + dy, br.width(), br.height())
        if box.top() < 1 or box.left() < 1 or box.right() > vw - 2 or box.bottom() > vh - 1:
            continue
        if not any(box.intersects(o) for o in ground) and not any(box.intersects(cr) for cr in chips):
            return (round(dx), round(dy))
    return None


bad, stuck, chip_px = [], [], {}
for name, raw in (("demo", demo_raw()), ("knot", knot), ("edge", edge)):
    for scale, w, h in ((100, 711, 236), (125, 670, 210), (150, 629, 181), (150, 700, 400), (250, 900, 500),
                        (300, 900, 500)):
        app.setStyleSheet(style.qss(pal, "comfortable", scale))
        c = StageCanvas(pal, scale=scale)
        c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        c.resize(w, h)
        c.show()
        app.processEvents()
        c.set_edit(True)
        c.set_model(BS.stage_model(raw), BS.cast_model(raw)["units"][0]["name"], refit=True,
                    handles=BS.stage_handles(raw))
        app.processEvents()
        c._fit()
        nw, nh = w + 37, (h - 23 if h > 250 else h + 41)        # the author drags the split
        c.resize(nw, nh)
        app.processEvents()
        vw, vh = c.viewport().width(), c.viewport().height()
        at = f"{name} {scale}% {w}x{h} -> {nw}x{nh}"
        chips = [QRectF(ch.geometry()) for ch in (c._compass, c._hint) if ch.isVisible()]
        chip_px[f"{scale}"] = c._compass.font().pixelSize()
        for lab in c._labels:
            b = c.mapFromScene(lab["anchor"].pos())
            t = lab["item"]
            br = t.boundingRect()
            r = QRectF(b.x() + t.pos().x(), b.y() + t.pos().y(), br.width(), br.height())
            if not (r.top() >= 0 and r.left() >= 0 and r.right() <= vw and r.bottom() <= vh):
                bad.append(f"{at}: {t.text()!r} is cut by the stage edge")
            if any(r.intersects(cr) for cr in chips):
                free = free_tier(c, lab, chips, vw, vh)
                (stuck if free is None else bad).append(
                    f"{at}: {t.text()!r} under a chip" + ("" if free is None else f" with a free tier at {free}"))
        c.hide()
        c.deleteLater()
        app.processEvents()
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "bad": bad, "stuck": stuck,
                  "chip_px": chip_px}))
'''


def _native(code):
    import ff9mapkit
    pkg_root = Path(ff9mapkit.__file__).resolve().parent.parent
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, timeout=300, env=env, cwd=str(pkg_root))
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    err = r.stderr.decode("utf-8", "replace")[-600:]
    if "QT-PLATFORM-UP" not in lines:
        pytest.skip(f"no native Qt platform here: {err}")
    assert r.returncode == 0, f"the measuring child crashed AFTER Qt came up:\n{err}"
    out = json.loads(lines[-1])
    if out["platform"] in ("offscreen", "minimal"):
        pytest.skip(f"no native font database ({out['platform']})")
    assert Path(out["file"]).resolve().is_relative_to(pkg_root)
    return out


def test_after_a_split_drag_no_name_sits_under_a_chip_with_a_tier_free_natively():
    """Measured with REAL fonts, after a resize: the demo field, an eight-post knot and a bottom-edge route,
    at 100/125/150/250/300% (the default window's stages and roomier ones), each stage dragged 37px wider and
    23px shorter or 41px taller. No name is cut by the stage edge, and a name under a chip has no free tier
    left. Before: at the base the drag left 'watchman', 'guard_3', 'patrol · sentry' under a chip with
    tiers free and cut 'guard_5' at the edge. (The chips are measured at the size they now draw.)"""
    out = _native(_NATIVE_RESIZE_CHILD)
    assert out["chip_px"] == {str(s): style.type_px("type_caption", s) for s in (100, 125, 150, 250, 300)}
    assert out["bad"] == [], "\n".join(out["bad"])


# =================================================================== Y5: the glued pairs' ground
def _ladder(app, mode, scale=100):
    from ff9mapkit.workspace.behaviordoc import LadderView
    lad = LadderView(pick_palette(mode))
    lad.setStyleSheet(style.qss(pick_palette(mode), scale=scale))
    lad.set_rows("watchman", [
        {"index": 1, "conds": ["active raider", "near raider 450"], "verb": "announce", "detail": "",
         "decos": [], "unconditional": False},
        {"index": 2, "conds": [], "verb": "patrol", "detail": "", "decos": [], "unconditional": True}])
    lad.resize(900, 300)
    lad.show()
    app.processEvents()
    return lad


@pytest.mark.parametrize("scale", [100, 150])
@pytest.mark.parametrize("mode", ["mist", "light", "nord"])
def test_a_glued_pair_sits_on_its_rows_own_ground(app, mode, scale):
    """Every glued pair ('AND' + its condition, the arrow + the verb), rendered under the sheet: the gap
    between its two parts is the CARD's fill (surface_2), not the page colour (bg) the universal QWidget
    rule painted behind it -- read from the pixels of the row, and from the mechanism (the box wears
    widgets.TRANSPARENT)."""
    d = derive(dict(theme.THEMES[mode]))
    assert d["bg"] != d["surface_2"], "calibration: the two grounds differ"
    lad = _ladder(app, mode, scale)
    boxes = [w for w in lad.findChildren(QWidget) if w.objectName() == "gluedPair"]
    assert len(boxes) == 3, f"calibration: two rows hold 3 glued pairs, found {len(boxes)}"
    for box in boxes:
        assert box.styleSheet() == widgets.TRANSPARENT, "the box is not the house's transparent container"
        frame = box.parentWidget()
        assert frame.property("role") == "card"
        a, b = [w for w in box.children() if isinstance(w, QWidget)][:2]
        img = frame.grab().toImage()
        gx = box.x() + (a.geometry().right() + b.geometry().left()) // 2     # the gap between the two parts
        for gy in (box.y() + 1, box.y() + box.height() // 2, box.y() + box.height() - 2):
            px = img.pixelColor(gx, gy).name()
            assert px == d["surface_2"], f"{mode} {scale}%: a glued pair stands on {px}, not the card's {d['surface_2']}"
    lad.close()


def test_the_branch_row_is_still_one_spoken_branch(app):
    """The glue is layout only: the row still names itself once, and the arrow is still painted, not said."""
    lad = _ladder(app, "mist")
    rows = [w for w in lad.findChildren(QWidget) if w.property("role") == "card"]
    assert [_name(r) for r in rows] == ["branch 1: active raider and near raider 450 then announce",
                                        "branch 2: always then patrol"]
    assert not [lb for lb in lad.findChildren(QLabel) if _name(lb).strip() in ("→", "->")]
    lad.close()
