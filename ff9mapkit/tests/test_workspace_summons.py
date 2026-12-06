"""Fences for the Summons tab (:mod:`ff9mapkit.workspace.summonsdoc`) and its Qt-free half
(:mod:`ff9mapkit.workspace.summonscan`).

The laws fenced FIRST are the ones this surface exists to keep: construction and tab-show do NO work
(no install lookup, no container read), nothing here can reach this machine (the install read arrives
through the ``read_fn`` constructor seam and ``sync=True`` runs the worker inline), and nothing decoded
is ever written to disk.

THE FIXTURE IS OWNED HERE (``sample_container`` / ``sample_read`` / ``make_doc`` / ``rewire``) and
``tools/gui_snap.py`` loads it by path for the ``summons:*`` surfaces -- one owner, so the snap and the
tests can never disagree about what a loaded Summons tab looks like. The container is the compose
suite's synthetic one (scenery + creature palettes, creature pages, one camera shot): kit-authored
bytes, zero game bytes. It is served under a real summon's id because the browser lists named effects.

Width constants are never asserted (offscreen lies about width): counts, text, states, relationships.
"""
from __future__ import annotations

import os
import sys
import tomllib
from pathlib import Path

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from PySide6.QtGui import QAccessible                                           # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QAbstractSlider, QAbstractSpinBox, QApplication,  # noqa: E402
                               QComboBox, QLineEdit, QListWidget, QScrollBar, QWidget)

from ff9mapkit import cli, config, provision                                    # noqa: E402
from ff9mapkit.editor.theme import pick_palette                                 # noqa: E402
from ff9mapkit.summons import rescore as R                                      # noqa: E402
from ff9mapkit.summons import reskin as RS                                      # noqa: E402
from ff9mapkit.workspace import summonscan                                      # noqa: E402
from ff9mapkit.workspace import summonsdoc                                      # noqa: E402
from ff9mapkit.workspace.summonsdoc import SummonsDoc                           # noqa: E402
from tests import test_summon_compose as TC                                     # noqa: E402

RAMUH = 186                                      # a listed summon id the synthetic bytes are served as
SHIVA = 38


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolate_data_dir(tmp_path, monkeypatch):
    """Nothing below should reach the kit cache -- and if something ever does, it lands in a tmp tree."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "kitdata"))


# =============================================================================== THE FIXTURE ===
def sample_container() -> bytes:
    """The synthetic container every lane can edit: 2 creature pages + their palettes, a 16-entry and
    a SHARED 256-entry scenery palette, one camera shot. Zero game bytes."""
    return TC.build_both_container()


class _Reads:
    """The ``read_fn`` double: serves the synthetic bytes for any id, and counts what was asked."""

    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail                           # an exception INSTANCE to raise instead

    def __call__(self, effect):
        self.calls.append(int(effect))
        if self.fail is not None:
            raise self.fail
        return sample_container(), "synthetic container (kit-authored)"


def sample_read():
    return _Reads()


class _Runner:
    """The shell's ``run_job`` stand-in: records the job and lets the test finish it."""

    def __init__(self):
        self.jobs = []

    def __call__(self, argv, **kw):
        self.jobs.append((list(argv), kw))
        return True

    def finish(self, code=0):
        self.jobs[-1][1]["on_finished"](code)


def _answer_dialogs(sd, scratch):
    """Every file dialog the tab can open answers from ``scratch`` -- no native dialog ever opens -- and
    Open folder records what it would have shown instead of launching Explorer."""
    scratch = Path(scratch)
    sd.t_spec = scratch / "specs" / summonscan.default_spec_name(RAMUH)
    sd.t_asked = []
    sd._ask_save_path = lambda suggested: sd.t_asked.append(("save", suggested)) or str(sd.t_spec)
    sd._ask_open_path = lambda start: sd.t_asked.append(("open", start)) or str(sd.t_spec)
    sd._ask_mod_folder = lambda: str(scratch / "MOD")
    sd._ask_view_folder = lambda: str(scratch / "VIEW")
    sd.t_revealed = []
    sd._reveal_folder = lambda path: sd.t_revealed.append(str(path)) or True


def _container_file(scratch) -> Path:
    """The synthetic container as a FILE -- what the CLI reads through its own ``--from``."""
    p = Path(scratch) / ("ef%03d.bytes" % RAMUH)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(sample_container())
    return p


def make_doc(tmp_path, *, pal=None, **over):
    """A SummonsDoc wired entirely to doubles: ``doc.t_read`` (the install read), ``doc.t_run`` (the
    job runner), ``doc.t_spec`` (where a Save dialog lands), ``doc.t_stage`` (the staging root), and the
    cast's folder pinned to ``tmp_path/cast`` (``view_out``)."""
    read = over.pop("read_fn", None) or sample_read()
    run = over.pop("run", None) or _Runner()
    kw = dict(run=run, read_fn=read, sync=True, staging=str(tmp_path / "stage"),
              from_path=str(_container_file(tmp_path)), view_out=str(tmp_path / "cast"))
    kw.update(over)
    doc = SummonsDoc(pal or pick_palette("dark"), tmp_path / "kit", **kw)
    doc.t_read, doc.t_run = read, run
    doc.t_stage = Path(kw["staging"]) if kw["staging"] else None
    _answer_dialogs(doc, tmp_path)
    return doc


def rewire(sd, scratch, *, read=None):
    """Swap a LIVE SummonsDoc's seams for the doubles -- for the tab the real Workspace built (the
    shell fences below, and gui_snap's ``summons:*`` surfaces). After this the doc cannot reach an
    install, cannot open a native file dialog or Explorer, cannot start a real job (its runner is the
    recording ``_Runner``: the SHELL's would launch the real CLI), and names no folder outside
    ``scratch``. Returns the read double."""
    sd._read_fn = read or sample_read()
    sd._sync = True
    sd._staging = str(Path(scratch) / "stage")
    sd._from_path = str(_container_file(scratch))
    sd._view_out = sd._view_out_base = str(Path(scratch) / "cast")
    sd._run = _Runner()
    sd._was_stopped = lambda: False
    _answer_dialogs(sd, scratch)
    return sd._read_fn


@pytest.fixture
def doc(app, tmp_path):
    d = make_doc(tmp_path)
    d.resize(1000, 760)
    d.show()
    app.processEvents()
    yield d
    d.close()


def _labels(doc):
    return [doc.listw.item(i).text() for i in range(doc.listw.count())]


# ================================================================== no work until it is asked for ===
def test_construction_and_tab_show_touch_nothing(app, tmp_path):
    """The startup-spend law: the Workspace BUILDS this tab at launch, so building it (and showing it)
    may not look for the install or read a container."""
    read = _Reads(fail=AssertionError("the install was read uninvited"))
    d = make_doc(tmp_path, read_fn=read)
    assert d.listw.count() == 0                    # not even the names table before the first show
    d.show()
    app.processEvents()
    d.hide()
    d.show()
    app.processEvents()
    assert read.calls == []
    assert d.loaded() is None and d._stack.currentWidget() is d._state_page
    assert d.crumb_label() == "browse summons"
    d.close()


def test_the_real_default_seam_is_not_resolved_at_construction(app, tmp_path, monkeypatch):
    """The same law for the DEFAULT: with no seam injected, building and showing the tab still must
    not call into the install lookup or the container reader."""
    hit = []
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: hit.append("game") or "")
    monkeypatch.setattr(R, "read_stock_effect", lambda *a, **k: hit.append("read") or (b"", ""))
    d = SummonsDoc(pick_palette("dark"), tmp_path / "kit")
    d.show()
    app.processEvents()
    assert hit == []
    d.close()


# ============================================================================== the effect list ===
def test_the_list_shows_the_summons_by_name_and_id(doc):
    rows = _labels(doc)
    assert any(r.startswith("Ramuh (full)") and "ef186" in r for r in rows)
    assert any(r.startswith("Bahamut (full)") and "ef227" in r for r in rows)
    assert not any(r.startswith("Fire") for r in rows)          # Summons only is on
    assert "summon effect" in doc.count_lbl.fullText()


def test_the_summon_set_is_derived_from_the_names_not_from_an_id_table():
    rows = summonscan.effect_rows()
    summons = {r.raw for r in rows if r.summon}
    for raw in ("Shiva__Full", "Odin__Short", "Carbuncle_Ruby__Full", "Fenrir_Wind__Short",
                "Phoenix_Rebirth_Flame"):
        assert raw in summons
    for raw in ("Fire__Single", "Goblin_Punch", "Tent", "Odin_Sword__Single"):
        assert raw not in summons
    assert not any(r.raw.startswith("Unused_") for r in rows)


def test_unticking_summons_only_lists_every_named_effect(doc):
    n = doc.listw.count()
    doc.summons_only.setChecked(False)
    assert doc.listw.count() > n
    assert any(r.startswith("Fire (single)") for r in _labels(doc))


def test_search_matches_a_name_and_an_id(doc):
    doc.search.setText("ramuh")
    assert _labels(doc) and all("Ramuh" in r for r in _labels(doc))
    doc.search.setText("ef227")
    assert [r for r in _labels(doc)] == ["Bahamut (full)  ·  ef227"]
    doc.search.setText("zzzz")
    assert doc.listw.count() == 0


def test_select_widens_the_filter_to_reach_a_hidden_effect(doc):
    assert doc.select(0)                           # Fire (single): not a summon
    assert not doc.summons_only.isChecked()
    assert doc.loaded().effect == 0


# ====================================================================== reading and showing one ===
def test_picking_a_summon_reads_it_once_and_shows_pages_palettes_and_shots(doc):
    assert doc.select(RAMUH)
    ld = doc.loaded()
    assert doc.t_read.calls == [RAMUH]
    assert doc._stack.currentWidget() is doc._detail_page
    assert doc.d_title.text() == "Ramuh (full)" and "ef186" in doc.d_sub.text()
    assert ld.sha256[:12] in doc.d_sub.text()
    # the pages export-art can decode: both creature pages, drawn
    assert [p.name for p in ld.pages] == ["tex.part0", "tex.part1"]
    assert set(doc._tiles) == {"tex.part0", "tex.part1"}
    for pic, _pv, _scale in doc._tiles.values():
        assert not pic.pixmap().isNull()
    assert "2 decodable pages" in doc.pages_sum.text()
    # the palette rows scaffold declares, as swatches
    assert doc.pal_list.count() == len(ld.palettes) == 4
    assert not doc.pal_list.item(0).icon().isNull()
    # the shots summon-rescore read lists
    assert len(ld.shots) == 1 and doc._shot_lay.count() == 1
    assert ld.shots[0].letter == "A" and "1 resolved shot," in doc.cam_sum.text()
    assert doc.crumb_label() == "Ramuh (full)"


def test_a_shot_row_states_its_focal_distance_and_durations():
    ld = summonscan.describe(RAMUH, sample_container(), "synthetic")
    s = ld.shots[0]
    assert s.seq_tick == 10 and s.span > 0 and s.n_keyframes >= 2
    assert s.head.startswith("Shot A") and "fires at tick 10" in s.head and "runs %d frames" % s.span in s.head
    assert s.focal and all(h > 0 for _f, h, _d in s.focal)
    assert "H %d" % s.focal[0][1] in s.focal_line
    assert s.moves and "fr" in s.move_line


def test_a_page_is_drawn_through_its_own_palette_row():
    """The picture is the container's bytes: texel (x, y) carries the colour its index names in the
    page's own CLUT row."""
    ld = summonscan.describe(RAMUH, sample_container(), "synthetic")
    pv = ld.pages[0]
    table = summonscan.color_table(summonscan.words_at(ld.blob, pv.clut_offset, pv.clut_entries))
    img = summonsdoc.page_image(pv, table)
    assert (img.width(), img.height()) == (pv.w, pv.h) == (128, 128)
    for x, y in ((0, 0), (17, 5), (127, 127), (64, 90)):
        assert img.pixel(x, y) == table[pv.indices[y * pv.w + x]]


def test_selecting_a_palette_row_shows_its_measurements(doc):
    doc.select(RAMUH)
    ld = doc.loaded()
    i16 = next(i for i, p in enumerate(ld.palettes) if p.entries == 16)
    doc.pal_list.setCurrentRow(i16)                # the 16-entry scenery palette
    p = ld.palettes[i16]
    assert doc.pal_name.text() == p.name
    assert "16 entries, 4bpp" in doc.pal_facts.text() and "headroom %d" % p.headroom in doc.pal_facts.text()
    assert not doc.sw_stock.pixmap().isNull() and not doc.sw_new.pixmap().isNull()
    private = next(i for i, p in enumerate(ld.palettes) if not p.shared)
    shared = next(i for i, p in enumerate(ld.palettes) if p.shared)
    doc.pal_list.setCurrentRow(private)
    assert not doc.pal_why.isVisibleTo(doc)        # a private palette has nothing to explain
    assert "shared" not in doc.pal_list.item(private).text()
    doc.pal_list.setCurrentRow(shared)             # a SHARED one says why, in the kit's own words
    assert doc.pal_why.isVisibleTo(doc) and doc.pal_why.text() == ld.palettes[shared].shared_reason
    assert "shared" in doc.pal_list.item(shared).text()


def test_a_second_pick_of_the_same_effect_is_served_from_memory(doc):
    doc.select(RAMUH)
    doc.select(SHIVA)
    doc.select(RAMUH)
    assert doc.t_read.calls == [RAMUH, SHIVA]
    assert doc.loaded().effect == RAMUH


@pytest.mark.parametrize("exc,title", [
    (config.ConfigError("FF9 install not found"), "FF9 install not found"),
    (R.RescoreError("no TextAsset 'ef186' in this install"), "This effect could not be read"),
])
def test_a_failed_read_teaches_and_a_retry_recovers(app, tmp_path, exc, title):
    read = _Reads(fail=exc)
    d = make_doc(tmp_path, read_fn=read)
    d.show()
    app.processEvents()
    d.select(RAMUH)
    assert d._stack.currentWidget() is d._state_page and d._state[0] in ("nogame", "error")
    assert any(title in lb.text() for lb in d._state_page.findChildren(type(d.d_title)))
    read.fail = None
    d.reload()
    assert d.loaded() is not None and d._stack.currentWidget() is d._detail_page
    d.close()


def test_one_read_at_a_time_and_the_late_one_paints_nothing(app, tmp_path):
    """A pick made while a read is in flight is read when that one lands, and the superseded answer
    never reaches the detail pane (the identity fence lives at the slot)."""
    d = make_doc(tmp_path, sync=False)
    d.show()
    app.processEvents()
    d._want, d._loading = SHIVA, RAMUH             # Ramuh's read is in flight; the user moved to Shiva
    late = summonscan.describe(RAMUH, sample_container(), "synthetic")
    d._sync = True                                 # ...so the follow-up read runs inline here
    d._finish_load(RAMUH, late, "", "")
    assert d.loaded().effect == SHIVA and d.t_read.calls == [SHIVA]
    assert d.d_title.text() == "Shiva (full)"
    assert RAMUH in d._cache                       # the late answer is kept, not shown
    d.close()


def test_nothing_decoded_is_written_anywhere(doc, tmp_path, monkeypatch):
    """No page, swatch or thumbnail becomes a file: the tab's whole footprint on disk is nothing."""
    monkeypatch.chdir(tmp_path)
    before = sorted(p for p in tmp_path.rglob("*") if p.is_file())
    doc.select(RAMUH)
    doc.pal_list.setCurrentRow(1)
    doc.hue_spin.setValue(140.0)                   # a recolour redraws from memory, too
    doc.compare_btn.setChecked(True)
    doc.retheme(pick_palette("light"))
    assert sorted(p for p in tmp_path.rglob("*") if p.is_file()) == before


def test_retheme_redraws_the_loaded_effect_and_keeps_the_selection(doc):
    doc.select(RAMUH)
    doc.pal_list.setCurrentRow(2)
    doc.retheme(pick_palette("light"))
    assert doc.loaded().effect == RAMUH and doc.pal_list.currentRow() == 2
    assert set(doc._tiles) == {"tex.part0", "tex.part1"}


# ============================================================================ the Qt-free half ===
def test_the_identity_rows_are_the_scaffolds_own():
    """The rows the tab starts from parse to the tables `summon-reskin scaffold` emits (label aside)."""
    blob = sample_container()
    ld = summonscan.describe(RAMUH, blob, "synthetic")
    text, _pmap = RS.scaffold(RAMUH, blob=blob, source="synthetic")
    mine, theirs = tomllib.loads(summonscan.spec_text(ld, ld.rows)), tomllib.loads(text)
    mine["reskin"].pop("label")
    theirs["reskin"].pop("label")
    assert mine == theirs
    # a row a gate would refuse starts OFF, exactly as the scaffold writes it
    assert [r.enabled for r in ld.rows] == [not p.shared for p in ld.palettes]
    assert any(p.shared for p in ld.palettes) and any(not p.shared for p in ld.palettes)


# ============================================================================ rung 1: recolour ===
def _pick(doc, name):
    doc.pal_list.setCurrentItem(doc._pal_items[name])


def _img(doc, page):
    return doc._tiles[page][0].pixmap().toImage()


def _sha_file(path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _override(mod_root) -> Path:
    return Path(mod_root) / "FF9_Data" / "SpecialEffects" / ("ef%03d" % RAMUH)


def _target_row(text, name) -> dict:
    return next(t for t in tomllib.loads(text)["reskin"]["target"] if t["name"] == name)


def test_a_fresh_effect_builds_the_stock_container(doc):
    """The rows the tab starts from are the scaffold's: 0 changed bytes, every gate run."""
    doc.select(RAMUH)
    res = doc.result()
    assert res.built and res.ok and res.changed == 0
    assert doc.sha_edit.text() == res.sha_out == doc.loaded().sha256
    assert "SELF-CHECK" in doc.build_note.text() and "at identity" in doc.build_note.text()
    assert doc.save_btn.text() == "Save spec" and not doc.model().dirty


def test_moving_a_knob_redraws_the_page_that_palette_colours(doc):
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    before0, before1 = _img(doc, "tex.part0"), _img(doc, "tex.part1")
    doc.hue_spin.setValue(120.0)
    res = doc.result()
    assert res.built and res.changed > 0 and res.sha_out != doc.loaded().sha256
    assert doc.sha_edit.text() == res.sha_out
    assert _img(doc, "tex.part0") != before0, "the page drawn through the moved palette must redraw"
    assert _img(doc, "tex.part1") == before1, "...and a page another palette colours must not"
    assert "recoloured" in doc._pal_items["creature.part0"].text()
    assert "recoloured" not in doc._pal_items["creature.part1"].text()
    assert "%d bytes changed" % res.changed in doc.build_note.text()
    assert "mean H" in doc.row_measure.text() and "bytes differ" in doc.row_measure.text()
    assert doc.save_btn.text() == "Save spec *"


def test_the_picture_is_the_container_the_spec_builds(doc):
    """Not a preview of the edit: every indexed page is drawn through the CLUT row of the PATCHED
    container the kit's own builder returned."""
    doc.select(RAMUH)
    _pick(doc, "creature.part1")
    doc.hue_spin.setValue(-75.0)
    doc.sat_spin.setValue(0.6)
    res, ld = doc.result(), doc.loaded()
    for name, (pic, pv, scale) in doc._tiles.items():
        table = summonscan.color_table(summonscan.words_at(res.patched, pv.clut_offset, pv.clut_entries))
        img = summonsdoc.page_image(pv, table)
        shown = pic.pixmap().toImage()
        for x, y in ((3, 3), (64, 64), (120, 9)):
            want = img.pixelColor(x, y)
            if want.alpha():                       # a cutout texel shows the ground, not a colour
                assert shown.pixelColor(x * scale, y * scale).rgb() == want.rgb(), (name, x, y)
    assert ld.blob != res.patched


def test_the_preview_flips_between_stock_and_the_build(doc):
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    doc.hue_spin.setValue(150.0)
    assert [pv.name for _pic, pv, _s in doc._preview] == ["tex.part0"]
    pic = doc._preview[0][0]
    built = pic.pixmap().toImage()
    doc.compare_btn.setChecked(True)
    stock = pic.pixmap().toImage()
    assert stock != built and "STOCK" in doc.preview_note.text()
    doc.compare_btn.setChecked(False)
    assert pic.pixmap().toImage() == built
    assert doc.sw_stock.pixmap().toImage() != doc.sw_new.pixmap().toImage()


def test_the_slider_and_the_box_are_one_number(doc):
    doc.select(RAMUH)
    _pick(doc, "creature.part1")
    row = doc._current_row()
    doc.hue_slider.setValue(45)
    assert doc.hue_spin.value() == 45.0 and row.hue_rotate == 45.0
    doc.hue_spin.setValue(-12.5)
    assert doc.hue_slider.value() in (-12, -13) and row.hue_rotate == -12.5
    doc.sat_slider.setValue(50)
    assert doc.sat_spin.value() == 0.5 and row.saturation == 0.5
    doc.sat_spin.setValue(3.0)                     # the box runs past the slider: the kit's range
    assert doc.sat_slider.value() == doc.sat_slider.maximum() and row.saturation == 3.0
    doc.val_slider.setValue(80)
    assert row.value == 0.8


def test_set_to_is_the_same_colour_restated_and_writes_hue_to(doc):
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    stock = doc.loaded().sha256
    doc.hue_to_radio.setChecked(True)              # at a zero rotation the switch moves no byte
    assert doc.result().sha_out == stock and doc.result().changed == 0
    row = _target_row(doc.result().text, "creature.part0")
    assert "hue_to" in row and "hue_rotate" not in row
    assert doc.hue_slider.minimum() == 0 and doc.hue_slider.maximum() == 360
    doc.hue_spin.setValue(200.0)
    assert doc.result().changed > 0 and doc._current_row().hue_to == 200.0
    doc.hue_rotate_radio.setChecked(True)          # ...and back: a delta that lands within a tenth
    row = _target_row(doc.result().text, "creature.part0")
    assert "hue_rotate" in row and "hue_to" not in row
    mean = doc.loaded().palette("creature.part0").mean_h
    assert abs(((mean + row["hue_rotate"]) - 200.0 + 180.0) % 360.0 - 180.0) <= 0.05
    assert doc.result().built and doc.result().changed > 0


def test_reset_row_puts_the_scaffolds_row_back(doc):
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    doc.hue_spin.setValue(99.0)
    doc.note_edit.setText("teal")
    doc.note_edit.editingFinished.emit()
    assert doc.model().dirty
    doc.reset_btn.click()
    assert not doc.model().dirty and doc.result().sha_out == doc.loaded().sha256
    assert doc.hue_spin.value() == 0.0


def test_a_refusal_is_the_kits_own_words_and_the_cli_says_the_same(doc, capsys):
    """The tab adds no gate and bypasses none: enabling a shared palette refuses exactly as the
    command line refuses the saved file, and the picture stays on the last spec that built."""
    doc.select(RAMUH)
    shared = next(p.name for p in doc.loaded().palettes if p.shared)
    _pick(doc, shared)
    doc.hue_spin.setValue(60.0)                    # the row is OFF: it states an intent, splices nothing
    assert doc.result().built and doc.result().changed == 0
    before = _img(doc, "tex.part0")
    doc.row_enabled.setChecked(True)
    res = doc.result()
    assert not res.built and "SHARED palette" in res.refusal
    assert doc.sha_edit.text() == ""
    assert "REFUSED" in doc.build_note.text() and res.refusal in doc.build_note.text()
    assert doc.build_note.property("state") == "error"
    assert _img(doc, "tex.part0") == before
    path = doc.save_spec()                         # a refused spec still saves: the CLI gets the last word
    assert path and "refuses" in doc.spec_status.text()
    capsys.readouterr()
    rc = cli.main(["summon-reskin", "plan", path, "--from", doc._from_path])
    cap = capsys.readouterr()
    assert rc == 2 and "REFUSED" in cap.err and res.refusal in cap.err
    doc.ack_shared.setChecked(True)                # the acknowledgement the refusal asked for
    assert doc.result().built and doc.result().changed > 0
    assert "REFUSED" not in doc.build_note.text() and doc.sha_edit.text() == doc.result().sha_out


def test_a_value_lift_on_a_zero_headroom_row_refuses_until_acknowledged(doc, capsys):
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    assert doc.loaded().palette("creature.part0").headroom == 0
    doc.val_spin.setValue(1.2)
    assert not doc.result().built and "ZERO HEADROOM" in doc.result().refusal
    doc.ack_headroom.setChecked(True)
    assert doc.result().built
    doc.val_spin.setValue(3.0)                     # builds, and the self-check's blow-out gate FAILS
    res = doc.result()
    assert res.built and not res.ok and res.failing
    assert "self-check FAILS" in doc.build_note.text() and res.failing[0] in doc.build_note.text()
    assert doc.build_note.property("state") == "error"
    path = doc.save_spec()
    capsys.readouterr()
    rc = cli.main(["summon-reskin", "build", path, "--from", doc._from_path, "--out",
                   str(doc.t_stage), "--no-previews"])
    cap = capsys.readouterr()
    assert rc == 1 and "REFUSING TO STAGE" in cap.err, "the CLI refuses to stage what the tab flagged"


# ================================================================================ the spec file ===
NOTE = 'the "cold" pass \\ second part, with an e-acute: é'


def test_the_saved_spec_plans_to_the_sha256_the_tab_shows(doc, capsys):
    """THE PARITY FENCE: the file Save writes, run through `summon-reskin plan`, reports the output
    sha256 the tab reported -- because the tab built from that very text."""
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    doc.hue_spin.setValue(120.0)
    doc.sat_spin.setValue(0.8)
    _pick(doc, "creature.part1")
    doc.hue_to_radio.setChecked(True)
    doc.hue_spin.setValue(200.0)
    doc.note_edit.setText(NOTE)
    doc.note_edit.editingFinished.emit()
    shown, gates = doc.sha_edit.text(), doc.result().gate_line
    assert len(shown) == 64 and shown != doc.loaded().sha256
    path = doc.save_spec()
    assert path == str(doc.t_spec) and doc.t_asked and doc.t_asked[0][0] == "save"
    assert Path(path).read_text(encoding="utf-8") == doc.result().text
    assert b"\r" not in Path(path).read_bytes()
    assert doc.save_btn.text() == "Save spec" and "Saved" in doc.spec_status.text()
    assert _target_row(Path(path).read_text(encoding="utf-8"), "creature.part1")["note"] == NOTE
    RS.load_spec(path)                             # an ordinary spec: the kit's own loader takes it
    capsys.readouterr()
    rc = cli.main(["summon-reskin", "plan", path, "--from", doc._from_path])
    out = capsys.readouterr().out
    assert "reskin sha256  : %s" % shown in out
    assert gates in out
    # ...and the VERDICT is the same one: plan exits 1 exactly when the tab says the self-check fails
    assert rc == (0 if doc.result().ok else 1), out
    assert ("self-check FAILS" in doc.build_note.text()) == (rc == 1)

    # a gentle edit (a uniform value scale keeps every ramp's light-to-dark order): passes both ways
    for name in ("creature.part0", "creature.part1"):
        _pick(doc, name)
        doc.reset_btn.click()
    _pick(doc, "creature.part0")
    doc.val_spin.setValue(0.9)
    assert doc.result().ok and doc.result().changed > 0
    shown = doc.sha_edit.text()
    assert doc.save_spec() == path
    capsys.readouterr()
    rc = cli.main(["summon-reskin", "plan", path, "--from", doc._from_path])
    out = capsys.readouterr().out
    assert rc == 0 and "reskin sha256  : %s" % shown in out, out


def test_save_will_not_replace_a_file_this_session_does_not_own(doc, tmp_path):
    doc.select(RAMUH)
    foreign = tmp_path / "mine" / summonscan.default_spec_name(RAMUH)
    foreign.parent.mkdir()
    foreign.write_text("# somebody's finished spec\n", encoding="utf-8")
    doc.spec_edit.setText(str(foreign))
    doc.spec_edit.editingFinished.emit()
    _pick(doc, "creature.part0")
    doc.hue_spin.setValue(30.0)
    assert doc.save_spec() == ""
    assert "already exists" in doc.spec_status.text() and doc.spec_status.property("state") == "error"
    assert foreign.read_text(encoding="utf-8") == "# somebody's finished spec\n"
    assert doc.t_asked == [], "a refusal is said in the tab, not asked in a dialog"
    assert not doc.run_action("plan") and doc.t_run.jobs == [], "...and no job runs on an unsaved spec"
    assert doc.save_spec(ask=True) == str(doc.t_spec)       # Save as... asks, and the answer is a yes


def test_open_continues_a_saved_spec_and_then_owns_it(app, tmp_path):
    a = make_doc(tmp_path / "a")
    a.show()
    a.select(RAMUH)
    shared = next(p.name for p in a.loaded().palettes if p.shared)
    _pick(a, "creature.part0")
    a.hue_spin.setValue(-40.0)
    a.val_spin.setValue(0.9)
    _pick(a, "creature.part1")
    a.hue_to_radio.setChecked(True)
    a.hue_spin.setValue(310.0)
    _pick(a, shared)
    a.row_enabled.setChecked(True)
    a.ack_shared.setChecked(True)
    a.sat_spin.setValue(1.3)
    a.note_edit.setText(NOTE)
    a.note_edit.editingFinished.emit()
    path = a.save_spec()
    assert path
    b = make_doc(tmp_path / "b")
    b.show()
    b.select(RAMUH)
    assert b.open_spec(path)
    assert [r.key for r in b.model().rows] == [r.key for r in a.model().rows]
    assert b.result().sha_out == a.result().sha_out and not b.model().dirty
    assert b.spec_edit.text() == path and "Opened" in b.spec_status.text()
    _pick(b, "creature.part1")                     # the editor shows the opened row, in its own form
    assert b.hue_to_radio.isChecked() and b.hue_spin.value() == 310.0
    b.hue_spin.setValue(300.0)
    assert b.save_spec() == path, "an opened spec is this session's to rewrite"
    a.close()
    b.close()


def _other_effect(t):
    return t.replace("effect = %d" % RAMUH, "effect = %d" % SHIVA)


def _orthogonality(t):
    return t + '\n[reskin.orthogonality]\nrescore = "cam.toml"\n'


def _other_sha(t):
    at = t.index('expect_sha256 = "') + len('expect_sha256 = "')
    return t[:at] + "0" * 64 + t[at + 64:]


def _unknown_palette(t):
    return t.replace('name = "creature.part0"', 'name = "creature.part9"')


def _unknown_key(t):
    return t.replace("[reskin]", "[reskin]\nmint_clut = true", 1)


@pytest.mark.parametrize("mutate,says", [
    (_other_effect, "spec for ef038"),
    (_orthogonality, "does not edit"),
    (_other_sha, "different container"),
    (_unknown_palette, "does not declare"),
    (_unknown_key, "could not be read"),
])
def test_open_refuses_a_spec_it_cannot_carry_whole(doc, mutate, says):
    doc.select(RAMUH)
    before = [r.key for r in doc.model().rows]
    text = mutate(summonscan.spec_text(doc.loaded(), doc.model().rows))
    doc.t_spec.parent.mkdir(parents=True, exist_ok=True)
    doc.t_spec.write_text(text, encoding="utf-8")
    assert not doc.open_spec(str(doc.t_spec))
    assert says in doc.spec_status.text() and doc.spec_status.property("state") == "error"
    assert [r.key for r in doc.model().rows] == before and doc.model().path == ""


def test_a_hand_written_spec_opens_with_its_unnamed_palettes_off(doc):
    """A spec that names one palette builds one; the rest come back OFF at identity, so opening it
    adds no edit and saving it adds no gate."""
    doc.select(RAMUH)
    ld = doc.loaded()
    doc.t_spec.parent.mkdir(parents=True, exist_ok=True)
    doc.t_spec.write_text(
        '[reskin]\neffect = %d\nexpect_sha256 = "%s"\n[reskin.defaults]\nsaturation = 0.5\n'
        '[[reskin.target]]\nname = "creature.part0"\nhue_rotate = 25.0\n' % (RAMUH, ld.sha256),
        encoding="utf-8")
    hand = RS.build(RS.load_spec(doc.t_spec), str(doc.t_spec), None, blob=ld.blob).sha_out
    assert doc.open_spec(str(doc.t_spec))
    rows = {r.name: r for r in doc.model().rows}
    assert rows["creature.part0"].hue_rotate == 25.0 and rows["creature.part0"].saturation == 0.5
    assert all(not r.enabled for n, r in rows.items() if n != "creature.part0")
    assert doc.result().sha_out == hand, "the opened rows build what the hand-written file builds"


# ============================================================================== the CLI ladder ===
def test_each_button_runs_the_cli_on_the_saved_spec(doc, tmp_path):
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    doc.hue_spin.setValue(75.0)
    spec, frm, stage = str(doc.t_spec), doc._from_path, str(doc.t_stage)
    head = [sys.executable, "-m", "ff9mapkit", "summon-reskin"]
    assert doc.run_action("plan")
    argv, kw = doc.t_run.jobs[-1]
    assert Path(spec).is_file(), "the button saved the spec first"
    assert argv == head + ["plan", spec, "--from", frm, "--out", stage]
    assert all(not b.isEnabled() for b in doc.job_btns.values())
    assert not doc.run_action("build"), "one job at a time"
    doc.t_run.finish(0)
    assert all(b.isEnabled() for b in doc.job_btns.values()) and "exit 0" in doc.spec_status.text()
    for action in ("build", "verify"):
        assert doc.run_action(action)
        assert doc.t_run.jobs[-1][0] == head + [action, spec, "--from", frm, "--out", stage]
        doc.t_run.finish(0)
    assert doc.rehearse_chk.isChecked(), "Deploy rehearses unless the user unticks it"
    assert doc.run_action("deploy")
    assert doc.t_run.jobs[-1][0] == head + ["deploy", spec, "--from", frm, "--dry-run", "--out", stage]
    doc.t_run.finish(0)
    assert doc.run_action("revert")                # the rehearsal's own staging root, the CLI's law
    assert doc.t_run.jobs[-1][0] == head + ["revert", spec, "--out", str(Path(stage) / "dry-run")]
    doc.t_run.finish(0)
    doc.rehearse_chk.setChecked(False)
    doc.mod_browse_btn.click()
    mod = str(tmp_path / "MOD")
    assert doc.mod_edit.text() == mod
    assert doc.run_action("deploy")
    assert doc.t_run.jobs[-1][0] == head + ["deploy", spec, "--from", frm, "--root", mod, "--out", stage]
    doc.t_run.finish(2)
    assert "exit 2" in doc.spec_status.text() and doc.spec_status.property("state") == "error"
    assert doc.run_action("revert")                # a revert's destination is history: never --root
    assert doc.t_run.jobs[-1][0] == head + ["revert", spec, "--out", stage]
    doc.t_run.finish(0)
    # the shell's job runner reads "deploy" in a subject as a FIELD deploy and snapshots the project
    for _argv, kw in doc.t_run.jobs:
        assert "deploy" not in kw["subject"].lower() and "install to game" not in kw["subject"].lower()
        assert kw["cwd"] == doc.kit


def test_with_no_seam_the_command_is_the_bare_cli(app, tmp_path):
    """In production the tab passes nothing the user did not say: the CLI resolves the install, the
    staging root and the mod folder exactly as it does on the command line."""
    d = make_doc(tmp_path, staging=None, from_path=None)
    d.show()
    d.select(RAMUH)
    head = [sys.executable, "-m", "ff9mapkit", "summon-reskin"]
    for action in ("plan", "build", "verify"):
        assert d.job_argv(action, "x.toml") == head + [action, "x.toml"]
    assert d.job_argv("deploy", "x.toml") == head + ["deploy", "x.toml", "--dry-run"]
    assert d.job_argv("revert", "x.toml") == head + [
        "revert", "x.toml", "--out", str(Path(RS.staging_root(RAMUH)) / "dry-run")]
    d.rehearse_chk.setChecked(False)
    assert d.job_argv("deploy", "x.toml") == head + ["deploy", "x.toml"]
    assert d.job_argv("revert", "x.toml") == head + ["revert", "x.toml"]
    d.close()


def test_the_ladder_runs_end_to_end_in_a_temp_tree(doc, tmp_path, capsys, monkeypatch):
    """Plan, Build, Verify, Deploy and Revert, each as the command the button builds, run for real:
    first as a rehearsal, then as a real write into a TEMP mod folder. Never the live install."""
    game = tmp_path / "GAME"                       # a real deploy resolves an install; it must be this
    game.mkdir()                                   # one and never fall through to the machine's own
    monkeypatch.setattr(config, "find_game_path", lambda explicit=None: game)
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    doc.val_spin.setValue(0.9)
    assert doc.result().ok and doc.result().changed > 0
    sha = doc.sha_edit.text()

    def go(action):
        assert doc.run_action(action)
        argv, _kw = doc.t_run.jobs[-1]
        capsys.readouterr()
        rc = cli.main(argv[3:])
        cap = capsys.readouterr()
        doc.t_run.finish(rc)
        return rc, cap

    rc, cap = go("plan")
    assert rc == 0 and "reskin sha256  : %s" % sha in cap.out and "nothing written" in cap.out
    rc, cap = go("build")
    assert rc == 0 and "STAGED" in cap.out, cap.out + cap.err
    rc, cap = go("verify")
    assert rc == 0 and "VERIFY: PASS" in cap.out, cap.out + cap.err
    rc, cap = go("deploy")
    assert rc == 0 and "DRY RUN" in cap.out, cap.out + cap.err
    mirror = _override(doc.t_stage / "dry-run" / "mod")
    assert mirror.is_file() and _sha_file(mirror) == sha, "the rehearsal staged the container the tab showed"
    rc, cap = go("revert")
    assert rc == 0 and not mirror.exists(), cap.out + cap.err

    mod = tmp_path / "MOD"
    doc.rehearse_chk.setChecked(False)
    doc.mod_edit.setText(str(mod))
    rc, cap = go("deploy")
    assert rc == 0 and "DEPLOYED" in cap.out, cap.out + cap.err
    assert _sha_file(_override(mod)) == sha
    rc, cap = go("revert")
    assert rc == 0 and not _override(mod).exists(), cap.out + cap.err
    assert not any(game.rglob("*")), "nothing was written into the (temp) install"


# ============================================================================ view in Blender ===
@pytest.fixture
def can_capture(monkeypatch):
    """This machine can capture a cast (the Windows plugin). Swaps the NAME the tab looks up, never
    ``sys`` itself -- a module-global patch is process-wide."""
    monkeypatch.setattr(summonsdoc, "_view_platform_ok", lambda: True)


def _view_head(effect=RAMUH):
    return [sys.executable, "-m", "ff9mapkit", "summon-view", "make", "--ef", str(effect)]


def _pin_user_dir(monkeypatch, user):
    """The CLI's per-user ``summon-view`` folder under ``user``; every other sub stays the conftest's pin."""
    pinned = provision._user_dir
    monkeypatch.setattr(provision, "_user_dir", lambda sub: user / sub if sub == "summon-view" else pinned(sub))


def _state(label):
    return label.property("state") or ""


def test_export_cast_runs_summon_view_make_through_the_job_runner(doc, can_capture, tmp_path):
    doc.select(RAMUH)
    assert doc.view_box.isVisible() and doc.view_btn.isEnabled()
    assert doc.view_status.text() == "", "a capture-capable machine is told nothing before a click"
    assert not doc.spec_box.isAncestorOf(doc.view_box), "outside the card that hides for palette-less effects"
    doc.view_btn.click()
    argv, kw = doc.t_run.jobs[-1]
    assert argv == _view_head() + ["--from", doc._from_path, "--out", str(tmp_path / "cast")]
    assert kw["cwd"] == doc.kit and "ef186" in kw["subject"]
    # the shell's job runner reads "deploy" in a subject as a FIELD deploy and snapshots the project
    assert "deploy" not in kw["subject"].lower() and "install to game" not in kw["subject"].lower()
    assert "Exporting ef186" in doc.view_status.text()
    assert not doc.view_btn.isEnabled() and not doc.view_folder_btn.isEnabled()
    assert doc.view_open_btn.isEnabled(), "Open folder does not wait for the job"
    assert all(not b.isEnabled() for b in doc.job_btns.values()), "one job at a time, shared with the ladder"
    assert not doc.run_view() and not doc.run_action("plan") and len(doc.t_run.jobs) == 1
    doc.t_run.finish(0)
    assert doc.view_btn.isEnabled() and all(b.isEnabled() for b in doc.job_btns.values())
    assert "ef186's cast is exported" in doc.view_status.text() and "Import Cast" in doc.view_status.text()
    assert _state(doc.view_status) == ""
    assert doc.view_status.accessibleName() == doc.view_status.text()


def test_a_reskin_job_holds_export_cast_until_it_finishes(doc, can_capture):
    doc.select(RAMUH)
    _pick(doc, "creature.part0")
    doc.hue_spin.setValue(75.0)
    assert doc.run_action("plan")
    assert not doc.view_btn.isEnabled() and not doc.run_view()
    doc.t_run.finish(0)
    assert doc.view_btn.isEnabled() and doc.run_view()


def test_export_cast_says_why_it_failed_or_was_stopped(app, tmp_path, can_capture):
    stopped = []
    d = make_doc(tmp_path, was_stopped=lambda: bool(stopped))
    d.show()
    d.select(RAMUH)
    for code, want in ((1, "exit 1: the plugin run did not finish"), (2, "exit 2: the kit refused"),
                       (62097, "exit 62097")):
        assert d.run_view()
        assert _state(d.view_status) == "", "a new export clears the last failure's colour"
        d.t_run.finish(code)
        assert want in d.view_status.text() and _state(d.view_status) == "error"
        assert d.view_btn.isEnabled(), "a failure frees the card"
    assert d.run_view()
    stopped.append(True)                           # the shell's Stop, set while THIS job runs (a kill)
    d.t_run.finish(62097)
    assert d.view_status.text().startswith("Stopped") and _state(d.view_status) == "warn"
    stopped.clear()                                # the shell resets its flag at the next launch
    assert d.run_view()
    d.t_run.finish(1)
    assert "exit 1" in d.view_status.text(), "an earlier Stop does not colour a later failure"
    assert d.run_view()
    d.t_run.finish(0)
    assert "exported" in d.view_status.text() and _state(d.view_status) == ""
    d.close()


def test_a_runner_that_refuses_leaves_nothing_busy(app, tmp_path, can_capture):
    class _Busy(_Runner):
        def __call__(self, argv, **kw):
            super().__call__(argv, **kw)
            return False                           # the shell: another job is running

    d = make_doc(tmp_path, run=_Busy())
    d.show()
    d.select(RAMUH)
    assert not d.run_view()
    assert d.view_btn.isEnabled() and not d._job_running and d._view_job_ef is None
    assert all(b.isEnabled() for b in d.job_btns.values())
    assert "Another job is running" in d.view_status.text() and _state(d.view_status) == "warn"
    d.close()


def test_the_job_keeps_the_effect_it_was_started_for(app, tmp_path, can_capture):
    d = make_doc(tmp_path)
    d.show()
    d.select(RAMUH)
    assert d.run_view()
    assert d.select(SHIVA) and d.loaded().effect == SHIVA
    assert not d.view_btn.isEnabled(), "still the one job, whichever effect is shown"
    assert "Exporting ef186" in d.view_status.text(), "a running job's line stays: it names its effect"
    d.t_run.finish(0)
    text = d.view_status.text().replace(summonsdoc._ZWSP, "")
    assert "ef186's cast is exported to %s" % (tmp_path / "cast") in text, "names the folder, not a button"
    assert "Open folder" not in text and "ef038" not in text
    assert d.t_run.jobs[-1][0][:7] == _view_head(RAMUH)
    d.close()


def test_a_finished_line_belongs_to_its_effect(app, tmp_path, can_capture):
    d = make_doc(tmp_path)
    d.show()
    d.select(RAMUH)
    assert d.run_view()
    d.t_run.finish(2)
    assert "ef186: exit 2" in d.view_status.text()
    assert d.select(SHIVA) and d.view_status.text() == "", "another effect's failure is not this card's"
    assert d.select(RAMUH) and d.view_status.text() == ""
    d.retheme(pick_palette("light"))               # ...and a retheme of the SAME effect keeps a line
    assert d.run_view()
    d.t_run.finish(1)
    d.retheme(pick_palette("dark"))
    assert "ef186: exit 1" in d.view_status.text()
    d.close()


def test_with_no_seam_the_view_command_is_the_bare_cli(app, tmp_path, monkeypatch):
    """In production the card passes nothing the user did not say, and the folder it names is the CLI's
    own default -- computed, never created, and wrappable (a long path must not floor the pane)."""
    user = tmp_path / "user"
    _pin_user_dir(monkeypatch, user)
    d = make_doc(tmp_path, from_path=None, view_out=None)
    d.show()
    d.select(RAMUH)
    assert d.view_argv(RAMUH) == _view_head()
    assert d.view_folder(RAMUH) == user / "summon-view" / "ef186_r0_player"
    assert d.view_glb(RAMUH) == user / "summon-view" / "ef186_r0_player" / "ef186_r0_player_cast.glb"
    assert "ef186_r0_player" in d.view_dest.text().replace(summonsdoc._ZWSP, "")
    assert ("\\" + summonsdoc._ZWSP) in d.view_dest.text() or ("/" + summonsdoc._ZWSP) in d.view_dest.text()
    assert not user.exists(), "picking an effect creates no folder"
    d.close()


def test_the_cast_folder_is_looked_at_only_when_open_folder_is_pressed(app, tmp_path, monkeypatch, can_capture):
    """The no-I/O-uninvited law for the card, measured: picking, retheming and a whole job cycle never
    look at the per-user cast folder; Open folder does (the spy is calibrated by that second half)."""
    user = tmp_path / "user"
    _pin_user_dir(monkeypatch, user)
    looks = []
    for name in ("exists", "is_dir", "is_file", "stat"):
        real = getattr(Path, name)

        def spy(self, *a, _real=real, _name=name, **k):
            if str(self).startswith(str(user)):
                looks.append(_name)
            return _real(self, *a, **k)

        monkeypatch.setattr(Path, name, spy)
    d = make_doc(tmp_path, view_out=None)
    d.show()
    d.select(RAMUH)
    d.retheme(pick_palette("light"))
    assert d.select(SHIVA) and d.select(RAMUH)
    assert d.run_view()
    d.t_run.finish(1)
    assert looks == [], "picking, retheming and a job cycle never look at the cast folder"
    assert not d.open_view_folder()
    assert looks, "Open folder is the one thing that looks"
    d.close()


def test_choose_folder_is_passed_as_out_and_default_folder_undoes_it(app, tmp_path, monkeypatch, can_capture):
    user = tmp_path / "user"
    _pin_user_dir(monkeypatch, user)
    d = make_doc(tmp_path, view_out=None)
    d.show()
    d.select(RAMUH)
    assert not d.view_default_btn.isVisible()
    d.view_folder_btn.click()
    chosen = str(tmp_path / "VIEW")
    assert d.view_argv(RAMUH)[-2:] == ["--out", chosen] and d.view_folder(RAMUH) == Path(chosen)
    assert "VIEW" in d.view_dest.text() and d.view_default_btn.isVisible()
    d._ask_view_folder = lambda: ""                 # a cancelled dialog changes nothing
    assert not d.choose_view_folder() and d.view_argv(RAMUH)[-1] == chosen
    d.view_default_btn.click()
    assert d.view_argv(RAMUH) == _view_head()[:5] + ["--ef", "186", "--from", d._from_path]
    assert d.view_folder(RAMUH) == user / "summon-view" / "ef186_r0_player"
    assert not d.view_default_btn.isVisible() and "ef186_r0_player" in d.view_dest.text().replace(
        summonsdoc._ZWSP, "")
    d.close()


def test_open_folder_opens_only_when_this_effects_cast_is_there(doc, can_capture, tmp_path):
    doc.select(RAMUH)
    out = tmp_path / "cast"
    doc.view_open_btn.click()
    assert doc.t_revealed == [] and "Export cast first" in doc.view_status.text()
    out.mkdir()
    (out / "ef038_r0_player_cast.glb").write_bytes(b"")      # ANOTHER effect's cast in a shared folder
    doc.view_open_btn.click()
    assert doc.t_revealed == [] and "Nothing exported for ef186" in doc.view_status.text()
    (out / "ef186_r0_player_cast.glb").write_bytes(b"")
    doc.view_open_btn.click()
    assert doc.t_revealed == [str(out)]
    doc._reveal_folder = lambda path: False         # the desktop would not open it
    assert not doc.open_view_folder() and "Could not open" in doc.view_status.text()


def test_open_folder_during_its_own_export_says_it_is_still_running(doc, can_capture):
    doc.select(RAMUH)
    assert doc.run_view()
    assert not doc.open_view_folder()
    assert "Still exporting ef186" in doc.view_status.text() and _state(doc.view_status) == ""
    assert doc.t_revealed == []
    doc.t_run.finish(1)                            # it failed: nothing was written, and nothing runs now
    assert not doc.open_view_folder()
    assert "Nothing exported for ef186" in doc.view_status.text(), "a finished job is not still exporting"


def test_the_platform_gate_is_sys_platform_only(monkeypatch):
    """The real gate, not a stand-in: swap the module's NAME ``sys`` (never sys itself)."""
    import types
    for plat, want in (("win32", True), ("linux", False), ("darwin", False)):
        monkeypatch.setattr(summonsdoc, "sys", types.SimpleNamespace(platform=plat, executable=sys.executable))
        assert summonsdoc._view_platform_ok() is want


def test_off_windows_the_card_says_why_and_stays_greyed(app, tmp_path, monkeypatch):
    monkeypatch.setattr(summonsdoc, "_view_platform_ok", lambda: False)
    d = make_doc(tmp_path)
    d.show()
    d.select(RAMUH)
    assert d.view_box.isVisible()

    def any_live():
        return d.view_btn.isEnabled() or d.view_folder_btn.isEnabled() or d.view_open_btn.isEnabled()

    assert not any_live()
    assert "needs Windows x64" in d.view_status.text()
    assert not d.run_view() and d.t_run.jobs == []
    _pick(d, "creature.part0")
    d.hue_spin.setValue(75.0)
    assert d.run_action("plan")
    d.t_run.finish(0)
    assert not any_live(), "a finished job must not re-enable what the platform disables"
    d.close()


def test_the_view_status_survives_a_retheme(doc, can_capture):
    doc.select(RAMUH)
    assert doc.run_view()
    doc.t_run.finish(2)
    text = doc.view_status.text()
    doc.retheme(pick_palette("light"))
    assert doc.view_status.text() == text and _state(doc.view_status) == "error"


def test_construction_and_tab_show_resolve_no_cast_folder(app, tmp_path, monkeypatch):
    """The startup-spend law for the card: with no seam, building and showing the tab never even
    COMPUTES the per-user cast folder, let alone looks at it."""
    seen = []
    pinned = provision._user_dir
    monkeypatch.setattr(provision, "_user_dir", lambda sub: seen.append(sub) or pinned(sub))
    d = SummonsDoc(pick_palette("dark"), tmp_path / "kit")
    d.show()
    app.processEvents()
    assert "summon-view" not in seen
    d.close()


def test_the_view_command_is_one_the_cli_takes(doc, can_capture, tmp_path, monkeypatch, capsys):
    """The argv the button builds, run through the real CLI entry: it parses, resolves the (temp)
    install, reads the --from container and asks for a capture into --out. The capture itself needs
    the Windows plugin, so it is refused here the way the kit refuses it."""
    from ff9mapkit.sfxhost import stage as ST
    from ff9mapkit.summons.view import cast
    game = tmp_path / "GAME"
    game.mkdir()
    monkeypatch.setattr(config, "find_game_path", lambda explicit=None: game)
    seen = []

    def refuse(ef, **kw):
        seen.append((ef, kw["out"], kw["container"] == sample_container(), kw["game"]))
        raise ST.HostRefused("no plugin on this test machine")

    monkeypatch.setattr(cast, "capture_effect", refuse)
    doc.select(RAMUH)
    assert doc.run_view()
    argv, _kw = doc.t_run.jobs[-1]
    capsys.readouterr()
    rc = cli.main(argv[3:])
    doc.t_run.finish(rc)
    assert rc == 2 and "summon-view refused: no plugin on this test machine" in capsys.readouterr().err
    assert seen == [(RAMUH, tmp_path / "cast", True, game)]
    assert "exit 2: the kit refused" in doc.view_status.text()
    assert not any(game.rglob("*")) and not (tmp_path / "cast").exists()


# ============================================================================== a11y and style ===
_WATCH = (QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QListWidget, QAbstractSlider)


def _acc_name(wd) -> str:
    iface = QAccessible.queryAccessibleInterface(wd)
    return (iface.text(QAccessible.Text.Name) or "").strip() if iface is not None else ""


def test_every_control_of_the_loaded_tab_announces_a_name(app, doc):
    """The Workspace-wide a11y sweep only ever sees this tab's front door (it never picks an effect),
    so the loaded detail is swept here."""
    doc.select(RAMUH)
    app.processEvents()
    holes = []
    for wd in doc.findChildren(QWidget):
        if not isinstance(wd, _WATCH) or not wd.isVisible() or isinstance(wd, QScrollBar):
            continue
        if wd.objectName().startswith("qt_") or isinstance(wd.parentWidget(), (QComboBox, QLineEdit)):
            continue
        if not _acc_name(wd):
            holes.append(f"{type(wd).__name__}#{wd.objectName() or '-'}")
    assert not holes, f"controls with no screen-reader name: {holes}"


def test_the_recolour_sliders_carry_a_focus_ring_rule():
    from ff9mapkit.workspace import style
    css = style.qss(pick_palette("dark"))
    assert "QSlider#summonHue, QSlider#summonSat, QSlider#summonVal { border: 1px solid transparent" in css
    assert "QSlider#summonHue:focus, QSlider#summonSat:focus, QSlider#summonVal:focus" in css


def test_the_button_rows_wrap_instead_of_flooring_the_pane(doc):
    """Five buttons in an HBox floor their card at their SUM. The job row is a flow: its floor is its
    widest button. Structural on purpose -- offscreen lies about every width."""
    doc.select(RAMUH)
    lay = doc.job_btns["plan"].parentWidget().layout()
    assert isinstance(lay, summonsdoc._FlowLayout) and lay.count() == 5
    widest = max(b.sizeHint().width() for b in doc.job_btns.values())
    assert lay.minimumSize().width() <= widest
    assert lay.heightForWidth(widest + 4) > lay.heightForWidth(4000), "narrow wraps to more lines"
    view = doc.view_btn.parentWidget().layout()     # the View in Blender row is a flow too
    assert isinstance(view, summonsdoc._FlowLayout) and view.count() == 4
    assert view.minimumSize().width() <= max(b.sizeHint().width() for b in
                                             (doc.view_btn, doc.view_open_btn, doc.view_folder_btn,
                                              doc.view_default_btn))


# ================================================================================== the shell ===
@pytest.fixture
def win(app):
    from ff9mapkit.workspace import anim
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    w.show()
    app.processEvents()
    yield w
    w.close()


def test_the_shell_spends_the_tab_everywhere_a_tab_is_reached(app, win, tmp_path, monkeypatch):
    """The call-site law: a tab the rail, the Home page and Ctrl-K do not reach is a tab nobody finds.
    And reaching it reads nothing -- the install is read on the user's own pick."""
    hit = []
    monkeypatch.setattr(R, "read_stock_effect", lambda *a, **k: hit.append("read") or (b"", ""))
    sd = win.summons_doc
    i = win.tabs.indexOf(sd)
    assert i >= 0 and win.tabs.tabText(i) == "Summons"
    # the jobs run through the SHELL's runner (whose Stop kills the CLI, and the effect host with it),
    # and the card learns a Stop from the shell's own flag
    assert sd._run == win.run_job
    win._stopped = True
    assert sd._was_stopped() is True
    win._stopped = False
    assert sd._was_stopped() is False
    battles = dict(win._rail_groups)["Battles"]
    assert sd in battles and battles.index(sd) == battles.index(win.battle) + 1, "beside Battle"
    cmds = {label: fn for label, _kind, fn in win._command_index()}
    go = next(fn for label, fn in cmds.items() if label.startswith("Go to Summons"))
    go()
    app.processEvents()
    assert win.tabs.currentWidget() is sd
    assert hit == [] and sd.loaded() is None, "reaching the tab loads nothing by itself"
    assert sd.listw.count() > 0, "...but the list is up: it is the packaged names table"
    win.retheme(pick_palette("light"))                              # the tinted glyph re-renders, no crash
    assert sd.pal == win.pal
    rewire(sd, tmp_path)
    crumbs = []
    monkeypatch.setattr(win.crumb, "set", lambda cs: crumbs.append([c.label for c in cs]))
    assert sd.select(RAMUH) and sd.loaded().effect == RAMUH
    assert sd.view_box.isVisible(), "the View in Blender card is reached with the effect"
    assert sd.view_btn.isEnabled() is (sys.platform == "win32"), "the REAL platform gate decides"
    assert crumbs and crumbs[-1] == ["Ramuh (full)"], "the breadcrumb follows the effect shown"
    win.retheme(pick_palette("dark"))                               # ...and so does a loaded effect
    assert sd.loaded().effect == RAMUH and set(sd._tiles) == {"tex.part0", "tex.part1"}


def test_the_summon_icon_exists_in_the_family(app):
    from ff9mapkit.workspace import icons
    assert "summon" in icons.names() and not icons.pixmap("summon", "#ffffff", 46).isNull()
