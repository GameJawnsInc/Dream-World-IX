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
  saying so -- the door-target, event-words and zone-draw prompts too, and the canvas's own
  right-click menus (their answer is a bare index into the last feed: the canvas says when one
  opens, and the doc checks the field and the row at that index when it answers).
* P3 (audit :212) -- a room that loaded without its art said nothing: the canvas showed a bare
  walkmesh. The bundle carries the reason (``art_note``) from the read that found it, and the room's
  resting line says it in one clause (the rest is the Art button's tooltip). A field whose art is
  borrowed by name or a native scene is told so, not that it has none.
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
from fakes over ``extract``'s two calls). A menu run past its exec seam FAILS by name (the shared
``seam_watchdog``), never hangs.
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
    # ★ NO FENCE HERE MAY SKIP. The root conftest turns a FileNotFoundError under cache_dir() into a
    # SKIP when the templates are not extracted (a fresh worktree) -- and the cache IS what P1 writes,
    # so a real regression there (the folder never made: every first load of a room fails) went
    # "5 skipped", exit 0. Nothing in this file reads a template, so it says so.
    monkeypatch.setattr(provision, "templates_present", lambda: True)
    monkeypatch.setattr(FloorplanDoc, "deploy_pin_path",
                        lambda self: tmp_path / ".ff9deploy.toml")
    return game


def test_the_suite_never_reaches_the_real_install(_no_real_install, tmp_path):
    from ff9mapkit import config, provision
    assert config.find_game_path(None) == _no_real_install.resolve()
    assert provision.cache_dir() == tmp_path / "_kit_cache"
    assert provision.templates_present(), "a fence here could go SKIPPED instead of FAILED"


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


@pytest.fixture(autouse=True)
def _no_modal_past_the_seam(seam_watchdog):
    """The canvas's right-click menus are answered through its exec seam. A menu a call site runs past that
    seam would wait on a key forever: the shared watchdog (tests/conftest.py) closes it and the test FAILS,
    naming it, instead of hanging the run."""
    yield seam_watchdog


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


def test_an_orphan_a_killed_compose_left_is_swept(donor):
    """A HARD kill (the hazard P1 names) skips the writer's own clean-up, and each temp has a name
    of its own, so nothing ever overwrote one: every kill left a file in the cache for good. The
    next write clears the old ones -- and never one young enough to be another writer's."""
    import time
    folder = donor.cache.parent
    folder.mkdir(parents=True)
    old = folder / "real_351_cam0.k1ll3d.tmp.png"
    young = folder / "real_351_cam0.wr1t1n.tmp.png"
    for p in (old, young):
        p.write_bytes(_png_bytes()[:40])
    then = time.time() - P._STALE_TMP_S - 60
    os.utime(old, (then, then))
    P.build_surface(351, 0)
    assert not old.exists(), "a killed compose's temp file was never swept"
    assert young.exists(), "a temp young enough to be another writer's was removed"
    assert _whole(donor.cache)


def test_a_failed_write_keeps_the_entry_that_was_there(tmp_path):
    """MECHANISM test (``_atomic_png`` alone; its call sites are fenced above and below): a writer
    that dies part-way leaves the previous file untouched (byte for byte) and no temp file; a writer
    with nothing to write leaves it as it was too."""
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


def _composed_room(tmp_path):
    """A composed Floorplan room on disk (its own camera, walkmesh and [[layers]] art): the
    field.toml path."""
    from ff9mapkit import floorplan as FP
    plan = {"name": "D", "mod_folder": "FF9CustomMap", "id_base": 30700, "entry": "A",
            "rooms": [{"name": "A", "poly": [[0, 0], [2400, 0], [2400, 1800], [0, 1800]]}],
            "doors": []}
    FP.compose_and_emit(plan, tmp_path, log=None)
    return next((tmp_path / "A").glob("*.field.toml"))


def test_a_project_backdrop_is_written_through_the_temp_file(tmp_path, monkeypatch):
    """The call-site half for a project room, through the loader's own entry
    (build_surface_from_project): its composite goes through the same whole-or-nothing write (it is
    recomposed on every load, so a cut-off one is never reused -- but a reader can still catch it
    half-written)."""
    real, seen = P._atomic_png, []

    def spy(dest, write):
        seen.append(Path(dest))
        return real(dest, write)
    monkeypatch.setattr(P, "_atomic_png", spy)
    b = P.build_surface_from_project(_composed_room(tmp_path))
    assert b["png"] and seen == [Path(b["png"])], "the project backdrop was saved straight onto its path"
    assert _whole(b["png"]) and b.get("art_note") is None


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
    assert said.startswith("No art shown:") and "donor field #351" in said, said
    assert d.status.property("state") == "warn"
    d.tools.set_current("select")                                  # every tool's resting line says it
    assert d.status.text().startswith("No art shown:")


def test_the_art_note_is_one_clause_and_the_rest_is_the_art_buttons(app, donor):
    """The no-art line leads the note pinned over the canvas, and at the 150% text rung its long
    form ran six lines over the top ~45% of the room. It is one clause now (the reason); that
    clicks still land on the walkmesh is the Art button's tooltip, beside the reason again. The
    pixels are tools/gui_snap's place:noart (offscreen widths are fiction)."""
    donor.mode = "none"
    d, _calls = _doc(app)
    d.show_field("FORK", {"field": {"source_field": 351}}, Path("C:/somewhere/FORK.field.toml"))
    d._on_loaded((("real", 351), 0), P.build_surface(351, 0))
    art = d.status.text().split(" · ")[0]
    assert art == f"No art shown: {P.donor_art_note(351)}", art
    tip = d.view_strip.button("art").toolTip()
    assert P.donor_art_note(351) in tip and "still lands on the real walkmesh" in tip, tip


def test_a_gestures_own_sentence_is_not_buried_under_the_art_note(app, donor):
    """CONTROL (it passes with P3's display change undone): a gesture's own sentence is said alone,
    never under the art note."""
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
    """MECHANISM test (``_compose_project_backdrop`` alone; the call site is
    test_a_composed_room_that_lost_its_art_carries_the_note): the project lane's reasons, each said
    in words -- no [[layers]] yet (a normal state, not a warning), a missing art file, no layer on
    this camera."""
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
    toml = _composed_room(tmp_path)
    from ff9mapkit import build as B
    for spec in B.FieldProject.load(str(toml)).raw.get("layers") or []:
        (toml.parent / spec["image"]).unlink(missing_ok=True)       # the art went missing
    b = P.build_surface_from_project(toml)
    assert b["png"] is None and "missing" in (b.get("art_note") or "") and b["art_state"] == "warn"


@pytest.mark.parametrize("key, value, words", [
    ("borrow_bg", "GRGR_MAP420_GR_CEN_0", "its art is borrowed from GRGR_MAP420_GR_CEN_0"),
    ("bgs", "scene/room.bgs", "its art is a native scene (room.bgs)"),
])
def test_a_room_whose_art_lives_elsewhere_is_not_told_it_has_none(app, tmp_path, key, value, words):
    """A field that runs a real room's background by name (``[field] borrow_bg``, with no
    source_field -- the World Hub's rooms, the journeys, the continent's waystation) or ships a
    native scene (``[field] bgs``) HAS art: the game draws it, Place does not. It was told "this
    field has no art yet (no [[layers]])". Said as it is now, and as no warning."""
    import tomllib
    from ff9mapkit import build as B
    from ff9mapkit.editor import model
    toml = _composed_room(tmp_path)
    raw = tomllib.loads(toml.read_text(encoding="utf-8"))
    raw.pop("layers", None)
    raw["field"][key] = value
    toml.write_text(model.dumps(raw), encoding="utf-8")
    assert B.donor_field_id(raw) is None                           # Place reads its OWN surface
    b = P.build_surface_from_project(toml)
    assert b["png"] is None and (b.get("art_note") or "").startswith(words), b.get("art_note")
    assert "no art yet" not in b["art_note"] and b["art_state"] == ""
    d, _calls = _doc(app)
    d.show_field("HUB", raw, toml)
    d._on_loaded((d._source, 0), b)
    said = d.status.text()
    assert words in said and "no art yet" not in said and d.status.property("state") != "warn"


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


def test_a_row_deleted_under_the_floor_menu_is_not_moved(app):
    """The SAME dict, the same surface -- but the marker's row left it while the floor menu was open
    (the snapshot cannot see that: nothing it holds moved). The row is judged again after the menu,
    or the move landed on a detached row: a phantom undo step and a status line about an NPC the
    field no longer has."""
    data = {"field": {"source_field": 351}, "npc": [{"name": "A", "pos": [0, 1500]}]}
    d, calls = _placed(app, data)

    def drop_then_pick(rows):
        data["npc"].pop(0)                                         # the same dict, the row gone
        return rows[1]
    d._choose_hit = drop_then_pick
    d._on_marker_moved(0, dict(_UP, stacked=[_UP, _LOW]))
    assert calls == [], "a move was recorded for a row the field no longer has"
    assert "A is no longer in this field" in d.status.text()


def test_a_surface_dropped_under_the_zone_prompt_draws_nothing(app, tmp_path):
    """The zone-draw prompt: the same dict, but a regenerate dropped the surface the four corners
    were found on while the author typed the event's words (forget_surface, then the shell's
    re-feed). The corners are the old walkmesh's: not drawn."""
    path = tmp_path / "PIC.field.toml"
    path.write_text("", encoding="utf-8")
    data = {"field": {"id": 30990}}
    d, calls = _placed(app, data, path=str(path), member="PIC")
    d.tools.set_current("regions")
    d.rkind_btns["event"].setChecked(True)

    def regenerate_then_answer(cur):
        d.forget_surface(path)
        d.show_field("PIC", data, path)                            # the shell's re-feed
        return "Watch your step."
    d._ask_message = regenerate_then_answer
    d._on_region_drawn([(0, 600), (100, 600), (100, 700), (0, 700)])
    assert "event" not in data and calls == []
    assert "the zone was not drawn" in d.status.text()


def test_an_untouched_field_still_takes_the_menus_answer(app):
    """CONTROL: the guard must not fire on a quiet menu -- the same field, the same surface."""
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


# ...and the canvas's OWN right-click menus. They run a nested QMenu.exec loop and then emit a bare
# index into the doc's last feed: a reload under the menu made that index name another row -- or
# another field's (a Delete chosen on door0 deleted the next field's door). Driven through the
# canvas's real menu code, with only its exec seam answering (a re-feed while it is "open").
_ZONE_B = [[200, 500], [300, 500], [300, 600], [200, 600]]
_OTHER = "C:/somewhere/OTHER.field.toml"


def _two_doors():
    return {"field": {"source_field": 351},
            "gateway": [{"name": "door0", "to": 0, "zone": _ZONE},
                        {"name": "door1", "to": 5, "zone": _ZONE_B}]}


def _answer_menu(d, pick, during=None):
    """The canvas's menu, answered: ``during`` runs while it is open, then the entry whose text
    starts with ``pick`` is chosen."""
    seen = []

    def exec_(menu, pos):
        seen.append([a.text() for a in menu.actions()])
        if during is not None:
            during()
        return next(a for a in menu.actions() if a.text().startswith(pick))
    d.canvas._exec_menu = exec_
    return seen


def _region_menu_doc(app, data):
    from PySide6.QtCore import QPoint
    d, calls = _placed(app, data)
    d.tools.set_current("regions")
    assert len(d._region_rows_cache) == len(data.get("gateway") or []), "the zones were not fed"
    return d, calls, (lambda i: d.canvas._region_menu(i, QPoint(0, 0)))


def test_a_region_menu_answered_after_another_field_opened_deletes_nothing(app):
    """The reviewer's case: the menu showed 'Delete door0' on FORK, another field opened under
    it, and OTHER's only door was deleted (the doc's row cache still held FORK's rows)."""
    d, calls, menu = _region_menu_doc(app, _two_doors())
    other = {"field": {"source_field": 352}, "gateway": [{"name": "exitB", "to": 5, "zone": _ZONE}]}
    _answer_menu(d, "Delete", lambda: d.show_field("OTHER", other, Path(_OTHER)))
    menu(0)
    assert [g["name"] for g in other["gateway"]] == ["exitB"] and calls == []
    said = d.status.text()
    assert "The field changed while the menu was open" in said and "door0 was not deleted" in said
    assert d.status.property("state") == "warn"


def test_a_region_menu_answered_after_a_reload_deletes_nothing(app):
    """The same field reloaded under the menu (a Trace regenerate re-feeds a NEW dict, its rows
    in another order): index 0 now names door1. Neither door may go."""
    data = _two_doors()
    d, calls, menu = _region_menu_doc(app, data)
    fresh = copy.deepcopy(data)
    fresh["gateway"].reverse()
    _answer_menu(d, "Delete", lambda: d.show_field("FORK", fresh, Path("C:/somewhere/FORK.field.toml")))
    menu(0)
    assert [g["name"] for g in fresh["gateway"]] == ["door1", "door0"] and calls == []
    assert "door0 was not deleted" in d.status.text()


def test_a_region_menu_answered_after_its_rows_moved_in_place_deletes_nothing(app):
    """The same dict, the same surface -- but its rows were reordered under the menu and the feed
    re-derived: the snapshot holds nothing that moved, so the ROW at the index is checked too."""
    data = _two_doors()
    d, calls, menu = _region_menu_doc(app, data)

    def reorder():
        data["gateway"].reverse()
        d._refresh_regions()
    _answer_menu(d, "Delete", reorder)
    menu(0)
    assert [g["name"] for g in data["gateway"]] == ["door1", "door0"] and calls == []
    assert "door0 was not deleted" in d.status.text()


def test_a_door_target_chosen_from_a_stale_menu_asks_nothing(app):
    """'Set gateway target…' chosen after another field opened under the menu: refused before the
    id prompt even opens -- the prompt's own snapshot was taken after the menu, too late."""
    d, calls, menu = _region_menu_doc(app, _two_doors())
    other = {"field": {"source_field": 352}, "gateway": [{"name": "exitB", "to": 5, "zone": _ZONE}]}
    asked = []
    d._ask_field_id = lambda cur: asked.append(cur) or 777
    _answer_menu(d, "Set gateway target", lambda: d.show_field("OTHER", other, Path(_OTHER)))
    menu(0)
    assert other["gateway"][0]["to"] == 5 and asked == [] and calls == []
    assert "door0 was not changed" in d.status.text()


def test_a_marker_menu_answered_after_a_reload_deletes_nothing(app):
    """The marker's menu, the same hole: the reload re-fed the markers in another order, so index 0
    named B in the new dict, and its Delete passed every row check there."""
    data = {"field": {"source_field": 351},
            "npc": [{"name": "A", "pos": [0, 1500]}, {"name": "B", "pos": [200, 1500]}]}
    d, calls = _placed(app, data)
    fresh = copy.deepcopy(data)
    fresh["npc"].reverse()
    from PySide6.QtCore import QPoint
    _answer_menu(d, "Delete", lambda: d.show_field("FORK", fresh, Path("C:/somewhere/FORK.field.toml")))
    d.canvas._marker_menu(0, QPoint(0, 0))
    assert [n["name"] for n in fresh["npc"]] == ["B", "A"] and calls == []
    assert "NPC A was not deleted" in d.status.text()


def test_a_quiet_region_menu_still_deletes(app):
    """CONTROL: nothing moved under the menu -- its answer lands, on the zone it was opened on."""
    data = _two_doors()
    d, calls, menu = _region_menu_doc(app, data)
    seen = _answer_menu(d, "Delete")
    menu(0)
    assert any(t.startswith("Delete door0") for t in seen[0]), seen
    assert [g["name"] for g in data["gateway"]] == ["door1"] and len(calls) == 1


def test_another_fields_feed_leaves_no_rows_for_a_stale_index(app):
    """The cache half, with no menu open: a field with no surface yet replaces this one, and the
    canvas is cleared -- so must the doc's row caches be, or an index still in flight (the Delete
    key's, a late emit) paired the old row with the NEW dict."""
    d, calls, _menu = _region_menu_doc(app, _two_doors())
    other = {"field": {"source_field": 352}, "gateway": [{"name": "exitB", "to": 5, "zone": _ZONE}]}
    d.show_field("OTHER", other, Path(_OTHER))
    assert d._region_rows_cache == [] and d._marker_rows_cache == []
    d.canvas.region_deleted.emit(0)
    assert [g["name"] for g in other["gateway"]] == ["exitB"] and calls == []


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
    """CONTROL (it passes under every P4 revert): on the Import tab, the picker still opens."""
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


def test_a_sweep_that_cannot_even_load_restores_the_button(app):
    """The sweep's own module failed to import. It was resolved in the click AFTER the button went
    busy, so the error escaped the slot: the button stayed disabled and 'Sweeping fields…' for the
    session, and every later click returned at the busy check. Now it is an answer like any other."""
    doc = _import_doc(app, None)

    def broken():
        raise ImportError("forkreport could not be loaded")
    doc._find_rooms_fn = broken
    tabs = _tabs(doc)
    tabs.setCurrentWidget(doc)
    QApplication.processEvents()
    doc.on_suggest_rooms()
    assert not doc._rooms_busy and doc.rooms_btn.isEnabled()
    assert doc.rooms_btn.text() == "Suggest a test room…"
    assert doc.warned and "forkreport could not be loaded" in doc.warned[0][1]


def test_a_sweep_that_found_nothing_says_so_not_zero_rooms_to_pick(app):
    """A background sweep that found no room the picker can offer used to say "0 suggested test
    rooms. Click Suggest a test room… to pick one." -- a click that opens only a 'No test rooms'
    box. It says what the box says, and the way on (Find…). The count is the picker's rows."""
    unknown = SimpleNamespace(rooms=[SimpleNamespace(field_id=999_999)])   # in no catalog
    doc = _import_doc(app, lambda game=None: unknown)
    tabs = _tabs(doc)                              # (held: the tab widget owns the doc)
    doc.on_suggest_rooms()
    said = doc.rooms_note.text()
    assert "found no clean swap or demo rooms" in said and "Find…" in said, said
    assert "Click Suggest" not in said and tabs.currentWidget() is not doc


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


def test_a_record_with_no_field_beside_it_still_imports(app, tmp_path):
    """A record from a second Generate (it carries ``after``) copied out alone, or left in a folder
    whose field is gone: the verdict says "older" (no walkmesh names its session), but there is no
    field it is older THAN. It was refused, claiming "older than the field beside it" -- while the
    Trace tab opens the very same record. One rule now (tracedoc.record_superseded): it imports."""
    from ff9mapkit.workspace import tracedoc
    folder = tmp_path / "copied"
    side = _sidecar(folder, session="sessB", stamp="sessB")
    data = json.loads(side.read_text(encoding="utf-8"))
    data["after"] = "sessA"
    side.write_text(json.dumps(data), encoding="utf-8")
    (folder / "walkmesh.obj").unlink()                             # nothing beside it but the record
    assert tracedoc.record_verdict(data, folder) == "older"
    assert not tracedoc.record_superseded(data, folder)
    doc = _plan(app)
    doc._ask_import = lambda: str(side)
    doc.on_import_room()
    assert len(doc._session["rooms"]) == 1, doc.status.fullText()
    assert "older than the field" not in doc.status.fullText()


def test_the_trace_tab_says_no_field_was_built_when_none_is_beside_the_record(app, tmp_path):
    """K7. The same record the Floorplan now imports (an "older" verdict, no field.toml beside it) opens in the
    Trace tab unstamped -- which is right -- under the words "the field on disk was built from a later
    session", about a field that is not there. With no field.toml it says so."""
    from PIL import Image
    from ff9mapkit.workspace import tracedoc
    from ff9mapkit.workspace.tracedoc import TraceDoc
    folder = tmp_path / "copied"
    side = _sidecar(folder, session="sessB", stamp="sessB")
    photo = tmp_path / "photo.png"
    Image.new("RGB", (800, 600), (90, 80, 70)).save(photo)
    data = json.loads(side.read_text(encoding="utf-8"))
    data.update(after="sessA", image=str(photo), upright=True, name="HALL", id="30791")
    side.write_text(json.dumps(data), encoding="utf-8")
    (folder / "walkmesh.obj").unlink()
    assert tracedoc.record_verdict(data, folder) == "older" and not list(folder.glob("*.field.toml"))
    doc = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    doc.open_path(str(side))
    said = doc.status.text()
    assert doc._stamped is False, "calibration: the record is not in step with anything on disk"
    assert "later session" not in said and "field on disk" not in said, said
    assert "No field.toml is beside" in said, said


def test_a_trace_record_in_step_with_its_field_still_imports(app, tmp_path):
    """CONTROL: the guard reads the verdict, not the presence of a stamp -- a record the field WAS
    built from (and one from before the token, which cannot be judged) import as they always did."""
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
