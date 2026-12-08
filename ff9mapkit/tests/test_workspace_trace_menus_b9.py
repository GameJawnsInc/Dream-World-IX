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
  Review of that work: the project's rows re-read round the session's only RENUMBER the session's
  zones, so the Trace tab's answer FOLLOWS its row to its new index (it was refused, and the refusal
  said the field changed when it had not); the judge holds the row alone, so a surface swapped under
  a Place menu, the field's rows untouched, no longer drops the answer either; and a quiet zone
  menu's walk-out rotate is fenced to land.
* T2 -- every right-click built a ``QMenu`` child under the long-lived canvas (the zone, marker and
  vertex menus) or the Place tab (its stacked-floor chooser) and left it there for the session. Each
  is freed (``deleteLater``) once its answer has run. Review of that work: the door-target and
  event-words prompts those menus open left a hidden ``QInputDialog`` per answer under either tab;
  each is freed too.

Offscreen; nothing here is a geometry claim. No test reads the developer's machine: the game lookup
lands on an empty tmp folder with the fall-through closed, the kit cache is a tmp folder, the photos
and the project file are written under ``tmp_path``, and every prompt is a stubbed instance seam. The
canvas menus and the Place tab's stacked-floor chooser are answered through their own exec seams (a
real ``QMenu`` is built, filled and freed; only its popup is skipped), and the prompts through
theirs (``_exec_dialog``): no test here runs a real popup, and one a call site would run past its seam is
closed by the shared ``seam_watchdog`` and FAILS the test by name, so none can wait on a key forever.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")
pytest.importorskip("PIL")

import inspect                                                           # noqa: E402

import shiboken6                                                         # noqa: E402
from PySide6.QtCore import QEvent, QPoint                                # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QMenu  # noqa: E402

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


@pytest.fixture(autouse=True)
def _no_modal_past_the_seam(seam_watchdog):
    """Every menu and prompt here is answered through its exec seam. One a call site stops sending through it
    (a bare ``menu.exec`` / ``dlg.exec``) would wait on a key forever: the shared watchdog (tests/conftest.py)
    closes it and the test FAILS, naming it, instead of hanging the run."""
    yield seam_watchdog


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


@pytest.mark.parametrize("pick, want, done", [
    ("Delete", ["Two."], "region deleted"),                # traced_zone0 went, traced_zone1 stayed
    ("Set message", ["Reworded.", "Two."], "event reworded"),   # zone0's words, not zone1's
])
def test_the_projects_own_rows_re_read_under_the_menu_answer_the_zone_it_was_opened_on(
        app, tmp_path, pick, want, done):
    """No reload at all -- the project's own doors and zones re-read under the menu (a regenerate
    finishing, the shell's offer of the open field), which RE-NUMBERS the session's zones: the Place
    tab's door0 is gone from the file, so the index the menu was opened on (traced_zone0's) now names
    traced_zone1. A bare index took the wrong zone of the same session; the first judge refused the
    answer and said the field had changed -- but the session is the same and traced_zone0 is still
    there, the same row. The answer follows that row to its new index (review finding: a valid
    answer refused, and the refusal misdescribed why)."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=11)
    _draw(doc, _ZONE_1, "event", words="One.")
    _draw(doc, _ZONE_2, "event", words="Two.")
    toml = _project_file(doc, tmp_path, with_door=True)
    doc._project = {"out": str(toml.parent), "name": "PIC", "fid": None}   # an armed session
    doc.offer_project(toml)                                # the shell's feed: reads the file's rows
    labels = [r.get("name") for r in doc._region_rows_cache]
    assert labels == ["traced_door0", "door0 (project)", "traced_zone0", "traced_zone1"], labels
    doc._ask_message = lambda cur: "Reworded."

    def door_gone_from_the_file():
        _project_file(doc, tmp_path, with_door=False)
        doc.offer_project(toml)
    _answer_menu(doc, pick, door_gone_from_the_file)
    _zone_menu(doc, 2)                                     # traced_zone0
    assert [r.get("name") for r in doc._region_rows_cache][:2] == [
        "traced_door0", "traced_zone0"], "the re-read did not re-number the zones"
    assert [r.get("message") for r in doc._regions if r["kind"] == "event"] == want
    assert [r["to"] for r in doc._regions if r["kind"] == "gateway"] == [11]
    said = _said(doc)[0]                 # (an armed session also says it differs from the project)
    assert said.endswith(done) and "was not" not in said and "while the menu" not in said, said


def test_a_quiet_zone_menu_still_answers(app, tmp_path):
    """CONTROL: the judge must not fire on a quiet menu -- a target, the walk-out rotate -- nor on a
    re-read that leaves the row where it was (the project's own zone lands after the session's). A
    guard that refused every menu answer, and said so, passed every other fence here: the rotate is
    the one answer no other test watched LAND (review finding)."""
    doc = _trace(app, tmp_path)
    _draw(doc, _DOOR, to=0)
    _draw(doc, _ZONE_1, "event", words="One.")
    doc._ask_field_id = lambda cur: 301
    _answer_menu(doc, "Set gateway target")
    _zone_menu(doc, 0)
    assert doc._regions[0]["to"] == 301
    history = len(doc._history)
    _answer_menu(doc, "Walk-out")
    _zone_menu(doc, 0)
    got, rotated = doc._regions[0]["quad"], _DOOR[1:] + _DOOR[:1]
    assert all(abs(g[0] - e[0]) < 0.2 and abs(g[1] - e[1]) < 0.2 for g, e in zip(got, rotated)), got
    assert len(doc._history) == history + 1, "the rotate is one undo step"
    said, state = _said(doc)
    assert "was not" not in said and state != "warn" and "reshaped" in said, (said, state)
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
    # the Trace tab's answers follow their session row across a renumber; the Place tab's refuse one
    # (batch 8's fenced choice: test_a_region_menu_answered_after_its_rows_moved_in_place_...)
    assert doc._menu_answers._index_of is not None and place._menu_answers._index_of is None
    # ...and no comment still sends a reader to the guard this replaced (review finding)
    assert "_menu_moved" not in inspect.getsource(P), "placedoc still names the deleted _menu_moved"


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
    """The Place tab's own menu: a click over two floors asks which one. Two clicks, two menus --
    both children of the doc, both freed, and each answer still lands. Answered through the doc's
    own exec seam (``PlaceDoc._exec_menu``), never a real popup: the first cut of this fence pressed
    Return on a REAL modal menu from a polling timer with no deadline, so a menu whose last entry was
    disabled hung the run with no output (review finding). The entry is chosen by its words, so a
    menu that grows another entry still answers -- or fails, at once."""
    data = {"field": {"source_field": 351}}
    d, calls = _place(app, data)
    seen = []

    def exec_(menu, pos):
        seen.append(menu)                                  # held: its C++ life is read below
        return next(a for a in menu.actions()
                    if a.text().startswith("Where the click meets the floor behind"))
    d._exec_menu = exec_
    for _ in range(2):
        d._on_surface_clicked(dict(_UP, stacked=[_UP, _LOW]))
    assert len(seen) == 2, "the floor menu never came up"
    assert [m.parent() is d for m in seen] == [True, True], "the menu is the doc's own child"
    assert [n["pos"] for n in data["npc"]] == [[10, 1000], [10, 1000]] and len(calls) == 2
    _free_answered_menus()
    assert _dead(seen) == [False, False], "an answered floor menu is still alive"
    assert d.findChildren(QMenu) == []


# ============================================ T1 review: the Place judge holds the row, not the field
_ZONE = [[0, 500], [100, 500], [100, 600], [0, 600]]
_ZONE_B = [[200, 500], [300, 500], [300, 600], [200, 600]]


def _swap_surface(d):
    """The surface under the open field replaced -- a re-composed bundle for the same source landing
    (the loader's own path: cached, then applied) -- with the field's dict and rows untouched."""
    old = d._bundle()
    new = {k: v for k, v in old.items() if k != "_pixmap"}
    d._bundles[(d._source, 0)] = new
    d._apply_bundle(new, refit=False)
    assert d._bundle() is new and new is not old


def test_a_surface_swapped_under_a_zone_menu_still_deletes_the_zone(app):
    """The same dict and the same row; only the surface under the canvas was replaced while the menu
    was open. Every answer these menus give acts on the ROW alone (a zone's corners are the field's
    own world numbers), so the Delete lands on the door it was opened on. The judge used to hold a
    field snapshot too and drop this answer, saying the field changed -- a branch no other fence
    could fail (review finding), and a refusal for nothing the answer depended on."""
    data = {"field": {"source_field": 351},
            "gateway": [{"name": "door0", "to": 0, "zone": _ZONE},
                        {"name": "door1", "to": 5, "zone": _ZONE_B}]}
    d, calls = _place(app, data)
    d.tools.set_current("regions")
    assert len(d._region_rows_cache) == 2, "the zones were not fed"
    _answer_menu(d, "Delete", lambda: _swap_surface(d))
    d.canvas._region_menu(0, QPoint(0, 0))
    assert [g["name"] for g in data["gateway"]] == ["door1"] and len(calls) == 1
    assert "was not" not in d.status.text() and d.status.property("state") != "warn"


def test_a_surface_swapped_under_a_marker_menu_still_deletes_the_marker(app):
    data = {"field": {"source_field": 351},
            "npc": [{"name": "A", "pos": [0, 1500]}, {"name": "B", "pos": [200, 1500]}]}
    d, calls = _place(app, data)
    _answer_menu(d, "Delete", lambda: _swap_surface(d))
    d.canvas._marker_menu(0, QPoint(0, 0))
    assert [n["name"] for n in data["npc"]] == ["B"] and len(calls) == 1
    assert "was not" not in d.status.text()


# ================================== T1/T2 review: the prompts those menus open leave no dialog behind
def _trace_host(app, tmp_path):
    return _trace(app, tmp_path)


def _place_host(app, tmp_path):
    return _place(app, {"field": {"source_field": 351}})[0]


@pytest.mark.parametrize("host", [_trace_host, _place_host], ids=["trace", "place"])
@pytest.mark.parametrize("ask, current, give, want", [
    ("_ask_field_id", 11, lambda dlg: dlg.setIntValue(301), 301),
    ("_ask_message", "Old.", lambda dlg: dlg.setTextValue("New words."), "New words."),
])
def test_an_answered_prompt_leaves_no_dialog_under_the_tab(app, tmp_path, host, ask, current,
                                                           give, want):
    """Set gateway target and Set message each built a QInputDialog child of the long-lived tab and
    left it there, hidden, for the session -- one per answer, on the Trace tab and the Place tab
    alike (review finding). Answered (OK) and dismissed (Cancel) alike, each is freed once its value
    is read, and the value still comes back. Answered through the tab's exec seam: the real dialog,
    as built, with no popup."""
    doc = host(app, tmp_path)
    held = []

    def ok(dlg):
        held.append(dlg)
        give(dlg)
        return QDialog.DialogCode.Accepted

    def cancel(dlg):
        held.append(dlg)
        return QDialog.DialogCode.Rejected
    doc._exec_dialog = ok
    assert getattr(doc, ask)(current) == want
    doc._exec_dialog = cancel
    assert getattr(doc, ask)(current) is None
    assert [type(g) for g in held] == [QInputDialog] * 2
    assert [g.parent() is doc for g in held] == [True, True], "the prompt is the tab's own child"
    _free_answered_menus()
    assert _dead(held) == [False, False], "an answered prompt is still alive under the tab"
    assert doc.findChildren(QInputDialog) == []
