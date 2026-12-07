"""The Editor page around a form: its title, its save bar, its column, its sections, its hints.

A review of the field editor found the forms correct and the PAGE around them unhelpful:

* THE TITLE WAS AN ADDRESS. The tree, the breadcrumb, the tab and the Inspector all said "Sage"; the
  form said "npc:0" -- the row's storage key, which also changes when an earlier row is deleted.
* SAVE WAS OFF SCREEN. The Save row was the last widget of a form twice the viewport's height, Delete
  sat beside it at the same weight, and Save lit up with nothing on screen to say why (it follows the
  FIELD's unsaved state, because it writes the field's whole file).
* THE HINTS POINTED AWAY. "usually placed in Blender" on a position the app's own Place tab sets with a
  click; a CLI command for a sound id the Sounds tab lists.
* THE INPUTS RAN AWAY. With the side panes shut a four-digit id sat in a box the width of the window.
* THIRTEEN FLAT FIELDS. The NPC form had no structure to scan by.

Every fence here is a relation, a colour-free property or a px number the sheet owns -- never a
text-derived width -- so offscreen is sound.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint                                                 # noqa: E402
from PySide6.QtWidgets import (QApplication, QFormLayout, QFrame, QLabel,        # noqa: E402
                               QLineEdit, QPushButton, QVBoxLayout, QWidget)

from ff9mapkit.editor import forms                                                # noqa: E402
from ff9mapkit.workspace import anim, forms_qt, style, widgets                    # noqa: E402

_M = "T"                                              # open_field keys the member by its [field] NAME
_TOML = (
    '[field]\nname = "T"\nid = 30100\narea = 11\n\n'
    '[player]\nspawn = [0, -400]\n\n'
    '[[npc]]\nname = "bob"\npreset = "vivi"\ndialogue = "hi there"\npos = [0, 0]\n\n'
    '[[npc]]\nname = "ann"\npreset = "vivi"\n\n'
    '[[prop]]\nprop = "barrel"\npos = [100, 0]\n\n'          # no name: the tree calls it what it IS
    '[[chest]]\npos = [0, 80]\nitem = ["Potion", 1]\nflag = 8712\n\n'   # no name key at all
    '[[surface]]\nfootstep = "alt"\nfloor = 0\n'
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
    w.resize(1900, 760)                               # WIDE: the column has to bind. SHORT: the form has to scroll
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


def _title(win) -> str:
    """The mounted form's title, in full (the label may be eliding it)."""
    assert win._form_name is not None, "no form is mounted -- nothing to title"
    return win._form_name.accessibleName()


def _form(win):
    """The form mounted in the Editor page (by LAYOUT membership: a re-mount leaves the old page's
    widgets alive as children of the host until their deferred delete runs)."""
    lay = win.doc_host_lay
    found = [lay.itemAt(i).widget() for i in range(lay.count())
             if lay.itemAt(i).widget() is not None and isinstance(lay.itemAt(i).widget().layout(), QFormLayout)]
    assert len(found) == 1, f"expected one mounted form, found {len(found)}"
    return found[0]


def _input(win, label):
    return next(w for w in _form(win).findChildren(QLineEdit) if w.accessibleName() == label)


# ---------------------------------------------------------------------- the title is the row's name
@pytest.mark.parametrize("key", ["npc:0", "prop:0", "chest:0", "surface:0"])
def test_a_form_is_titled_with_what_the_tree_calls_its_row(win, app, key):
    """One name per row, everywhere it is shown -- and never the storage key."""
    item = _select(win, app, key)
    assert _title(win) == item.text(0), (
        f"the tree calls this row {item.text(0)!r} and its form is titled {_title(win)!r}")
    assert _title(win) != key and ":" + key.split(":")[1] not in _title(win), \
        f"the form is titled with its storage key ({_title(win)!r})"


@pytest.mark.parametrize("key, label", [("player", "Player & entry"), ("field", "Field")])
def test_a_single_sections_form_wears_its_tree_label(win, app, key, label):
    win._goto_tree_section(_M, key)
    win._select_object(_M, key)
    _pump(app)
    assert _title(win) == label == win.tree.currentItem().text(0)


def test_a_saved_rename_reaches_the_tree_and_the_title(win, app):
    """The title is built at mount, so a Save that renames the row has to re-point it -- or the page
    says one name and the tree beside it another until the next click."""
    _select(win, app, "npc:0")
    _input(win, "Name").setText("Robert")
    _pump(app)
    win._save()
    _pump(app)
    assert win.tree.currentItem().text(0) == "Robert", "the tree row kept the old name"
    assert _title(win) == "Robert", "the form's title kept the old name"


def test_a_nameless_row_is_called_what_it_is():
    """A chest has no name key and a prop's is optional; ``#0`` under a 26px title says nothing."""
    from ff9mapkit.workspace.shell import Workspace
    lab = Workspace._row_label
    assert lab("chest", 0, {"item": ["Potion", 1]}) == "Potion x1"
    assert lab("chest", 0, {"item": [232, 2]}) == "item 232 x2"
    assert lab("chest", 0, {"gil": 500}) == "500 gil"
    assert lab("chest", 3, {"pos": [0, 0]}) == "#3", "an EMPTY chest falls back to its place in the list"
    assert lab("prop", 0, {"prop": "barrel"}) == "barrel"
    assert lab("prop", 0, {"name": "crate", "prop": "barrel"}) == "crate", "a name still wins"
    assert lab("npc", 2, ["not", "a", "table"]) == "#2", "a malformed inline row still lists"


# ------------------------------------------------------------------------------- the save bar
def test_the_save_bar_is_pinned_under_the_page(win, app):
    """Save is on screen at the TOP of a form that needs scrolling, and at its END -- and at the end
    the form's last row is clear of the bar, not under it."""
    _select(win, app, "npc:0")
    sc, form = win.doc_scroll, _form(win)
    foot = sc.footer()
    assert foot is not None and foot.isVisible(), "a mounted form has no pinned save bar"
    assert foot.isAncestorOf(win._save_btn), "Save is not in the pinned bar"
    assert not win.doc_host.isAncestorOf(win._save_btn), "Save is still inside the scrolled page"
    vp = sc.viewport().geometry()
    assert win.doc_host.height() > vp.height() + 100, "the form must NEED scrolling -- fence void"
    for where in ("top", "end"):
        bar = sc.verticalScrollBar()
        bar.setValue(0 if where == "top" else bar.maximum())
        _pump(app)
        vp = sc.viewport().geometry()
        assert foot.geometry().top() == vp.bottom() + 1, f"at the {where}: the bar is not directly under the page"
        assert sc.viewportMargins().bottom() == foot.height() > 0, \
            f"at the {where}: the page does not keep the bar's height clear"
        assert foot.geometry().bottom() <= sc.rect().bottom(), f"at the {where}: the bar runs off the pane"
    form_end = form.mapTo(sc, QPoint(0, form.height())).y()
    assert form_end <= foot.geometry().top(), (
        f"scrolled to its end, the form runs {form_end - foot.geometry().top()}px under the save bar")


@pytest.mark.parametrize("section", ["npc", "cutscene"])
def test_the_save_bar_leaves_with_its_form(win, app, section):
    """A page with nothing to save (a group header, the cutscene summary) wears no bar, and gets the
    bar's height back."""
    _select(win, app, "npc:0")
    assert win.doc_scroll.footer() is not None
    win._goto_tree_section(_M, section)
    _pump(app)
    assert win.doc_scroll.footer() is None, f"the {section} page kept the last form's save bar"
    assert win.doc_scroll.viewportMargins().bottom() == 0, "...and the margin that held it"
    assert win._save_btn is None and win._save_state is None


def test_delete_sits_apart_from_save(win, app):
    """One mis-click from Save is the wrong place for Delete: it is the bar's LAST control, a clear
    gap from Reset, in the quiet (outline) style."""
    _select(win, app, "npc:0")
    foot = win.doc_scroll.footer()
    btns = sorted(foot.findChildren(QPushButton), key=lambda b: b.mapTo(foot, QPoint(0, 0)).x())
    assert [b.text() for b in btns] == ["Save", "Reset", "Delete NPC"]
    save, reset, delete = btns
    gap = delete.mapTo(foot, QPoint(0, 0)).x() - (reset.mapTo(foot, QPoint(0, 0)).x() + reset.width())
    assert gap >= 3 * reset.width(), f"Delete is {gap}px from Reset -- still beside it"
    assert delete.property("role") == "quiet" and save.objectName() == "accent"


def test_the_save_bar_says_what_is_unsaved(win, app):
    """Save writes the field's whole FILE, so it lights for an edit made on another form. The bar
    names the field with unsaved changes, and the tooltip names the file."""
    _select(win, app, "npc:0")
    assert not win._save_btn.isEnabled() and win._save_state.fullText() == "", "a clean form says nothing"
    assert "T.field.toml" in win._save_btn.toolTip()
    _input(win, "Name").setText("Robert")
    _pump(app)
    assert win._save_btn.isEnabled() and win._save_state.fullText() == "Unsaved changes in T"
    _select(win, app, "npc:1")                         # fold the edit, land on a form nobody touched
    assert win._save_ctx["key"] == "npc:1"
    assert win._save_btn.isEnabled(), "the fixture no longer lights Save from another form -- fence void"
    assert win._save_state.fullText() == "Unsaved changes in T", \
        "Save is lit on an untouched form and nothing on the page says why"
    win._save()
    _pump(app)
    assert not win._save_btn.isEnabled() and win._save_state.fullText() == ""


def test_removing_a_single_section_is_named_plainly(win, app):
    """'Remove player' read as removing the player, over a confirm that said 'Delete this player'."""
    win._goto_tree_section(_M, "player")
    win._select_object(_M, "player")
    _pump(app)
    texts = [b.text() for b in win.doc_scroll.footer().findChildren(QPushButton)]
    assert texts[-1] == "Remove player setup", texts
    assert win._context_actions(win.tree.currentItem())[0][0] == "Remove player setup"


# ---------------------------------------------------------------------------------- the column
def test_a_form_page_is_held_to_a_column_and_other_pages_are_not(win, app):
    cap = style.scale_px(style.FORM_W, win._text_scale)
    _select(win, app, "npc:0")
    win._room_split.moveSplitter(0, 1)                 # the author drags the room aside (direction B: the
    _pump(app)                                         # form sits BESIDE it, at its own floor, until then)
    vp = win.doc_scroll.viewport().width()
    assert vp > cap + 100, f"the viewport ({vp}px) must be WIDER than the column ({cap}px) -- fence void"
    assert win.doc_host.width() == cap, f"a form page is {win.doc_host.width()}px wide in a {cap}px column"
    foot = win.doc_scroll.footer()
    delete = [b for b in foot.findChildren(QPushButton)][-1]
    right = delete.mapTo(foot, QPoint(0, 0)).x() + delete.width()
    assert right <= cap, f"Delete ends at {right}px -- past the {cap}px column the form ends on"
    win._goto_tree_section(_M, "npc")                 # the group header: not a form
    _pump(app)
    assert win.doc_host.width() == win.doc_scroll.viewport().width() > cap, \
        "a page that is not a form kept the form column"


@pytest.mark.parametrize("scale", [100, 125, 150])
def test_the_column_is_the_sheets_so_the_text_dial_moves_it(scale):
    """A setMaximumWidth in Python would freeze at the size the form was mounted at."""
    from ff9mapkit.editor.theme import pick_palette
    sheet = style.qss(pick_palette("dark"), "comfortable", scale)
    want = f"max-width: {style.scale_px(style.FORM_W, scale)}px"
    for rule in ('QWidget#docHost[column="true"]', "QWidget#saveBarRow"):
        line = next((ln for ln in sheet.splitlines() if ln.strip().startswith(rule)), "")
        assert want in line, f"at {scale}% the {rule} rule reads {line.strip()!r}"


def test_a_whole_number_box_stays_short(app):
    """A box for '192' does not need the width of a sentence -- and a Browse row must not be shortened
    (the button would be left stranded beside a gap)."""
    from ff9mapkit.editor.theme import pick_palette
    w, _ = forms_qt.build_form(forms.FIELD_SPEC, {"name": "T", "id": "30100", "area": "11"},
                               pick_palette("dark"), short_numbers=True)
    w.resize(900, 1400)
    w.show()
    _pump(app)
    try:
        by = {e.accessibleName(): e for e in w.findChildren(QLineEdit)}
        name, number = by["Name"], by["Field ID"]
        assert name.width() > 400, "the form must be WIDE for the comparison to mean anything"
        assert number.width() <= number.sizeHint().width() + 2 < name.width() / 2, (
            f"Field ID is {number.width()}px beside a {name.width()}px Name (its own hint is "
            f"{number.sizeHint().width()}px)")
    finally:
        w.close()
    # A FACING box is short in EVERY host, asked or not: it shares its row with a compass, and a box
    # the width of the row would push the compass off the end of it.
    for short in (True, False):
        n, _ = forms_qt.build_form(forms.NPC_SPEC, {"name": "bob", "face": "64"}, pick_palette("dark"),
                                   short_numbers=short)
        n.resize(900, 1400)
        n.show()
        _pump(app)
        try:
            by = {e.accessibleName(): e for e in n.findChildren(QLineEdit)}
            facing = by["Facing"]
            assert facing.width() <= facing.sizeHint().width() + 2 < by["Name"].width() / 2, (
                f"short_numbers={short}: Facing is {facing.width()}px beside a {by['Name'].width()}px Name")
        finally:
            n.close()
    m, _ = forms_qt.build_form(forms.MUSIC_SPEC, {}, pick_palette("dark"), pick=lambda *a, **k: None,
                               short_numbers=True)
    m.resize(900, 600)
    m.show()
    _pump(app)
    try:
        song = next(e for e in m.findChildren(QLineEdit) if e.accessibleName() == "Field BGM song id")
        assert song.width() > 400, "a number box WITH a Browse button fills its row"
    finally:
        m.close()


def test_the_editor_page_asks_for_short_number_boxes_and_other_hosts_do_not(win, app):
    """The call site spends the mechanism (a renderer option nobody passes is a wish), and the renderer's
    default leaves the battle and cutscene panels as they were reviewed."""
    from ff9mapkit.editor.theme import pick_palette
    _select(win, app, "field")
    number, name = _input(win, "Field ID"), _input(win, "Name")
    # its own size hint, and narrower than a text box -- a RELATION, never "half of": the offscreen font
    # stub inflates a line edit's hint 2-3x, and the page's column holds the text box to a cap
    assert number.width() <= number.sizeHint().width() + 2 and number.width() < name.width(), (
        f"the Editor's own form did not ask for short number boxes (Field ID {number.width()}px, "
        f"its hint {number.sizeHint().width()}px, Name {name.width()}px)")
    plain, _ = forms_qt.build_form(forms.FIELD_SPEC, {"name": "T", "id": "30100", "area": "11"},
                                   pick_palette("dark"))
    plain.resize(900, 1400)
    plain.show()
    _pump(app)
    try:
        by = {e.accessibleName(): e for e in plain.findChildren(QLineEdit)}
        assert by["Field ID"].width() == by["Name"].width(), \
            "the renderer's DEFAULT changed: every other host of build_form just got short boxes"
    finally:
        plain.close()


# -------------------------------------------------------------------------------- the sections
def _headings(form):
    return [w.property("formSection") for w in form.findChildren(QWidget) if w.property("formSection")]


@pytest.fixture
def guided():
    was = forms_qt._GUIDED
    yield forms_qt.set_guided
    forms_qt.set_guided(was)


def test_a_long_form_is_cut_into_named_sections(app, guided):
    from ff9mapkit.editor.theme import pick_palette
    for mode in (True, False):
        guided(mode)
        w, _ = forms_qt.build_form(forms.NPC_SPEC, {"name": "bob"}, pick_palette("dark"))
        assert _headings(w) == ["Who it is", "What it says", "Where it stands", "When it appears"], \
            f"guided={mode}: {_headings(w)}"


def test_a_section_never_heads_nothing(app, guided):
    """Guided mode tucks expert fields into the Advanced drawer. A section whose every field went there
    prints no heading; one whose FIRST field went there prints it over its first row that stayed."""
    from ff9mapkit.editor.theme import pick_palette
    spec = [forms.Field("a", "A", forms.STR, "advanced: tucked", group="Opens tucked"),
            forms.Field("b", "B", forms.STR, "stays"),
            forms.Field("c", "C", forms.STR, "advanced: tucked", group="All tucked"),
            forms.Field("d", "D", forms.STR, "stays", group="Last")]
    guided(True)
    w, _ = forms_qt.build_form(spec, {}, pick_palette("dark"))
    assert _headings(w) == ["Opens tucked", "Last"]
    lay = w.layout()
    first = lay.itemAt(0, QFormLayout.ItemRole.SpanningRole)
    assert first is not None and first.widget().property("formSection") == "Opens tucked", \
        "the heading did not go in with the section's first row on the page"
    guided(False)
    w, _ = forms_qt.build_form(spec, {}, pick_palette("dark"))
    assert _headings(w) == ["Opens tucked", "All tucked", "Last"], "Full mode shows every section"


def test_only_a_section_below_another_row_wears_a_rule(app, guided):
    """The page's title rule sits directly above a form's first row: a heading there would stack a
    second hairline a few pixels under it."""
    from ff9mapkit.editor.theme import pick_palette
    guided(True)

    def ruled(form):
        return {w.property("formSection"): any(f.frameShape() == QFrame.Shape.HLine for f in w.findChildren(QFrame))
                for w in form.findChildren(QWidget) if w.property("formSection")}
    npc, _ = forms_qt.build_form(forms.NPC_SPEC, {}, pick_palette("dark"))
    assert ruled(npc) == {"Who it is": False, "What it says": True, "Where it stands": True,
                          "When it appears": True}
    event, _ = forms_qt.build_form(forms.EVENT_SPEC, {}, pick_palette("dark"))
    assert ruled(event)["What it says"] is True, \
        "the event form's first heading comes AFTER its name row -- it needs its rule"


def test_every_section_heading_is_a_real_label(app, guided):
    """The heading is text a screen reader and the theme both reach (a QLabel in a sheet role), not a
    painted decoration."""
    from ff9mapkit.editor.theme import pick_palette
    guided(True)
    w, _ = forms_qt.build_form(forms.CHEST_SPEC, {}, pick_palette("dark"))
    for host in (x for x in w.findChildren(QWidget) if x.property("formSection")):
        labs = host.findChildren(QLabel)
        assert len(labs) == 1 and labs[0].text() == host.property("formSection")
        assert labs[0].property("role") == "formhead"
    assert 'QLabel[role="formhead"]' in style.qss(pick_palette("dark")), "the heading's role has no rule"


# ----------------------------------------------------------------------------------- the hints
def _all_specs():
    return {n: v for n, v in vars(forms).items() if n.endswith("_SPEC") and isinstance(v, list)}


def test_no_hint_sends_the_author_out_of_the_app_for_what_the_app_does():
    assert _all_specs(), "found no form specs -- fence void"
    for name, spec in _all_specs().items():
        for f in spec:
            assert "usually placed in Blender" not in (f.help or ""), f"{name}.{f.key}: {f.help!r}"
    place = [(forms.NPC_SPEC, "pos"), (forms.PROP_SPEC, "pos"), (forms.CHEST_SPEC, "pos"),
             (forms.GATEWAY_SPEC, "zone"), (forms.EVENT_SPEC, "zone"),
             (forms.PLAYER_SPEC, "spawn"), (forms.PLAYER_SPEC, "arrival")]
    for spec, key in place:                           # every key the room writes says so
        f = next(x for x in spec if x.key == key)
        assert "room beside this form" in f.help, \
            f"{key}: the Editor's room sets this and the hint does not say so: {f.help!r}"
        assert "Place tab" not in f.help, f"{key}: the hint sends the author to a tab that retired: {f.help!r}"
    step = next(x for x in forms.PLAYER_SPEC if x.key == "footstep")
    assert "Sounds tab" in step.help and "sfx-list" not in step.help, step.help


def test_the_place_tab_really_writes_what_the_hints_send_people_to_it_for():
    """The hints above are a promise about another module. Keep them honest against it."""
    from ff9mapkit.workspace import placedoc
    for fn in ("place_npc", "place_prop", "set_spawn", "set_arrival", "place_gateway", "place_event"):
        assert callable(getattr(placedoc, fn, None)), f"placedoc.{fn} is gone -- a hint now points at nothing"
    kinds = {m["kind"] for m in placedoc.content_markers(
        {"chest": [{"pos": [0, 0]}], "npc": [{"pos": [0, 0]}], "prop": [{"pos": [0, 0]}]})}
    assert {"chest", "npc", "prop"} <= kinds, "Place no longer draws a marker the hint says can be dragged"


# ---------------------------------------------------------------------------------- the counts
def test_a_count_is_written_in_words():
    from ff9mapkit.workspace.shell import _count_noun
    assert _count_noun("npc", 2) == "2 NPCs" and _count_noun("npc", 1) == "1 NPC"
    assert _count_noun("gateway", 1) == "1 gateway" and _count_noun("prop", 0) == "0 props"


def test_the_group_page_counts_in_words(win, app):
    win._goto_tree_section(_M, "npc")
    _pump(app)
    lay = win.doc_host_lay
    texts = [lab.text() for i in range(lay.count()) if lay.itemAt(i).widget() is not None
             for lab in lay.itemAt(i).widget().findChildren(QLabel)]
    assert any("2 NPCs on this field" in t for t in texts), texts
    assert not any("(s)" in t for t in texts), texts
    win._goto_tree_section(_M, "gateway")             # an EMPTY list
    _pump(app)
    texts = [lab.text() for i in range(lay.count()) if lay.itemAt(i).widget() is not None
             for lab in lay.itemAt(i).widget().findChildren(QLabel)]
    assert any("No gateways on this field yet" in t for t in texts), texts


# ------------------------------------------------------------------- the footer scroll area itself
def test_a_footer_holds_still_while_the_page_scrolls(app):
    """The mechanism under the save bar, on its own: under the viewport, as tall as the margin kept for
    it, unmoved by a scroll (a viewport CHILD is dragged by one), re-fitted by a resize, and gone --
    margin and all -- when removed."""
    sa = widgets.FooterScrollArea()
    body = QWidget()
    body.setMinimumHeight(2000)
    sa.setWidget(body)
    sa.setWidgetResizable(True)
    sa.resize(420, 300)
    sa.show()
    foot = QWidget()
    QVBoxLayout(foot).addWidget(QPushButton("Save"))
    sa.set_footer(foot)
    _pump(app)
    try:
        assert foot.parentWidget() is sa, "a footer parented to the viewport scrolls with the page"

        def fitted():
            vp = sa.viewport().geometry()
            assert foot.geometry().top() == vp.bottom() + 1 and foot.width() == vp.width()
            assert sa.viewportMargins().bottom() == foot.height() == foot.sizeHint().height() > 0
        fitted()
        before = foot.geometry()
        sa.verticalScrollBar().setValue(700)
        _pump(app)
        assert sa.verticalScrollBar().value() == 700, "the page did not scroll -- fence void"
        assert foot.geometry() == before, "the footer moved with the scroll"
        sa.resize(520, 380)
        _pump(app)
        fitted()
        tall = sa.viewport().height()
        sa.set_footer(None)
        _pump(app)
        assert sa.footer() is None and sa.viewportMargins().bottom() == 0
        assert sa.viewport().height() > tall, "the page did not get the footer's height back"
    finally:
        sa.close()
