"""Five rendering defects of the field editor, each MEASURED on the real surface before it was fixed.

A review round rendered the Editor through ``tools/gui_snap.py`` and read the PNGs. Five things on screen
were wrong, and every one of them had a correct mechanism sitting next to it:

1. THE INSPECTOR CLIPPED A LONG TITLE. The title was a plain single-line QLabel, so its full text was the
   pane's minimum width; under a widgetResizable scroll host with the h-bar off that is a CLIP of the whole
   card (measured: a 238px viewport holding 391px of content). ``[[surface]]`` rows have no name, so their
   label is a sentence -- the first rows long enough to trip it.
2. AN ERROR NOTICE CRUSHED ANOTHER ROW. QFormLayout keeps ONE per-row height array for TWO cached widths
   (the real width and its own size-hint width). A size-hint query between the height query and the
   arrangement leaves the array sized for the wrong width; the rows then sum to more than the form was
   given, and ``qGeomCalc`` takes the whole shortfall from the BIGGEST row (measured: the dialogue row's
   preview panel 120px -> 64px, its fixed 74px box overflowing). Showing a notice is what re-orders the
   queries.
3. THE SELECTED TREE ROW WORE TWO RAILS. Qt paints a tree row's indent as its own panel with the
   ``::item`` rule, so the rail (and the rounded corners) were drawn once at the row's edge and once at
   the item's.
4. THE TOOLBAR DROPPED AN ELLIPSIS. A toolbar button shows its action's ``iconText``, which Qt derives
   by stripping a trailing ellipsis -- "Open Save…" rendered as "Open Save", beside Close and Save All.
5. THE CUTSCENE SUMMARY FLOATED. Its page ended with no stretch, so the spare height was spread BETWEEN
   its three widgets.

Relations and colours only (a row is at least as tall as it asks; one run of the rail colour; no gap
wider than the layout's own spacing), never an absolute width -- so offscreen is sound here.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtGui import QColor                                                  # noqa: E402
from PySide6.QtWidgets import (QApplication, QFormLayout, QLabel, QLineEdit,     # noqa: E402
                               QPlainTextEdit, QToolButton)

from ff9mapkit.editor import theme                                                # noqa: E402
from ff9mapkit.workspace import anim                                              # noqa: E402

_M = "T"                                              # open_field keys the member by its [field] NAME
_LONG_WORD = "Bartholomew_the_extraordinarily_long_named_gatekeeper_of_the_northern_gate"
_TOML = (
    '[field]\nname = "T"\nid = 30100\narea = 11\n\n'
    '[[npc]]\nname = "bob"\npreset = "vivi"\ndialogue = "hi there"\npos = [0, 0]\n\n'
    f'[[npc]]\nname = "{_LONG_WORD}"\npreset = "vivi"\n\n'
    # no name: the tree, the breadcrumb and the Inspector title all wear the row's SUMMARY sentence
    '[[surface]]\nfootstep = "alt"\nblocks = "player"\nfloor = 0\n'
    'zone = [[-600, -1200], [600, -1200], [600, -400], [-600, -400]]\n\n'
    '[cutscene]\nonce = true\nsteps = [\n  { say = "The hut is silent..." },\n  { wait = 30 },\n]\n'
)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)                           # a test that leaves motion on strands real animations
    pal = pick_palette("dark")
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1900, 1300)                              # room to spare: the gap + clip claims need SLACK to exist
    w.show()
    p = tmp_path / "T.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    assert w.open_field(str(p))
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    yield w
    w.close()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _select(win, app, key):
    """Select a tree row the way the shipped jumps do (group header first, so its children exist)."""
    win._goto_tree_section(_M, key.split(":")[0])
    if ":" in key:
        win._select_object(_M, key)
    _pump(app)
    return win.tree.currentItem()


# ------------------------------------------------------------------ 1. the Inspector never clips its card
@pytest.mark.parametrize("key, why", [
    ("surface:0", "a nameless row's summary SENTENCE"),
    ("npc:1", "one unbreakable word -- word wrap alone cannot break it"),
])
def test_a_long_inspector_card_never_floors_the_pane(win, app, key, why):
    """What the card SAYS contributes nothing to the pane's minimum width: the floor under the long
    row equals the floor under a three-letter one. (A floor above the viewport is the clip.)

    Title AND body: the body repeats the name, so an unbreakable one floors the pane a second time
    from there -- its own ``setMinimumWidth(0)`` never could stop that (a minimum of 0 is the default;
    it is the minimumSizeHint the layout honours)."""
    sc = win._insp_scroll
    _select(win, app, "npc:0")
    floor_short = sc.widget().minimumSizeHint().width()
    _select(win, app, key)
    assert len(win.insp_title.text()) > 40, f"the fixture's title is not long ({why}) -- fence void"
    floor_long = sc.widget().minimumSizeHint().width()
    assert floor_long == floor_short, (
        f"{why}: the card raised the Inspector's floor {floor_short} -> {floor_long}px; past the "
        f"viewport that is a clip of the whole card, not a scrollbar (the h-bar is off)")


@pytest.mark.parametrize("key", ["surface:0", "npc:1"])
def test_the_inspector_card_fits_its_viewport(win, app, key):
    """End to end, on the real pane: content no wider than the viewport that shows it."""
    _select(win, app, key)
    sc = win._insp_scroll
    assert sc.viewport().width() > 120, "the pane must be OPEN -- a collapsed one passes vacuously"
    assert sc.widget().width() <= sc.viewport().width(), (
        f"the Inspector lays out {sc.widget().width()}px of card in a {sc.viewport().width()}px viewport")


# ------------------------------------------------------- 2. a notice never takes height from another row
def _form(win):
    """The form mounted NOW: the one still in the document layout. ``doc_host.findChildren`` also returns
    the previous page's widgets -- ``deleteLater`` is deferred, and nothing in a test delivers it -- so a
    search over the host reads a form that is no longer on screen."""
    lay = win.doc_host_lay
    forms_ = [lay.itemAt(i).widget() for i in range(lay.count())
              if lay.itemAt(i).widget() is not None and isinstance(lay.itemAt(i).widget().layout(), QFormLayout)]
    assert len(forms_) == 1, f"expected ONE mounted form in the document layout, found {len(forms_)}"
    return forms_[0]


def _form_rows(win):
    """``[(label, field_box)]`` of the mounted form's top-level QFormLayout."""
    fl = _form(win).layout()
    rows = []
    for r in range(fl.rowCount()):
        fi, li = fl.itemAt(r, QFormLayout.ItemRole.FieldRole), fl.itemAt(r, QFormLayout.ItemRole.LabelRole)
        if fi is None or fi.widget() is None or li is None or li.widget() is None:
            continue
        lab = li.widget()
        ql = lab if isinstance(lab, QLabel) else next(iter(lab.findChildren(QLabel)), None)
        rows.append((ql.text() if ql is not None else "?", fi.widget()))
    return rows


def _need(box):
    lay = box.layout()
    return lay.totalHeightForWidth(box.width()) if lay.hasHeightForWidth() else box.minimumSizeHint().height()


def test_an_error_notice_never_takes_height_from_another_row(win, app):
    """Type a bad value into ONE field: every row still gets the height it asks for at its own width.

    The victim was whichever row was TALLEST (the dialogue row, with its wrap preview), not the row
    that raised the notice -- so the fence is over every row, and names the preview on its own.

    THE PREMISE: the form is not squeezed under its own minimum width. Offscreen fonts are wider than real
    ones, so here the 820px form column held a form whose floor was 859-865px -- and a box layout measures
    a squeezed child's height at its FLOOR's width, not the width it is given. Whether that answer happened
    to match depended on the notice's wording (batch 7 reworded it, and 16px went missing from the dialogue
    row). Natively the form is never under its floor: it sits AT it, which is its size hint (gui_snap
    form:npc-notice measures every row there: the preview gets 152, 178, 204px at 100/125/150%). So where
    offscreen squeezes it, the column is lifted past the floor. The QFormLayout cache fault fires at the hint's
    width too -- natively at 150% the preview got 180 of its 204px, its footer over its box, while this fence
    stayed green -- so offscreen fonts cannot stand in for it here: its teeth are the two
    test_form_rows_* mechanism fences below, each calibrated in place. This one keeps the end-to-end relation
    on the real NPC form."""
    _select(win, app, "npc:0")
    floor = _form(win).minimumSizeHint().width()
    if _form(win).width() < floor:
        win.doc_host.setStyleSheet(f"QWidget#docHost {{ max-width: {floor + 40}px; }}")
        _pump(app)
    form = _form(win)
    assert form.width() >= floor, f"the form is squeezed under its floor ({form.width()} < {floor}) -- fence void"
    starved = [(n, b.height(), _need(b)) for n, b in _form_rows(win) if b.height() < _need(b)]
    assert not starved, f"rows under their own need BEFORE any edit: {starved}"

    form = _form(win)
    assert [n for n, _b in _form_rows(win)][0].startswith("Name"), "this is not the NPC form -- fence void"
    pos = next(w for w in form.findChildren(QLineEdit) if w.accessibleName().startswith("Position"))
    pos.setText("abc")                                 # one coordinate short -> the notice appears
    _pump(app, 10)
    notices = [w for w in form.findChildren(QLabel)
               if w.property("role") == "notice" and w.isVisible() and w.text()]
    assert notices, "the bad value raised no notice -- the fence would be measuring an unchanged form"

    starved = [(n, b.height(), _need(b)) for n, b in _form_rows(win) if b.height() < _need(b)]
    assert not starved, f"(row, got, needs) -- a notice on Position starved: {starved}"
    preview = next(w for w in form.findChildren(QPlainTextEdit) if "wrap preview" in w.accessibleName())
    panel = preview.parentWidget()
    assert panel.height() >= panel.minimumSizeHint().height(), (
        f"the wrap-preview panel is {panel.height()}px against a {panel.minimumSizeHint().height()}px "
        f"minimum: its fixed-height box overflows and the footer prints over the preview")


def test_form_rows_are_arranged_for_the_width_they_are_given(app):
    """The mechanism, with no shell and no event order: drop the caches (what showing a notice does),
    ask the height at the real width, ask the size hint (which asks the height at the HINT's width),
    then arrange.

    CALIBRATED IN PLACE: the same sequence through the BARE ``QFormLayout.setGeometry`` must starve a
    row first, or this proves nothing about the override. If a future Qt stops mis-sizing, the
    calibration says so and the workaround is dead weight -- a skip that names it, not a silent pass."""
    from PySide6.QtCore import QRect

    from ff9mapkit.editor import forms
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import forms_qt, widgets
    forms_qt.set_guided(False)
    try:
        # pos = "abc": the form is BUILT showing a notice. The notice is the one label on the form with
        # no measure cap, so it is what needs a different number of lines at the two widths -- without
        # it every row asks the same height at both and there is nothing to mis-size.
        form, _getters = forms_qt.build_form(
            forms.NPC_SPEC, {"name": "bob", "dialogue": "hi there", "pos": "abc"}, pick_palette("dark"))
    finally:
        forms_qt.set_guided(True)
    lay = form.layout()
    assert isinstance(lay, widgets.FormLayout), "build_form no longer spends widgets.FormLayout"
    form.show()
    _pump(app)
    hint_w = lay.totalSizeHint().width()

    def starved(arrange, w):
        lay.invalidate()
        h = lay.heightForWidth(w)
        lay.totalSizeHint()                            # re-sizes the shared row array for the HINT's width
        arrange(QRect(0, 0, w, h))
        out = []
        for r in range(lay.rowCount()):
            fi = lay.itemAt(r, QFormLayout.ItemRole.FieldRole)
            if fi is not None and fi.widget() is not None and fi.widget().height() < _need(fi.widget()):
                out.append((w, r, fi.widget().height(), _need(fi.widget())))
        return out

    widths = [hint_w + d for d in (120, 200, 280, 360, 480, 640)]    # clearly NOT the hint's width
    bare = [s for w in widths for s in starved(lambda rect: QFormLayout.setGeometry(lay, rect), w)]
    ours = [s for w in widths for s in starved(lay.setGeometry, w)]
    form.close()
    if not bare:
        pytest.skip("a bare QFormLayout no longer arranges rows for its size hint's width -- "
                    "widgets.FormLayout's eviction is dead weight on this Qt; remove it")
    assert not ours, f"(width, row, got, needs) arranged for the size hint's width, not the one given: {ours}"


def test_form_rows_at_the_hint_s_width_are_never_another_width_s(app):
    """The same fault mirrored, AT the size hint's width: the hint's height cached, a NARROWER width asked last
    (the shared row array re-sized for it: taller rows), then the arrange at the hint's width trusts the cached
    slot and places the narrower width's rows, the biggest row paying the shortfall. widgets.FormLayout skipped
    the hint's width ("the two slots agree") -- natively at 150% the NPC form sits AT its floor, which is its
    hint, and a notice on Position cut 24px from the dialogue row, the wrap preview's footer printed over its box
    (review of the merged batch 7; gui_snap form:npc-notice now measures every row against its own need).

    CALIBRATED IN PLACE, as the test above: the bare ``QFormLayout.setGeometry`` must starve a row first."""
    from PySide6.QtCore import QRect

    from ff9mapkit.editor import forms
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import forms_qt, widgets
    forms_qt.set_guided(False)
    try:
        form, _getters = forms_qt.build_form(
            forms.NPC_SPEC, {"name": "bob", "dialogue": "hi there", "pos": "abc"}, pick_palette("dark"))
    finally:
        forms_qt.set_guided(True)
    lay = form.layout()
    assert isinstance(lay, widgets.FormLayout), "build_form no longer spends widgets.FormLayout"
    form.show()
    _pump(app)
    hint_w = lay.sizeHint().width()                    # (the width the override compares a rect's with)

    def starved(arrange, narrower):
        lay.invalidate()
        h = lay.heightForWidth(hint_w)                 # the hint's slot, cached
        lay.heightForWidth(narrower)                   # ...and the row array, re-sized for a narrower width
        arrange(QRect(0, 0, hint_w, h))
        out = []
        for r in range(lay.rowCount()):
            fi = lay.itemAt(r, QFormLayout.ItemRole.FieldRole)
            if fi is not None and fi.widget() is not None and fi.widget().height() < _need(fi.widget()):
                out.append((narrower, r, fi.widget().height(), _need(fi.widget())))
        return out

    narrower = [hint_w - d for d in (40, 80, 120, 160, 240)]
    bare = [s for w in narrower for s in starved(lambda rect: QFormLayout.setGeometry(lay, rect), w)]
    ours = [s for w in narrower for s in starved(lay.setGeometry, w)]
    form.close()
    if not bare:
        pytest.skip("a bare QFormLayout no longer arranges the hint's width with another width's rows -- "
                    "widgets.FormLayout's hint-width eviction is dead weight on this Qt; remove it")
    assert not ours, f"(asked last, row, got, needs) arranged at the hint's width with another width's rows: {ours}"


# --------------------------------------------------------------------- 3. one rail, and the arrows stay
def _runs(cols):
    runs = []
    for x in cols:
        if runs and x == runs[-1][1] + 1:
            runs[-1][1] = x
        else:
            runs.append([x, x])
    return runs


def _columns_wearing(img, rect, rgb):
    ys = range(max(0, rect.top()), min(img.height(), rect.bottom() + 1))
    return [x for x in range(img.width()) if any(img.pixel(x, y) == rgb for y in ys)]


@pytest.mark.parametrize("key", ["npc:0", "npc"])
def test_the_selected_tree_row_wears_one_rail(win, app, key):
    """Exactly ONE run of the rail colour on the selected row, and it sits at the item's own edge."""
    item = _select(win, app, key)
    tok = theme.derive(win.pal)
    img = win.tree.viewport().grab().toImage()
    assert img.devicePixelRatio() == 1.0, "the census reads device pixels as logical ones"
    r = win.tree.visualItemRect(item)
    runs = _runs(_columns_wearing(img, r, QColor(tok["selection_rail"]).rgb()))
    assert runs, "no rail colour on the selected row at all -- the census would pass on a blank tree"
    assert len(runs) == 1, f"the selected row draws {len(runs)} rails (x runs {runs}); the indent is its own panel"
    assert abs(runs[0][0] - r.left()) <= 1, f"the rail starts at x={runs[0][0]}, the item at {r.left()}"


def test_a_parent_row_keeps_its_expand_arrow(win, app):
    """Styling ``::branch`` (what removes the second rail) makes Qt stop drawing its own arrows -- so the
    sheet draws ours, in the muted ink, for a selected parent and an unselected one alike."""
    group = _select(win, app, "npc")
    assert group.childCount() > 0 and group.parent() is not None
    tok = theme.derive(win.pal)
    img = win.tree.viewport().grab().toImage()
    ink = QColor(tok["muted"]).rgb()
    other = next(group.parent().child(i) for i in range(group.parent().childCount())
                 if group.parent().child(i).childCount() > 0 and group.parent().child(i) is not group)
    for row, what in ((group, "the SELECTED parent"), (other, "an unselected parent")):
        r = win.tree.visualItemRect(row)
        cell = r.adjusted(-win.tree.indentation(), 0, 0, 0)
        cell.setRight(r.left() - 1)                    # the one indent cell that holds this row's arrow
        assert _columns_wearing(img, cell, ink), f"{what} has no expand arrow in its indent cell"


# -------------------------------------------------------------------------- 4. the toolbar's ellipsis
def test_the_toolbar_button_keeps_the_ellipsis_of_a_dialog_action(win):
    """"Open Save…" opens a file dialog, and the ellipsis is the only thing separating it from the two
    VERBS it sits between (Close, Save All). A toolbar button paints the action's iconText."""
    btn = next((b for b in win.findChildren(QToolButton) if b.text().startswith("Open Save")), None)
    assert btn is not None, "the toolbar has no Open Save button -- fence void"
    assert btn.text().endswith("…"), f"the toolbar button reads {btn.text()!r}: Qt stripped the ellipsis"


def test_an_elide_button_drops_its_hint_before_it_cuts_a_word(app):
    """The ellipsis above costs the toolbar ~12px, and at the default window the flexible search button
    paid for it with a LETTER ("Search anythin…"). A button given a ``short`` phrase paints that whole
    phrase first, and elides only when even it does not fit. The full label stays its accessible name."""
    from PySide6.QtGui import QFontMetricsF

    from ff9mapkit.workspace import widgets
    full, short = "Search anything  (Ctrl-K)", "Search anything"
    b = widgets.ElideButton(full, short=short)
    b.show()
    _pump(app)
    adv, pad = QFontMetricsF(b.font()).horizontalAdvance, b._pad()

    def at(text_px):
        b.resize(int(text_px) + pad, b.height())
        _pump(app)
        return b.text()

    assert at(adv(full) + 12) == full, "room for the whole label: nothing is dropped"
    assert at((adv(short) + adv(full)) / 2) == short, "the hint goes BEFORE a letter does"
    cut = at(adv(short) * 0.6)
    assert cut.endswith("…") and short.startswith(cut[:-1]), f"too narrow for the short phrase: {cut!r}"
    assert b.accessibleName() == full, "the painted text is never the button's name"
    b.setText("Find")                                  # a relabel drops the fallback written for the old one
    assert at(adv("Find") * 0.6) != short and at(adv("Find") + 12) == "Find"
    b.close()


# ------------------------------------------------------------------------ 5. the cutscene summary packs
def test_the_cutscene_summary_packs_to_the_top(win, app):
    """No gap between the page's widgets wider than the layout's own spacing: spare height goes BELOW."""
    _select(win, app, "cutscene")
    lay = win.doc_host_lay
    widgets = [lay.itemAt(i).widget() for i in range(lay.count()) if lay.itemAt(i).widget() is not None]
    assert len(widgets) >= 3, "the summary page is a header, a scene line and a button row"
    spare = win.doc_host.height() - sum(w.height() for w in widgets)
    assert spare > 120, f"only {spare}px of spare height on the page -- the gap claim is vacuous"
    gaps = [b.y() - (a.y() + a.height()) for a, b in zip(widgets, widgets[1:])]
    assert max(gaps) <= lay.spacing() + 1, f"spare height spread between the widgets: gaps {gaps}px"
