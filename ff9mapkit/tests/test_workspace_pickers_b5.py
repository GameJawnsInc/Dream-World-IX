"""Fences for the pickers batch (GUI audit, batch 5): Place's scene-twin join, the Info Hub's Enter key,
the field card picker's resize request, the never-freed animation picker dialogs, and the concept
resolver's word match over the tree's section keys. (The card pickers' decode-on-open and free-on-close
rows are master's file-backed icons + ``done()`` -> ``deleteLater``, fenced in test_field_cards and
test_model_cards.)

Offscreen, no install, no real caches: every thumbnail disk probe is patched to a miss, the
battle census is patched to explode if anything starts it, and each dialog under test is the dialog
alone (no Workspace).
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

import shiboken6                                                      # noqa: E402
from PySide6.QtCore import QEvent, Qt                                # noqa: E402
from PySide6.QtTest import QTest                                      # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog                   # noqa: E402

from ff9mapkit.editor.theme import pick_palette                       # noqa: E402
from ff9mapkit.scene import entityjoin                                # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _flush_deletes():
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


class _FakeDlg(QDialog):
    """A picker double: exec() answers at once; every instance is recorded so the test can ask
    whether the call site freed it."""
    made = []

    def __init__(self, parent=None, *a, **kw):
        super().__init__(parent)
        self.result = None
        self.place_member = None
        _FakeDlg.made.append(self)

    def exec(self):
        self.result = "7"
        return 1


# ============================================================================ placedoc: the scene twin
_Q = [[[500 + 200 * k, 500], [600 + 200 * k, 500], [600 + 200 * k, 600], [500 + 200 * k, 600]]
      for k in range(3)]


def _row_keyed_fork(app):
    """An --editable fork with a scene.toml: ``ff9mapkit import`` writes UNNAMED gateways, and the
    add-on carries each one's zone by ``row = i`` (it never rewrites the field.toml to name them)."""
    from tests.test_workspace_place import _placed
    data = {"field": {"source_field": 351},
            "gateway": [{"to": 101}, {"to": 102}, {"to": 103}],
            "npc": [{"name": "guard", "preset": "vivi"}]}
    scene = {"gateway": [{"row": i, "zone": _Q[i]} for i in range(3)],
             "npc": [{"row": 0, "pos": [0, 1500]}]}
    d, calls = _placed(app, data, scene=scene)
    return d, calls, data, scene


def test_place_joins_a_scene_row_by_row_key_as_the_build_does(app):
    d, _calls, data, scene = _row_keyed_fork(app)
    d.tools.set_current("regions")
    gws = [r for r in d._region_rows_cache if r["kind"] == "gateway"]
    assert [r["data_index"] for r in gws] == [0, 1, 2]
    joined = entityjoin.merge_entities(data["gateway"], scene["gateway"])
    for r in gws:                    # the twin Place judges by IS the row the build merges in
        assert r["scene"] is scene["gateway"][r["data_index"]], r
        assert joined[r["data_index"]]["zone"] == r["scene"]["zone"]
        assert "Blender" in r["label"], r["label"]


def test_deleting_or_reshaping_a_row_keyed_door_is_refused(app, monkeypatch):
    """Deleting door 0 here shifted doors 1-2 onto the scene rows keyed 0-1 (the build then failed
    "needs a 'to'"); a corner drag wrote a field.toml zone the scene's own zone overrode."""
    d, calls, data, _scene = _row_keyed_fork(app)
    d.tools.set_current("regions")
    i0 = next(r["i"] for r in d._region_rows_cache if r["kind"] == "gateway" and r["data_index"] == 0)
    d._on_region_deleted(i0)
    assert calls == [] and len(data["gateway"]) == 3, data["gateway"]
    assert "Blender" in d.status.text() and d.status.property("state") == "warn"
    assert "None" not in d.status.text(), "an unnamed twin must be named in words, not 'None'"
    d._on_region_changed(i0, [(510, 500), (610, 500), (610, 600), (510, 600)])
    assert calls == [] and all("zone" not in g for g in data["gateway"]), data["gateway"]
    monkeypatch.setattr(d, "_ask_field_id", lambda cur: 300)
    d._on_region_retarget(i0)                # the scene carries no 'to': the target is the field's
    assert data["gateway"][0]["to"] == 300 and len(calls) == 1


def test_a_row_keyed_npc_marker_is_blenders(app):
    d, calls, data, _scene = _row_keyed_fork(app)
    e = d._marker_owner({"kind": "npc", "index": 0, "label": "guard"})
    assert e["scene"] is _scene["npc"][0] and e["data_index"] == 0
    i = next(k for k, m in enumerate(d.canvas._markers) if m["kind"] == "npc")
    assert d.canvas._markers[i]["locked"], "Place must not offer a drag the scene overrides"
    d._on_marker_moved(i, {"xz": (0.0, 1000.0), "pos": (0.0, 0.0, 1000.0), "floor": 0, "tri": 0,
                           "s": 1.0, "stacked": []})
    assert calls == [] and "pos" not in data["npc"][0]


def test_the_twin_follows_every_rule_of_the_build_join(app):
    """Parity over the join's three keys (row, name, legacy order) and its misses, judged against
    entityjoin.merge_entities itself -- a second copy of a join is a second opinion."""
    from tests.test_workspace_place import _doc
    cases = [
        ([{"to": 1}, {"name": "b", "to": 2}], [{"name": "b", "zone": _Q[1]}, {"row": 0, "zone": _Q[0]}]),
        ([{"to": 1}, {"to": 2}], [{"zone": _Q[0]}, {"zone": _Q[1]}]),                 # legacy, in order
        ([{"to": 1}, {"to": 2}], [{"zone": _Q[0]}]),                                  # legacy miscount
        ([{"name": "a", "to": 1}], [{"row": 0, "zone": _Q[0]}, {"name": "a", "zone": _Q[1]}]),
        ([{"name": "a", "to": 1}], [{"name": "z", "zone": _Q[0]}]),
    ]
    for base, scene_list in cases:
        d, _ = _doc(app)
        d._data, d._scene = {"gateway": base}, {"gateway": scene_list}
        merged = entityjoin.merge_entities(base, scene_list)
        for i in range(len(base)):
            twin = d._scene_twin("gateway", i)
            want = {k: v for k, v in (twin or {}).items() if k != "row"}
            assert {**base[i], **want} == merged[i], (base, scene_list, i)
        d.close()


# ============================================================================ forms_qt: the Info Hub's Enter
def test_enter_in_the_info_hub_copies_the_name_and_never_starts_the_census(app, monkeypatch, tmp_path):
    from ff9mapkit.battle import locate as loc
    from ff9mapkit.workspace import forms_qt
    from ff9mapkit.workspace.forms_qt import CatalogLibrary

    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path))       # a cold, private battle-index cache
    loc._MEMO.clear()
    monkeypatch.setattr(forms_qt, "_locate_mod", None, raising=False)

    def _boom(*_a, **_k):
        raise RuntimeError("the census must not run in a test")
    monkeypatch.setattr(loc, "build_map", _boom)
    monkeypatch.setattr(loc, "_build_fresh", _boom, raising=False)

    lib = CatalogLibrary(None, None, pick_palette("dark"))
    lib.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    from PySide6.QtWidgets import QPushButton
    copy_name = next(b for b in lib.findChildren(QPushButton) if b.text() == "Copy name")
    built, copied = [], []
    lib.build_btn.clicked.connect(lambda: built.append(1))
    copy_name.clicked.connect(lambda: copied.append(1))
    try:
        lib.cats.setCurrentRow(lib._cat_kinds.index("encounter"))
        lib.show()
        app.processEvents()
        assert lib.build_btn.isVisible(), "the Encounters section shows its Build button"
        assert copy_name.isDefault() and not lib.build_btn.isDefault()
        lib.q.setFocus()
        QTest.keyClicks(lib.q, "gob")
        QTest.keyClick(lib.q, Qt.Key.Key_Return)
        if lib.lst.count():
            lib.lst.setCurrentRow(0)
        lib.lst.setFocus()
        QTest.keyClick(lib.lst, Qt.Key.Key_Return)
        app.processEvents()
        assert built == [], "Enter clicked the hidden-default Build battle index (a ~10 s census)"
        assert len(copied) == 2, "Enter is Copy name, in the search box and in the list"
        assert not any(b.autoDefault() for b in (lib.build_btn, lib.blender_btn))
    finally:
        lib.close()
        lib.deleteLater()
        _flush_deletes()
        loc._MEMO.clear()


# ============================================================================ the never-freed pickers
def test_pick_animation_frees_its_dialog(app, monkeypatch):
    from ff9mapkit.workspace import animpicker
    monkeypatch.setattr(animpicker, "AnimPickerDialog", _FakeDlg)
    _FakeDlg.made.clear()
    got = animpicker.pick_animation(None, pick_palette("dark"), kinds=["anim"], current="")
    (dlg,) = _FakeDlg.made
    _flush_deletes()
    assert got == "7" and not shiboken6.isValid(dlg)


def test_a_slot_browse_frees_its_nested_dialog(app, monkeypatch):
    """The slots mode's Browse… hands the nested picker the SHARED frame service: a never-freed child
    kept its four signal connections to it for as long as the parent lived, one more per click."""
    from ff9mapkit.editor import forms
    from ff9mapkit.workspace import animpicker
    from tests.test_anim_picker import _StubAnimFrames
    parent = animpicker.AnimPickerDialog(None, pick_palette("dark"), mode="slots", block=None,
                                         current="", anim_frames=_StubAnimFrames())
    monkeypatch.setattr(animpicker, "AnimPickerDialog", _FakeDlg)
    _FakeDlg.made.clear()
    slot = forms.ANIM_SLOTS[0]
    parent._browse_slot(slot)
    (dlg,) = _FakeDlg.made
    _flush_deletes()
    assert parent.slot_edits[slot].text() == "7" and not shiboken6.isValid(dlg)
    parent.deleteLater()
    _flush_deletes()


# ============================================================================ fieldcards: resize
# (The open's decode cost and the freed-on-close picker are master's own mechanism -- file-backed row
# icons and done() -> deleteLater -- fenced in test_field_cards / test_model_cards; only the resize
# request is this batch's.)
@pytest.fixture
def previews_on(monkeypatch):
    """Previews on, every disk probe a miss: no real thumbs cache is read."""
    from ff9mapkit.workspace import thumbs as thumbs_mod
    monkeypatch.setattr(thumbs_mod, "enabled", lambda: True)
    monkeypatch.setattr(thumbs_mod, "cached_thumb_fast", lambda _toml, _fid: None)


def test_a_resize_asks_for_the_cards_it_reveals(app, previews_on):
    from ff9mapkit.workspace.fieldcards import FieldCardPicker
    from tests.test_field_cards import _StubFieldThumbs
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs())
    try:
        dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        dlg.resize(500, 400)
        dlg.show()
        app.processEvents()
        dlg._scroll_timer.stop()
        dlg.resize(dlg.width() + 400, dlg.height() + 300)        # maximize, in effect
        app.processEvents()
        assert dlg._scroll_timer.isActive(), "a viewport resize must schedule the in-view request"
    finally:
        dlg.close()
        _flush_deletes()


# ============================================================================ concepts: the section keys
def test_every_tree_section_key_resolves_to_its_own_card_or_none():
    """The Inspector's 'About this…' resolves a selected group's SECTION KEY. A reverse substring sent
    'event' (the Events group) to the Story flag card, found inside 'geventglobal'. Every key the tree
    can show is pinned here: a new card that claims a section must be added on purpose."""
    from ff9mapkit.workspace import concepts
    from ff9mapkit.workspace.shell import _LISTS, _SINGLE
    want = {"field": "field", "encounter": "encounter", "prop": "prop", "gateway": "gateway",
            "flag": "story-flag", "journey_menu": "world-hub"}
    keys = ["field", "camera"] + [k for k, _l in _SINGLE] + [k for k, _l in _LISTS]
    got = {k: (c.term if (c := concepts.resolve(k)) else None) for k in keys}
    assert got == {k: want.get(k) for k in keys}, got
    assert concepts.resolve("events") is None
    # the word match keeps what the substring match was for
    assert concepts.resolve("story flag").term == "story-flag"
    assert concepts.resolve("gEventGlobal[0x10]").term == "story-flag"
    assert concepts.resolve("walk").term == "walkmesh"          # a word still being typed


# ============================================================================ the review of batch 5
def test_deleting_a_twinless_door_before_row_keyed_ones_is_refused(app):
    """Door 0 has NO scene twin, but doors 1-2 are joined by row = 1 / row = 2: deleting door 0 here
    shifts them onto the wrong scene rows, twin or not."""
    from tests.test_workspace_place import _placed
    data = {"field": {"source_field": 351},
            "gateway": [{"to": 100, "zone": _Q[0]}, {"to": 101}, {"to": 102}]}
    scene = {"gateway": [{"row": 1, "zone": _Q[1]}, {"row": 2, "zone": _Q[2]}]}
    d, calls = _placed(app, data, scene=scene)
    d.tools.set_current("regions")
    i0 = next(r["i"] for r in d._region_rows_cache if r["kind"] == "gateway" and r["data_index"] == 0)
    assert d._region_rows_cache[i0]["scene"] is None, "fixture: door 0 has no twin"
    d._on_region_deleted(i0)
    assert calls == [] and len(data["gateway"]) == 3, "the delete shifted the row-keyed doors"
    assert "position" in d.status.text() and d.status.property("state") == "warn"
    i2 = next(r["i"] for r in d._region_rows_cache if r["kind"] == "gateway" and r["data_index"] == 2)
    d._on_region_deleted(i2)                       # the LAST row shifts nothing -- but it has a twin
    assert len(data["gateway"]) == 3
