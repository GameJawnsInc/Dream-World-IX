"""Fences for the Trace-menus lane of GUI audit batch 9 (leftovers of batch 8's place_import lane).

* T1 (audit :101 on the Trace tab) -- the canvas says when its zone menu opens (``menu_opening``) and
  closes (``menu_closed``), because the menu's answer is a bare INDEX into the host's last feed, given
  after the menu's own event loop. Batch 8 bound the Place tab's answers to what each menu was opened
  on; the Trace tab used the same canvas menus and connected neither signal, so a reload under the menu
  (another photo, a project reopened) -- or the project's own doors and zones re-read, which re-numbers
  the zones -- sent the answer to whatever row the index named NOW: a Delete chosen on one session's
  door deleted the next session's. The two hosts now share ONE judge (``backdrop.MenuAnswers``); every
  answer the Trace tab takes from the menu (Delete, Set gateway target, Set message, the walk-out
  rotate) is judged by it, and a dropped answer is said. The prompts those entries open (the door's
  target, the zone's words) are checked again when they answer, and the floor's own vertex menu --
  whose answer the canvas applies to the trace it holds -- refuses a floor that was re-fed under it.
* T2 -- every right-click built a ``QMenu`` child under the long-lived canvas (the zone, marker and
  vertex menus) or the Place tab (its stacked-floor chooser) and left it there for the session. Each
  is freed (``deleteLater``) once its answer has run.

Offscreen; nothing here is a geometry claim. No test reads the developer's machine: the game lookup
lands on an empty tmp folder with the fall-through closed, the kit cache is a tmp folder, the photos
and the project file are written under ``tmp_path``, and every prompt is a stubbed instance seam. The
canvas menus are answered through the canvas's own exec seam (a real ``QMenu`` is built, filled and
freed; only its popup is skipped); the stacked-floor chooser, which has no seam, is a REAL popup
answered by a key press.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")
pytest.importorskip("PIL")

import shiboken6                                                         # noqa: E402
from PySide6.QtCore import QEvent, QPoint, Qt, QTimer                    # noqa: E402
from PySide6.QtTest import QTest                                         # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu                        # noqa: E402

from ff9mapkit import imagefield as IF                                   # noqa: E402
from ff9mapkit.editor.theme import pick_palette                          # noqa: E402
from ff9mapkit.scene import guide                                        # noqa: E402
from ff9mapkit.workspace import placedoc as P                            # noqa: E402
from ff9mapkit.workspace.backdrop import MenuAnswers                     # noqa: E402
from ff9mapkit.workspace.tracedoc import TraceDoc                        # noqa: E402

KIT = Path(__file__).resolve().parents[1]                                # the ff9mapkit checkout


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install (the folder
    exists first -- find_game_path trusts only a path that exists -- and the fall-through is closed);
    the kit cache is a tmp folder. Nothing here reads a template, so none may SKIP for want of one."""
    from ff9mapkit import config, provision
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(provision, "cache_dir", lambda: tmp_path / "_kit_cache")
    monkeypatch.setattr(provision, "templates_present", lambda: True)
    return game


def test_the_suite_never_reaches_the_real_install(_no_real_install, tmp_path):
    from ff9mapkit import config, provision
    assert config.find_game_path(None) == _no_real_install.resolve()
    assert provision.cache_dir() == tmp_path / "_kit_cache"


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW: the widgets a test built die parked, never under a forced GC pass."""
    yield
    qt_drain()


def _free_answered_menus():
    """Run the deferred deletes a freed menu is waiting on (what the event loop does next)."""
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    QApplication.processEvents()


# ================================================================= the Trace tab, two sessions
_DOOR = [(60.0, 300.0), (140.0, 300.0), (140.0, 330.0), (60.0, 330.0)]
_ZONE_1 = [(200.0, 340.0), (300.0, 340.0), (300.0, 380.0), (200.0, 380.0)]
_ZONE_2 = [(200.0, 400.0), (300.0, 400.0), (300.0, 430.0), (200.0, 430.0)]
_FLOOR_A = [(130.0, 200.0), (254.0, 200.0), (364.0, 440.0), (20.0, 440.0)]
_FLOOR_B = [(100.0, 220.0), (280.0, 220.0), (370.0, 430.0), (10.0, 430.0)]


def _photo(tmp_path, name, colour):
    from PIL import Image
    p = tmp_path / name
    Image.new("RGB", (800, 600), colour).save(p)
    return p


def _trace(app, tmp_path):
    """A Trace tab on photo A, the Regions tool up. Generate never runs (the run seam is a stub)."""
    doc = TraceDoc(pick_palette("dark"), KIT, run=lambda *a, **k: True)
    doc.resize(760, 700)
    doc.show()
    QApplication.processEvents()
    doc.load_image(_photo(tmp_path, "a.png", (90, 80, 70)))
    doc.tools.set_current("regions")
    return doc


def _draw(doc, px, kind="gateway", to=0, words=""):
    """One zone, drawn the way the canvas hands a finished quad over (world corners)."""
    doc.rkind_btns[kind].setChecked(True)
    doc.gw_to.setValue(to)
    doc.ev_msg.setText(words)
    cam = doc.canvas.camera()
    doc._on_region_drawn([IF.click_to_world(cam, p) for p in px])


def _reload(doc, tmp_path, *zones):
    """Another session under the menu: photo B opened (the reopen paths all land in load_image), with
    its own zones drawn -- so the old index names a row that exists, in the NEW session."""
    doc.load_image(_photo(tmp_path, "b.png", (20, 80, 70)))
    doc.tools.set_current("regions")
    for kind, px, to, words in zones:
        _draw(doc, px, kind, to, words)


def _answer_menu(doc, pick, during=None):
    """The canvas's zone/vertex menu, answered through its exec seam: ``during`` runs while it is
    open, then the entry whose text starts with ``pick`` is chosen (None: nothing). Returns the real
    QMenus it was handed, so a test can read their C++ life."""
    seen = []

    def exec_(menu, pos):
        seen.append(menu)
        if during is not None:
            during()
        if pick is None:
            return None
        return next(a for a in menu.actions() if a.text().startswith(pick))
    doc.canvas._exec_menu = exec_
    return seen


def _zone_menu(doc, i):
    doc.canvas._region_menu(i, QPoint(0, 0))


def _said(doc):
    return doc.status.text(), doc.status.property("state")


# ---------------------------------------------------------------- T1: a reload under the zone menu
def test_a_reload_under_the_zone_menu_deletes_nothing_in_the_new_session(app, tmp_path):
    """The reviewer's case, on the Trace tab: Delete chosen on session A's door, session B opened under
    the menu. B's door sat at the same index and was deleted."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=11)
    seen = _answer_menu(doc, "Delete", lambda: _reload(doc, tmp_path, ("gateway", _DOOR, 99, "")))
    _zone_menu(doc, 0)
    assert seen, "the zone menu never opened"
    assert [(r["kind"], r["to"]) for r in doc._regions] == [("gateway", 99)], doc._regions
    assert len(doc._history) == 1, "an undo step was pushed for a delete that did not happen"
    said, state = _said(doc)
    assert "The field changed while the menu was open" in said, said
    assert "traced_door0 was not deleted" in said and state == "warn", (said, state)


def test_a_door_target_chosen_after_a_reload_asks_nothing(app, tmp_path):
    """Set gateway target chosen after the reload: refused before its id prompt opens."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=11)
    asked = []
    doc._ask_field_id = lambda cur: asked.append(cur) or 301
    _answer_menu(doc, "Set gateway target",
                 lambda: _reload(doc, tmp_path, ("gateway", _DOOR, 99, "")))
    _zone_menu(doc, 0)
    assert asked == [] and doc._regions[0]["to"] == 99
    assert "traced_door0 was not changed" in _said(doc)[0]


def test_event_words_chosen_after_a_reload_ask_nothing(app, tmp_path):
    doc = _trace(app, tmp_path)
    _draw(doc, _ZONE_1, "event", words="Old words.")
    asked = []
    doc._ask_message = lambda cur: asked.append(cur) or "Wrong field."
    _answer_menu(doc, "Set message", lambda: _reload(doc, tmp_path, ("event", _ZONE_1, 0, "Mine.")))
    _zone_menu(doc, 0)
    assert asked == [] and doc._regions[0]["message"] == "Mine."
    assert "traced_zone0 was not changed" in _said(doc)[0]


def test_a_walk_out_rotate_chosen_after_a_reload_moves_nothing(app, tmp_path):
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=11)
    _answer_menu(doc, "Walk-out", lambda: _reload(doc, tmp_path, ("gateway", _DOOR, 99, "")))
    _zone_menu(doc, 0)
    got = doc._regions[0]["quad"]
    assert all(abs(g[0] - e[0]) < 0.2 and abs(g[1] - e[1]) < 0.2 for g, e in zip(got, _DOOR)), got
    assert len(doc._history) == 1 and "traced_door0 was not changed" in _said(doc)[0]


def _project_file(doc, tmp_path, with_door):
    """The project's own field.toml beside an armed session: a door drawn in Place (``door0``) or
    none. Its zone is world corners the canvas can draw at this pitch."""
    out = tmp_path / "proj"
    out.mkdir(exist_ok=True)
    toml = out / "PIC.field.toml"
    cam = doc.canvas.camera()
    rows = ""
    if with_door:
        zone = [[round(c) for c in IF.click_to_world(cam, p)]
                for p in [(60.0, 240.0), (140.0, 240.0), (140.0, 270.0), (60.0, 270.0)]]
        rows = f'[[gateway]]\nname = "door0"\nto = 5\nzone = {zone}\n'
    toml.write_text('[field]\nname = "PIC"\n\n' + rows, encoding="utf-8")
    return toml


def test_the_projects_own_rows_re_read_under_the_menu_delete_nothing(app, tmp_path):
    """No reload at all -- the project's own doors and zones re-read under the menu (a regenerate
    finishing, the shell's offer of the open field), which re-numbers the zones: the Place tab's
    door0 is gone from the file, so the index the menu was opened on (traced_zone0) now names
    traced_zone1. The Delete would have taken the wrong zone of the same session."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=11)
    _draw(doc, _ZONE_1, "event", words="One.")
    _draw(doc, _ZONE_2, "event", words="Two.")
    toml = _project_file(doc, tmp_path, with_door=True)
    doc._project = {"out": str(toml.parent), "name": "PIC", "fid": None}   # an armed session
    doc.offer_project(toml)                                # the shell's feed: reads the file's rows
    labels = [r.get("name") for r in doc._region_rows_cache]
    assert labels == ["traced_door0", "door0 (project)", "traced_zone0", "traced_zone1"], labels

    def door_gone_from_the_file():
        _project_file(doc, tmp_path, with_door=False)
        doc.offer_project(toml)
    _answer_menu(doc, "Delete", door_gone_from_the_file)
    _zone_menu(doc, 2)                                     # traced_zone0
    assert [r.get("name") for r in doc._region_rows_cache] == [
        "traced_door0", "traced_zone0", "traced_zone1"], "the re-read did not re-number the zones"
    assert [r.get("message") for r in doc._regions if r["kind"] == "event"] == ["One.", "Two."]
    assert "traced_zone0 was not deleted" in _said(doc)[0]


def test_a_quiet_zone_menu_still_answers(app, tmp_path):
    """CONTROL: the judge must not fire on a quiet menu, nor on a re-read that leaves the row where
    it was (the project's own zone lands after the session's)."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=0)
    _draw(doc, _ZONE_1, "event", words="One.")
    doc._ask_field_id = lambda cur: 301
    _answer_menu(doc, "Set gateway target")
    _zone_menu(doc, 0)
    assert doc._regions[0]["to"] == 301
    toml = _project_file(doc, tmp_path, with_door=False)
    doc._project = {"out": str(toml.parent), "name": "PIC", "fid": None}

    cam = doc.canvas.camera()
    zone_p = [[round(c) for c in IF.click_to_world(cam, p)] for p in _ZONE_2]

    def a_project_zone_lands_after():
        toml.write_text(toml.read_text(encoding="utf-8")
                        + f'[[event]]\nname = "zoneP"\nzone = {zone_p}\n', encoding="utf-8")
        doc.offer_project(toml)
    _answer_menu(doc, "Delete", a_project_zone_lands_after)
    _zone_menu(doc, 1)                                     # traced_zone0: still index 1 after
    assert [r["kind"] for r in doc._regions] == ["gateway"], doc._regions
    assert "was not" not in _said(doc)[0]


def test_both_canvas_hosts_bind_the_one_judge(app, tmp_path):
    """ONE mechanism, two call sites: the Place tab and the Trace tab each hold the shared judge,
    bound to their own canvas (a copy of the guard in either host is how this hole reopened)."""
    doc = _trace(app, tmp_path)
    place = P.PlaceDoc(pick_palette("dark"), on_edit=lambda m, lb: None)
    for host in (doc, place):
        judge = host._menu_answers
        assert type(judge) is MenuAnswers
        host.canvas.menu_opening.emit("region", 0)
        assert judge._open is not None and judge._open[:2] == ("region", 0)
        host.canvas.menu_closed.emit()
        assert judge._open is None
    assert not hasattr(P.PlaceDoc, "_menu_moved") and not hasattr(P.PlaceDoc, "_on_menu_opening")


# ----------------------------------------------------------- T1: the prompts those entries open
def test_a_reload_under_the_door_target_prompt_writes_nothing(app, tmp_path):
    """The menu answered on a quiet field, then session B opened while the id prompt was up: the
    answer wrote A's detached row, pushed an undo step onto B and said 'door retargeted'."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=11)

    def reload_then_answer(cur):
        _reload(doc, tmp_path, ("gateway", _DOOR, 99, ""))
        return 301
    doc._ask_field_id = reload_then_answer
    _answer_menu(doc, "Set gateway target")
    _zone_menu(doc, 0)
    assert doc._regions[0]["to"] == 99 and len(doc._history) == 1
    said, state = _said(doc)
    assert "The field changed while you answered" in said, said
    assert "traced_door0's target was not changed" in said and state == "warn"


def test_a_reload_under_the_event_words_prompt_writes_nothing(app, tmp_path):
    doc = _trace(app, tmp_path)
    _draw(doc, _ZONE_1, "event", words="Old words.")

    def reload_then_answer(cur):
        _reload(doc, tmp_path, ("event", _ZONE_1, 0, "Mine."))
        return "Wrong field."
    doc._ask_message = reload_then_answer
    _answer_menu(doc, "Set message")
    _zone_menu(doc, 0)
    assert doc._regions[0]["message"] == "Mine." and len(doc._history) == 1
    assert "traced_zone0's message was not changed" in _said(doc)[0]


# ----------------------------------------------------------- T1: the floor's own vertex menu
def test_a_reload_under_the_vertex_menu_deletes_nothing_on_the_new_floor(app, tmp_path):
    """The vertex menu's answer is the canvas's own (the trace it holds): with session B's floor fed
    under it, 'Delete vertex 0' took B's first vertex."""
    doc = _trace(app, tmp_path)
    doc.tools.set_current("floor")
    doc.canvas._commit_floor(_FLOOR_A)

    def reload_and_trace():
        doc.load_image(_photo(tmp_path, "b.png", (20, 80, 70)))
        doc.canvas._commit_floor(_FLOOR_B)
    _answer_menu(doc, "Delete vertex", reload_and_trace)
    doc.canvas._vertex_menu(0, QPoint(0, 0))
    assert doc._floor == _FLOOR_B and doc.canvas.floor() == _FLOOR_B
    said, state = _said(doc)
    assert "The floor changed while the menu was open — vertex 0 was not deleted." in said, said
    assert state == "warn"


def test_a_quiet_vertex_menu_still_deletes(app, tmp_path):
    doc = _trace(app, tmp_path)
    doc.tools.set_current("floor")
    doc.canvas._commit_floor(_FLOOR_A)
    _answer_menu(doc, "Delete vertex")
    doc.canvas._vertex_menu(0, QPoint(0, 0))
    assert doc._floor == _FLOOR_A[1:]


# ================================================================ T2: no menu outlives its answer
def _dead(menus):
    return [shiboken6.isValid(m) for m in menus]


def test_answered_zone_menus_leave_no_menu_under_the_canvas(app, tmp_path):
    """Three right-clicks on a zone -- one dismissed, one answered, one deleting it: three menus were
    built, each a child of the long-lived canvas, and none may survive its answer."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=11)
    held, owners = [], []
    for pick in (None, "Walk-out", "Delete"):
        seen = _answer_menu(doc, pick)
        _zone_menu(doc, 0)
        held += seen
        owners += [m.parent() is doc.canvas for m in seen]
    assert len(held) == 3 and owners == [True] * 3, "the menu is the canvas's own child"
    assert doc._regions == [], "the last menu's Delete did not land"
    _free_answered_menus()
    assert _dead(held) == [False] * 3, "an answered zone menu is still alive"
    assert doc.canvas.findChildren(QMenu) == []


def test_an_answered_vertex_menu_leaves_no_menu_under_the_canvas(app, tmp_path):
    doc = _trace(app, tmp_path)
    doc.tools.set_current("floor")
    doc.canvas._commit_floor(_FLOOR_A)
    held = _answer_menu(doc, "Delete vertex")
    doc.canvas._vertex_menu(0, QPoint(0, 0))
    assert len(held) == 1 and held[0].parent() is doc.canvas and doc._floor == _FLOOR_A[1:]
    _free_answered_menus()
    assert _dead(held) == [False] and doc.canvas.findChildren(QMenu) == []


def _flat_quad(y=0.0, x0=-1000, x1=1000, z0=500, z1=2500):
    a, b, c, d = (x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)
    return [(a, b, c), (a, c, d)]


def _place(app, data):
    """A Place tab on a donor field's surface -- a flat quad floor under a made-up camera, handed to
    the doc as the loader would (no install read)."""
    calls = []
    d = P.PlaceDoc(pick_palette("dark"), on_edit=lambda m, lb: calls.append((m, lb)))
    d.resize(700, 640)
    d.show()
    d.tools.set_current("place")
    QApplication.processEvents()
    d.show_field("FORK", data, Path("C:/somewhere/FORK.field.toml"))
    tris = _flat_quad()
    bundle = {"donor": 351, "source": d._source, "cam_index": 0, "n_cams": 1,
              "cam": guide.make_camera(26.0, 3000.0, fov_x_deg=42.0), "png": None,
              "tris": tris, "floors": [0] * len(tris)}
    d._bundles[(d._source, 0)] = bundle
    d._apply_bundle(bundle, refit=True)
    QApplication.processEvents()
    return d, calls


def test_an_answered_marker_menu_leaves_no_menu_under_the_canvas(app):
    data = {"field": {"source_field": 351},
            "npc": [{"name": "A", "pos": [0, 1500]}, {"name": "B", "pos": [200, 1500]}]}
    d, calls = _place(app, data)
    held = _answer_menu(d, "Delete")
    d.canvas._marker_menu(0, QPoint(0, 0))
    assert [n["name"] for n in data["npc"]] == ["B"] and len(calls) == 1
    assert len(held) == 1 and held[0].parent() is d.canvas
    _free_answered_menus()
    assert _dead(held) == [False] and d.canvas.findChildren(QMenu) == []


_LOW = {"xz": (10.0, 1000.0), "pos": (10.0, 0.0, 1000.0), "floor": 0, "tri": 0, "s": 2.0}
_UP = {"xz": (20.0, 1100.0), "pos": (20.0, -300.0, 1100.0), "floor": 1, "tri": 2, "s": 1.0}


def test_the_stacked_floor_menu_leaves_no_menu_under_the_place_tab(app):
    """The Place tab's own menu: a click over two floors asks which one, through a real popup here
    (it has no seam), answered by key. Two clicks, two menus -- both children of the doc, both freed,
    and each answer still lands."""
    data = {"field": {"source_field": 351}}
    d, calls = _place(app, data)
    seen, owners, tries = [], [], []

    def answer():
        tries.append(1)
        p = QApplication.activePopupWidget()
        if isinstance(p, QMenu):
            seen.append(p)                                 # held: its C++ life is read below
            owners.append(p.parent() is d)                 # read now: the next click's own loop
            p.setActiveAction(p.actions()[-1])             # frees this one ("...the floor behind")
            QTest.keyClick(p, Qt.Key.Key_Return)
        elif len(tries) < 600:                             # the popup is not up yet: look again
            QTimer.singleShot(10, answer)
    for _ in range(2):
        tries.clear()
        QTimer.singleShot(0, answer)
        d._on_surface_clicked(dict(_UP, stacked=[_UP, _LOW]))
    assert len(seen) == 2, "the floor menu never came up"
    assert owners == [True, True], "the menu is the doc's own child (the leak this fences)"
    assert [n["pos"] for n in data["npc"]] == [[10, 1000], [10, 1000]] and len(calls) == 2
    _free_answered_menus()
    assert _dead(seen) == [False, False], "an answered floor menu is still alive"
    assert d.findChildren(QMenu) == []
