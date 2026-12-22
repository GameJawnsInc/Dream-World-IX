"""Renaming and deleting a row other rows depend on, the problem mark in the tree, and the doors that
arrive at a field.

Four small things, one idea: the editor knows which rows name which, so it should ACT on it.

* A RENAME BROKE WHAT NAMED IT. Renaming an NPC left its choice, its held prop and its cutscene naming
  nobody, silently -- the next Check said so, long after the cause.
* A DELETE DID THE SAME, behind a confirm that named only the row being deleted.
* A PROBLEM WAS INVISIBLE UNTIL SELECTED. The Inspector lists a field's problem rows, but only once the
  field is selected; the tree said nothing.
* A FIELD COULD NOT SEE ITS OWN DOORS. A gateway says where it lands; the field it lands in did not say
  which doors arrive, or which arrival row each one picks.

Offscreen is sound here: every fence is the file's data, a tree property, a pixel colour or a link.
"""
from __future__ import annotations

import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtGui import QColor                                                  # noqa: E402
from PySide6.QtWidgets import QApplication, QFormLayout, QLineEdit, QPushButton   # noqa: E402

from ff9mapkit.editor import theme                                                # noqa: E402
from ff9mapkit.workspace import anim, icons, widgets                              # noqa: E402

_M = "T"
_TOML = '''
[field]
name = "T"
id = 30100
area = 11

[walkmesh]
quad = [[-1200, 400], [1200, 400], [1200, -1800], [-1200, -1800]]

[player]
spawn = [0, -400]

[cutscene]
actors = ["bob"]
[[cutscene.steps]]
actor = "bob"
walk = "stage"

[[flag]]
name = "gate_open"
index = 8712

[[npc]]
name = "bob"
preset = "vivi"
pos = [0, 0]
requires_flag = "gate_open"

[[npc]]
name = "ann"
preset = "vivi"
pos = [600, -900]

[[npc]]
name = "typo"
preset = "vivvi"
pos = [-600, -900]

[[prop]]
name = "staff"
prop = "barrel"
attach_to = "bob"

[[prop]]
prop = "barrel"
pos = [-700, -1200]

[[event]]
name = "lever"
message = "Click."
set_flag = ["gate_open", 1]
zone = [[700, -200], [1000, -200], [1000, -500], [700, -500]]

[[marker]]
name = "stage"
pos = [0, -900]

[[choice]]
npc = "bob"
prompt = "Open the gate?"
[[choice.options]]
text = "Yes"
set_flag = ["gate_open", 1]
'''


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    pal = pick_palette("dark")
    _apply_app_theme(app, pal)
    w = Workspace(pal)
    w.resize(1500, 800)
    w.show()
    p = tmp_path / "T.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    assert w.open_field(str(p))
    w.tabs.setCurrentWidget(w.editor_page)
    _pump(app)
    yield w
    w._maybe_prompt_unsaved = lambda **_kw: True      # a test that leaves an edit must not open a dialog
    w.close()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _select(win, app, key):
    win._goto_tree_section(_M, key.split(":")[0])
    if ":" in key:
        win._select_object(_M, key)
    _pump(app)
    return win.tree.currentItem()


def _input(win, label):
    lay = win.doc_host_lay
    form = next(lay.itemAt(i).widget() for i in range(lay.count())
                if lay.itemAt(i).widget() is not None
                and isinstance(lay.itemAt(i).widget().layout(), QFormLayout))
    return next(w for w in form.findChildren(QLineEdit) if w.accessibleName() == label)


def _save(win, app):
    next(b for b in win.doc_scroll.footer().findChildren(QPushButton) if b.text() == "Save").click()
    _pump(app)


def _data(win):
    return win._doc(_M).data


def _said(win) -> str:
    """Everything the last result told the author: the banner and the rows under it."""
    return win.banner.text() + " | " + " | ".join(win.problems.item(i).text() for i in range(win.problems.count()))


def _warned(win) -> bool:
    """The result line READS as a warning: the banner's state is "warn", which draws the alert-warn mark before
    its words (it is a ClampLabel: widgets.state_mark) -- the words hold no warning glyph (the no-emoji pass;
    tests/test_workspace_shell_marks_b10.py fences the mark's pixels)."""
    assert "\u26a0" not in win.banner.text(), "the warning sign paints as a colour emoji"
    return win.banner.property("state") == "warn" and widgets.mark_room(win.banner) > 0


def _img(icon):
    return icon.pixmap(16, 16).toImage()


# =========================================================================== rename
def test_saving_a_new_name_takes_the_rows_that_named_it(win, app):
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    d = _data(win)
    assert d["npc"][0]["name"] == "rob"
    assert d["choice"][0]["npc"] == "rob", "the choice still asks for an NPC that no longer exists"
    assert d["prop"][0]["attach_to"] == "rob" and d["cutscene"]["actors"] == ["rob"]
    assert d["cutscene"]["steps"][0]["actor"] == "rob"
    assert win._node_problems("choice", d["choice"][0], _M) == [], "the rename left a problem behind"


def _rows(win):
    return [win.problems.item(i) for i in range(win.problems.count())]


def _note(win):
    return next((it for it in _rows(win) if "renamed in" in it.text()), None)


def test_the_save_says_what_else_it_changed(win, app):
    """As a ROW under the result line, not in the line: the banner is one line tall in a console of the
    default height, and everything past its first few words was cut off there (rendered, 2026-12)."""
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    note = _note(win)
    assert note is not None and "renamed in 3 other rows that named “bob”" in note.text(), _said(win)
    assert "staff" in note.text() and "Cutscene" in note.text(), "the rows it changed are not named"
    assert "renamed" not in win.banner.text(), "the note is back in the line that gets cut off"
    assert "wrote T.field.toml" in win.banner.text()


def test_the_problems_rows_wrap_to_the_column(win, app):
    """The list scrolled sideways, and at the console's default height its scrollbar sat on the one
    row there is room for. The mechanism's own fences are tests/test_workspace_wrap_rows.py; this is
    the call site."""
    from ff9mapkit.editor import feedback as fb
    from ff9mapkit.workspace import widgets
    long = ("the Blender scene beside this field still places “bob” by name — rename it there too, or "
            "“rob” loses its place, and nothing in the game will say why he is standing at the origin")
    win._show_problems(fb.Verdict(fb.WARN, "Saved"), [fb.Problem(fb.WARN, long), fb.Problem(fb.WARN, "short")])
    _pump(app)
    lst = win.problems
    assert isinstance(lst.itemDelegate(), widgets.WrapRowsDelegate)
    assert lst.horizontalScrollBar().maximum() == 0, "the Problems list scrolls sideways again"
    assert lst.visualItemRect(lst.item(0)).height() > lst.visualItemRect(lst.item(1)).height(), \
        "a long row is no taller than a short one: it did not wrap"
    assert lst.visualItemRect(lst.item(0)).right() <= lst.viewport().width()


def test_a_note_is_not_drawn_as_a_warning(win, app, tmp_path):
    """Something the app did and something the author must fix are two shapes, in two inks."""
    (tmp_path / "T.scene.toml").write_text('[[npc]]\nname = "bob"\npos = [50, 60]\n', encoding="utf-8")
    win._scene_names.pop(_M, None)
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    note = _note(win)
    warn = next(it for it in _rows(win) if "Blender scene" in it.text())
    assert _rows(win).index(note) < _rows(win).index(warn), "what was done reads before what is left to do"
    assert _img(note.icon()) != _img(warn.icon()), "a note wears the warning's icon"
    img = _img(note.icon())
    inks = {img.pixelColor(x, y).name() for x in range(16) for y in range(16) if img.pixelColor(x, y).alpha() > 200}
    assert inks and QColor(win.pal["warn"]).name() not in inks and QColor(win.pal["error"]).name() not in inks


@pytest.mark.parametrize("name", sorted(theme.THEMES))
def test_the_notes_icon_clears_the_list_it_sits_on(name):
    """The Problems list is a well on ``surface`` (style.py); the note's icon is drawn in ``muted``."""
    pal = theme.THEMES[name]
    assert theme._contrast(pal["muted"], pal["surface"]) >= 3.0, \
        f"{name}: the note icon is {theme._contrast(pal['muted'], pal['surface']):.2f}:1 on the list"


def _save_line(win):
    return win._save_state.fullText()


def test_the_save_bar_says_it_too_beside_the_button_that_was_pressed(win, app):
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    assert _save_line(win).startswith("Saved — renamed in 3 other rows"), _save_line(win)
    _input(win, "Position (x, z)").setText("10, 20")          # more to save: the old report is over
    _pump(app)
    assert _save_line(win) == f"Unsaved changes in {_M}"
    win._save_all()                                           # ...whichever save comes next
    _pump(app)
    assert _save_line(win) == "", "a later save repeated the last rename"


def test_the_save_bar_line_does_not_follow_the_author_to_another_row(win, app):
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    _select(win, app, "npc:1")
    assert _save_line(win) == ""


def test_the_tab_and_the_breadcrumb_take_the_new_name(win, app):
    """The tree row and the form's title already did; these two went on showing the old name."""
    _select(win, app, "npc:0")
    tab = win.tabs.indexOf(win.editor_page)
    assert win.tabs.tabToolTip(tab) == "Editor — bob" and win._content_crumbs[-1].label == "bob"
    assert win.tabs.tabText(tab) == "Editor", "the Editor tab label must not move with the selection"
    _input(win, "Name").setText("rob")
    _save(win, app)
    assert win.tabs.tabToolTip(tab) == "Editor — rob"
    assert win._content_crumbs[-1].label == "rob", [c.label for c in win._content_crumbs]


def test_save_all_keeps_the_note_its_own_result_would_write_over(win, app):
    """Save All folds the open form (the rename happens THERE) and then reports "Saved 1 field(s)"."""
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    win._save_all()
    _pump(app)
    assert "Saved 1 field(s)" in win.banner.text()
    assert _data(win)["choice"][0]["npc"] == "rob" and _note(win) is not None, _said(win)


def test_check_keeps_the_note_above_what_the_check_finds(win, app):
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    win.on_check()
    _pump(app)
    assert _note(win) is not None and _rows(win).index(_note(win)) == 0, _said(win)


def test_a_note_is_said_once(win, app):
    """A click away reports the rename; a Save All an hour later must not report it again."""
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _select(win, app, "npc:1")
    assert _note(win) is not None
    _input(win, "Position (x, z)").setText("610, -900")
    win._save_all()
    _pump(app)
    assert "Saved 1 field(s)" in win.banner.text() and _note(win) is None, _said(win)


def test_the_renamed_rows_are_written_to_the_file(win, app, tmp_path):
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    text = (tmp_path / "T.field.toml").read_text(encoding="utf-8")
    assert 'npc = "rob"' in text and 'attach_to = "rob"' in text and '"bob"' not in text


def test_a_choice_is_relabelled_when_its_npc_is_renamed(win, app):
    """A choice is CALLED by its NPC's name in the tree, so a rename changes what the choice is called."""
    _select(win, app, "choice:0")
    assert win._object_item(_M, "choice:0").text(0).startswith("bob:")
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    it = win._object_item(_M, "choice:0")
    assert it.text(0).startswith("rob:") and win._payload(it)[1] == it.text(0)


def test_one_undo_takes_the_whole_rename_back(win, app):
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    win._undo()
    _pump(app)
    d = _data(win)
    assert d["npc"][0]["name"] == "bob" and d["choice"][0]["npc"] == "bob" and d["prop"][0]["attach_to"] == "bob", \
        "undo took back the name and left the rows that followed it"


def test_leaving_the_form_follows_a_new_name_too(win, app):
    """Most edits never see Save: they are folded into the open file when the author clicks away."""
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _select(win, app, "npc:1")
    d = _data(win)
    assert d["npc"][0]["name"] == "rob" and d["choice"][0]["npc"] == "rob" and d["cutscene"]["actors"] == ["rob"]
    assert "Renamed “bob” to “rob”" in _said(win), _said(win)


def test_renaming_a_flag_takes_its_users(win, app):
    _select(win, app, "flag:0")
    _input(win, "Name").setText("gate_up")
    _save(win, app)
    d = _data(win)
    assert d["npc"][0]["requires_flag"] == "gate_up" and d["event"][0]["set_flag"][0] == "gate_up"
    assert d["choice"][0]["options"][0]["set_flag"][0] == "gate_up"


def test_a_namesake_keeps_the_references_where_they_are(win, app):
    _data(win)["npc"][1]["name"] = "bob"            # two NPCs called bob
    win._refresh_objects(_M)
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    assert _data(win)["choice"][0]["npc"] == "bob", "the references were moved off a row that still exists"
    assert "renamed" not in _said(win)


def test_an_edit_that_is_not_a_rename_says_nothing_about_one(win, app):
    _select(win, app, "npc:0")
    _input(win, "Position (x, z)").setText("10, 20")
    _save(win, app)
    assert "renamed" not in _said(win) and _warned(win) is False


def test_a_name_blender_places_gets_a_warning_not_a_silent_break(win, app, tmp_path):
    """The Blender scene joins its rows to the field's BY NAME, and that file is Blender's to write."""
    (tmp_path / "T.scene.toml").write_text('[[npc]]\nname = "bob"\npos = [50, 60]\n', encoding="utf-8")
    win._scene_names.pop(_M, None)
    _select(win, app, "npc:0")
    _input(win, "Name").setText("rob")
    _save(win, app)
    said = _said(win)
    assert _warned(win) and "Blender scene" in said and "“bob”" in said, said


def test_a_block_the_rename_does_not_read_is_named(win, app):
    _data(win)["mechanism"] = [{"lever": "stage"}]
    _select(win, app, "marker:0")
    _input(win, "Name").setText("dais")
    _save(win, app)
    assert _data(win)["cutscene"]["steps"][0]["walk"] == "dais"
    said = _said(win)
    assert "[mechanism]" in said and "“stage”" in said and _warned(win), said


# =========================================================================== delete
def test_a_delete_names_the_rows_it_would_strand(win, app, monkeypatch):
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, text: asked.append(text) or False)
    win._delete_object(_M, "npc", single=False, idx=0, label="NPC")
    assert len(asked) == 1
    assert "3 other rows name it and will be left naming nothing" in asked[0], asked[0]
    assert "staff" in asked[0] and "Cutscene" in asked[0]
    assert len(_data(win)["npc"]) == 3, "No was answered and the row is gone"


def test_a_block_with_no_tree_row_is_called_by_its_tab(win, app, monkeypatch):
    """The Behavior block has no row in the tree: a sentence that names it says where to find it."""
    _data(win)["behavior"] = {"unit": [{"npc": "ann"}]}
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, text: asked.append(text) or False)
    win._delete_object(_M, "npc", single=False, idx=1, label="NPC")
    assert "1 other row names it" in asked[0] and "the Behavior tab" in asked[0], asked[0]
    _select(win, app, "npc:1")
    _input(win, "Name").setText("anna")
    _save(win, app)
    assert _data(win)["behavior"]["unit"][0]["npc"] == "anna"
    assert "the Behavior tab" in _note(win).text(), _note(win).text()


def test_a_delete_nothing_depends_on_asks_plainly(win, app, monkeypatch):
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, text: asked.append(text) or False)
    win._delete_object(_M, "npc", single=False, idx=1, label="NPC")
    assert asked and "naming nothing" not in asked[0], asked[0]


def test_a_delete_counts_one_row_in_the_singular(win, app, monkeypatch):
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, text: asked.append(text) or False)
    win._delete_object(_M, "marker", single=False, idx=0, label="Marker")
    assert "1 other row names it and will be left naming nothing: Cutscene." in asked[0], asked[0]


# =========================================================================== the mark in the tree
def test_a_problem_row_its_list_and_its_field_are_marked(win, app):
    from ff9mapkit.workspace import shell
    _select(win, app, "npc:2")
    row, clean = win._object_item(_M, "npc:2"), win._object_item(_M, "npc:1")
    group, other = win._object_item(_M, "npc", kind="group"), win._object_item(_M, "prop", kind="group")
    assert row.data(0, shell._PROBLEM) is True and not clean.data(0, shell._PROBLEM)
    assert group.data(0, shell._PROBLEM) is True and not other.data(0, shell._PROBLEM)
    assert win._member_items[_M].data(0, shell._PROBLEM) is True
    assert _img(row.icon(0)) != _img(clean.icon(0)), "the flag is set and nothing is drawn"
    assert _img(group.icon(0)) == _img(row.icon(0)), "a marked list and its marked row wear one icon"


def test_a_marked_rows_tooltip_says_what_the_mark_means(win, app):
    _select(win, app, "npc:2")
    assert "has a problem" in win._object_item(_M, "npc:2").toolTip(0)
    assert "has a problem" in win._object_item(_M, "npc", kind="group").toolTip(0)
    assert "has a problem" not in win._object_item(_M, "npc:1").toolTip(0)


def test_the_marks_are_the_inspectors_own_list(win, app):
    """One predicate: a row is marked exactly when the field's card links to it as a problem."""
    from ff9mapkit.workspace import shell
    _select(win, app, "npc:0")
    _select(win, app, "prop:0")
    bad = {k for k, _ in win._problem_rows(_M)}
    for sect, n in (("npc", 3), ("prop", 2), ("event", 1), ("marker", 1), ("choice", 1), ("flag", 1)):
        win._goto_tree_section(_M, sect)
        for i in range(n):
            it = win._object_item(_M, f"{sect}:{i}")
            assert bool(it.data(0, shell._PROBLEM)) == (f"{sect}:{i}" in bad), f"{sect}:{i}"


def test_fixing_the_problem_takes_the_marks_off(win, app):
    from ff9mapkit.workspace import shell
    _select(win, app, "npc:2")
    _data(win)["npc"][2]["preset"] = "vivi"
    win._refresh_problem_marks(_M)
    for it in (win._object_item(_M, "npc:2"), win._object_item(_M, "npc", kind="group"), win._member_items[_M]):
        assert not it.data(0, shell._PROBLEM)


def test_a_save_that_makes_a_problem_marks_it(win, app):
    """Deleting nothing, renaming nothing: just a value Check would refuse, typed and saved."""
    from ff9mapkit.workspace import shell
    _data(win)["npc"][2]["preset"] = "vivi"
    win._refresh_objects(_M)
    _select(win, app, "prop:1")
    assert not win._object_item(_M, "prop:1").data(0, shell._PROBLEM)
    _input(win, "Position (x, z)").setText("")       # a prop with no place: the build refuses it
    _save(win, app)
    assert win._object_item(_M, "prop:1").data(0, shell._PROBLEM) is True


def test_the_marks_survive_a_rebuild_and_a_theme_switch(win, app):
    from ff9mapkit.workspace import shell
    win._refresh_objects(_M)
    _pump(app)
    _select(win, app, "npc:2")
    assert win._object_item(_M, "npc:2").data(0, shell._PROBLEM) is True
    win.retheme(theme.pick_palette("light"))
    _pump(app)
    row, clean = win._object_item(_M, "npc:2"), win._object_item(_M, "npc:1")
    assert _img(row.icon(0)) != _img(clean.icon(0)), "the theme switch redrew the icon without its mark"


@pytest.mark.parametrize("name", sorted(theme.THEMES))
def test_the_mark_is_a_triangle_in_the_top_corner_clear_of_the_unsaved_dot(app, name):
    """Two status marks on one 16px icon: they must not be one blob. The problem mark is drawn in the
    TOP-right in ``warn``; the unsaved dot keeps the bottom-right; a row can wear both."""
    pal = theme.THEMES[name]
    base = icons.pixmap("person", pal["muted"], 16)
    w = int(base.width() / base.devicePixelRatio())
    warn = QColor(pal["warn"]).rgb() & 0xFFFFFF

    def warm(pm):
        img = pm.toImage()
        k = img.width() // w
        return {(x // k, y // k) for x in range(img.width()) for y in range(img.height())
                if (img.pixel(x, y) >> 24) > 200 and (img.pixel(x, y) & 0xFFFFFF) == warn}
    mark = warm(icons.with_corner_mark(base, pal["warn"]))
    dot = warm(icons.with_corner_dot(base, pal["warn"]))
    assert len(mark) >= 8, f"{name}: the mark is {len(mark)}px of solid colour -- too small to see"
    assert all(x >= w // 2 and y < w // 2 for x, y in mark), "the mark left the top-right corner"
    assert not (mark & dot), "the problem mark and the unsaved dot share pixels"
    both = warm(icons.with_corner_mark(icons.with_corner_dot(base, pal["warn"]), pal["warn"]))
    assert mark <= both and len(both) > len(mark), "wearing both, one of them is lost"
    ground = pal["surface"]                          # the tree's ground
    assert theme._contrast(pal["warn"], ground) >= 3.0, \
        f"{name}: the mark is {theme._contrast(pal['warn'], ground):.2f}:1 on the tree"


def test_the_tree_really_is_on_the_ground_the_mark_was_measured_against(win, app):
    img = win.tree.viewport().grab().toImage()
    assert QColor(img.pixel(img.width() - 3, img.height() - 3)).name() == QColor(win.pal["surface"]).name()


# =========================================================================== the doors that arrive
@pytest.fixture
def campaign(app, tmp_path, monkeypatch):
    """GLADE (the entry) has two doors into TRAIL: one whose entrance TRAIL has an arrival row for, one
    it does not. TRAIL also has an arrival row no door uses."""
    from ff9mapkit import campaign as C
    from ff9mapkit import prefs
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import shell
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    root = tmp_path / "demo"
    root.mkdir()
    mem = [C.Member(100, 30100, "GLADE", "borrow", 11, "", "GLADE/GLADE.field.toml", False),
           C.Member(101, 30101, "TRAIL", "borrow", 11, "", "TRAIL/TRAIL.field.toml", False)]
    edges = [{"frm": "GLADE", "to": "TRAIL", "entrance": 2, "story_conditional": False},
             {"frm": "GLADE", "to": "TRAIL", "entrance": 5, "story_conditional": False}]
    plan = C.CampaignPlan(name="Demo", mod_folder="M", id_base=30100, flag_base=C.FIRST_SAFE_FLAG,
                          flags_per_field=64, entry_name="GLADE", entry_entrance=0,
                          members=mem, edges=edges, seams=[])
    (root / "campaign.toml").write_text(C.render_campaign_toml(plan), encoding="utf-8")
    for nm in ("GLADE", "TRAIL"):
        (root / nm).mkdir()
    (root / "GLADE" / "GLADE.field.toml").write_text(
        '[field]\nid = 30100\nname = "GLADE"\narea = 11\n\n[player]\nspawn = [0, 0]\n\n'
        '[[gateway]]\nname = "east"\nto = 30101\nentrance = 2\n\n'
        '[[gateway]]\nname = "west"\nto = 30101\nentrance = 5\n', encoding="utf-8")
    (root / "TRAIL" / "TRAIL.field.toml").write_text(
        '[field]\nid = 30101\nname = "TRAIL"\narea = 11\n\n[player]\nspawn = [0, 0]\n\n'
        '[[player.arrival]]\nentrance = 2\npos = [10, 20]\n\n'
        '[[player.arrival]]\nentrance = 7\npos = [70, 70]\n', encoding="utf-8")
    w = shell.Workspace(pick_palette("dark"))
    assert w.open_campaign(root / "campaign.toml")
    yield w
    w.close()


def test_a_field_lists_the_doors_that_arrive_and_where_each_lands(campaign, app):
    w = campaign
    w._goto_row("TRAIL", "player")
    _pump(app)
    body = w.insp_body.text()
    assert "DOORS THAT ARRIVE HERE" in body, body
    assert 'href="goto:obj:GLADE:gateway:0"' in body and "lands at arrival 2" in body and "(10, 20)" in body
    assert 'href="goto:obj:GLADE:gateway:1"' in body and "lands on the spawn" in body
    assert "no arrival row for entrance 5" in body
    assert "arrival 7: no door in this campaign arrives with entrance 7" in body


def test_a_doors_card_says_everywhere_it_leads(campaign, app):
    """``[[gateway]] later``: the card named the first destination alone, which is half of where the door goes. The
    later ones are listed (a member as a link), each under its flag's own link, and one nobody owns is a warning."""
    w = campaign
    data = w._doc("GLADE").data
    data["flag"] = [{"name": "bells_down", "index": 8720}]
    data["gateway"][0]["later"] = [{"requires_flag": "bells_down", "to": 30100}]
    w._goto_row("GLADE", "gateway:0")
    _pump(app)
    body = w.insp_body.text()
    assert "gateway → " in body and "later #0 → " in body and ">GLADE</a>" in body, body
    assert "leads elsewhere when set" in body and "bells_down" in body and "not in this campaign" not in body
    data["gateway"][0]["later"].append({"requires_flag": 8721, "to": 9899})
    w._goto_row("GLADE", "gateway:1")
    w._goto_row("GLADE", "gateway:0")
    _pump(app)
    body = w.insp_body.text()
    assert "later #1 → field 9899" in body and "not in this campaign" in body, body


def test_the_player_card_writes_its_arrival_rows_in_words(campaign, app):
    """The card whose subject IS the arrival rows printed them as a Python literal cut off mid-row."""
    w = campaign
    w._doc("TRAIL").data["player"]["arrival"][0]["face"] = 192
    w._doc("TRAIL").data["player"]["arrival"].append("junk")       # a hostile row must not blank the card
    w._goto_row("TRAIL", "player")
    _pump(app)
    body = w.insp_body.text()
    assert "spawn: at 0, 0" in body and "arrival 2: at 10, 20 · facing east" in body, body
    assert "arrival 7: at 70, 70" in body and "malformed row" in body
    assert "{" not in body and "&#x27;entrance" not in body and "'entrance'" not in body, "a raw literal is back"


def test_an_unnamed_door_is_not_just_a_number(campaign, app):
    """The tree calls an unnamed gateway "#1" under the heading "Gateways"; a link has no heading."""
    w = campaign
    w._doc("GLADE").data["gateway"][1].pop("name")
    w._goto_row("TRAIL", "player")
    _pump(app)
    body = w.insp_body.text()
    assert "GLADE · gateway #1" in body and "GLADE · east" in body, body


def test_a_door_link_selects_the_gateway_in_the_other_field(campaign, app):
    w = campaign
    w._goto_row("TRAIL", "player")
    _pump(app)
    w._inspect_link("goto:obj:GLADE:gateway:1")
    _pump(app)
    cur = w.tree.currentItem()
    assert w._payload(cur)[2] == "gateway:1" and w._payload(w._ancestor_field(cur))[1] == "GLADE"
    assert 'href="goto:obj:TRAIL:player"' in w.insp_body.text(), "the gateway does not link back"


def test_the_entry_field_is_arrived_at_by_the_campaign_itself(campaign, app):
    w = campaign
    w._goto_row("GLADE", "player")
    _pump(app)
    body = w.insp_body.text()
    assert "the campaign's start" in body and "lands on the spawn" in body
    assert "no arrival row" not in body, "a field with no arrival rows is not missing one"


def test_the_door_list_agrees_with_the_campaign_check(campaign, app):
    """Same doors, same verdicts: every entrance the check calls uncovered is a line that says so."""
    from pathlib import Path
    from ff9mapkit import campaign as C
    w = campaign
    warnings = "\n".join(C.lint_campaign(w.plan, Path(w.campaign_path).parent)[1])
    uncovered = re.findall(r"inbound entrance (\d+)", warnings)
    unrouted = re.findall(r"arrival\]\] entrance (\d+) is not routed", warnings)
    assert uncovered == ["5"] and unrouted == ["7"], \
        f"the campaign check no longer says what this fence reads:\n{warnings}"
    w._goto_row("TRAIL", "player")
    _pump(app)
    body = w.insp_body.text()
    for ent in uncovered:
        assert f"no arrival row for entrance {ent}" in body
    for ent in unrouted:
        assert f"arrival {ent}: no door in this campaign" in body


def test_a_loose_field_has_no_door_list(win, app):
    _select(win, app, "player")
    assert "DOORS THAT ARRIVE HERE" not in win.insp_body.text()


# =========================================================================== the behavior link
def test_a_link_to_the_behavior_block_opens_its_tab(win, app):
    _data(win)["behavior"] = {"unit": [{"npc": "ann"}]}
    _select(win, app, "npc:1")
    body = win.insp_body.text()
    assert f'href="goto:obj:{_M}:behavior"' in body and "the Behavior tab" in body, body
    win._inspect_link(f"goto:obj:{_M}:behavior")
    _pump(app)
    assert win.tabs.currentWidget() is win.behavior_doc
