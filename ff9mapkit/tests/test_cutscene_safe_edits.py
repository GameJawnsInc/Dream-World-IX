"""Fences for the Cutscene tab's edits that went wrong without saying so: a read-only field (a bundled
example) took every edit and Save then refused them all, and the banner told the author to copy the
field with nothing that made the copy; Duplicate made a build error every time (the copy plays when
its original does); "Add scene..." promised a question and asked none; and closing the window raised
from a queued call that outlived the PROBLEMS list.
"""
from __future__ import annotations

import inspect
import os
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, Qt                         # noqa: E402
from PySide6.QtGui import QKeyEvent                           # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton   # noqa: E402

from ff9mapkit.editor.theme import pick_palette              # noqa: E402
from ff9mapkit.workspace import cutscenedoc, shell, widgets  # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc      # noqa: E402
from tests.test_cutscenedoc import FIELD_TOML, _fed, _mesh_bytes, _shown   # noqa: E402
from tests.test_workspace_cutscene_b6 import _no_real_install, _toml   # noqa: E402,F401  (an autouse fixture)

_PROTECTED = "that is a bundled example -- edit a copy, or scaffold one with `ff9mapkit new`"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def edits():
    return []


@pytest.fixture
def copies():
    return []


@pytest.fixture
def doc(app, edits, copies):
    d = CutsceneDoc(pick_palette("dark"), on_edit=lambda member, label: edits.append(label),
                    copy_field=copies.append)
    yield d
    d.hide()
    d.instruments.setParent(None)


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_restage_timer", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


def _settle():
    QApplication.processEvents()
    QApplication.processEvents()


def _read_only(doc, tmp_path, toml=FIELD_TOML, w=1500):
    _shown(doc, tmp_path, w=w, toml=toml)
    doc.show_field("GLEN", tomllib.loads(toml), tmp_path / "GLEN.field.toml", readonly_reason=_PROTECTED)
    _settle()
    return doc._raw


# ============================================================================================
# 1: closing the window
# ============================================================================================
def test_the_problems_lists_queued_resize_outlives_the_list(doc, tmp_path):
    """Closing the window deleted the PROBLEMS list while a queued resize was waiting, and the resize
    asked the list its row count: a RuntimeError out of the event loop (render-caught)."""
    import shiboken6
    lost = FIELD_TOML.replace('walk = "altar"', 'walk = "nowhere"')
    _shown(doc, tmp_path, toml=lost)
    assert doc.problems_list.count() > 0, "premise: the list has rows"
    shiboken6.delete(doc.problems_list)
    doc._fit_problems()                                # nothing raised
    assert not shiboken6.isValid(doc.problems_list)


# ============================================================================================
# 2: a read-only field is read-only
# ============================================================================================
def test_a_read_only_field_has_no_editing_controls(doc, tmp_path):
    _read_only(doc, tmp_path)
    for b in (doc.add_step_btn, doc.settings_btn, doc.add_scene_btn, doc.dup_scene_btn, doc.del_scene_btn):
        assert not b.isEnabled(), f"{b.text()} is live on a read-only field"
        assert "read-only" in b.toolTip()
    lad = doc.ladder
    assert lad.actions == {}
    assert not any(r.findChildren(cutscenedoc._RowTool) for r in lad._rows), "a row still has its tools"
    assert all(r.grip is None for r in lad._rows), "a row can still be dragged"
    assert not doc.cast_add.isEnabled()
    outs = [b for b in doc.cast_strip.findChildren(QPushButton) if "out of this scene" in b.accessibleName()]
    assert outs and all(b.isHidden() for b in outs), "the cast strip's x still shows"
    assert doc._rail_actions() == []
    doc._on_step_select(0)                             # a walk selected: nothing on the stage to drag
    assert doc._stage_handles() is None and not doc.canvas._edit
    assert doc.board_btn.isEnabled(), "watching the storyboard changes nothing: it stays"


def test_no_road_in_edits_a_read_only_field(doc, tmp_path, edits):
    """The controls are off, and the same rule stands at every method a key, a menu, a drag or a
    seam could still reach."""
    import copy
    raw = _read_only(doc, tmp_path)
    before = copy.deepcopy(raw)
    doc._add_step()
    doc._edit_step(0)
    doc._move_step(0, 1)
    doc._move_step_to(0, 2)
    doc._dup_step(0)
    doc._del_step(0)
    doc._add_scene()
    doc._dup_scene()
    doc._del_scene()
    doc._apply_settings()
    doc._add_cast("Tam")
    doc._remove_cast("Cid")
    doc._apply_step()
    doc._on_stage_move(("target", 0, 0), 10, 20)
    doc._on_stage_insert(("path_pt", 0, 0, 0))
    doc._on_stage_delete(("path_pt", 0, 0, 0))
    doc._after_cast_edit("add Tam to the scene")
    doc.ladder._on_row_key(0, "delete")
    assert doc._raw == before and not edits, "a read-only field changed"
    assert doc.editor.scene is None, "a step editor opened on a read-only field"


def test_every_method_that_edits_the_document_is_guarded():
    """A law in a docstring is a wish: every CutsceneDoc method that hands the shell an edit
    (``_after_edit``) wears the read-only guard, so a new one cannot forget it."""
    import ast
    import textwrap
    src = textwrap.dedent(inspect.getsource(CutsceneDoc))
    tree = ast.parse(src)
    cls = tree.body[0]
    loose = []
    for fn in cls.body:
        if not isinstance(fn, ast.FunctionDef) or fn.name in ("_after_edit",):
            continue
        calls = {n.func.attr for n in ast.walk(fn) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
                 and n.func.value.id == "self"}
        if "_after_edit" in calls:
            guarded = any(isinstance(d, ast.Name) and d.id == "_writes" for d in fn.decorator_list)
            if not guarded:
                loose.append(fn.name)
    assert not loose, f"edits a read-only field could still reach: {loose}"


def test_the_banner_offers_the_copy_and_says_the_tools_are_off(doc, tmp_path, copies):
    _read_only(doc, tmp_path)
    assert doc.ro_bar.isVisible() and doc.copy_btn.isVisible()
    assert doc.ro_banner.text() == widgets.protected_words(_PROTECTED, copy_button=True)
    assert "nothing here can change it" in doc.ro_banner.text() and "cannot be saved" not in doc.ro_banner.text()
    doc.copy_btn.click()
    assert copies == ["GLEN"], "the button did not ask the shell for the copy"


def test_an_open_settings_card_closes_when_its_field_turns_out_read_only(doc, tmp_path):
    """The same field shown again read-only (a field switch closes the card on its own; this one is
    not a switch): the card had been left open over a field nothing may change."""
    _shown(doc, tmp_path)
    doc.settings_btn.setChecked(True)
    assert not doc.settings_card.isHidden()
    doc.show_field("GLEN", doc._raw, doc._path, readonly_reason=_PROTECTED)
    assert not doc.settings_btn.isChecked() and doc.settings_card.isHidden()


def test_without_a_copy_door_the_banner_says_what_it_always_said(app, tmp_path):
    d = CutsceneDoc(pick_palette("dark"))
    try:
        _shown(d, tmp_path)
        d.show_field("GLEN", tomllib.loads(FIELD_TOML), tmp_path / "GLEN.field.toml", readonly_reason=_PROTECTED)
        assert d.copy_btn.isHidden() and "cannot be saved" in d.ro_banner.text()
    finally:
        d.hide()
        d.instruments.setParent(None)


def test_a_writable_field_after_a_read_only_one_has_everything_back(doc, tmp_path):
    _shown(doc, tmp_path, w=1500)
    tips = {b: b.toolTip() for b in (doc.add_step_btn, doc.settings_btn, doc.add_scene_btn,
                                     doc.dup_scene_btn, doc.del_scene_btn)}
    doc.show_field("GLEN", tomllib.loads(FIELD_TOML), tmp_path / "GLEN.field.toml", readonly_reason=_PROTECTED)
    doc.show_field("GLEN", tomllib.loads(FIELD_TOML), tmp_path / "GLEN.field.toml")
    _settle()
    assert doc.ro_bar.isHidden()
    for b, tip in tips.items():
        assert b.isEnabled() and b.toolTip() == tip, b.text()
    assert doc.ladder.actions and doc.ladder._rows[0].findChildren(cutscenedoc._RowTool)
    assert doc.cast_add.isEnabled()
    assert doc._rail_actions()


def test_a_read_only_field_with_no_scene_offers_no_add(doc, tmp_path):
    bare = FIELD_TOML.split("[[cutscene]]")[0]
    _read_only(doc, tmp_path, toml=bare)
    assert doc._stack.currentWidget() is doc._guide_page
    assert not [b for b in doc._guide_page.findChildren(QPushButton) if b.text() == "Add a scene"]


def test_a_read_only_rows_keys_do_nothing(doc, tmp_path, edits):
    _read_only(doc, tmp_path)
    row = doc.ladder._rows[0]
    ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(row, ev)
    _settle()
    assert len(doc._steps()) == 3 and not edits


# ============================================================================================
# 2: the shell makes the copy
# ============================================================================================
@pytest.fixture
def example(app, tmp_path, monkeypatch):
    """A Workspace with a 'bundled example' open: a field folder under tmp ``examples/`` (the shell's
    own protected_reason, answering for that folder as the real one does for the kit's)."""
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    ex = tmp_path / "examples"
    src = ex / "glen"
    src.mkdir(parents=True)
    (src / "GLEN.field.toml").write_text(_toml("GLEN", 30998), encoding="utf-8")
    (src / "walkmesh.bgi").write_bytes(_mesh_bytes())
    (src / "art").mkdir()
    (src / "art" / "layer_0.png").write_bytes(b"png")

    def reason(p):
        try:
            Path(p).resolve().relative_to(ex.resolve())
        except ValueError:
            return None
        return _PROTECTED
    monkeypatch.setattr(shell, "protected_reason", reason)
    w = shell.Workspace(pick_palette("dark"))
    assert w.open_field(src / "GLEN.field.toml")
    w.tabs.setCurrentWidget(w.cutscene_doc)
    assert w.cutscene_doc._readonly, "premise: the example opens read-only"
    yield w, src
    w.hide()


def test_the_copy_lands_whole_in_the_folder_picked_and_opens_editable(example, tmp_path):
    w, src = example
    mine = tmp_path / "mine"
    mine.mkdir()
    w._ask_copy_dest = lambda s: str(mine)
    target = w._copy_protected_field("GLEN")
    assert target == mine / "glen"
    assert sorted(p.relative_to(target).as_posix() for p in target.rglob("*")) == \
        ["GLEN.field.toml", "art", "art/layer_0.png", "walkmesh.bgi"], "the folder did not come whole"
    assert Path(w.member_paths["GLEN"]) == (target / "GLEN.field.toml").resolve(), "the copy is not what is open"
    assert not w.cutscene_doc._readonly and w.cutscene_doc.ro_bar.isHidden(), "the copy opened read-only"
    assert w.cutscene_doc.add_step_btn.isEnabled()
    assert w.tabs.currentWidget() is w.cutscene_doc
    assert "yours to edit" in w.statusBar().currentMessage()
    assert (src / "GLEN.field.toml").read_text(encoding="utf-8") == _toml("GLEN", 30998), "the example changed"


def test_a_second_copy_never_writes_into_the_first(example, tmp_path):
    w, src = example
    mine = tmp_path / "mine"
    (mine / "glen").mkdir(parents=True)
    (mine / "glen" / "keep.txt").write_text("mine", encoding="utf-8")
    w._ask_copy_dest = lambda s: str(mine)
    target = w._copy_protected_field("GLEN")
    assert target == mine / "glen-2"
    assert (mine / "glen" / "keep.txt").read_text(encoding="utf-8") == "mine"
    assert sorted(p.name for p in (mine / "glen").iterdir()) == ["keep.txt"]


def test_a_copy_into_another_read_only_place_or_a_cancel_does_nothing(example, tmp_path):
    w, src = example
    w._ask_copy_dest = lambda s: None                  # the dialog cancelled
    assert w._copy_protected_field("GLEN") is None
    w._ask_copy_dest = lambda s: str(tmp_path / "examples")   # into the examples themselves
    assert w._copy_protected_field("GLEN") is None
    assert "Not copied" in w.statusBar().currentMessage()
    assert sorted(p.name for p in (tmp_path / "examples").iterdir()) == ["glen"]
    assert Path(w.member_paths["GLEN"]) == (src / "GLEN.field.toml").resolve(), "the example is still what is open"


def test_the_cutscene_tabs_button_reaches_the_shells_copy(example, tmp_path):
    w, _src = example
    mine = tmp_path / "mine"
    mine.mkdir()
    w._ask_copy_dest = lambda s: str(mine)
    w.cutscene_doc.copy_btn.click()
    assert (mine / "glen" / "GLEN.field.toml").exists()


# ============================================================================================
# 3, 4: Duplicate and Add scene open the new scene's settings
# ============================================================================================
def _focused(doc):
    w = QApplication.focusWidget()
    return w.accessibleName() if w is not None else None


def test_duplicate_opens_the_copys_settings_at_its_beat_and_says_why(doc, tmp_path, edits):
    """Every Duplicate was a build error: the copy plays at the same point as its original."""
    from tests.test_cutscenedoc import _focused_doc
    _focused_doc(doc, tmp_path)
    doc.rail.setCurrentRow(0)
    doc.dup_scene_btn.click()
    _settle()
    assert doc._scene == 1 and len(edits) == 1
    assert doc.settings_btn.isChecked() and not doc.settings_card.isHidden(), "the copy's settings did not open"
    assert "same point of the story as scene #0" in doc.settings_note.text()
    assert doc.settings_note.property("state") == "warn", "the clash is real: it is said as one"
    assert _focused(doc) == "Requires beat", _focused(doc)
    box = next(le for le in doc.settings_card.findChildren(QLineEdit) if le.accessibleName() == "Requires beat")
    assert box.selectedText() == "100", "the beat is selected, ready to type over"
    box.setText("150")
    doc.settings_apply.click()
    assert not any(1 in p["scenes"] and p["short"] == "plays with another scene" for p in doc._problems)


def test_add_scene_opens_the_new_scenes_settings_at_its_name(doc, tmp_path, edits):
    from tests.test_cutscenedoc import _focused_doc
    _focused_doc(doc, tmp_path)
    n = len(doc._raw["cutscene"])
    doc.add_scene_btn.click()
    _settle()
    assert len(doc._raw["cutscene"]) == n + 1 and doc._scene == n
    assert doc.settings_btn.isChecked() and "Give it a name" in doc.settings_note.text()
    assert _focused(doc) == "Scene name", _focused(doc)
    assert "Its settings open" in doc.add_scene_btn.toolTip()
    assert "dispatch" not in doc.add_scene_btn.toolTip() and "mint" not in doc.add_scene_btn.toolTip()


def test_the_first_scene_from_the_guide_opens_its_settings_too(doc, tmp_path):
    bare = FIELD_TOML.split("[[cutscene]]")[0]
    _fed(doc, tmp_path, bare)
    assert doc._stack.currentWidget() is doc._guide_page
    doc._add_scene()
    _settle()
    assert doc._stack.currentWidget() is doc._content and doc.settings_btn.isChecked()


def test_a_duplicate_under_a_changed_step_is_refused_and_opens_nothing(doc, tmp_path, edits):
    _shown(doc, tmp_path)
    doc._edit_step(1)
    doc.editor.value_line.setText("64")
    doc.dup_scene_btn.click()
    assert not edits and not doc.settings_btn.isChecked()
