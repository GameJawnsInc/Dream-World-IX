"""Fences for C++-BUILT LIST ROWS (``widgets.add_row``) in the dialogs the Workspace frees.

The 2026-12-08 crash: Qt deleting a freed dialog deleted its list and then a Python-BUILT row, whose shiboken
wrapper's destructor ran into BindingManager::releaseWrapper on a wrapper already torn down (the animation
picker; named from the minidump's RTTI, never reproduced -- see test_anim_picker's fence). A row built in
C++ has no wrapper class, so Qt deletes it without calling shiboken. Every other dialog that is freed with
rows in a list now builds them that way:

  the deploy-drift change list (fenced in test_workspace_drift, beside its fixtures), the Ctrl-K palette,
  Save as prefab, the field and model card pickers, and the FF9-region checklist (region_catalog_list).

Each fence USES the surface the way an author does (browse, filter, tick), then asserts no row of its list
holds a live Python wrapper and none was built by Python. The probe's own ``item(i)`` temporaries die
inside ``_row_wrappers``, so whatever is still found was made and KEPT by the code under test.
"""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

import shiboken6                                                         # noqa: E402
from PySide6.QtCore import Qt                                            # noqa: E402
from PySide6.QtWidgets import QApplication, QListWidget, QListWidgetItem  # noqa: E402

from ff9mapkit.editor.theme import pick_palette                          # noqa: E402
from ff9mapkit.workspace import widgets                                  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _row_wrappers(lst):
    ptrs = {shiboken6.getCppPointer(lst.item(i))[0] for i in range(lst.count())}
    return [w for w in shiboken6.getAllValidWrappers()
            if isinstance(w, QListWidgetItem) and shiboken6.getCppPointer(w)[0] in ptrs]


def _assert_wrapperless(lst, what):
    assert lst.count() > 0, f"premise: {what} has rows"
    assert _row_wrappers(lst) == [], f"{what}: a row holds a live Python wrapper"
    assert not any(shiboken6.createdByPython(lst.item(i)) for i in range(lst.count())), \
        f"{what}: a row was built in Python (QListWidgetItem(...))"


# ------------------------------------------------------------------------------- the helper itself
def test_add_row_builds_in_cpp_and_reads_back_by_number(app):
    lst = QListWidget()
    a = widgets.add_row(lst, "plain")
    b = widgets.add_row(lst, "rich", data=7, tooltip="tip", check=Qt.CheckState.Checked, bold=True)
    c = widgets.add_row(lst, "grey", data="k", enabled=False)
    d = widgets.add_row(lst, "heading", pickable=False, foreground="#123456")
    assert (a, b, c, d) == (0, 1, 2, 3)
    assert widgets.row_data(lst, a) is None and widgets.row_data(lst, b) == 7
    assert widgets.row_data(lst, c) == "k" and widgets.row_data(lst, 99) is None
    assert widgets.row_data(lst, -1) is None and widgets.current_data(lst) is None
    lst.setCurrentRow(b)
    assert widgets.current_data(lst) == 7
    rb, rc, rd = lst.item(b), lst.item(c), lst.item(d)
    assert rb.toolTip() == "tip" and rb.checkState() == Qt.CheckState.Checked and rb.font().bold()
    assert rb.flags() & Qt.ItemFlag.ItemIsUserCheckable
    assert not (rc.flags() & Qt.ItemFlag.ItemIsEnabled)
    assert rd.flags() == Qt.ItemFlag.NoItemFlags and rd.foreground().color().name() == "#123456"
    del rb, rc, rd
    _assert_wrapperless(lst, "add_row's list")


def test_add_row_refuses_a_python_object_as_row_data(app):
    """A dict on a row rides it as a PyObject released in the middle of Qt's teardown -- the record belongs
    on the dialog, looked up by row number. A law in a docstring is a wish, so it raises."""
    lst = QListWidget()
    with pytest.raises(TypeError, match="plain value"):
        widgets.add_row(lst, "x", data={"anim_id": 1})
    assert lst.count() == 0, "a refused row is not half-added"


def test_list_heading_is_a_cpp_row(app):
    lst = QListWidget()
    row = widgets.list_heading(lst, "file.toml", bold=True)
    widgets.add_row(lst, "   a change")
    assert row == 0 and lst.item(0).flags() == Qt.ItemFlag.NoItemFlags and lst.property("headings") is True
    _assert_wrapperless(lst, "a headed list")


# ------------------------------------------------------------------------------- the dialogs
def test_the_region_checklist_rows_are_cpp_built(app):
    arcs = [SimpleNamespace(key="evil_forest", name="Evil Forest", seed=250, members=[250, 251], note="disc 1"),
            SimpleNamespace(key="ice_cavern", name="Ice Cavern", seed=300, members=None, note="")]
    lst = widgets.region_catalog_list(SimpleNamespace(title="t", arcs=arcs), exclude={"ice_cavern"})
    for i in range(lst.count()):                               # what Select all does (a temporary per row)
        it = lst.item(i)
        if it.flags() & Qt.ItemFlag.ItemIsEnabled:
            it.setCheckState(Qt.CheckState.Checked)
    del it
    assert [widgets.row_data(lst, i) for i in range(lst.count())] == ["evil_forest", "ice_cavern"]
    _assert_wrapperless(lst, "the region checklist")


def test_the_command_palette_rows_are_cpp_built(app):
    from ff9mapkit.workspace.palette import CommandPalette
    ran = []
    p = CommandPalette(None, [("Check", "command", lambda: ran.append("check")),
                              ("Cargo Room", "field", lambda: ran.append("cargo"))], pick_palette("dark"))
    p._refilter("zzzz-no-such-thing")                         # the unpickable "nothing matches" row
    assert p.lst.count() == 1 and p.lst.item(0).flags() == Qt.ItemFlag.NoItemFlags
    p._refilter("cargo")
    p.lst.activated.emit(p.lst.currentIndex())                # Enter / double-click on the row
    assert ran == ["cargo"], "activating the row still runs its command"
    _assert_wrapperless(p.lst, "the Ctrl-K palette")         # BEFORE a refill replaces the rows it touched
    p._refilter("")
    _assert_wrapperless(p.lst, "the Ctrl-K palette, refilled")


def test_the_save_prefab_rows_are_cpp_built_and_a_tick_still_counts(app):
    """The rows are C++-built, and a tick still reaches the dialog's OWN handler: the model's dataChanged
    replaced itemChanged (which handed Python a wrapper of the row), and the suggested name still follows."""
    from ff9mapkit.workspace.worldprefabsave import SavePrefabDialog
    isle = {"table": "island", "center": [672.0, -608.0], "radius": 60.0, "seed": 5.0, "ground": "desert",
            "step": 1}
    snow = {**isle, "ground": "snow"}
    steps = [{"row": r, "label": r["table"]} for r in (isle, snow)]
    dlg = SavePrefabDialog(steps, taken=set())
    before = dlg.name_edit.text()
    for i in range(dlg.list.count()):
        it = dlg.list.item(i)
        it.setCheckState(Qt.CheckState.Checked if it.checkState() != Qt.CheckState.Checked
                         else Qt.CheckState.Unchecked)
    del it
    assert dlg.name_edit.text() != before, "the name follows the ticks (the dialog heard them)"
    _assert_wrapperless(dlg.list, "Save as prefab")


def test_the_field_card_rows_are_cpp_built(app):
    from ff9mapkit.workspace.fieldcards import FieldCardPicker
    dlg = FieldCardPicker(None, pick_palette("dark"), None)
    if dlg.listw.count() == 0:
        pytest.skip("no baked realfield catalog on this machine")
    dlg.regions.setCurrentRow(1)                               # a region filter refills the cards
    for r in (0, 2, 1):
        dlg.listw.setCurrentRow(r)
    fid = widgets.current_data(dlg.listw)
    dlg.q.setText(str(fid))                                    # a search refill keeps the chosen card
    assert widgets.current_data(dlg.listw) == fid
    dlg._ok()
    assert dlg.result == str(fid)
    _assert_wrapperless(dlg.listw, "the field cards")
    _assert_wrapperless(dlg.regions, "the field cards' regions")


def test_the_model_card_rows_are_cpp_built(app):
    from ff9mapkit.workspace.modelcards import ModelCardPicker
    dlg = ModelCardPicker(None, pick_palette("dark"), None)
    for r in (0, 3, 2):
        dlg.listw.setCurrentRow(r)
    name = widgets.current_data(dlg.listw)
    dlg.listw.doubleClicked.emit(dlg.listw.currentIndex())     # a double-click answers
    assert dlg.result == name
    _assert_wrapperless(dlg.listw, "the model cards")
