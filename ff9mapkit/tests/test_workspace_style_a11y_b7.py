"""Style and accessibility fences, batch 7 (GUI audit, lane style_a11y).

* S1 -- an UNCHECKED checkbox / radio / list-row box is a 1px ring and nothing else, so the ring is a
  non-text graphic and owes the 3.0 floor against its own fill and the ground around it. It wore the
  divider token (1.17-1.73 in every palette). Measured from the palette per selector AND from the rendered
  pixels, in all 8 palettes; a disabled box still looks different from an enabled one.
* S2 -- ``role_label`` / ``notice`` / ``caption`` no longer freeze the screen-reader name at the first
  text (Qt reads, and announces, the live text only while the name is empty); a decorative empty-state
  glyph is painted, so it is no longer announced as "white diamond". Read through ``QAccessible``, the
  thing a screen reader asks -- never ``accessibleName()``, which said "" the whole time the glyph was
  being announced.
* S3 -- a combo's drop-down and a spin box's steppers are themed: the drop-down area is the field's own
  fill (no Fusion bevel cutting the radius), every arrow is a chevron in the muted ink, and the boxes grow
  with the text dial (read back from Qt's own sub-control rects).
* S4 -- a checkable list row's box wears the theme (the ring and the fill of a checkbox), and a disabled
  row's words are muted, not the full text ink (the Save as prefab steps, the region pickers).
* S5 -- a caller's width on a ``Prose`` is its measure: the navigator's 150..240 teach line follows the
  dial (240 -> 300 at 125%) instead of being overwritten by the constructor's 380 (-> 475).
* S6 -- a breadcrumb ancestor shows the focus ring (no widget sheet left to out-rank the app's).
* S7 -- the version chip is a button: Tab reaches it, the left button and Space open it (no other mouse
  button), it has a spoken name, a focus ring, and its update state is the app sheet's.
* S8 -- the shared-flags table is a well with an edge and a focus ring, through the real dialog.

Offscreen: colour proofs hold there (the font DB is stubbed, colour is not); the only geometry asserted is
what the sheet pins in px (a sub-control box), never a text width. Every Workspace is built against the
root conftest's prefs pin plus ``prefs._path`` below, and the install lookup answers "no game"
(``_no_real_install``, the shape of tests/test_worldforest.py's pin). No dialog execs: the one real dialog
is answered through shell's ``QDialog`` name.
"""
from __future__ import annotations

import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPoint, Qt                                  # noqa: E402
from PySide6.QtGui import QAccessible, QColor                                  # noqa: E402
from PySide6.QtTest import QTest                                               # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QApplication, QCheckBox,       # noqa: E402
                               QComboBox, QDialog, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QRadioButton, QSpinBox, QStyle, QStyleOptionComboBox,
                               QStyleOptionSpinBox, QTableWidget, QVBoxLayout, QWidget)

from ff9mapkit import __version__, config, prefs                               # noqa: E402
from ff9mapkit.editor import breadcrumb as bc                                  # noqa: E402
from ff9mapkit.editor import theme                                             # noqa: E402
from ff9mapkit.editor.theme import _contrast, derive, pick_palette             # noqa: E402
from ff9mapkit.workspace import anim, shell, style, widgets                    # noqa: E402

_FLOOR = 3.0                                          # WCAG 1.4.11, non-text
_MODES = list(theme.THEMES)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup a Workspace makes answers "no game"."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


def test_no_test_here_finds_the_real_install():
    with pytest.raises(config.ConfigError):
        config.find_game_path()


@pytest.fixture
def make_win(app, tmp_path, monkeypatch, qt_drain):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    made = []

    def _make(mode="mist"):
        w = shell.Workspace(pick_palette(mode))
        w.resize(1280, 820)
        made.append(w)
        return w

    yield _make
    for w in made:
        w.close()
    qt_drain()


@pytest.fixture
def host(app, qt_drain):
    """A shown host carrying the REAL sheet, the way the app carries it (on an ancestor, inherited)."""
    made = []

    def _host(mode="mist", scale=100, *widgets_):
        h = QWidget()
        h.setStyleSheet(style.qss(pick_palette(mode), scale=scale))
        lay = QVBoxLayout(h)
        for w in widgets_:
            lay.addWidget(w)
        h.resize(360, 80 + 60 * len(widgets_))
        h.show()
        app.processEvents()
        made.append(h)
        return h

    yield _host
    for h in made:
        h.close()
    qt_drain()


def _name(w) -> str:
    """What a screen reader asks for: the QAccessible NAME (a label with no name set reads its text)."""
    iface = QAccessible.queryAccessibleInterface(w)
    return "" if iface is None else (iface.text(QAccessible.Text.Name) or "")


def _hex(img, x, y) -> str:
    return img.pixelColor(x, y).name()


# ------------------------------------------------------------------ reading the sheet's own rules
def _rules(css):
    """``[(selectors, body)]`` in source order, comments stripped."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [([s.strip() for s in sel.split(",")], body) for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css)]


def _decl(css, selector, prop):
    """The value the LAST rule naming ``selector`` gives ``prop`` (``border`` -> its colour word)."""
    val = None
    for sels, body in _rules(css):
        if selector not in sels:
            continue
        for m in re.finditer(r"(?:^|;)\s*" + re.escape(prop) + r"\s*:\s*([^;]+)", body):
            val = m.group(1).strip()
    return val


# =================================================================== S1: the unchecked ring
_INDICATORS = ("QCheckBox::indicator", "QRadioButton::indicator", "QListView::indicator")


@pytest.mark.parametrize("mode", _MODES)
def test_an_unchecked_ring_clears_the_non_text_floor(mode):
    """The ring, at rest AND under the pointer, against the fill inside it and each ground a control sits
    on (the page, a pane, a card), read from the sheet the palette renders -- for the three indicators."""
    pal = theme.THEMES[mode]
    d = derive(dict(pal))
    css = style.qss(pal)
    grounds = {k: d[k] for k in ("bg", "surface", "surface_2")}
    low = []
    for sel in _INDICATORS:
        fill = _decl(css, sel, "background")
        assert fill and fill.startswith("#"), f"{mode}: {sel} has no fill of its own"
        for state in ("", ":hover"):
            border = _decl(css, sel + state, "border")
            assert border, f"{mode}: {sel}{state} draws no ring"
            ring = border.split()[-1]
            for gname, g in {**grounds, "its fill": fill}.items():
                r = _contrast(ring, g)
                if r < _FLOOR:
                    low.append(f"{sel}{state} {ring} on {gname} {g}: {r:.2f}")
    assert not low, f"{mode}: an unchecked ring below the {_FLOOR} non-text floor:\n" + "\n".join(low)


def _ring_scan(img, y):
    """Walk the row ``y`` from the left: the ground, the ring (the first pixels that are not the ground --
    the strongest of the first two, since a circle's edge may blend into its first pixel), and the box's
    fill four pixels in."""
    ground = img.pixelColor(0, y).name()
    for x in range(1, img.width() - 4):
        if img.pixelColor(x, y).name() != ground:
            ring = max((img.pixelColor(x + i, y).name() for i in (0, 1)), key=lambda c: _contrast(c, ground))
            return ground, ring, img.pixelColor(x + 4, y).name()
    raise AssertionError("no ring found on the row")


@pytest.mark.parametrize("mode", _MODES)
def test_the_rendered_ring_clears_the_floor_and_a_disabled_box_still_differs(host, mode):
    """A property is not a rendered colour: measured from the pixels of a real unchecked checkbox and
    radio under the sheet. And a DISABLED box must not look like an enabled one -- the disabled ring
    stepped down to the divider ink when the enabled ring took muted."""
    boxes = [QCheckBox("Option"), QRadioButton("Choice"), QCheckBox("Off")]
    boxes[2].setEnabled(False)
    h = host(mode, 100, *boxes)
    measured = {}
    for b in boxes:
        b.clearFocus()                                  # the window hands focus to the first box: the
        QApplication.processEvents()                    # FOCUS ring is not the ring under test
        assert not b.hasFocus()
        img = h.grab(b.geometry()).toImage()            # from the host: a box has no ground of its own
        measured[b.text()] = _ring_scan(img, img.height() // 2)
    for label in ("Option", "Choice"):
        ground, ring, fill = measured[label]
        assert _contrast(ring, ground) >= _FLOOR, f"{mode} {label}: ring {ring} on ground {ground}"
        assert _contrast(ring, fill) >= _FLOOR, f"{mode} {label}: ring {ring} on its fill {fill}"
    assert measured["Off"][1] != measured["Option"][1], (
        f"{mode}: a disabled box draws the same ring as an enabled one ({measured['Off'][1]})")


# =================================================================== S2: names that follow the text
@pytest.mark.parametrize("factory", ["role_label", "notice", "caption"])
def test_a_status_label_names_its_live_text(app, factory):
    """Each of the three factories, built with one text and re-said with another: the screen-reader name
    is the NEW text (Qt fires the name-change event only for a label with no name of its own)."""
    lab = getattr(widgets, factory)("Pick a sound, then press Play.")
    lab.setText("No audio for this sound — nothing to play")
    assert lab.accessibleName() == "", f"{factory} still sets a name of its own, so Qt announces no change"
    assert _name(lab) == "No audio for this sound — nothing to play"


def test_the_sounds_note_announces_a_play_error(app, tmp_path, qt_drain):
    """The audit's trigger, at its real call site: the Sounds tab's note (built by ``notice``) re-said by
    the tab's own ``_say`` after a failed Play. Built on tripwire seams -- building the tab reads nothing."""
    from ff9mapkit.workspace.soundsdoc import SoundsDoc

    def _trip(*a, **k):
        raise AssertionError("the Sounds tab reached for I/O in a test that gave it none")

    doc = SoundsDoc(pick_palette("dark"), tmp_path / "kit", run=_trip, catalog_fn=_trip, audio_fn=_trip,
                    player_factory=_trip, mod_fn=_trip, names_path=tmp_path / "names.toml")
    first = _name(doc.note)
    doc._say("No audio for this sound — the file could not be read", "warn")
    assert _name(doc.note) == "No audio for this sound — the file could not be read", (
        f"the note still says {first!r} to a screen reader")
    doc.close()
    qt_drain()


def _glyph(w):
    return next(lb for lb in w.findChildren(QLabel) if lb.property("role") == "empty_glyph")


def test_a_decorative_glyph_is_not_announced_and_is_still_drawn(host):
    """The text glyph of an empty state is not read out by its Unicode name -- and it still PAINTS (in the
    role's ink, at a size that holds it), or the fix would be deleting the mark."""
    w = widgets.empty_state("◇", "Nothing open yet", teach="Open a field to begin.")
    host("mist", 100, w)
    g = _glyph(w)
    assert _name(g) == "", f"the decorative glyph is announced as {_name(g)!r}"
    assert g.sizeHint().width() > 0 and g.sizeHint().height() > 0
    img = g.grab().toImage()
    ink = derive(dict(theme.MIST))["text_subtle"]           # QLabel[role="empty_glyph"]'s colour
    inked = sum(_hex(img, x, y) == ink for x in range(img.width()) for y in range(img.height()))
    assert inked > 0, "the glyph paints nothing"


def test_an_icon_glyph_stays_silent_too(app):
    from PySide6.QtGui import QPixmap
    pm = QPixmap(8, 8)
    pm.fill(QColor("#808080"))
    assert _name(_glyph(widgets.empty_state("", "No battle map open", icon_pixmap=pm))) == ""


# =================================================================== S3: combo + spin sub-controls
def _combo_arrow(combo):
    opt = QStyleOptionComboBox()
    combo.initStyleOption(opt)
    return combo.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, opt,
                                        QStyle.SubControl.SC_ComboBoxArrow, combo)


def _spin_rect(spin, sc):
    opt = QStyleOptionSpinBox()
    spin.initStyleOption(opt)
    return spin.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, opt, sc, spin)


def _inked(img, rect, hexes):
    return sum(_hex(img, x, y) in hexes for x in range(rect.left(), rect.right() + 1)
               for y in range(rect.top(), rect.bottom() + 1))


@pytest.mark.parametrize("mode", ["mist", "light"])
@pytest.mark.parametrize("scale", [100, 150])
def test_the_drop_down_is_the_fields_own_ground_with_a_themed_chevron(host, mode, scale):
    d = derive(dict(theme.THEMES[mode]))
    combo = QComboBox()
    combo.addItems(["Mist (FF9)", "Light"])
    host(mode, scale, combo)
    r = _combo_arrow(combo)
    assert r.width() == style.scale_px(style.DROP_W, scale), f"drop-down box {r.width()}px at {scale}%"
    img = combo.grab().toImage()
    top = _hex(img, r.center().x(), r.top() + 2)
    assert top == d["field"], f"{mode} {scale}%: the drop-down paints {top}, not the field {d['field']}"
    assert _inked(img, r, {d["muted"]}) > 0, f"{mode} {scale}%: no muted chevron in the drop-down"


@pytest.mark.parametrize("mode", ["mist", "light"])
@pytest.mark.parametrize("scale", [100, 150])
def test_the_steppers_are_themed_and_follow_the_dial(host, mode, scale):
    d = derive(dict(theme.THEMES[mode]))
    spin = QSpinBox()
    spin.setRange(0, 10)
    spin.setValue(5)                                  # both steppers live: neither is at its limit
    host(mode, scale, spin)
    img = spin.grab().toImage()
    for sc in (QStyle.SubControl.SC_SpinBoxUp, QStyle.SubControl.SC_SpinBoxDown):
        r = _spin_rect(spin, sc)
        assert r.width() == style.scale_px(style.SPIN_BTN_W, scale), f"{sc} {r.width()}px at {scale}%"
        assert _inked(img, r, {d["muted"]}) > 0, f"{mode} {scale}%: no muted chevron on {sc}"
        assert _hex(img, r.center().x(), r.center().y()) in (d["field"], d["muted"]) or \
            _inked(img, r, {d["field"]}) > r.width(), f"{mode}: {sc} is not on the field's ground"


def test_the_chevron_art_is_drawn_at_the_dials_size():
    for scale in (100, 125, 150):
        css = style.qss(theme.MIST, scale=scale)
        url = re.search(r"QComboBox::down-arrow \{ image: url\(([^)]+)\)", css).group(1)
        svg = open(url, encoding="utf-8").read()
        assert f'width="{style.scale_px(style.CHEVRON_W, scale)}"' in svg
        assert derive(dict(theme.MIST))["muted"] in svg


# =================================================================== S4: list rows
_PREFAB_STEPS = [{"row": {"table": "sink"}, "label": "sink at 412, -230"},
                 {"row": {"table": "island", "ground": "desert"}, "label": "island r60 seed 5 at 672, -608"},
                 {"row": {"table": "mountain"}, "label": "mountain 19,3 at 664, -604, turned 90"}]


@pytest.mark.parametrize("mode", ["mist", "light", "dracula"])
def test_a_checkable_list_rows_box_wears_the_theme(app, host, mode):
    """The region pickers' list (``widgets.region_catalog_list``: every row checkable, a region already in
    the arc checkable AND disabled). An enabled row's box is the checkbox's ring on the field; a disabled
    row's box is the disabled ring on the page colour, and its words are muted, not the full text ink."""
    from types import SimpleNamespace as NS
    d = derive(dict(theme.THEMES[mode]))
    arcs = NS(arcs=[NS(key="a", name="Dali", seed=100, members=[], note=""),
                    NS(key="b", name="Lindblum", seed=200, members=[], note="")])
    lw = widgets.region_catalog_list(arcs, exclude={"b"})
    host(mode, 100, lw)
    img = lw.viewport().grab().toImage()
    on, off = lw.visualItemRect(lw.item(0)), lw.visualItemRect(lw.item(1))
    _g, ring, fill = _ring_scan(img.copy(on.adjusted(4, 0, 0, 0)), on.height() // 2)
    assert (ring, fill) == (d["muted"], d["field"]), f"{mode}: an enabled list box draws {ring} on {fill}"
    _g, dring, dfill = _ring_scan(img.copy(off.adjusted(4, 0, 0, 0)), off.height() // 2)
    assert (dring, dfill) == (d["border"], d["bg"]), f"{mode}: the disabled list box draws {dring} on {dfill}"
    words = off.adjusted(off.height() + 8, 0, 0, 0)       # past the box: the row's text
    assert _inked(img, words, {d["text"]}) == 0, f"{mode}: the disabled row's words are in the full text ink"
    assert _inked(img, words, {d["muted"]}) > 0, f"{mode}: the disabled row's words are not muted"


@pytest.mark.parametrize("mode", ["mist", "light", "dracula"])
def test_a_greyed_prefab_step_reads_as_greyed(app, qt_drain, mode):
    """The audit's trigger, through the real dialog (Save as prefab, shown, never exec'd): the sink step
    is a disabled row, and not one pixel of its words is in the full text ink; an enabled step's are."""
    from ff9mapkit.workspace.worldprefabsave import SavePrefabDialog
    d = derive(dict(theme.THEMES[mode]))
    dlg = SavePrefabDialog(_PREFAB_STEPS, taken=())
    dlg.setStyleSheet(style.qss(theme.THEMES[mode]))   # the sheet the app's window hands its dialogs
    lw = dlg.list
    dlg.show()
    QApplication.processEvents()
    img = lw.viewport().grab().toImage()
    sink, live = lw.visualItemRect(lw.item(0)), lw.visualItemRect(lw.item(2))
    assert not (lw.item(0).flags() & Qt.ItemFlag.ItemIsEnabled), "calibration: the sink step is the disabled row"
    assert _inked(img, sink, {d["text"]}) == 0, f"{mode}: the greyed step's words are in the full text ink"
    assert _inked(img, sink, {d["muted"]}) > 0, f"{mode}: the greyed step's words are not muted"
    assert _inked(img, live.adjusted(live.height() + 8, 0, 0, 0), {d["text"]}) > 0, (
        "calibration: an enabled step's words ARE in the text ink")
    dlg.close()
    qt_drain()


# =================================================================== S5: a caller's measure
def _teach(w):
    return next(lb for lb in w.findChildren(widgets.Prose))


@pytest.mark.parametrize("scale", [100, 125, 150])
def test_a_callers_measure_follows_the_dial(host, scale):
    """The navigator's 150..240 teach line, read back at the dial: the cap and the floor both scale by the
    font the caption actually wears (read from the label, not assumed)."""
    w = widgets.empty_state("◇", "Nothing open yet", teach="Open a journey, campaign, or field.",
                            teach_width=(150, 240))
    host("mist", scale, w)
    t = _teach(w)
    k = t.font().pixelSize() / style.type_px("type_caption", 100)
    assert t.font().pixelSize() == style.type_px("type_caption", scale), "calibration: the sheet reached it"
    assert t.maximumWidth() == int(240 * k + 0.5), f"{scale}%: the caller's 240 became {t.maximumWidth()}"
    assert t.minimumWidth() == int(150 * k + 0.5), f"{scale}%: the caller's 150 floor is {t.minimumWidth()}"


def test_a_prose_without_a_caller_width_keeps_its_own_measure(host):
    c = widgets.caption("A hint.")
    host("mist", 150, c)
    k = c.font().pixelSize() / style.type_px("type_caption", 100)
    assert c.maximumWidth() == int(widgets.CAPTION_W * k + 0.5)


def test_the_navigator_teach_line_and_glyph_at_their_call_site(app, make_win):
    """The shell's own empty navigator: at 125% the teach line is 300px (240 * 1.25), not 475, and its
    glyph says nothing to a screen reader."""
    w = make_win()
    w._apply_text_scale(125)
    w.show()
    app.processEvents()
    t = _teach(w._nav_empty)
    t.ensurePolished()                                # the pane may be hidden on Home: polish it anyway
    k = t.font().pixelSize() / style.type_px("type_caption", 100)
    assert k == 1.25
    assert t.maximumWidth() == 300, f"the navigator's teach line is capped at {t.maximumWidth()}px"
    assert _name(_glyph(w._nav_empty)) == ""


# =================================================================== S6: the breadcrumb's ring
def _state_delta(app, w, on, off):
    off(w)
    app.processEvents()
    rest = w.grab().toImage()
    on(w)
    app.processEvents()
    after = w.grab().toImage()
    off(w)
    app.processEvents()
    return rest, after


@pytest.mark.parametrize("mode", ["mist", "nord", "solarized-light"])
def test_a_breadcrumb_ancestor_shows_where_the_keyboard_is(app, host, mode):
    d = derive(dict(theme.THEMES[mode]))
    bar = shell.BreadcrumbBar(theme.THEMES[mode])
    bar.set([bc.Crumb(bc.CAMPAIGN, "Stolen Ember", "@campaign"), bc.Crumb(bc.FIELD, "GLADE", "GLADE"),
             bc.Crumb(bc.OBJECT, "npc 0", "npc:0")])
    host(mode, 100, bar)
    links = [b for b in bar.findChildren(QPushButton) if b.isVisible()]
    assert len(links) == 2, "the two ancestors are the links"
    for b in links:
        assert b.objectName() == "crumbLink" and b.styleSheet() == "", "a widget sheet out-ranks the app's ring"
        rest, after = _state_delta(app, b, lambda x: x.setFocus(), lambda x: x.clearFocus())
        y = rest.height() // 2
        assert _hex(after, 0, y) == d["focus"], f"{mode}: a focused crumb's edge is {_hex(after, 0, y)}"
        assert _hex(rest, 0, y) != d["focus"], f"{mode}: the ring shows at rest"
        rest, after = _state_delta(app, b, lambda x: x.setDown(True), lambda x: x.setDown(False))
        assert rest != after, f"{mode}: a crumb shows nothing when pressed"


def test_the_crumb_box_did_not_move(app, host):
    """The reserved transparent border is paid for by the padding: the new box is the old box."""
    old = QPushButton("Stolen Ember")
    old.setStyleSheet("border:none;background:transparent;padding:2px 4px;")
    new = QPushButton("Stolen Ember")
    new.setObjectName("crumbLink")
    host("mist", 100, old, new)
    assert new.sizeHint() == old.sizeHint()


# =================================================================== S7: the version chip
def test_the_version_chip_is_a_named_keyboard_button(app, make_win, monkeypatch):
    opened = []
    monkeypatch.setattr(shell.Workspace, "_open_update_dialog", lambda self: opened.append(1))
    w = make_win()
    w.show()
    app.processEvents()
    chip = w.version_label
    assert isinstance(chip, QAbstractButton), "the version chip is a mouse-only label"
    assert chip.focusPolicy() & Qt.FocusPolicy.TabFocus, "Tab cannot reach the version chip"
    assert chip.styleSheet() == "", "a widget sheet out-ranks the chip tier's focus ring"
    assert __version__ in _name(chip) and "update" in _name(chip), f"spoken as {_name(chip)!r}"
    QTest.mouseClick(chip, Qt.MouseButton.RightButton)
    QTest.mouseClick(chip, Qt.MouseButton.MiddleButton)
    assert opened == [], "a right or middle click opened the update dialog"
    QTest.mouseClick(chip, Qt.MouseButton.LeftButton)
    chip.setFocus()
    QTest.keyClick(chip, Qt.Key.Key_Space)
    assert opened == [1, 1], "the left button and Space open the update dialog"
    rest, after = _state_delta(app, chip, lambda x: x.setFocus(), lambda x: x.clearFocus())
    focus = derive(dict(w.pal))["focus"]
    assert _hex(after, 0, after.height() // 2) == focus, "a focused version chip shows no ring"
    # an update lights it from the app sheet, and the name says so
    w._on_update_result({"current": __version__, "latest": "9.9.9", "ok": True, "newer": True}, manual=False)
    app.processEvents()
    assert chip.property("state") == "update" and "9.9.9" in _name(chip)
    lit = chip.grab().toImage()
    accent = derive(dict(w.pal))["accent"]
    assert _inked(lit, lit.rect(), {accent}) > 0, "the update state does not light the chip"


def test_the_version_chip_follows_a_theme_switch(app, make_win):
    """The chip's ink is the app sheet's, so a live retheme moves it with no inline sheet to re-tint."""
    w = make_win("dark")
    w.show()
    app.processEvents()
    for mode in ("nord", "solarized-light"):
        w.retheme(pick_palette(mode))
        app.processEvents()
        img = w.version_label.grab().toImage()
        assert _inked(img, img.rect(), {derive(dict(theme.THEMES[mode]))["muted"]}) > 0, mode


# =================================================================== S8: the shared-flags table
def test_the_shared_flags_table_is_a_well_with_a_ring(app, make_win, monkeypatch):
    """Through the real dialog (``_edit_shared_flags``), answered by shell's ``QDialog`` name: at rest the
    table's left edge is the border token on a surface fill; focused, the edge is the focus colour."""
    seen = {}

    class _Probe(QDialog):
        def exec(self):
            tbl = self.findChild(QTableWidget)
            self.show()
            app.processEvents()
            rest, after = _state_delta(app, tbl, lambda x: x.setFocus(), lambda x: x.clearFocus())
            y = rest.height() // 2
            # the fill under the last row, at the right (the vertical header owns the left)
            seen.update(rest=_hex(rest, 0, y), fill=_hex(rest, rest.width() - 12, rest.height() - 6),
                        focus=_hex(after, 0, y))
            return int(QDialog.DialogCode.Rejected)

    monkeypatch.setattr(shell, "QDialog", _Probe)
    w = make_win("mist")
    w.show()
    app.processEvents()
    assert w._edit_shared_flags("Campaign flags", [{"name": "bridge_open", "index": 8712}]) is None
    d = derive(dict(theme.MIST))
    assert seen["focus"] == d["focus"], f"a focused table's edge is {seen['focus']}, not the focus ring"
    assert seen["rest"] == d["border"], f"the table's resting edge is {seen['rest']}"
    assert seen["fill"] == d["surface"], f"the table's well is {seen['fill']}"
