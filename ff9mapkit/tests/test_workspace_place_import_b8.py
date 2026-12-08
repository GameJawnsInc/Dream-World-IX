"""Fences for the Place + Import lane of GUI audit batch 8.

* P1 (audit :54) -- a room's backdrop PNG was saved straight onto its fixed cache path, and a donor
  room's is reused forever once it exists: a process killed mid-compose left a cut-off file that
  every later load took as the art, so the room loaded with no art for good. The write now goes
  through a temp file of its own that replaces the entry in one step, and a cached file that does
  not read back as a whole PNG is treated as absent and composed again.
* P2 (audit :101) -- the stacked-floor menu (a click, and a marker drag's re-pick) wrote its answer
  into whatever field was open when the menu closed. A Trace regenerate can reload the field or drop
  its surface under the menu, so the spot came from the OLD floor and the row could be the old
  dict's. Every prompt in the room now snapshots the field first and writes nothing when it moved,
  saying so -- the door-target and event-words prompts too, which had the same hole.
* P3 (audit :212) -- a room that loaded without its art said nothing: the canvas showed a bare
  walkmesh. The bundle carries the reason (``art_note``) from the read that found it, and the room's
  resting line says it.
* P4 (audit :102) -- the find-rooms sweep read its cache key at the FINISH (a game folder changed
  mid-sweep filed the old install's rooms under the new one) and popped its picker over whatever
  tab was current. The worker now sweeps the install it was started for and hands that key back
  with the result; the picker opens only over the Import tab, and a sweep that ends elsewhere is
  said under the Suggest button.
* P5 (batch 7 leftover) -- the Floorplan's "Import traced room" took a ``.trace.json`` that the
  Trace tab itself calls OLDER than its field (batch 7's session stamp), i.e. a floor the field no
  longer has. It consults the same verdict now and refuses, naming why.

Offscreen; nothing here is a geometry claim. Every file is written under ``tmp_path``: the kit cache
(``provision.cache_dir``) is pinned there per test, the game lookup lands on an empty tmp folder with
the fall-through closed, and no test reads the install (the donor's camera, walkmesh and art come
from fakes over ``extract``'s two calls).
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")
pytest.importorskip("PIL")

from PySide6.QtWidgets import QApplication, QTabWidget, QWidget          # noqa: E402

from ff9mapkit.editor.theme import pick_palette                          # noqa: E402
from ff9mapkit.scene import guide                                        # noqa: E402
from ff9mapkit.workspace import placedoc as P                            # noqa: E402
from ff9mapkit.workspace.floorplandoc import FloorplanDoc                # noqa: E402
from ff9mapkit.workspace.importdoc import ImportDoc                      # noqa: E402

KIT = Path(__file__).resolve().parents[1]                                # the ff9mapkit checkout


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install: the
    folder exists first (find_game_path trusts only a path that exists) and the fall-through is
    closed. The kit cache (the room's backdrops) is a tmp folder; the Floorplan's .ff9deploy.toml
    pin is a tmp path (it is gitignored and per-checkout)."""
    from ff9mapkit import config, provision
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(provision, "cache_dir", lambda: tmp_path / "_kit_cache")
    monkeypatch.setattr(FloorplanDoc, "deploy_pin_path",
                        lambda self: tmp_path / ".ff9deploy.toml")
    return game


def test_the_suite_never_reaches_the_real_install(_no_real_install, tmp_path):
    from ff9mapkit import config, provision
    assert config.find_game_path(None) == _no_real_install.resolve()
    assert provision.cache_dir() == tmp_path / "_kit_cache"


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die parked, not under a forced GC pass (THE GC-CHILD LAW's teardown half); a
    Floorplan's judge debounce is disarmed first, so no worker thread outlives its test."""
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_debounce", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


# ============================================================ a donor room, without the install
def _png_bytes(size=(96, 64), colour=(30, 140, 90, 255)):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGBA", size, colour).save(buf, "PNG")
    return buf.getvalue()


def _whole(path) -> bool:
    from PIL import Image
    try:
        with Image.open(path) as im:
            im.verify()
    except Exception:                                  # noqa: BLE001
        return False
    return True


@pytest.fixture()
def donor(tmp_path, monkeypatch):
    """Donor field 351 as ``extract`` would hand it over -- a real .bgx camera and a real .bgi quad
    floor, written under tmp -- with ``compose_background`` a recorder the test arms: ``mode`` is
    "art" (writes a whole PNG), "none" (no art: returns None) or "killed" (writes half a PNG to
    the path it was given, then dies)."""
    from ff9mapkit import extract
    from ff9mapkit.scene import bgi, bgx
    src = tmp_path / "donor351"
    src.mkdir()
    (src / "camera.bgx").write_text(bgx.build(guide.make_camera(26.0, 3000.0, fov_x_deg=42.0), []),
                                    encoding="utf-8")
    (src / "walkmesh.bgi").write_bytes(
        bgi.quad([(-1000, 500), (1000, 500), (1000, 2500), (-1000, 2500)]).to_bytes())
    state = SimpleNamespace(mode="art", calls=[])

    def cache_field(fid):
        assert int(fid) == 351
        return {"camera": str(src / "camera.bgx"), "walkmesh": str(src / "walkmesh.bgi")}

    def compose_background(field, out_path, **kw):
        state.calls.append(Path(out_path))
        if state.mode == "none":
            return None
        data = _png_bytes()
        if state.mode == "killed":
            Path(out_path).write_bytes(data[: len(data) // 2])
            raise RuntimeError("the process died mid-compose")
        Path(out_path).write_bytes(data)
        return (96, 64)

    monkeypatch.setattr(extract, "cache_field", cache_field)
    monkeypatch.setattr(extract, "compose_background", compose_background)
    state.cache = tmp_path / "_kit_cache" / "place" / "real_351_cam0.png"
    return state


# ======================================================================= P1: the cached backdrop
def test_a_cut_off_cached_backdrop_is_composed_again(donor):
    """Audit :54, the hazard. A backdrop cut off by a killed process sat at the cache path, and
    `is_file()` took it as the room's art forever -- the room loaded with no art for good."""
    donor.cache.parent.mkdir(parents=True)
    whole = _png_bytes()
    donor.cache.write_bytes(whole[: len(whole) // 2])              # what a kill mid-save left
    bundle = P.build_surface(351, 0)
    assert len(donor.calls) == 1, "the cut-off file was reused as the room's art"
    assert bundle["png"] == str(donor.cache) and _whole(donor.cache)
    assert bundle.get("art_note") is None
    P.build_surface(351, 0)                                       # ...and a WHOLE one is the cache:
    assert len(donor.calls) == 1, "a whole cached backdrop was composed again"   # read, not redone


def test_a_compose_killed_mid_write_leaves_no_cache_entry(donor):
    """The other half: the compose writes to a temp file of its own, never the cache entry, so a
    death mid-write leaves nothing behind that a later load could take for the art."""
    donor.mode = "killed"
    with pytest.raises(RuntimeError):
        P.build_surface(351, 0)
    assert donor.calls and donor.calls[0] != donor.cache, "the compose wrote onto the cache entry"
    assert not donor.cache.exists(), "a half-written backdrop was left at the cache path"
    assert not list(donor.cache.parent.glob("*.tmp.png")), "the temp file was left behind"
    donor.mode = "art"
    bundle = P.build_surface(351, 0)                               # the next load composes it whole
    assert bundle["png"] == str(donor.cache) and _whole(donor.cache)


def test_a_failed_write_keeps_the_entry_that_was_there(tmp_path):
    """The mechanism on its own: a writer that dies part-way leaves the previous file untouched
    (byte for byte) and no temp file; a writer with nothing to write leaves it as it was too."""
    dest = tmp_path / "place" / "entry.png"
    dest.parent.mkdir(parents=True)
    old = _png_bytes(colour=(200, 10, 10, 255))
    dest.write_bytes(old)

    def dies(tmp):
        Path(tmp).write_bytes(b"\x89PNG half")
        raise OSError("disk full")
    with pytest.raises(OSError):
        P._atomic_png(dest, dies)
    assert dest.read_bytes() == old
    assert P._atomic_png(dest, lambda tmp: None) is None and dest.read_bytes() == old
    assert sorted(p.name for p in dest.parent.iterdir()) == ["entry.png"]


def _layered_project(tmp_path):
    """A two-layer project (camera 0) -- test_workspace_place's own shape."""
    from PIL import Image
    from ff9mapkit import build as B
    proj_dir = tmp_path / "proj"
    proj_dir.mkdir()
    Image.new("RGBA", (384, 448), (200, 40, 40, 255)).save(proj_dir / "back0.png")
    Image.new("RGBA", (32, 48), (40, 200, 40, 255)).save(proj_dir / "crop.png")
    raw = {"field": {"id": 30990},
           "layers": [{"image": "back0.png", "z": 4000},
                      {"image": "crop.png", "z": 100, "position": [200, 300], "size": [32, 48]}]}
    toml = proj_dir / "EDIT.field.toml"
    toml.write_text("", encoding="utf-8")
    return B.FieldProject(raw, proj_dir, toml_path=toml), proj_dir


def test_a_project_backdrop_is_written_through_the_temp_file(tmp_path, monkeypatch):
    """The call-site half for a project room: its composite goes through the same whole-or-nothing
    write (it is recomposed on every load, so a cut-off one is never reused -- but a reader can
    still catch it half-written)."""
    real, seen = P._atomic_png, []

    def spy(dest, write):
        seen.append(Path(dest))
        return real(dest, write)
    monkeypatch.setattr(P, "_atomic_png", spy)
    project, _proj = _layered_project(tmp_path)
    png = P._project_backdrop(project, guide.make_camera(26.0, 3000.0, fov_x_deg=42.0), 0)
    assert png and seen == [Path(png)], "the project backdrop was saved straight onto its path"
    assert _whole(png)


# ===================================================================== P3: a room with no art says so
def _doc(app, on_edit=None, tool="place"):
    calls = []
    d = P.PlaceDoc(pick_palette("dark"), on_edit=on_edit or (lambda m, lb: calls.append((m, lb))))
    d.resize(700, 640)
    d.show()
    if tool:
        d.tools.set_current(tool)
    QApplication.processEvents()
    return d, calls


def _flat_quad(y=0.0, x0=-1000, x1=1000, z0=500, z1=2500):
    a, b, c, d = (x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)
    return [(a, b, c), (a, c, d)]


def _bundle(source=("real", 351), png=None):
    tris = _flat_quad()
    return {"donor": 351, "source": source, "cam_index": 0, "n_cams": 1,
            "cam": guide.make_camera(26.0, 3000.0, fov_x_deg=42.0),
            "png": png, "tris": tris, "floors": [0] * len(tris)}


def test_a_donor_room_without_art_says_so_and_why(app, donor):
    """Audit :212. compose_background found no art: the bundle carries the reason and the room's
    resting line says it, as a warning -- the canvas alone showed a bare walkmesh and nothing else."""
    donor.mode = "none"
    bundle = P.build_surface(351, 0)
    assert bundle["png"] is None and "351" in (bundle.get("art_note") or "")
    d, _calls = _doc(app)
    d.show_field("FORK", {"field": {"source_field": 351}}, Path("C:/somewhere/FORK.field.toml"))
    d._on_loaded((("real", 351), 0), bundle)                       # the loader's own landing
    said = d.status.text()
    assert said.startswith("No art:") and "donor field #351" in said, said
    assert "clicks still land" in said
    assert d.status.property("state") == "warn"
    d.tools.set_current("select")                                  # every tool's resting line says it
    assert d.status.text().startswith("No art:")


def test_a_gestures_own_sentence_is_not_buried_under_the_art_note(app, donor):
    donor.mode = "none"
    d, _calls = _doc(app)
    d.show_field("FORK", {"field": {"source_field": 351}}, Path("C:/somewhere/FORK.field.toml"))
    d._on_loaded((("real", 351), 0), P.build_surface(351, 0))
    d._refresh("Placed NPC at (1, 2)")
    assert d.status.text() == "Placed NPC at (1, 2)"


def test_art_that_will_not_decode_is_said(app, tmp_path):
    """A PNG that is there but does not decode (Qt reads it null) used to be dropped in silence."""
    junk = tmp_path / "junk.png"
    junk.write_bytes(b"\x89PNG\r\n\x1a\n not really")
    d, _calls = _doc(app)
    d.show_field("FORK", {"field": {"source_field": 351}}, Path("C:/somewhere/FORK.field.toml"))
    b = _bundle(png=str(junk))
    d._bundles[(("real", 351), 0)] = b
    d._apply_bundle(b, refit=True)
    assert "junk.png could not be read" in d.status.text()
    assert d.status.property("state") == "warn"


def test_a_project_room_says_why_it_has_no_art(tmp_path):
    """The project lane's reasons, each said in words: no [[layers]] yet (a normal state, not a
    warning), a missing art file, no layer on this camera."""
    from ff9mapkit import build as B
    cam = guide.make_camera(26.0, 3000.0, fov_x_deg=42.0)
    proj = tmp_path / "p"
    proj.mkdir()
    toml = proj / "X.field.toml"
    toml.write_text("", encoding="utf-8")

    def run(raw, ci=0):
        return P._compose_project_backdrop(B.FieldProject(raw, proj, toml_path=toml), cam, ci)
    png, note, state = run({"field": {"id": 30990}})
    assert png is None and "no art yet" in note and state == ""
    png, note, state = run({"field": {"id": 30990}, "layers": [{"image": "gone.png", "z": 10}]})
    assert png is None and "gone.png is missing" in note and state == "warn"
    from PIL import Image
    Image.new("RGBA", (384, 448), (9, 9, 9, 255)).save(proj / "here.png")
    png, note, state = run({"field": {"id": 30990}, "layers": [{"image": "here.png", "z": 10}]}, 1)
    assert png is None and "camera 1" in note and state == "warn"
    png, note, state = run({"field": {"id": 30990}, "layers": [{"image": "here.png", "z": 10}]})
    assert png and note is None and state == ""


def test_a_composed_room_that_lost_its_art_carries_the_note(tmp_path):
    """The call site: build_surface_from_project puts the reason in the bundle the room shows."""
    from ff9mapkit import floorplan as FP
    plan = {"name": "D", "mod_folder": "FF9CustomMap", "id_base": 30700, "entry": "A",
            "rooms": [{"name": "A", "poly": [[0, 0], [2400, 0], [2400, 1800], [0, 1800]]}],
            "doors": []}
    FP.compose_and_emit(plan, tmp_path, log=None)
    toml = next((tmp_path / "A").glob("*.field.toml"))
    from ff9mapkit import build as B
    for spec in B.FieldProject.load(str(toml)).raw.get("layers") or []:
        (toml.parent / spec["image"]).unlink(missing_ok=True)       # the art went missing
    b = P.build_surface_from_project(toml)
    assert b["png"] is None and "missing" in (b.get("art_note") or "") and b["art_state"] == "warn"


# ================================================= P2: an answer belongs to the field it was asked for
def _placed(app, data, path="C:/somewhere/FORK.field.toml", member="FORK"):
    d, calls = _doc(app)
    d.show_field(member, data, Path(path))
    d._bundles[(d._source, 0)] = _bundle(source=d._source)
    d._apply_bundle(d._bundles[(d._source, 0)], refit=True)
    QApplication.processEvents()
    return d, calls


_LOW = {"xz": (10.0, 1000.0), "pos": (10.0, 0.0, 1000.0), "floor": 0, "tri": 0, "s": 2.0}
_UP = {"xz": (20.0, 1100.0), "pos": (20.0, -300.0, 1100.0), "floor": 1, "tri": 2, "s": 1.0}


def test_a_field_reloaded_under_the_floor_menu_gets_nothing(app):
    """Audit :101, the click. A Trace reload re-feeds a NEW dict while the stacked-floor menu is
    open; the chosen spot came from the old floor. Neither field may take it."""
    data = {"field": {"source_field": 351}}
    d, calls = _placed(app, data)
    fresh = copy.deepcopy(data)

    def reload_then_pick(rows):
        d.show_field("FORK", fresh, Path("C:/somewhere/FORK.field.toml"))
        return rows[1]
    d._choose_hit = reload_then_pick
    d._on_surface_clicked(dict(_UP, stacked=[_UP, _LOW]))
    assert "npc" not in data and "npc" not in fresh and calls == []
    said = d.status.text()
    assert "The field changed while you chose a floor" in said and "nothing was placed" in said
    assert d.status.property("state") == "warn"


def test_a_surface_dropped_under_the_floor_menu_gets_nothing(app, tmp_path):
    """The same field, the same dict -- but a regenerate dropped the surface the click was cast on
    (forget_surface, then the shell's re-feed). The spot is the old walkmesh's: not written."""
    path = tmp_path / "PIC.field.toml"
    path.write_text("", encoding="utf-8")
    data = {"field": {"id": 30990}}
    d, calls = _placed(app, data, path=str(path), member="PIC")
    assert d._source == ("project", str(path)) and d._bundle() is not None

    def regenerate_then_pick(rows):
        d.forget_surface(path)
        d.show_field("PIC", data, path)                            # the shell's re-feed
        return rows[1]
    d._choose_hit = regenerate_then_pick
    d._on_surface_clicked(dict(_UP, stacked=[_UP, _LOW]))
    assert "npc" not in data and calls == []
    assert "nothing was placed" in d.status.text()


def test_a_field_reloaded_under_a_marker_re_pick_moves_nothing(app):
    """Audit :101, the marker. A drag that lands on a stacked pixel re-picks its floor through the
    same menu; the row it held was the OLD dict's."""
    data = {"field": {"source_field": 351}, "npc": [{"name": "A", "pos": [0, 1500]}]}
    d, calls = _placed(app, data)
    fresh = copy.deepcopy(data)

    def reload_then_pick(rows):
        d.show_field("FORK", fresh, Path("C:/somewhere/FORK.field.toml"))
        return rows[1]
    d._choose_hit = reload_then_pick
    d._on_marker_moved(0, dict(_UP, stacked=[_UP, _LOW]))
    assert data["npc"][0]["pos"] == [0, 1500] and fresh["npc"][0]["pos"] == [0, 1500]
    assert calls == []
    said = d.status.text()
    assert "The field changed while you chose a floor" in said and "NPC A was not moved" in said


def test_an_untouched_field_still_takes_the_menus_answer(app):
    """The guard must not fire on a quiet menu: the same field, the same surface."""
    data = {"field": {"source_field": 351}, "npc": [{"name": "A", "pos": [0, 1500]}]}
    d, calls = _placed(app, data)
    d._choose_hit = lambda rows: rows[1]
    d._on_marker_moved(0, dict(_UP, stacked=[_UP, _LOW]))
    assert data["npc"][0]["pos"] == [10, 1000] and len(calls) == 1
    d._on_surface_clicked(dict(_UP, stacked=[_UP, _LOW]))
    assert len(data["npc"]) == 2 and len(calls) == 2


_ZONE = [[0, 500], [100, 500], [100, 600], [0, 600]]


def test_a_field_reloaded_under_the_door_target_prompt_is_not_retargeted(app):
    """The same hole in the room's other prompts: a door's target, asked from its menu."""
    data = {"field": {"source_field": 351}, "gateway": [{"name": "door0", "to": 0, "zone": _ZONE}]}
    d, calls = _placed(app, data)
    d.tools.set_current("regions")
    fresh = copy.deepcopy(data)

    def reload_then_answer(cur):
        d.show_field("FORK", fresh, Path("C:/somewhere/FORK.field.toml"))
        return 301
    d._ask_field_id = reload_then_answer
    d._on_region_retarget(0)
    assert data["gateway"][0]["to"] == 0 and fresh["gateway"][0]["to"] == 0 and calls == []
    assert "door0's target was not changed" in d.status.text()


def test_a_field_reloaded_under_the_event_words_prompt_is_not_reworded(app):
    data = {"field": {"source_field": 351},
            "event": [{"name": "zone0", "message": "...", "zone": _ZONE}]}
    d, calls = _placed(app, data)
    d.tools.set_current("regions")
    fresh = copy.deepcopy(data)

    def reload_then_answer(cur):
        d.show_field("FORK", fresh, Path("C:/somewhere/FORK.field.toml"))
        return "Watch your step."
    d._ask_message = reload_then_answer
    d._on_region_reword(0)
    assert data["event"][0]["message"] == "..." and fresh["event"][0]["message"] == "..."
    assert calls == [] and "zone0's message was not changed" in d.status.text()


# ============================================================ P4: the find-rooms sweep and its picker
_SWEEP = SimpleNamespace(rooms=[SimpleNamespace(field_id=50), SimpleNamespace(field_id=52)])


def _import_doc(app, sweep_fn):
    """An Import tab whose sweep runs IN PLACE through its two seams (no thread, no install), with
    the picker and the error box recorded instead of opened."""
    doc = ImportDoc(pick_palette("dark"), KIT, run=lambda *a, **k: True,
                    problems=lambda *a, **k: None)
    doc._find_rooms_fn = lambda: sweep_fn
    doc._start_sweep = lambda work: work()
    doc.opened, doc.warned = [], []
    doc._pick_realfield = lambda **kw: doc.opened.append(kw)
    doc._warn = lambda title, text: doc.warned.append((title, text))
    return doc


def _tabs(doc):
    """The Workspace's shape: the Import tab beside another, the OTHER one current."""
    tabs = QTabWidget()
    other = QWidget()
    tabs.addTab(other, "Build")
    tabs.addTab(doc, "Import")
    tabs.setCurrentWidget(other)
    tabs.show()
    QApplication.processEvents()
    return tabs


def test_a_sweep_that_ends_on_another_tab_is_noted_not_popped(app):
    """Audit :102. The picker popped over whatever tab the author had moved to while the ~45 s
    sweep ran. Now the result waits under the Suggest button, and one click there opens it from
    the cache -- no second sweep."""
    swept = []
    doc = _import_doc(app, lambda game=None: swept.append(game) or _SWEEP)
    tabs = _tabs(doc)
    doc.on_suggest_rooms()
    assert len(swept) == 1
    assert doc.opened == [], "the picker opened over another tab"
    assert doc.rooms_note.isVisibleTo(doc)
    assert "2 suggested test rooms" in doc.rooms_note.text() and "Suggest a test room" in \
        doc.rooms_note.text()
    tabs.setCurrentWidget(doc)
    QApplication.processEvents()
    doc.on_suggest_rooms()
    assert len(swept) == 1 and len(doc.opened) == 1, "the cached sweep did not open on the click"
    assert doc.opened[0]["title"] == "Suggested test rooms"
    assert not doc.rooms_note.isVisibleTo(doc), "the note outlived the click that read it"


def test_a_sweep_that_ends_on_the_import_tab_opens_its_picker(app):
    doc = _import_doc(app, lambda game=None: _SWEEP)
    tabs = _tabs(doc)
    tabs.setCurrentWidget(doc)
    QApplication.processEvents()
    doc.on_suggest_rooms()
    assert len(doc.opened) == 1 and not doc.rooms_note.isVisibleTo(doc)


def test_a_game_folder_changed_mid_sweep_is_not_filed_under_the_new_one(app, tmp_path, monkeypatch,
                                                                       _no_real_install):
    """Audit :102, the key. The sweep read install A; the author pointed the app at install B while
    it ran; the finish read the key THEN and cached A's rooms as B's (and opened them). The worker
    now sweeps exactly the install it was started for and hands that key back."""
    b = tmp_path / "game_b"
    b.mkdir()
    swept = []

    def sweep(game=None):
        swept.append(game)
        monkeypatch.setenv("FF9_GAME_PATH", str(b))                 # changed while it ran
        return _SWEEP
    doc = _import_doc(app, sweep)
    tabs = _tabs(doc)
    tabs.setCurrentWidget(doc)
    QApplication.processEvents()
    a_key = str(_no_real_install.resolve())
    doc.on_suggest_rooms()
    assert swept == [a_key], "the sweep did not read the install it was started for"
    assert doc._rooms_cache_key == a_key, "A's rooms were filed under B"
    assert doc.opened == [], "the old folder's rooms were offered for the new one"
    said = doc.rooms_note.text()
    assert doc.rooms_note.isVisibleTo(doc) and "game folder changed" in said
    assert doc.rooms_note.property("state") == "warn"


def test_a_failed_sweep_on_another_tab_is_noted_not_boxed(app):
    def sweep(game=None):
        raise RuntimeError("no install here")
    doc = _import_doc(app, sweep)
    tabs = _tabs(doc)                              # (held: the tab widget owns the doc)
    doc.on_suggest_rooms()
    assert tabs.currentWidget() is not doc
    assert doc.warned == [], "an error box opened over another tab"
    assert "no install here" in doc.rooms_note.text() and doc.rooms_note.property("state") == "error"
    assert doc.rooms_btn.isEnabled() and doc._rooms_cache is None


# ============================================================== P5: an older trace record is refused
def _sidecar(folder, *, session, stamp):
    """A Trace session record whose floor un-projects to a clean room, beside a walkmesh.obj that
    names the session the field was BUILT from (the stamp every Generate rewrites)."""
    from ff9mapkit import imagefield as IF
    cam = guide.make_camera(26.0, IF.DEFAULT_DISTANCE, fov_x_deg=IF.DEFAULT_FOV)
    world = [(-800, 600), (800, 600), (800, 1800), (-800, 1800)]
    floor = [list(IF.world_to_click(cam, p)) for p in world]
    folder.mkdir(parents=True, exist_ok=True)
    side = folder / "photo.trace.json"
    side.write_text(json.dumps({"pitch": 26.0, "floor": floor, "session": session}),
                    encoding="utf-8")
    (folder / "walkmesh.obj").write_text(f"# ff9mapkit image-field walkmesh\n"
                                         f"{IF._SESSION_STAMP}{stamp}\nv 0 0 0\n",
                                         encoding="utf-8")
    assert IF.generated_session(folder) == stamp
    return side


class _Run:
    def __call__(self, argv, **kw):
        return True


def _plan(app):
    doc = FloorplanDoc(pick_palette("dark"), KIT, run=_Run())
    doc._debounce.setInterval(3_600_000)           # the sync judge lane only (no stray worker)
    doc.id_box.setText("30500")
    return doc


@pytest.mark.parametrize("route", ["record", "toml"])
def test_a_trace_record_older_than_its_field_is_refused(app, tmp_path, route):
    """Batch 7 leftover. The Trace tab will not arm a record older than its field (a later Generate
    built the field and could not write its record); the Floorplan imported that stale floor all
    the same. Both routes in -- the record itself, or the project's field.toml beside it."""
    side = _sidecar(tmp_path / "proj", session="sessA", stamp="sessB")
    toml = side.parent / "HALL.field.toml"
    toml.write_text('[field]\nid = 30784\nname = "HALL"\n', encoding="utf-8")
    doc = _plan(app)
    doc._ask_import = lambda: str(side if route == "record" else toml)
    doc.on_import_room()
    assert not doc._session["rooms"], "the stale floor was imported as a room"
    said = doc.status.fullText()
    assert "photo.trace.json is older than the field" in said and "Trace tab" in said, said
    assert doc._note_state == "error"


def test_a_trace_record_in_step_with_its_field_still_imports(app, tmp_path):
    """The guard reads the verdict, not the presence of a stamp: a record the field WAS built from
    (and one from before the token, which cannot be judged) import as they always did."""
    doc = _plan(app)
    doc._ask_import = lambda: str(_sidecar(tmp_path / "same", session="sessA", stamp="sessA"))
    doc.on_import_room()
    assert len(doc._session["rooms"]) == 1
    old = _sidecar(tmp_path / "untokened", session="sessA", stamp="sessB")
    data = json.loads(old.read_text(encoding="utf-8"))
    data.pop("session")
    old.write_text(json.dumps(data), encoding="utf-8")
    doc._ask_import = lambda: str(old)
    doc.on_import_room()
    assert len(doc._session["rooms"]) == 2
