"""Fences for the no-emoji pass's DOCS lane (C3): the other Workspace documents say a warning with a mark, an icon or a
word -- never the U+26A0 warning sign.

THE OWNER'S RULE (memory feedback-no-emoji-glyphs-svg-icons): U+26A0 paints as a COLOUR BITMAP on Windows that ignores
the app's ink. The mechanism lane built the ways round it (tests/test_workspace_marks_b10.py); this lane SPENDS them at
the call sites it owns, and every warning stays SAID as one:

* a STATUS LINE / caption / note the app drives to warn or error wears the M2 state mark (``widgets.set_state``): Place's
  status (a warned surface, the zones resting line), Floorplan's status (a refused room, an uncomposed project), the
  World tab's 3D caption (a folder the game does not load) and its scan summary (a blank world the game cannot reach),
  a carry card's draft line (a stale draft), the dialogue preview's overflow note, a form field's validate notice, the
  Cutscene staging summary;
* a CANVAS LABEL wears the M3 mark (``backdrop._label(mark=)``): a warned surface held to a floor alone;
* a LIST ROW holds an icon: the Cutscene staging rows (alert-warn in ``warn_text``; a scene not checked alert-info in
  ``muted``), sized to the list's own font and re-tinted on a theme switch;
* a TOOLTIP cannot hold a picture, so it says "Warning:" in words: the canvas zones and surfaces, the campaign map's
  nodes, the World atlas's cells.

One mechanism fix rode in, found by spending M2 at these call sites and measured natively: a wrapped caption squeezed
shorter than its words (the 3D page's, in a short window) lost its mark -- ``widgets._first_line_box`` centred the
overflowing block above the label while QLabel draws it from the top; it now clamps as QLabel does.

The static census (tests/_glyph_census.py) holds the lane's files at zero sites. Colour proofs run offscreen (colour is
font-independent); nothing here claims a width. Nothing touches the developer's machine: every game lookup lands on a
tmp folder with the fall-through closed, prefs live in tmp, the stock-world cache is a seam answering None.
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QSize                                          # noqa: E402
from PySide6.QtGui import QColor, QImage, QPixmap                         # noqa: E402
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget         # noqa: E402

from ff9mapkit import prefs                                               # noqa: E402
from ff9mapkit.editor.theme import THEMES, _contrast, derive, pick_palette   # noqa: E402
from ff9mapkit.workspace import icons, style, widgets                     # noqa: E402

from tests import _glyph_census as gc                                     # noqa: E402

WARN_SIGN = "\u26a0"                            # (an escape: this file holds no glyph)

# THE LANE'S FILES: every output literal in them is held to zero emoji-class sites (worldview3d carries the caption's
# state now, so it is held too)
LANE_FILES = (
    "workspace/backdrop.py", "workspace/placedoc.py", "workspace/floorplandoc.py", "workspace/mapview.py",
    "workspace/worlddoc.py", "workspace/worldview3d.py", "workspace/worldforest.py", "workspace/cutscenedoc.py",
    "workspace/cutscenescan.py", "workspace/forms_qt.py",
)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL (tests/test_worldforest.py's _no_real_install): the game is an EMPTY tmp folder, made
    first; the fall-through (user config, registry, Steam, the default path) is closed; the deploy probes answer "no
    game" and the revert cache is a tmp folder; prefs live in tmp; the World tab's stock grid is a seam (no bundle
    read, no cache written)."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    from ff9mapkit.workspace import worldscan
    game = tmp_path_factory.mktemp("game")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    prefs_dir = tmp_path_factory.mktemp("prefs")
    monkeypatch.setattr(prefs, "_path", lambda: prefs_dir / "prefs.json")
    monkeypatch.setattr(worldscan, "stock_context", lambda game, **_k: None)
    return game


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW's teardown half: widgets die here, never in a forced GC pass mid-test. Every debounce a doc
    here can leave armed (Floorplan's judge, Cutscene's restage) is stopped first, so no worker starts in somebody
    else's teardown."""
    yield
    for w in QApplication.topLevelWidgets():
        for name in ("_debounce", "_restage_timer"):
            try:
                t = getattr(w, name, None)
                if t is not None:
                    t.stop()
            except RuntimeError:                       # a wrapper whose C++ side already went
                pass
    qt_drain()


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


# ------------------------------------------------------------------------------------------------ helpers
def _pump(n=4):
    for _ in range(n):
        QApplication.processEvents()


def _marked(label, state="warn"):
    """The M2 state mark is ON ``label``: its state, its room (a left contents margin), the word a screen reader hears."""
    word = {"warn": "Warning", "error": "Problem"}[state]
    assert label.property("state") == state, f"{label.text()!r}: state {label.property('state')!r}, not {state!r}"
    assert widgets.mark_room(label) > 0, f"{label.text()!r}: {state} with no mark room -- a colour-only warning"
    assert label.accessibleDescription() == word, label.accessibleDescription()


def _unmarked(label):
    assert str(label.property("state") or "") == "", label.property("state")
    assert widgets.mark_room(label) == 0 and label.accessibleDescription() == ""


def _ink_pixels(img: QImage, ink: str, tol=60) -> int:
    q = QColor(ink)
    n = 0
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() > 128 and abs(c.red() - q.red()) + abs(c.green() - q.green()) + abs(c.blue() - q.blue()) <= tol:
                n += 1
    return n


# ============================================================================================ the static census
def test_the_lanes_files_hold_no_emoji_glyph():
    """The census's own scanner over this lane's files: zero emoji-class characters in any output literal -- and the
    one bare warn write the lane owed (the dialogue preview's overflow note) now goes through set_state."""
    left = [str(s) for s in gc.emoji_sites(LANE_FILES)]
    assert left == [], "an emoji glyph in the lane's text (use a mark, an icon or a word):\n" + "\n".join(left)
    bare = [w.src for w in gc.bare_state_writes(["workspace/forms_qt.py"])]
    assert "note.setProperty('state', 'warn')" not in bare, bare
    assert bare == ["n.setProperty('state', 'error')"], bare      # the notice's: it wears the mark from birth


# ============================================================================================ backdrop (M3 + words)
_WARN = "inaudible: the alternate footstep is the floor's own sound"
_TRI = [(-200.0, 0.0, 900.0), (200.0, 0.0, 900.0), (200.0, 0.0, 1300.0)]


def _canvas(rows):
    from ff9mapkit.scene import guide
    from ff9mapkit.workspace.backdrop import BackdropCanvas
    c = BackdropCanvas(THEMES["dark"])
    pm = QPixmap(384, 448)
    pm.fill(QColor("#7a7a7a"))
    c.set_backdrop(pm, guide.make_camera(26.0, 3000.0, fov_x_deg=42.0))
    c.resize(500, 560)
    c.show()
    _pump()
    c.set_regions([dict(r) for r in rows])
    _pump()
    return c


def test_a_warned_surface_held_to_a_floor_wears_the_mark_and_its_tips_say_warning(app):
    """A surface row with no outline (a floor alone) is drawn by its picked triangles and one label. Warned, the label
    is its plain name with the alert-warn MARK beside it in warn_text (it was a glyph glued to the name), and every
    tooltip it carries -- the label's and each triangle's -- says "Warning:" in words."""
    c = _canvas([{"i": 0, "quad": None, "picked": [_TRI], "label": "#1 alt footsteps", "kind": "surface",
                  "warn": _WARN}])
    lab = next(x for x in c._labels if x["anchor"].data(0) == "regionlabel")
    assert lab["text"].text() == "#1 alt footsteps"
    marks = [k for k in c._kids if isinstance(k, icons.TextItemMark)]
    assert len(marks) == 1 and marks[0].name() == "alert-warn", "the warned floor-only surface wears no mark"
    assert marks[0].ink() == derive(dict(THEMES["dark"]))["warn_text"].lower()
    assert lab["lead"] == marks[0].room() > 0                     # the words moved right to make the mark room
    tips = [lab["text"].toolTip()] + [it.toolTip() for it in c._scene.items() if it.data(0) == "surfacetri"]
    assert len(tips) == 2
    for tip in tips:
        assert tip == f"#1 alt footsteps\nWarning: {_WARN}", tip
    assert all(WARN_SIGN not in x["text"].text() for x in c._labels)


def test_a_warned_zone_tooltip_says_warning_in_words(app):
    """A trigger zone's tooltip (the quad itself, and its label's) says its warning on a line that begins "Warning:";
    an unwarned zone's is its name alone."""
    from ff9mapkit.workspace.backdrop import warn_tip
    c = _canvas([{"i": 0, "quad": [(-200.0, 900.0), (200.0, 900.0), (200.0, 1300.0), (-200.0, 1300.0)],
                  "label": "zone0", "kind": "event", "warn": "over-trigger ~31% -- fires outside the outline"},
                 {"i": 1, "quad": [(-200.0, 1500.0), (200.0, 1500.0), (200.0, 1900.0), (-200.0, 1900.0)],
                  "label": "zone1", "kind": "event", "warn": None}])
    assert c._region_items[0].toolTip() == "zone0\nWarning: over-trigger ~31% -- fires outside the outline"
    assert c._region_items[1].toolTip() == "zone1"
    assert warn_tip("x", None) == "x" and warn_tip("x", "y") == "x\nWarning: y"


# ============================================================================================ Place (M2 by state)
def _place(app, tmp_path, data, bundle):
    """tests/test_surface_authoring.py's _place, on a tmp path."""
    from ff9mapkit.workspace import placedoc as P
    d = P.PlaceDoc(pick_palette("dark"), on_edit=lambda m, lb: None)
    d.resize(700, 640)
    d.show()
    d.show_field("ROOM", data, tmp_path / "ROOM.field.toml")
    bundle = dict(bundle, source=d._source)
    d._bundles[(bundle["source"], 0)] = bundle
    d._apply_bundle(bundle, refit=True)
    d.tools.set_current("regions")
    _pump()
    return d


def _flat_bundle():
    from ff9mapkit.scene import guide

    def flat(x0, x1, z0=500, z1=2500):
        a, b, c, dd = (x0, 0.0, z0), (x1, 0.0, z0), (x1, 0.0, z1), (x0, 0.0, z1)
        return [(a, b, c), (a, c, dd)]
    return {"donor": None, "source": None, "cam_index": 0, "n_cams": 1,
            "cam": guide.make_camera(26.0, 3000.0, fov_x_deg=42.0), "png": None,
            "tris": flat(-1000, 1000) + flat(1000, 3000), "floors": [0, 0, 1, 1], "floor_names": None}


def test_place_says_a_warned_surface_and_its_warned_zones_with_the_mark(app, tmp_path):
    """A surface drawn with a problem (an alternate footstep that plays the floor's own sound: no player.footstep_alt)
    says it in words after the count, and the status line WEARS the mark (its warn state); the regions tool's resting
    line, counting zones with warnings, is a warn line too -- it was a glyph in a plain line."""
    data = {"field": {"id": 30000}}                      # no [player] footstep_alt: an alt surface is inaudible
    d = _place(app, tmp_path, data, _flat_bundle())
    d.rkind_btns["surface"].setChecked(True)
    d._on_region_drawn([(-900.0, 600.0), (900.0, 600.0), (900.0, 2400.0), (-900.0, 2400.0)])
    said = d.status.text()
    assert "triangles marked" in said and "inaudible" in said and WARN_SIGN not in said, said
    _marked(d.status)
    d._refresh()                                         # the regions tool's own resting line
    said = d.status.text()
    assert "1 with warnings (hover a marked zone)" in said and WARN_SIGN not in said, said
    _marked(d.status)
    calm = _place(app, tmp_path, {"field": {"id": 30000}, "player": {"footstep_alt": 907},    # an audible alt on
                                  "surface": [{"floor": 1, "footstep": "alt"}]}, _flat_bundle())   # a whole floor
    assert [r.get("warn") for r in calm._region_rows_cache] == [None], "premise: the calm zone has no warning"
    calm._refresh()
    assert "1 zone" in calm.status.text() and "with warnings" not in calm.status.text(), calm.status.text()
    _unmarked(calm.status)


# ============================================================================================ Floorplan (M2 by state)
def _plan(app, tmp_path, monkeypatch):
    from ff9mapkit.workspace.floorplandoc import FloorplanDoc
    monkeypatch.setattr(FloorplanDoc, "deploy_pin_path", lambda self: tmp_path / ".ff9deploy.toml")
    kit = Path(__file__).resolve().parents[1]

    def run(argv, **kw):
        raise AssertionError(f"a fence here runs no job: {argv}")
    doc = FloorplanDoc(pick_palette("dark"), kit, run=run)
    doc._debounce.setInterval(3_600_000)               # (tests/test_workspace_floorplan.py: the sync lane only)
    doc.id_box.setText("30500")
    return doc


def test_floorplan_says_a_refused_room_with_the_error_mark_and_the_verdict_keeps_it(app, tmp_path, monkeypatch):
    """A room drawn in a shape the gates refuse (two corners under 8u apart) says why in words, and the line wears the
    alert-ERROR mark from the gesture on -- it was a warning glyph in a plain line. The verdict that lands next calls it
    a problem too, and keeps the error (a "warn" note would have out-ranked it)."""
    doc = _plan(app, tmp_path, monkeypatch)
    doc._on_room_drawn([(0, 0), (1000, 0), (1004, 0), (1000, 1000), (0, 1000)])
    said = doc.status.fullText()
    assert "drawn" in said and "apart" in said and WARN_SIGN not in said, said
    _marked(doc.status, "error")
    doc.judge_now(sync=True)
    said = doc.status.fullText()
    assert "problem" in said and WARN_SIGN not in said, said
    _marked(doc.status, "error")


def test_floorplan_says_an_uncomposed_project_with_the_mark(app, tmp_path, monkeypatch):
    """A composed project edited since says "not composed yet" in words on a warn line (the mark), no glyph."""
    doc = _plan(app, tmp_path, monkeypatch)
    doc._on_room_drawn([(-1200, -800), (0, -800), (0, 800), (-1200, 800)])
    doc.judge_now(sync=True)
    doc._project, doc._stamped = {"out": str(tmp_path / "dungeon"), "name": "DUNGEON"}, False
    doc._refresh(judge=False)
    said = doc.status.fullText()
    assert "not composed yet — Recompose to update the project" in said and WARN_SIGN not in said, said
    _marked(doc.status)


# ============================================================================================ tooltips: words
def test_the_campaign_maps_node_tooltips_say_warning_in_words(app):
    """A node's tooltip cannot hold the mark: an unreachable field and one that needs a Blender export say
    "Warning:" in words; an entry field's says no warning."""
    from ff9mapkit.workspace.mapview import CampaignMap
    m = CampaignMap(THEMES["dark"])

    def node(**kw):
        base = {"name": "CAVE", "new_id": 4011, "mode": "native", "reachable": True, "needs_export": False,
                "is_entry": False}
        return SimpleNamespace(**{**base, **kw})
    lost = m._node_tooltip(node(reachable=False))
    assert "Warning: not reachable from the entry field." in lost and WARN_SIGN not in lost, lost
    export = m._node_tooltip(node(needs_export=True))
    assert "Warning: needs a Blender export." in export and WARN_SIGN not in export, export
    entry = m._node_tooltip(node(is_entry=True))
    assert "Warning" not in entry and WARN_SIGN not in entry, entry


def test_the_world_atlas_cell_tip_says_a_stale_mirror_in_words(app):
    """A block whose Disc4 mirror is stale says so on a line beginning "Warning:"; a current one says nothing."""
    from ff9mapkit.workspace.worlddoc import AtlasCanvas

    def cell(mirror):
        return SimpleNamespace(bx=3, by=17, kind="land", parts={}, donor_raw=None, mirror=mirror)
    tip = AtlasCanvas._cell_tip(None, cell("stale"))
    assert "Warning: Disc4 mirror stale — rerun world-mirror" in tip and WARN_SIGN not in tip, tip
    assert "Warning" not in AtlasCanvas._cell_tip(None, cell("current"))


# ============================================================================================ World (M2 by state)
def _world_doc_with_ini(tmp_path, folder, names):
    """tests/test_worldview3d.py's _doc_with_ini: a WorldDoc on a tmp game whose Memoria.ini loads ``names``."""
    from ff9mapkit.workspace.worlddoc import WorldDoc
    (tmp_path / "Memoria.ini").write_text("[Mod]\nFolderNames = " + ", ".join(f'"{n}"' for n in names) + "\n",
                                          encoding="utf-8")
    doc = WorldDoc(pick_palette("mist"), game_path_fn=lambda explicit=None: tmp_path)
    doc._census, doc._game = SimpleNamespace(root=tmp_path / folder), tmp_path
    return doc


def test_the_3d_caption_wears_the_mark_for_a_folder_the_game_does_not_load(app, tmp_path):
    """The 3D page's caption names a folder not in FolderNames in words, and WEARS the mark (its warn state) -- it was
    a glyph in a plain caption. A folder the game loads: a plain caption, no mark."""
    doc = _world_doc_with_ini(tmp_path, "FF9CustomMap-lab", ["FF9CustomMap", "FF9CustomMap-world"])
    doc.set_view_mode("3d", sync=True)
    cap = doc._view3d.caption
    assert "FF9CustomMap-lab is not in FolderNames" in cap.text() and WARN_SIGN not in cap.text(), cap.text()
    _marked(cap)
    loaded = _world_doc_with_ini(tmp_path, "FF9CustomMap-world", ["FF9CustomMap", "FF9CustomMap-world"])
    loaded.set_view_mode("3d", sync=True)
    assert "not in FolderNames" not in loaded._view3d.caption.text()
    _unmarked(loaded._view3d.caption)


def test_a_squeezed_caption_keeps_its_mark_on_its_first_drawn_line(app, tmp_path):
    """A wrapped caption squeezed SHORTER than its words (a short window takes the 3D page's height) is drawn from its
    top by QLabel -- the formatter would centre it, above the label -- so the mark must sit on that first drawn line,
    inside the label. Measured natively before the fix: the mark sat 38px above a 45px caption and was clipped away,
    leaving a colour-only warning (widgets._first_line_box now clamps as QLabelPrivate::layoutRect does)."""
    doc = _world_doc_with_ini(tmp_path, "FF9CustomMap-lab", ["FF9CustomMap", "FF9CustomMap-world"])
    doc.set_view_mode("3d", sync=True)
    cap = doc._view3d.caption
    _marked(cap)
    line = cap.fontMetrics().height()
    cap.setFixedHeight(line + 4)                                      # one line of a caption that needs several
    _pump()
    assert cap.heightForWidth(cap.width()) > cap.height() + line, "premise: the caption is squeezed"
    left, top, _h = widgets._first_line_box(cap)
    assert top >= cap.contentsRect().top(), f"the mark's line starts at {top}, above the label"
    room = widgets.mark_room(cap)
    img = cap.grab().toImage().convertToFormat(QImage.Format.Format_ARGB32)
    ink = QColor(cap.palette().color(cap.foregroundRole()))
    d = img.devicePixelRatio()
    n = sum(1 for y in range(img.height()) for x in range(int((left - room) * d), int((left - 1) * d))
            if abs(img.pixelColor(x, y).red() - ink.red()) + abs(img.pixelColor(x, y).green() - ink.green())
            + abs(img.pixelColor(x, y).blue() - ink.blue()) <= 60)
    assert n >= 8, "no mark pixels inside the squeezed caption"


def _land(doc, timeout=20.0):
    import time
    t = time.time()
    while doc._busy:
        assert time.time() - t < timeout, "the scan never landed"
        QApplication.processEvents()
        time.sleep(0.005)
    QApplication.processEvents()


@pytest.mark.parametrize("loaded", [False, True])
def test_a_blank_world_the_game_cannot_reach_marks_the_summary(app, tmp_path, monkeypatch, loaded):
    """The scan summary of a blank world whose folder is not in FolderNames says so in words and WEARS the mark (its
    warn state) -- it was a glyph in a plain caption. A blank world the game loads: plain words, no mark."""
    from ff9mapkit.world import blankworld as BW
    from ff9mapkit.workspace.worlddoc import WorldDoc
    from .test_worlddoc import _fake_game
    real = BW.status
    monkeypatch.setattr(BW, "status", lambda g, folder: {**real(g, folder), "registered": True, "id": 9013,
                                                         "loaded": loaded, "folder": "FF9CustomMap-world"})
    game = _fake_game(tmp_path)
    doc = WorldDoc(pick_palette("dark"), game_path_fn=lambda explicit=None: game, drafts_root=tmp_path / "drafts")
    doc.refresh()
    _land(doc)
    doc.refresh(folder=(game / "FF9CustomMap-world", BW.SENTINEL_DISC))
    _land(doc)
    assert doc._census.disc == BW.SENTINEL_DISC                       # (anti-vacuity: the blank world is shown)
    said = doc.summary_lbl.text()
    assert said.startswith("Blank world 9013") and WARN_SIGN not in said, said
    if loaded:
        assert "not in FolderNames" not in said, said
        _unmarked(doc.summary_lbl)
    else:
        assert "FF9CustomMap-world is not in FolderNames" in said, said
        _marked(doc.summary_lbl)
        doc._say_summary("Starting a blank world in FF9CustomMap-world…")   # a later line takes the mark off
        _unmarked(doc.summary_lbl)


def test_a_stale_draft_line_wears_the_mark(app, tmp_path):
    """A carry card's draft line says the source changed since the draft in words and WEARS the mark (its warn state);
    a draft with nothing stale, and the line's own re-read, are plain."""
    from ff9mapkit.world import draft as D
    from .test_worldforest import _tool
    tool, _p, _c = _tool(app, tmp_path)
    d = D.ensure_draft(tool.source(), game=tmp_path / "game", root=tmp_path / "drafts")
    tool._show_draft_info(d, {(0, 0)}, ["a", "b"], None)
    said = tool.draft_lbl.text()
    assert "changed since the draft was made (2 files)" in said and WARN_SIGN not in said, said
    _marked(tool.draft_lbl)
    tool._show_draft_info(d, {(0, 0)}, [], None)
    assert "changed since" not in tool.draft_lbl.text()
    _unmarked(tool.draft_lbl)
    tool._show_draft_info(d, {(0, 0)}, ["a"], None)
    _marked(tool.draft_lbl)
    real = tool._bg                                                   # the line said again while its counts are
    tool._bg = lambda what, fn: None if what == "draftinfo" else real(what, fn)   # still being read: plain words,
    tool._refresh_draft_label()                                                    # and no mark left over from them
    assert tool.draft_lbl.text().startswith("Draft of ") and "changed since" not in tool.draft_lbl.text()
    _unmarked(tool.draft_lbl)


# ============================================================================================ Cutscene (icons, M2)
def _cut(app, tmp_path, theme="dark"):
    from ff9mapkit.workspace.cutscenedoc import CutsceneDoc
    from .test_cutscenedoc import FIELD_TOML, _fed
    doc = CutsceneDoc(pick_palette(theme))
    _fed(doc, tmp_path, FIELD_TOML.replace('walk = "altar"', "walk = [2000, 2000]"))
    doc.stage_now(sync=True)
    return doc


def _icon_img(item, px):
    return item.icon().pixmap(QSize(px, px)).toImage().convertToFormat(QImage.Format.Format_ARGB32)


def test_a_staging_row_holds_the_alert_icon_in_warn_text_and_the_summary_wears_the_mark(app, tmp_path):
    """A stall row is the build's sentence with an alert-warn ICON in warn_text (a list row can hold a picture; it was
    a glyph glued to the sentence) and says "Warning" to a screen reader; the summary above it says how many staging
    problems in words on a warn line (the mark)."""
    from PySide6.QtCore import Qt
    doc = _cut(app, tmp_path)
    assert doc.stage_list.count() >= 1
    row = doc.stage_list.item(0)
    assert row.text().startswith("scene #") and WARN_SIGN not in row.text(), row.text()
    assert row.data(Qt.ItemDataRole.AccessibleDescriptionRole) == "Warning"
    px = doc.stage_list.iconSize().height()
    assert not row.icon().isNull() and px == icons.text_icon_px(doc.stage_list.font())
    ink = derive(dict(pick_palette("dark")))["warn_text"]
    assert _ink_pixels(_icon_img(row, px), ink) >= 8, "the row's icon is not alert-warn in warn_text"
    note = doc.stage_note
    assert "staging problem" in note.text() and WARN_SIGN not in note.text(), note.text()
    _marked(note)


def test_a_scene_not_checked_holds_the_info_icon_in_muted(app, tmp_path):
    """A scene the check could not walk (an unresolved name) is its own row: alert-info in muted ink, "Not checked"
    to a screen reader -- every row wears an icon, so the words line up."""
    from PySide6.QtCore import Qt
    from ff9mapkit.workspace.cutscenedoc import CutsceneDoc
    doc = CutsceneDoc(pick_palette("dark"))
    doc._stage_item("scene #1 not checked — unresolved names", {"scene": 1}, "skipped")
    row = doc.stage_list.item(0)
    assert row.data(Qt.ItemDataRole.AccessibleDescriptionRole) == "Not checked"
    px = doc.stage_list.iconSize().height()
    assert _ink_pixels(_icon_img(row, px), pick_palette("dark")["muted"]) >= 8


def test_a_theme_switch_retints_the_staging_icons(app, tmp_path):
    """The rows are not rebuilt on a theme switch: their icons re-tint in place to the new warn_text."""
    doc = _cut(app, tmp_path, "dark")
    row = doc.stage_list.item(0)
    px = doc.stage_list.iconSize().height()
    dark = derive(dict(pick_palette("dark")))["warn_text"]
    light = derive(dict(pick_palette("light")))["warn_text"]
    assert _contrast(dark, light) > 1.5, "premise: the two warn inks differ"
    doc.retheme(pick_palette("light"))
    assert doc.stage_list.item(0) is row, "the rows were rebuilt: the fence must re-tint the row already there"
    img = _icon_img(row, px)
    assert _ink_pixels(img, light) >= 8 and _ink_pixels(img, dark, tol=30) == 0, "the icon kept its old ink"


def test_the_staging_icons_follow_the_dial(app, tmp_path):
    """The icon is the capitals' band of the LIST'S own font, re-derived when the dial changes that font with the rows
    already up (the sheet re-renders; nothing rebuilds them)."""
    doc = _cut(app, tmp_path)
    host = QWidget()
    QVBoxLayout(host).addWidget(doc.instruments)
    pal = pick_palette("dark")
    got = []
    for scale in (100, 150):
        host.setStyleSheet(style.qss(pal, "comfortable", scale))
        host.show()
        _pump()
        sl = doc.stage_list
        want = icons.text_icon_px(sl.font())
        assert sl.iconSize() == QSize(want, want), (scale, sl.iconSize(), want)
        assert sl.item(0).icon().actualSize(QSize(want, want)) == QSize(want, want)
        got.append(want)
    assert got[0] < got[1], f"premise: the dial moved the list's font ({got})"


@pytest.mark.parametrize("name", sorted(THEMES))
def test_the_staging_icon_inks_clear_the_non_text_floor_on_every_row_ground(name):
    """THE GROUND LAW: an icon is a non-text graphic on the list's grounds -- its surface, the hovered row and the
    selected row -- and must clear 3:1 on each, read from the palette (the raw warn hue does not: 2.7 on solarized's
    selection)."""
    from ff9mapkit.workspace.cutscenedoc import CutsceneDoc
    p = derive(dict(THEMES[name]))
    for _icon, token, _word in CutsceneDoc._STAGE_MARKS.values():
        for ground in ("surface", "hover", "selection_bg"):
            assert _contrast(p[token], p[ground]) >= 3.0, (name, token, ground, round(_contrast(p[token], p[ground]), 2))


# ============================================================================================ forms (M2)
_LONG = "Lindblum" * 30                     # one word no FF9 window holds (tests/test_workspace_forms_b7.py)


def test_the_overflow_note_wears_the_mark_and_clears_with_its_words(app):
    """The dialogue preview's overflow note says how many lines may overflow in words and WEARS the mark (set_state:
    it was a glyph and a bare state write); a line that fits says so plainly; an emptied field leaves no warn state
    behind (a mark beside no words)."""
    from PySide6.QtWidgets import QLineEdit
    from ff9mapkit.workspace import forms_qt
    edit = QLineEdit()
    panel = forms_qt._wrap_preview_panel(edit, edit.text, 20)
    note = next(w for w in panel.findChildren(forms_qt._LineNote))
    edit.setText(_LONG)
    assert "may overflow the window" in note.text() and WARN_SIGN not in note.text(), note.text()
    _marked(note)
    edit.setText("Fits.")
    assert note.text().endswith("fits the window")
    _unmarked(note)
    edit.setText(_LONG)
    _marked(note)
    edit.setText("")
    assert note.text() == ""
    _unmarked(note)


def test_a_field_that_fails_its_parser_says_why_with_the_error_mark(app):
    """validate()'s notice under a field says the parser's words alone (it was a glyph and two spaces before them) and
    wears the alert-error mark: a notice wears it from birth."""
    from ff9mapkit.editor import forms
    from ff9mapkit.workspace import forms_qt
    w, getters = forms_qt.build_form(forms.SURFACE_SPEC,
                                     forms.entity_to_values(forms.SURFACE_SPEC, {"footstep": "Alt"}),
                                     pick_palette("dark"))
    assert w.validate() == 1
    from PySide6.QtWidgets import QLabel
    shown = [n for n in w.findChildren(QLabel) if n.property("role") == "notice" and n.text()]
    assert shown, "no notice said why"
    for n in shown:
        assert WARN_SIGN not in n.text() and not n.text().startswith(" "), repr(n.text())
        _marked(n, "error")
