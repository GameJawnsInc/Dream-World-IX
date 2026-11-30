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
import tomllib

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from PySide6.QtWidgets import QApplication                                      # noqa: E402

from ff9mapkit import config                                                    # noqa: E402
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


def make_doc(tmp_path, *, pal=None, **over):
    """A SummonsDoc wired entirely to doubles. Its doubles hang off it as ``doc.t_read``."""
    read = over.pop("read_fn", None) or sample_read()
    kw = dict(run=None, read_fn=read, sync=True)
    kw.update(over)
    doc = SummonsDoc(pal or pick_palette("dark"), tmp_path / "kit", **kw)
    doc.t_read = read
    return doc


def rewire(sd, scratch=None, *, read=None):
    """Swap a LIVE SummonsDoc's seams for the doubles -- for the tab the real Workspace built (the
    shell fences below, and gui_snap's ``summons:*`` surfaces). After this the doc cannot reach an
    install. Returns the read double."""
    sd._read_fn = read or sample_read()
    sd._sync = True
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
    assert not doc.pal_swatch.pixmap().isNull()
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


def test_the_shell_spends_the_tab_everywhere_a_tab_is_reached(app, win, monkeypatch):
    """The call-site law: a tab the rail, the Home page and Ctrl-K do not reach is a tab nobody finds.
    And reaching it reads nothing -- the install is read on the user's own pick."""
    hit = []
    monkeypatch.setattr(R, "read_stock_effect", lambda *a, **k: hit.append("read") or (b"", ""))
    sd = win.summons_doc
    i = win.tabs.indexOf(sd)
    assert i >= 0 and win.tabs.tabText(i) == "Summons"
    assets = dict(win._rail_groups)["Assets"]
    assert sd in assets and assets.index(sd) == assets.index(win.sounds_doc) + 1, "beside Sounds"
    cmds = {label: fn for label, _kind, fn in win._command_index()}
    go = next(fn for label, fn in cmds.items() if label.startswith("Go to Summons"))
    go()
    app.processEvents()
    assert win.tabs.currentWidget() is sd
    assert hit == [] and sd.loaded() is None, "reaching the tab loads nothing by itself"
    assert sd.listw.count() > 0, "...but the list is up: it is the packaged names table"
    win.retheme(pick_palette("light"))                              # the tinted glyph re-renders, no crash
    assert sd.pal == win.pal
    rewire(sd)
    assert sd.select(RAMUH) and sd.loaded().effect == RAMUH
    win.retheme(pick_palette("dark"))                               # ...and so does a loaded effect
    assert sd.loaded().effect == RAMUH and set(sd._tiles) == {"tex.part0", "tex.part1"}


def test_the_summon_icon_exists_in_the_family(app):
    from ff9mapkit.workspace import icons
    assert "summon" in icons.names() and not icons.pixmap("summon", "#ffffff", 46).isNull()
