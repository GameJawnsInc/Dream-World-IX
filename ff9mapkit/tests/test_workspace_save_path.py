"""The save path never reports success over an edit that did not reach disk (GUI audit, batch 2).

* Save All skipped protected and failing files in silence and posted a green "Saved N"; it ignored an
  invalid open form. It now names each failure with its reason and returns False, which F9 and the Build
  tab's own buttons spend.
* The close / switch prompt's Save swallowed write errors and closed the window anyway.
* The Build tab's Build / Deploy / Check read the file on disk with no save first.
* A refused tree switch left the highlight on the clicked row over the OLD form.
* A Choice's option form persisted only through its Update button.
* Journey manifest writes rewrote the protected bundled hub, and one path skipped the parse check.

Offscreen is sound here: every fence reads the file's data, a return value, or the Problems rows.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt                                                      # noqa: E402
from PySide6.QtTest import QTest                                                   # noqa: E402
from PySide6.QtWidgets import (QApplication, QFormLayout, QLineEdit, QListWidget,  # noqa: E402
                               QPushButton)

from ff9mapkit.workspace import anim                                               # noqa: E402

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

[[npc]]
name = "bob"
preset = "vivi"
pos = [0, 0]

[[npc]]
name = "ann"
preset = "vivi"
pos = [600, -900]

[[choice]]
npc = "bob"
prompt = "Open the gate?"
[[choice.options]]
text = "Yes"
party_add = ["vivi"]
[[choice.options]]
text = "No"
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


def _header_input(win, label):
    lay = win.doc_host_lay
    form = next(lay.itemAt(i).widget() for i in range(lay.count())
                if lay.itemAt(i).widget() is not None
                and isinstance(lay.itemAt(i).widget().layout(), QFormLayout))
    return next(w for w in form.findChildren(QLineEdit) if w.accessibleName() == label)


def _said(win) -> str:
    return win.banner.text() + " | " + " | ".join(win.problems.item(i).text() for i in range(win.problems.count()))


def _edit_bob(win, app, name="rob"):
    _select(win, app, "npc:0")
    _header_input(win, "Name").setText(name)


# ------------------------------------------------------------------ Save All
def test_save_all_names_a_protected_field_and_fails(win, app, monkeypatch):
    from ff9mapkit.workspace import shell
    _edit_bob(win, app)
    monkeypatch.setattr(shell, "protected_reason", lambda p: "it is a bundled example")
    assert win._save_all() is False
    assert f"{_M}: it is a bundled example" in _said(win), _said(win)
    assert "1 could not be written" in win.banner.text()
    assert _M in win._dirty_members(), "the edit is still in memory, still unsaved"


def test_save_all_names_a_failed_write(win, app, monkeypatch):
    _edit_bob(win, app)
    win._commit_active_ck()

    def boom():
        raise PermissionError("the file is locked")
    monkeypatch.setattr(win._docs[_M], "save", boom)
    assert win._save_all() is False
    assert "the file is locked" in _said(win)


def test_save_all_refuses_over_an_invalid_open_form(win, app, monkeypatch):
    _edit_bob(win, app)
    monkeypatch.setattr(win, "_commit_active_ck", lambda: False)
    assert win._save_all() is False
    assert "invalid value" in _said(win) and "not saved" in win.banner.text()


def test_save_all_with_nothing_to_save_says_so(win, app):
    assert win._save_all() is True
    assert "Nothing to save" in win.statusBar().currentMessage()


def test_save_all_writes_and_reports_success(win, app, tmp_path):
    _edit_bob(win, app)
    assert win._save_all() is True
    assert "Saved 1 field(s)" in win.banner.text()
    assert 'name = "rob"' in (tmp_path / "T.field.toml").read_text(encoding="utf-8")


# ------------------------------------------------------------------ the close prompt
@pytest.mark.parametrize("go_on", [False, True])
def test_a_failed_save_in_the_close_prompt_asks_before_closing(win, app, monkeypatch, go_on):
    _edit_bob(win, app)
    monkeypatch.setenv("QT_QPA_PLATFORM", "windows")   # read by the guard only: the app is built
    monkeypatch.setattr(win, "_ask_unsaved_fields", lambda dirty: "save")

    def boom():
        raise PermissionError("the file is locked")
    win._commit_active_ck()
    monkeypatch.setattr(win._docs[_M], "save", boom)
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, text: asked.append(text) or go_on)
    assert win._maybe_prompt_unsaved(closing=True) is go_on
    assert asked and "the file is locked" in asked[-1], "the failure is named in the question"


# ------------------------------------------------------------------ the Build tab saves first
def test_the_build_tab_spends_the_save_first_hook(win):
    assert win.build_deploy._before_go == win._save_before_build   # THE CALL-SITE LAW


def test_a_refused_save_starts_no_build(app, tmp_path):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.builddoc import BuildDoc
    from pathlib import Path
    ran = []
    doc = BuildDoc(pick_palette("dark"), Path(__file__).resolve().parents[2],
                   run=lambda argv, **kw: ran.append(argv) or True, problems=lambda *a, **k: None,
                   before_go=lambda *_: False)
    f = tmp_path / "F.field.toml"
    f.write_text('[field]\nid = 4008\nname = "F"\narea = 11\n', encoding="utf-8")
    doc.path.setText(str(f))
    doc._confirm = lambda *a, **k: True
    doc.on_go()
    doc.on_check()
    assert not ran, "a refused save must start nothing"


def test_save_before_build_saves_a_dirty_field(win, app, tmp_path):
    _edit_bob(win, app)
    assert win._save_before_build() is True
    assert 'name = "rob"' in (tmp_path / "T.field.toml").read_text(encoding="utf-8")


# ------------------------------------------------------------------ a refused switch keeps its highlight
def test_a_refused_tree_switch_keeps_the_highlight_on_the_open_form(win, app, monkeypatch):
    bob = _select(win, app, "npc:0")
    ann = _select(win, app, "npc:1")
    bob = _select(win, app, "npc:0")
    assert bob is not None and ann is not None and bob is not ann
    monkeypatch.setattr(win, "_commit_active_ck", lambda: False)
    win.tree.setCurrentItem(ann)
    _pump(app)
    assert win.tree.currentItem() is bob, "the highlight must stay on the row whose form is open"


# ------------------------------------------------------------------ a Choice's option form
def _option_text_box(win, text):
    return next(w for w in win.doc_host.findChildren(QLineEdit) if w.text() == text)


def test_an_option_edit_is_saved_without_update(win, app, tmp_path):
    _select(win, app, "choice:0")
    _option_text_box(win, "Yes").setText("Yes, open it")
    assert win._save_all() is True
    opts = win._doc(_M).data["choice"][0]["options"]
    assert opts[0]["text"] == "Yes, open it", "Save must fold the open option form"
    assert "Yes, open it" in (tmp_path / "T.field.toml").read_text(encoding="utf-8")


def test_an_option_edit_survives_a_tree_switch(win, app):
    _select(win, app, "choice:0")
    _option_text_box(win, "Yes").setText("Sure")
    _select(win, app, "npc:1")
    assert win._doc(_M).data["choice"][0]["options"][0]["text"] == "Sure"
    assert _M in win._dirty_members()


# ------------------------------------------------------------------ journey manifest writes
def test_the_journey_writer_refuses_a_protected_or_broken_hub(win, tmp_path, monkeypatch):
    from ff9mapkit.workspace import shell
    hub = tmp_path / "journeys.toml"
    hub.write_text('[hub]\nname = "H"\nid = 4600\n', encoding="utf-8")
    monkeypatch.setattr(win, "journey_root", str(hub))
    with pytest.raises(OSError, match="would no longer parse"):
        win._write_journey("[hub\n")
    assert hub.read_text(encoding="utf-8").startswith("[hub]"), "nothing was written"
    win._write_journey('[hub]\nname = "H2"\nid = 4600\n')
    assert 'name = "H2"' in hub.read_text(encoding="utf-8")
    monkeypatch.setattr(shell, "protected_reason", lambda p: "it is the bundled world_hub")
    with pytest.raises(OSError, match="protected"):
        win._write_journey('[hub]\nname = "H3"\nid = 4600\n')
    assert 'name = "H2"' in hub.read_text(encoding="utf-8")


# ------------------------------------------------------------------ the review of batch 2
def test_an_option_fold_keeps_the_keys_its_form_does_not_show(win, app):
    """The fold replaced the whole option dict: a party add (not on the form) vanished on the next boundary."""
    from ff9mapkit.editor import forms
    assert "party_add" not in {f.key for f in forms.CHOICE_OPTION_SPEC}, "fixture: party_add must be off the form"
    _select(win, app, "choice:0")
    _option_text_box(win, "Yes").setText("Go")
    assert win._save_all() is True
    opt = win._doc(_M).data["choice"][0]["options"][0]
    assert opt["text"] == "Go" and opt["party_add"] == ["vivi"]


def _footer_save(win):
    return next(b for b in win.doc_scroll.footer().findChildren(QPushButton) if b.text() == "Save")


def test_the_choice_pages_own_save_folds_the_open_option(win, app, tmp_path):
    _select(win, app, "choice:0")
    _option_text_box(win, "Yes").setText("Sure thing")
    _footer_save(win).click()
    _pump(app)
    assert "Sure thing" in (tmp_path / "T.field.toml").read_text(encoding="utf-8"),         "the page Save marked the field clean without the option edit"


def _opts_list(win):
    return next(w for w in win.doc_host.findChildren(QListWidget) if w.count() == 2 or w.count() == 1)


def test_a_refused_option_switch_holds_through_a_real_click(win, app):
    _select(win, app, "choice:0")
    _option_text_box(win, "Yes").setText("")           # an option needs text: the fold refuses
    lst = _opts_list(win)
    rect = lst.visualItemRect(lst.item(1))
    QTest.mouseClick(lst.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    _pump(app)
    assert lst.currentRow() == 0, "the click moved the list off the option whose typing is unfolded"
    assert lst.item(0).isSelected() and not lst.item(1).isSelected()


def test_remove_leaves_no_orphan_option_form(win, app):
    _select(win, app, "choice:0")
    next(b for b in win.doc_host.findChildren(QPushButton) if b.text() == "Remove").click()
    from PySide6.QtCore import QEvent
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)   # what a real event loop does next
    _pump(app)
    texts = [w.text() for w in win.doc_host.findChildren(QLineEdit)]
    assert "Yes" not in texts and "No" in texts, "the removed option's form is still open"


def test_save_all_keeps_the_folds_own_reason(win, app):
    _select(win, app, "choice:0")
    _option_text_box(win, "Yes").setText("")
    assert win._save_all() is False
    assert "needs text" in _said(win), _said(win)


def test_an_unrelated_unsaved_field_does_not_block_another_targets_build(win, app, tmp_path):
    other = tmp_path / "OTHER.field.toml"
    win._save_left = {"members": [_M], "battle": False}
    assert win._unsaved_in_target(str(other)) == [], "T has nothing to do with OTHER's build"
    assert win._unsaved_in_target(str(tmp_path / "T.field.toml")) == [_M]
    assert win._unsaved_in_target(None) == [_M]
