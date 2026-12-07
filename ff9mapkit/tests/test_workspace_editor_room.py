"""Direction B, "the room is the editor" -- rung 0: the Editor's page is the selected row's FIELD drawn on its
own art, with that row's form beside it.

Before this, the Editor was a column of forms whose positions were coordinates typed into text boxes, and the
room those coordinates mean lived one tab away, on Place. Now one page holds both:

* the ROOM is a Place doc in its Select tool -- a click on a placed thing or a zone opens its form beside the
  room, the bare floor takes nothing, and the row whose form is open is drawn selected;
* the FORM sits where the Inspector sat, so the Editor declares its right pane shut (its handle stays);
* the two share one document, so the form is FOLDED before any gesture reaches the room -- otherwise its
  unfolded values would be written back over what the room changed (review finding P1, the class the tabs
  cure by folding on the way in);
* an edit made on the room undoes back to the Editor, on the form that was beside it;
* a placement on the room opens the new row's form at once.

Behaviour and data only -- no width or font claim -- so offscreen is sound here; the real geometry is read
from native snaps (tools/gui_snap.py room:*).
"""
from __future__ import annotations

import inspect
import os
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPointF, Qt                           # noqa: E402
from PySide6.QtGui import QKeyEvent, QMouseEvent                          # noqa: E402
from PySide6.QtWidgets import QApplication                                # noqa: E402

import ff9mapkit                                                          # noqa: E402
from ff9mapkit import imagefield                                          # noqa: E402
from ff9mapkit.editor.theme import pick_palette                           # noqa: E402
from ff9mapkit.scene import guide                                         # noqa: E402
from ff9mapkit.workspace import panes, shell                              # noqa: E402

_M = "ROOMY"
_TOML = ('[field]\nid = 30999\nname = "ROOMY"\narea = 11\nsource_field = 351\n\n'
         '[player]\nspawn = [0, 1200]\n\n'
         '[[npc]]\nname = "Sage"\npreset = "vivi"\npos = [-400, 1500]\n\n'
         '[[npc]]\nname = "Vivi"\npreset = "vivi"\npos = [400, 1500]\n\n'
         '[[gateway]]\nname = "door"\nto = 100\nzone = [[-200, 2200], [200, 2200], [200, 2400], [-200, 2400]]\n')
_FLOOR = [((-1000.0, 0.0, 500.0), (1000.0, 0.0, 500.0), (1000.0, 0.0, 2500.0)),
          ((-1000.0, 0.0, 500.0), (1000.0, 0.0, 2500.0), (-1000.0, 0.0, 2500.0))]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(pick_palette("dark"))
    p = tmp_path / "ROOMY.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    assert w.open_field(p)
    w.resize(1700, 1000)
    w.show()
    w.tabs.setCurrentWidget(w.editor_page)
    QApplication.processEvents()
    yield w
    w.hide()


def _data(win):
    return win._doc(_M).data


def _select(win, key=None):
    """Select a row the way a user does: by its row in the tree (None = the field's own row)."""
    item = win._object_item(_M, key) if key else win._member_items[_M]
    assert item is not None, f"the tree has no row for {key}"
    if win.tree.currentItem() is item:
        win._on_select()
    else:
        win.tree.setCurrentItem(item)
    QApplication.processEvents()


def _arm(win):
    """The Editor's room with its room loaded (a kit-built flat floor; no install, no disk)."""
    room = win.editor_room
    bundle = {"donor": 351, "source": ("real", 351), "cam_index": 0, "n_cams": 1,
              "cam": guide.make_camera(26.0, 3000.0, fov_x_deg=42.0), "png": None,
              "tris": _FLOOR, "floors": [0, 0]}
    room._bundles[(("real", 351), 0)] = bundle
    win._sync_editor_room()
    QApplication.processEvents()
    assert room._bundle() is not None and room.canvas._select_mode, "the room must arm in Select"
    return room


def _marker_of(room, kind, row):
    return next(n for n, e in enumerate(room._marker_rows_cache) if e["kind"] == kind and e["row"] is row)


def _viewport_pt(room, world_xyz):
    cx, cy = imagefield.world_point_to_click(room.canvas.camera(), world_xyz)
    return QPointF(room.canvas.mapFromScene(QPointF(cx, cy)))


def _click(room, pt, button=Qt.MouseButton.LeftButton):
    """A press and a release that do not travel, delivered the way Qt delivers them (the event filter and
    the canvas's own press resolution both see it -- a direct handler call would skip both)."""
    vp = room.canvas.viewport()
    g = QPointF(vp.mapToGlobal(pt.toPoint()))
    for t, held in ((QEvent.Type.MouseButtonPress, button), (QEvent.Type.MouseButtonRelease,
                                                              Qt.MouseButton.NoButton)):
        QApplication.sendEvent(vp, QMouseEvent(t, pt, g, button, held, Qt.KeyboardModifier.NoModifier))
    QApplication.processEvents()


def _type(win, field, text):
    win._save_ctx["getters"][field].__self__.setText(text)


# ------------------------------------------------------------------ the page
def test_the_editor_tab_is_the_room_beside_the_form(win):
    i = win.tabs.indexOf(win.editor_page)
    assert i >= 0 and win.tabs.tabText(i) == "Editor"
    assert win.tabs.indexOf(win.doc_scroll) == -1, "the form scroller is a PART of the page now, not a tab"
    assert win._room_split.widget(0) is win.editor_room and win._room_split.widget(1) is win.doc_scroll
    assert not win._room_split.isCollapsible(1), "the form must never be dragged away"
    assert win.editor_room.tools.current() == "select", "the room starts by picking, not adding"


def test_the_editor_declares_the_inspector_shut_and_keeps_its_handle(win):
    spec = panes.TAB_SPECS["editor"]
    assert (spec.left, spec.right) == (panes.TREE, None)
    assert panes.TAB_SPECS["map"] == panes.CLASSIC, "the Map keeps the card: only the Editor gave it up"
    win._apply_panes(win.editor_page)
    QApplication.processEvents()
    assert win._central_split.sizes()[2] == 0
    assert win._central_split.count() == 3, "shut, never removed: a drag must still open it"


def test_the_form_takes_a_text_unit_share_and_the_room_the_rest():
    assert panes.room_form_width(2000, 8.0) == 448                 # 56 characters
    assert panes.room_form_width(600, 8.0) == 330                  # ...held under 55 % of the page
    assert panes.room_form_width(600, 8.0, floor_px=400) == 400    # ...and never under the form's floor


def test_the_form_beside_the_room_never_scrolls_sideways_until_the_author_drags(win):
    """The NPC and Player forms have fixed parts (the dialogue window's preview) that cannot shrink: a
    column cut under the form's floor clipped its inputs behind a sideways scrollbar (snap-caught at
    1280 / 100 %). The column grows to the form on screen -- a RELATION, so it holds offscreen too --
    and once the author drags the divider, the width is theirs. (Offscreen widths run ~2x the real ones,
    so the window is wide enough for the room's own floor plus the NPC form's, as a real 1280 is.)"""
    win.resize(2600, 1000)
    QApplication.processEvents()
    _arm(win)
    for key in ("player", "npc:1", "gateway:0"):
        _select(win, key)
        QApplication.processEvents()
        need = win.doc_host.minimumSizeHint().width()
        assert win.doc_scroll.viewport().width() >= need, (key, win.doc_scroll.viewport().width(), need)
    sp = win._room_split
    sp.moveSplitter(sp.sizes()[0] + 60, 1)                         # the author's drag (emits splitterMoved)
    QApplication.processEvents()
    mine = sp.sizes()
    _select(win, None)
    _select(win, "npc:0")
    QApplication.processEvents()
    assert sp.sizes() == mine, "the app re-sized a divider the author placed"



def test_the_rooms_tool_row_floors_it_at_its_widest_piece_never_a_sum(win):
    """Each tool's cluster spills -- its kinds, then each of their settings, one under another -- so the
    room's floor is its widest single piece. Regions' one row (Gateway, Event, Surface, to field,
    entrance) floored the room at ~590 px and the form beside it scrolled sideways (snap-caught, rung 3);
    a floor is a RELATION of hints, so it holds offscreen."""
    room = _arm(win)

    def w(*ws):
        return sum(x.minimumSizeHint().width() for x in ws) + 8 * (len(ws) - 1)
    lead = room.control_row._lead
    for tool, kind, pieces in (("regions", "gateway", ((room.gw_to_label, room.gw_to),
                                                       (room.gw_ent_label, room.gw_ent))),
                               ("place", "arrival", ((room.ent_label, room.ent_box),))):
        room.tools.set_current(tool)
        (room.rkind_btns if tool == "regions" else room.mode_btns)[kind].setChecked(True)
        QApplication.processEvents()
        kinds = room.rkind_btns if tool == "regions" else room.mode_btns
        widest = max([lead.minimumSizeHint().width(), room.tools.minimumSizeHint().width(),
                      w(*[b for b in kinds.values() if not b.isHidden()])] + [w(*p) for p in pieces])
        assert room.control_row.minimumSizeHint().width() <= widest + 1, (tool, kind)

# ------------------------------------------------------------------ the room follows the selection
def test_the_room_shows_for_a_field_and_draws_the_open_row_selected(win):
    room = _arm(win)
    assert not room.isHidden()
    d = _data(win)
    _select(win, "npc:1")
    assert room.canvas.selection() == ({_marker_of(room, "npc", d["npc"][1])}, frozenset())
    _select(win, "gateway:0")
    gate = next(r["i"] for r in room._region_rows_cache if r["kind"] == "gateway" and r["data_index"] == 0)
    assert room.canvas.selection() == (frozenset(), {gate})
    _select(win, "player")
    assert room.canvas.selection()[0] == {_marker_of(room, "spawn", d["player"])}
    _select(win, None)                                             # the field's own row: nothing on the art
    assert room.canvas.selection() == (frozenset(), frozenset())


def test_the_selection_follows_the_row_not_its_old_index(win):
    """An earlier row deleted on the art moves every index after it; the ring must stay on the ROW. What holds
    it there is the shell re-feeding the room after the edit with the form's HEALED key (proved by breaking
    it: without `_feed_place`'s re-feed the room keeps resolving the stale "npc:1" and the ring vanishes)."""
    room = _arm(win)
    d = _data(win)
    _select(win, "npc:1")
    vivi = d["npc"][1]
    room._on_marker_deleted(_marker_of(room, "npc", d["npc"][0]))  # Sage goes; Vivi is npc:0 now
    QApplication.processEvents()
    assert [n["name"] for n in d["npc"]] == ["Vivi"]
    assert room.canvas.selection()[0] == {_marker_of(room, "npc", vivi)}


def test_closing_the_project_takes_the_room_with_it(win):
    """The room sits ON the Editor page: Close cleared the tree and the form, and left the closed field's
    art (and a clickable floor) standing beside nothing."""
    room = _arm(win)
    assert not room.isHidden()
    win._close_project()
    QApplication.processEvents()
    assert room.isHidden() and room._data is None and room._bundle() is None
    assert win.room_map.marks() == [], "the closed field's map would still pick its rows"


def test_a_refused_field_shows_its_map_read_only(win):
    """Rung 1: a field Place refuses (here a bundled example) still shows WHERE things stand -- its
    top-down map, with the refusal said above it, and no tool to add anything with."""
    ex = Path(ff9mapkit.__file__).parent.parent / "examples" / "vivi-hut" / "hut_int.field.toml"
    assert win.open_field(ex)
    win.tabs.setCurrentWidget(win.editor_page)
    member = next(iter(win._member_items))
    win.tree.setCurrentItem(win._member_items[member])
    QApplication.processEvents()
    room = win.editor_room
    assert room._blocked, "the premise: a bundled example refuses placement"
    assert not room.isHidden() and room._fb.isVisible() and not room.canvas.isVisible()
    assert win.room_map.marks(), "the example's map draws its rows"
    assert room.fallback_note.text().startswith("Placement is off here")
    assert not any(room.tools.button(t).isEnabled() for t in ("select", "place", "regions"))


# ------------------------------------------------------------------ rung 1: the room loads itself
def _wait(pred, s=3.0):
    t = time.monotonic()
    while time.monotonic() - t < s:
        QApplication.processEvents()
        if pred():
            return True
        time.sleep(0.01)
    return pred()


def _fake_builder(monkeypatch, fail=False, lift_gate=True):
    """The donor read, faked (no install is touched) and counted; the suite's gate lifted unless told not."""
    from ff9mapkit.workspace import placedoc
    calls = []

    def build(donor, cam_index=0):
        calls.append((donor, cam_index))
        if fail:
            raise FileNotFoundError("no FF9 install here")
        return {"donor": donor, "source": ("real", donor), "cam_index": 0, "n_cams": 1,
                "cam": guide.make_camera(26.0, 3000.0, fov_x_deg=42.0), "png": None,
                "tris": _FLOOR, "floors": [0, 0], "floor_names": None}
    monkeypatch.setattr(placedoc, "build_surface", build)
    if lift_gate:
        monkeypatch.delenv("FF9MAPKIT_NO_ROOM_AUTOLOAD", raising=False)
    return calls


def test_the_suite_never_reads_a_room_by_itself(win, monkeypatch):
    """The gate that keeps every OTHER test off the developer's install: selecting a forked field reads
    nothing in the background under the suite (the root conftest sets it). The builder is faked here
    too, so that breaking the gate to prove this fence reads no install either."""
    assert os.environ.get("FF9MAPKIT_NO_ROOM_AUTOLOAD"), "the suite's gate is not set"
    calls = _fake_builder(monkeypatch, lift_gate=False)
    _select(win, "npc:1")
    _wait(lambda: False, 0.6)                                      # well past the read's beat
    room = win.editor_room
    assert calls == [] and room._loading is None and room._bundle() is None
    assert room._fb.isVisible(), "with no art, the map stands in"


def test_the_room_loads_itself_and_the_map_stands_in_until_it_lands(win, monkeypatch):
    calls = _fake_builder(monkeypatch)
    room = win.editor_room
    _select(win, "npc:1")
    assert room._fb.isVisible() and not room.canvas.isVisible(), "the map stands in at once"
    assert win.room_map.selected() == frozenset({"npc:1"}), "with the open row picked"
    assert _wait(lambda: room._bundle() is not None), "the room never loaded itself"
    assert calls == [(351, 0)]
    assert room.canvas.isVisible() and not room._fb.isVisible(), "the art takes over when it lands"
    assert room.canvas.selection()[0] == {_marker_of(room, "npc", _data(win)["npc"][1])}


def test_clicking_down_the_tree_reads_the_room_once(win, monkeypatch):
    """Each click feeds the room; the read starts only when the clicks stop -- a beat after the last one --
    and once. (The beat is stretched here so a loaded machine cannot fire it between two clicks.)"""
    calls = _fake_builder(monkeypatch)
    room = win.editor_room
    room._auto.setInterval(1500)
    for key in ("npc:0", "npc:1", "gateway:0", "player", "npc:0"):
        _select(win, key)
    # nothing READ yet (the faked read is quick, so "in flight" would already be over -- the call count
    # is what says whether a read started between the clicks)
    assert calls == [] and room._bundle() is None, f"the read did not wait for the clicks to stop: {calls}"
    assert _wait(lambda: room._bundle() is not None, 6.0)
    assert calls == [(351, 0)], calls


def test_a_failed_read_waits_for_the_authors_load(win, monkeypatch):
    """A missing install fails the read; it must not be read again on every click -- Load asks again."""
    calls = _fake_builder(monkeypatch, fail=True)
    room = win.editor_room
    _select(win, "npc:1")
    assert _wait(lambda: room._failed), "the failure never landed"
    assert room.fallback_note.text().startswith("Could not load the room")
    assert room._fb.isVisible(), "a failed read leaves the map standing in"
    _select(win, "npc:0")
    _wait(lambda: False, 0.5)
    assert calls == [(351, 0)], "a failed read was retried on its own"
    room.load_btn.click()
    assert _wait(lambda: len(calls) == 2), "Load did not ask again"


def test_a_click_on_the_map_opens_its_row(win):
    _select(win, None)
    QApplication.processEvents()
    rm = win.room_map
    mark = next(m for m in rm.marks() if m.key == "npc:1")
    pt = rm.mark_pos(mark)
    g = QPointF(rm.mapToGlobal(pt.toPoint()))
    for t, held in ((QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton),
                    (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
        QApplication.sendEvent(rm, QMouseEvent(t, pt, g, Qt.MouseButton.LeftButton, held,
                                               Qt.KeyboardModifier.NoModifier))
    QApplication.processEvents()
    assert win._save_ctx and win._save_ctx["key"] == "npc:1"
    assert rm.selected() == frozenset({"npc:1"})


def test_the_map_names_what_it_draws_and_the_card_map_does_not():
    """A FILL map is a picking surface: it paints each row's name. The Inspector card's map still paints
    only the N mark (its card names things, where text wraps)."""
    from ff9mapkit.workspace import roomsketch
    src = inspect.getsource(roomsketch.RoomSketch.paintEvent)
    assert "if self._fill:" in src and "self._paint_names(p, view)" in src


# ------------------------------------------------------------------ the room opens rows
def test_a_click_on_a_marker_opens_its_row_beside_the_room(win):
    room = _arm(win)
    _select(win, None)
    d = _data(win)
    x, z = d["npc"][1]["pos"]
    _click(room, _viewport_pt(room, (x, 0.0, z)))
    assert win._save_ctx and win._save_ctx["key"] == "npc:1"
    assert win.tabs.currentWidget() is win.editor_page
    assert room.canvas.selection()[0] == {_marker_of(room, "npc", d["npc"][1])}


def test_a_click_on_a_zone_opens_its_row(win):
    room = _arm(win)
    _select(win, None)
    _click(room, _viewport_pt(room, (0.0, 0.0, 2300.0)))          # the middle of the door's zone
    assert win._save_ctx and win._save_ctx["key"] == "gateway:0"


def test_a_click_on_the_bare_floor_adds_nothing(win):
    room = _arm(win)
    _select(win, None)
    before = [dict(n) for n in _data(win)["npc"]]
    _click(room, _viewport_pt(room, (-800.0, 0.0, 800.0)))        # floor, far from everything
    assert _data(win)["npc"] == before
    assert win._save_ctx["key"] == "field", "the open form stays: nothing was picked"


def test_placing_on_the_room_opens_the_new_rows_form(win):
    room = _arm(win)
    _select(win, None)
    room.tools.set_current("place")
    room.mode_btns["npc"].setChecked(True)
    room._apply_hit({"xz": (0.0, 900.0), "pos": (0.0, 0.0, 900.0), "floor": 0, "tri": 0, "s": 1.0})
    QApplication.processEvents()
    d = _data(win)
    assert len(d["npc"]) == 3
    assert win._save_ctx["key"] == "npc:2", "the placed row's form opens beside the room"
    assert room.canvas.selection()[0] == {_marker_of(room, "npc", d["npc"][2])}


# ------------------------------------------------------------------ one document, two editors
def test_a_typed_value_is_folded_before_a_gesture_on_the_room(win):
    room = _arm(win)
    _select(win, "npc:1")
    _type(win, "name", "Vivia")
    steps = len(win._undo_stack)
    _click(room, _viewport_pt(room, (-800.0, 0.0, 800.0)))        # any gesture: here, a bare click
    assert _data(win)["npc"][1]["name"] == "Vivia"
    assert len(win._undo_stack) == steps + 1, "the fold is an undo step of its own"
    assert any(e["label"] == "Vivia" for e in room._marker_rows_cache), "and the art shows it"


def test_a_form_that_will_not_fold_keeps_the_room_waiting(win):
    room = _arm(win)
    _select(win, "gateway:0")
    _type(win, "zone", "not a zone")
    vp = room.canvas.viewport()
    press = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(5, 5), QPointF(5, 5),
                        Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    assert win.eventFilter(vp, press) is True, "the press must be swallowed, not delivered"
    assert room.status.text().startswith("Fix the form's invalid value first")
    assert _data(win)["gateway"][0]["zone"][0] == [-200, 2200]


def test_a_room_edit_undoes_back_to_the_form_beside_it(win):
    room = _arm(win)
    _select(win, "npc:1")
    d = _data(win)
    i = _marker_of(room, "npc", d["npc"][1])
    room._on_marker_moved(i, {"xz": (300.0, 1800.0), "pos": (300.0, 0.0, 1800.0), "floor": 0, "stacked": []})
    QApplication.processEvents()
    assert _data(win)["npc"][1]["pos"] == [300, 1800]
    assert win._undo_stack[-1].focus == "npc:1"
    win.tabs.setCurrentWidget(win.map)                             # leave, then undo
    win._undo()
    QApplication.processEvents()
    assert _data(win)["npc"][1]["pos"] == [400, 1500]
    assert win.tabs.currentWidget() is win.editor_page
    assert win._save_ctx["key"] == "npc:1"


def test_the_hint_pill_keeps_its_first_words_in_a_narrow_room(app):
    """Beside a form the room is narrow, and the pill (what a click does here) ran off the LEFT edge --
    its first words, the ones that matter, cut. It now elides its TAIL on one line (wrapping grew it over
    the near floor, where the doors are)."""
    from ff9mapkit.workspace.backdrop import BackdropCanvas
    c = BackdropCanvas(pick_palette("dark"))
    c.resize(240, 320)
    c.show()
    c.set_backdrop(None, guide.make_camera(26.0, 3000.0, fov_x_deg=42.0))
    c.set_select_mode(True)
    QApplication.processEvents()
    c._place_hint()
    try:
        assert c._hint.x() >= 0, "the pill starts left of the room"
        assert c._hint.text().startswith("click"), c._hint.text()
        assert c._hint.text().endswith("…") and "\n" not in c._hint.text()
    finally:
        c.hide()


# ------------------------------------------------------------------ rung 2: the Place tab retired
def test_the_place_tab_retired_into_the_editors_room(win):
    labels = [win.tabs.tabText(i) for i in range(win.tabs.count())]
    assert "Place" not in labels and not hasattr(win, "place_doc"), labels
    assert "place" not in panes.TAB_SPECS and "place" not in win._tab_ids.values()
    fields = dict(win._rail_groups)["Fields"]
    assert fields[0] is win.editor_page and len(fields) == 5, "the Fields rail lost or gained a page"


def test_the_field_cards_place_button_opens_the_room_in_place(win):
    """The field-card picker's "Place content on this field" (and Ctrl-K's "Place content") jumped to the
    Place tab. It lands on the Editor now, that field's room in the Place tool."""
    win.tabs.setCurrentWidget(win.map)
    win.open_place_for_member(_M)
    QApplication.processEvents()
    room = win.editor_room
    assert win.tabs.currentWidget() is win.editor_page
    assert room._member == _M and room.tools.current() == "place" and not room.isHidden()


def test_ctrl_k_has_place_content_and_it_lands_on_the_room(win):
    cmds = {lbl: cb for lbl, _k, cb in win._command_index()}
    assert "Go to Place (click content onto the art)" not in cmds, "a command for a tab that retired"
    cb = cmds["Place content on the art (the Editor's room)"]
    win.tabs.setCurrentWidget(win.map)
    _select(win, "npc:0")
    cb()
    QApplication.processEvents()
    assert win.tabs.currentWidget() is win.editor_page and win.editor_room.tools.current() == "place"


def test_a_retired_tabs_saved_layout_is_dropped(app, tmp_path, monkeypatch):
    """A layout saved while the Place tab existed carries its pane record; carried forward, it would be
    written back on every exit for a tab nobody can show."""
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    monkeypatch.setattr(shell.prefs, "layout",
                        lambda: {"tab_splits": {"place": [140, 900, 0], "behavior": [150, 700, 200]}})
    w = shell.Workspace(pick_palette("dark"))
    try:
        assert "place" not in w._pane_records and w._pane_records.get("behavior") == [150, 700, 200]
    finally:
        w.close()


# ------------------------------------------------------------------ the call sites spend it
def test_the_call_sites_feed_and_fold_the_room():
    src = {n: inspect.getsource(getattr(shell.Workspace, n))
           for n in ("_on_select", "_feed_place", "_on_tab_changed", "eventFilter", "_on_room_edit",
                     "_build_central")}
    assert "self._sync_editor_room()" in src["_on_select"]
    assert "self._sync_editor_room()" in src["_feed_place"], "an edit on either room moves both"
    assert "self._sync_editor_room()" in src["_on_tab_changed"]
    assert "_ROOM_GESTURES" in src["eventFilter"] and "_fold_for_room" in src["eventFilter"]
    assert "focus=focus" in src["_on_room_edit"]
    assert "on_placed=" in src["_build_central"] and "installEventFilter(self)" in src["_build_central"]
    assert "self.room_map = self.editor_room.room_map" in src["_build_central"], "ONE map: the room's own"
    assert "self._feed_room_map(member, key)" in inspect.getsource(shell.Workspace._sync_editor_room)


# ------------------------------------------------------------------ rung 3: the map is edited too
# The same field with a floor the map can READ (an inline quad): the map judges a spot against it. The
# floor is smaller than what stands on and around it -- the door's zone runs past its far edge -- so a
# spot inside the drawing but off the floor exists to be refused.
_MAP_FLOOR = "\n[walkmesh]\nquad = [[-600, 700], [600, 700], [600, 2000], [-600, 2000]]\n"


@pytest.fixture
def mwin(app, tmp_path, monkeypatch):
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(pick_palette("dark"))
    p = tmp_path / "ROOMY.field.toml"
    p.write_text(_TOML + _MAP_FLOOR, encoding="utf-8")
    assert w.open_field(p)
    w.resize(1700, 1000)
    w.show()
    w.tabs.setCurrentWidget(w.editor_page)
    _select(w, None)
    QApplication.processEvents()
    assert w.room_map.floor(), "the premise: the map reads this field's floor"
    assert w.editor_room._fb.isVisible(), "the premise: no art, so the map stands in"
    yield w
    w.hide()


def _map_pt(rm, x, z) -> QPointF:
    return rm._at(rm._view(), (x, z))


def _map_gesture(rm, *pts, button=Qt.MouseButton.LeftButton):
    """A press at the first point, a move through every other, a release at the last -- delivered the way
    Qt delivers them (the shell's fold filter and the map's own press resolution both see it)."""
    def ev(t, pt, b, held):
        return QMouseEvent(t, pt, QPointF(rm.mapToGlobal(pt.toPoint())), b, held,
                           Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(rm, ev(QEvent.Type.MouseButtonPress, pts[0], button, button))
    for pt in pts[1:]:
        QApplication.sendEvent(rm, ev(QEvent.Type.MouseMove, pt, Qt.MouseButton.NoButton, button))
    QApplication.sendEvent(rm, ev(QEvent.Type.MouseButtonRelease, pts[-1], button, Qt.MouseButton.NoButton))
    QApplication.processEvents()


def _near(got, want, tol=2):
    return all(abs(a - b) <= tol for a, b in zip(got, want))


def test_on_floor_holds_inside_and_on_edges_and_a_flat_triangle_holds_nothing():
    from ff9mapkit.workspace import roomsketch
    tri = [((0.0, 0.0), (100.0, 0.0), (0.0, 100.0))]
    assert roomsketch.on_floor(tri, 10, 10) and roomsketch.on_floor(tri, 50, 50)    # inside, on an edge
    assert not roomsketch.on_floor(tri, 80, 80) and not roomsketch.on_floor(tri, -1, 5)
    assert not roomsketch.on_floor([((5.0, 5.0), (5.0, 5.0), (5.0, 5.0))], 99, 99), \
        "a zero-area triangle must not hold every point"
    assert not roomsketch.on_floor([], 0, 0)


def test_the_map_places_on_the_floor_and_opens_the_new_row(mwin):
    room, rm = mwin.editor_room, mwin.room_map
    room.tools.set_current("place")
    room.mode_btns["npc"].setChecked(True)
    assert rm.mode() == "place", "the room's tool arms the map"
    p = _map_pt(rm, 0.0, 900.0)
    _map_gesture(rm, p)
    d = _data(mwin)
    assert len(d["npc"]) == 3 and _near(d["npc"][2]["pos"], (0, 900))
    assert mwin._save_ctx["key"] == "npc:2", "the placed row's form opens beside the map"
    assert mwin._undo_stack[-1].label.startswith("place NPC")
    assert rm.selected() == frozenset({"npc:2"})


def test_the_map_refuses_a_spot_off_the_floor_and_says_why(mwin):
    room, rm = mwin.editor_room, mwin.room_map
    room.tools.set_current("place")
    steps = len(mwin._undo_stack)
    _map_gesture(rm, _map_pt(rm, 500.0, 2300.0))                 # drawn, but past the floor's far edge
    assert len(_data(mwin)["npc"]) == 2 and len(mwin._undo_stack) == steps
    assert "off the floor" in room.fallback_note.text()
    assert room.fallback_note.property("state") == "warn"


def test_a_place_click_inside_a_zone_still_places(mwin):
    """An NPC stands inside an event zone all the time: on the Place tool a zone is not a click target."""
    room, rm = mwin.editor_room, mwin.room_map
    zone = [(-200, 1800), (200, 1800), (200, 1950), (-200, 1950)]
    _data(mwin)["event"] = [{"name": "ev", "zone": [list(c) for c in zone]}]
    mwin._sync_editor_room()
    room.tools.set_current("place")
    _map_gesture(rm, _map_pt(rm, 0.0, 1875.0))
    assert len(_data(mwin)["npc"]) == 3 and _near(_data(mwin)["npc"][2]["pos"], (0, 1875))


def test_dragging_a_thing_on_the_map_moves_its_row(mwin):
    rm = mwin.editor_room.room_map
    assert rm is mwin.room_map and rm.mode() == "select"
    start, end = _map_pt(rm, -400.0, 1500.0), _map_pt(rm, -300.0, 1000.0)
    mid = QPointF((start.x() + end.x()) / 2, (start.y() + end.y()) / 2)
    _map_gesture(rm, start, mid, end)
    d = _data(mwin)
    assert _near(d["npc"][0]["pos"], (-300, 1000)), d["npc"][0]["pos"]
    assert d["npc"][1]["pos"] == [400, 1500], "only the dragged row moved"
    assert mwin._undo_stack[-1].label == "move NPC Sage"
    assert rm.dragging() is None
    sage = next(m for m in rm.marks() if m.key == "npc:0")
    assert _near(sage.xz, (-300, 1000)), "the map is re-fed from the document"


def test_a_drag_off_the_floor_springs_back(mwin):
    rm = mwin.room_map
    _map_gesture(rm, _map_pt(rm, -400.0, 1500.0), _map_pt(rm, 0.0, 1800.0), _map_pt(rm, 500.0, 2300.0))
    assert _data(mwin)["npc"][0]["pos"] == [-400, 1500]
    assert "off the floor" in mwin.editor_room.fallback_note.text()


def test_the_map_never_offers_a_handle_the_room_would_refuse(mwin):
    """The art's judge (_marker_why) decides for the map too: a verbatim fork's spawn is the donor's, so
    it is no drag handle -- and a drag that tries says why, and writes nothing."""
    room, rm = mwin.editor_room, mwin.room_map
    _data(mwin)["verbatim_eb"] = {"donor": 351}
    mwin._sync_editor_room()
    spawn = next(m for m in rm.marks() if m.kind == "spawn")
    assert rm._why_locked(spawn), "a locked mark is not offered as a handle"
    _map_gesture(rm, _map_pt(rm, 0.0, 1200.0), _map_pt(rm, 100.0, 1100.0), _map_pt(rm, 200.0, 1000.0))
    assert _data(mwin)["player"]["spawn"] == [0, 1200]
    assert "verbatim fork" in room.fallback_note.text()


def test_four_clicks_on_the_map_draw_a_zone_and_esc_drops_a_half_drawn_one(mwin):
    room, rm = mwin.editor_room, mwin.room_map
    room.tools.set_current("regions")
    room.rkind_btns["gateway"].setChecked(True)
    room.gw_to.setValue(200)                                      # a target set: no prompt
    assert rm.mode() == "regions"
    corners = [(-500.0, 800.0), (-300.0, 800.0), (-300.0, 1000.0), (-500.0, 1000.0)]
    for x, z in corners[:2]:
        _map_gesture(rm, _map_pt(rm, x, z))
    assert len(rm.corners()) == 2
    QApplication.sendEvent(rm, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
    assert rm.corners() == [] and len(_data(mwin)["gateway"]) == 1, "Esc drops it; nothing was written"
    for x, z in corners:
        _map_gesture(rm, _map_pt(rm, x, z))
    d = _data(mwin)
    assert len(d["gateway"]) == 2 and d["gateway"][1]["to"] == 200
    assert all(_near(got, want) for got, want in zip(d["gateway"][1]["zone"], corners)), \
        "the corners land in click order (0 -> 1 is the walk-out edge)"
    assert mwin._save_ctx["key"] == "gateway:1"


def test_a_typed_value_is_folded_before_a_gesture_on_the_map(mwin):
    _select(mwin, "npc:1")
    _type(mwin, "name", "Vivia")
    _map_gesture(mwin.room_map, _map_pt(mwin.room_map, -500.0, 800.0))   # a bare click, Select tool
    assert _data(mwin)["npc"][1]["name"] == "Vivia"


def test_the_author_can_pick_the_map_over_the_art(win):
    room = _arm(win)
    strip = room.view_strip
    assert not strip.isHidden() and strip.current() == "art" and strip.button("art").isEnabled()
    assert room.canvas.isVisible() and not room._fb.isVisible()
    strip.button("map").click()
    QApplication.processEvents()
    assert room._fb.isVisible() and not room.canvas.isVisible()
    assert win.room_map.mode() == "select", "the map takes the room's tool"
    win._sync_editor_room()                                       # a re-feed keeps the author's pick
    assert room._fb.isVisible() and strip.current() == "map"
    strip.button("art").click()
    QApplication.processEvents()
    assert room.canvas.isVisible() and not room._fb.isVisible()


def test_with_no_art_the_switch_says_map_and_art_is_off(mwin):
    strip = mwin.editor_room.view_strip
    assert strip.current() == "map" and not strip.button("art").isEnabled()


def test_a_refused_fields_map_picks_but_moves_nothing(win):
    ex = Path(ff9mapkit.__file__).parent.parent / "examples" / "vivi-hut" / "hut_int.field.toml"
    assert win.open_field(ex)
    win.tabs.setCurrentWidget(win.editor_page)
    win.tree.setCurrentItem(win._member_items[next(iter(win._member_items))])
    QApplication.processEvents()
    assert win.editor_room._blocked and win.room_map.mode() is None


def test_the_call_sites_wire_the_map_into_the_room():
    from ff9mapkit.workspace import placedoc
    ctor = inspect.getsource(placedoc.PlaceDoc.__init__)
    for sig, slot in (("floor_clicked", "_on_map_floor"), ("mark_moved", "_on_map_moved"),
                      ("quad_drawn", "_on_map_quad"), ("refused", "_refresh")):
        assert f"self.room_map.{sig}.connect(" in ctor and slot in ctor
    assert "self.room_map.set_mode(" in inspect.getsource(placedoc.PlaceDoc._refresh)
    assert "_marker_why(" in inspect.getsource(placedoc.PlaceDoc._map_lock), "the art's judge, not a copy"
    assert "self._apply_hit(" in inspect.getsource(placedoc.PlaceDoc._on_map_floor)
    assert "self._on_region_drawn(" in inspect.getsource(placedoc.PlaceDoc._on_map_quad)
    assert "self.room_map.installEventFilter(self)" in inspect.getsource(shell.Workspace._build_central)
    assert "room_map" in inspect.getsource(shell.Workspace.eventFilter)



# ------------------------------------------------------------------ the donor's own on the room
# A fork's carried [[object]] NPCs are the donor's, run by their own script: the room DRAWS them where the
# import recorded them (an author placing beside them has to see them) and never moves them.
_STOCK = ('\n[[object]]\nbin = "ROOMY.object0.bin"\nkind = "npc"\ndonor_idx = 5\n\n'
          '[[object.instances]]\narg = 0\nx = 300\nz = 900\n')


@pytest.fixture
def swin(app, tmp_path, monkeypatch):
    from ff9mapkit import prefs
    from ff9mapkit.content import region
    from ff9mapkit.eb import opcodes
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    (tmp_path / "ROOMY.object0.bin").write_bytes(
        region.pack_entry_funcs([(0, opcodes.encode(0x4B, 20, 20, 30))], entry_type=2))
    w = shell.Workspace(pick_palette("dark"))
    p = tmp_path / "ROOMY.field.toml"
    p.write_text(_TOML + _MAP_FLOOR + _STOCK, encoding="utf-8")
    assert w.open_field(p)
    w.resize(1700, 1000)
    w.show()
    w.tabs.setCurrentWidget(w.editor_page)
    _select(w, None)
    QApplication.processEvents()
    yield w
    w.hide()


def _stock_inst(win):
    return _data(win)["object"][0]["instances"][0]


def test_the_map_draws_the_donors_own_and_never_moves_them(swin):
    rm = swin.room_map
    stock = next(m for m in rm.marks() if m.key == "object:0")
    assert stock.stock and stock.label == "stock NPC 5" and stock.xz == (300.0, 900.0)
    assert rm._why_locked(stock), "never offered as a drag handle"
    steps = len(swin._undo_stack)
    _map_gesture(rm, _map_pt(rm, 300.0, 900.0), _map_pt(rm, 200.0, 1000.0), _map_pt(rm, 100.0, 1100.0))
    assert (_stock_inst(swin)["x"], _stock_inst(swin)["z"]) == (300, 900) and len(swin._undo_stack) == steps
    assert "field 351's own" in swin.editor_room.fallback_note.text()
    _map_gesture(rm, _map_pt(rm, 300.0, 900.0))                     # a click: nothing to open, so it SAYS
    assert swin._save_ctx["key"] == "field", "no row was opened for it"
    assert swin.editor_room.fallback_note.text().startswith("That is stock NPC 5.")
    assert swin.editor_room._map_owner(stock) is None, "no op ever resolves it to a row it would write"


def test_the_donors_own_count_on_the_maps_too_close_rings(swin):
    _data(swin)["npc"][0]["pos"] = [300, 1000]                      # Sage, 100 from the stock NPC
    swin._sync_editor_room()
    pairs = [{c.a.label, c.b.label} for c in swin.room_map.crowds()]
    assert {"NPC 'Sage'", "the donor's NPC (entry 5)"} in pairs
    (c,) = [c for c in swin.room_map.crowds() if "the donor's NPC (entry 5)" in (c.a.label, c.b.label)]
    assert c.need == 56.0 + 80.0, "the stock NPC's size is its own script's, read from the field's folder"


def test_the_art_draws_the_donors_own_locked_and_opens_no_form(swin):
    room = _arm(swin)
    i = next(n for n, e in enumerate(room._marker_rows_cache) if e.get("stock"))
    mk = room.canvas._markers[i]
    assert mk["label"] == "stock NPC 5" and mk["locked"] and not mk["open"]
    assert room.status.text().startswith("3 placed things · 1 zone · 1 stock"), "counted apart: not yours"
    room._on_marker_moved(i, {"xz": (0.0, 1200.0), "pos": (0.0, 0.0, 1200.0), "floor": 0, "stacked": []})
    assert (_stock_inst(swin)["x"], _stock_inst(swin)["z"]) == (300, 900), "a drag of it writes nothing"
    room._on_marker_clicked(i)
    assert swin._save_ctx["key"] == "field" and room.status.text().startswith("That is stock NPC 5.")


def test_a_stock_pick_on_any_map_opens_nothing():
    src = inspect.getsource(shell.Workspace._on_sketch_pick)
    assert 'startswith("object:")' in src, "the card map and the room map share this slot"
