"""The Behavior and Cutscene stages' drag guide. The dragged row's ring is its OWN collision reach, and it turns
the warning ink exactly where the rule its tab's check judges with says the pair jams: Check's crowding rule for
a Behavior post, the build's own walk obstacles for a Cutscene walk target. It used to be one 192u ring for
everything -- the player's reach twice.

Every fence is a relation, a distance or a pixel colour, never a text width, so offscreen is sound."""
from __future__ import annotations

import math
import os
import sys
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF                                                 # noqa: E402
from PySide6.QtGui import QColor                                                   # noqa: E402
from PySide6.QtWidgets import QApplication                                         # noqa: E402

from ff9mapkit import build, crowding                                              # noqa: E402
from ff9mapkit.editor import theme                                                 # noqa: E402
from ff9mapkit.workspace import behaviordoc, behaviorscan                          # noqa: E402
from ff9mapkit.workspace.behaviordoc import BehaviorDoc                            # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc                            # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from test_behaviordoc import demo_raw                                              # noqa: E402
from test_cutscenedoc import FIELD_TOML as GLEN, _mesh_bytes                       # noqa: E402

RAIDER = (80, 80)                                    # the demo field's raider, a bare NPC: reach 56


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def edoc(app):
    d = BehaviorDoc(theme.pick_palette("mist"), on_edit=lambda m, lab: None)
    yield d
    d.deleteLater()


def _drag_post(doc, raw, hid):
    doc.show_field("BGLADE", raw, None)
    doc.edit_btn.setChecked(True)
    i = next(k for k, r in enumerate(doc.canvas._move_items) if r["handle"]["id"] == hid)
    assert doc.canvas._begin_drag(("handle", i))
    return doc.canvas


# =========================================================================== the Behavior stage: Check's rule
def test_each_post_and_the_player_carry_checks_guide_and_nothing_else_does(edoc):
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    edoc.edit_btn.setChecked(True)
    handles = behaviorscan.stage_handles(raw)
    guides = edoc.canvas._guides
    want = {h["id"] for h in handles if h["kind"] in ("post", "player")}
    assert set(guides) == want and ("player",) in want and len(want) > 2
    assert guides[("pos", "watchman")] == crowding.guide(raw, "npc:0"), "the canvas spends crowding's own answer"
    reach, others = guides[("player",)]
    assert reach == crowding.PLAYER_REACH and all(o[0].startswith("NPC") for o in others), others


def test_a_post_rings_hot_exactly_under_the_pairs_sum(edoc):
    raw = demo_raw()
    c = _drag_post(edoc, raw, ("pos", "watchman"))
    need = 56 + 56
    c._drag_world(RAIDER[0] + need - 1, RAIDER[1])
    rings = c.guide_rings()
    assert [r[2] for r in rings] == [56, 56] and all(r[3] for r in rings), rings
    assert "too close to NPC 'raider'" in c._coords.toolTip()     # the whole line (the chip may elide it)
    c._drag_world(RAIDER[0] + need, RAIDER[1])
    assert c.guide_rings() == [(RAIDER[0] + need, RAIDER[1], 56.0, False)]
    assert "too close" not in c._coords.toolTip()
    assert len(c._drag["guide"]["items"]) == 1, "the other's ring goes when the clash does"
    c._end_drag()
    assert raw["npc"][0]["pos"] == [RAIDER[0] + need, RAIDER[1]]


def test_the_old_192_is_gone(edoc):
    """At 150 apart two bare NPCs are clear (they need 112): the old ring said they jammed."""
    c = _drag_post(edoc, demo_raw(), ("pos", "watchman"))
    c._drag_world(RAIDER[0] + 150, RAIDER[1])
    assert not c._drag["guide"]["hits"]
    assert not hasattr(behaviordoc, "SPACING_U") and not hasattr(behaviordoc.StageCanvas, "SPACING_KINDS")


def test_a_before_and_after_pair_never_rings(edoc):
    raw = demo_raw()
    raw.setdefault("flag", []).append({"name": "met", "index": 8720})
    raw["npc"][0]["requires_flag"] = "met"
    raw["npc"][1]["requires_flag_clear"] = "MET"         # the build's name matching: case does not count
    c = _drag_post(edoc, raw, ("pos", "watchman"))
    c._drag_world(*RAIDER)
    assert not c._drag["guide"]["hits"], "they are never on the floor together"


# =========================================================================== the Cutscene stage: the build's list
@pytest.fixture()
def cdoc(app, tmp_path):
    d = CutsceneDoc(theme.pick_palette("dark"))
    p = tmp_path / "GLEN.field.toml"
    p.write_text(GLEN, encoding="utf-8")
    (tmp_path / "walkmesh.bgi").write_bytes(_mesh_bytes())
    d.show_field("GLEN", tomllib.loads(GLEN), p)
    yield d
    d.hide()
    d.instruments.setParent(None)


def test_a_walk_target_is_judged_by_the_builds_own_obstacles(cdoc):
    cdoc._on_step_select(0)                              # Cid walks to the altar
    (hid,) = cdoc.canvas._guides
    reach, others = cdoc.canvas._guides[hid]
    p = build.FieldProject(cdoc._merged(), ".")
    beat = build._scene_beat(cdoc._merged()["cutscene"][0])
    assert reach == build._object_reach(p, "Cid")
    assert others == [(lb, x, z, r) for lb, (x, z), r in build._walk_obstacles(p, "Cid", beat)]
    labels = [o[0] for o in others]
    assert "the player's spawn" in labels and "NPC 'Tam'" in labels and "NPC 'Cid'" not in labels
    assert cdoc.canvas._begin_drag(("handle", 0))
    tam = next(o for o in others if o[0] == "NPC 'Tam'")
    need = reach + tam[3]
    cdoc.canvas._drag_world(tam[1], tam[2] - need + 1)
    assert [o[0] for o in cdoc.canvas._drag["guide"]["hits"]] == ["NPC 'Tam'"]
    cdoc.canvas._drag_world(tam[1], tam[2] - math.ceil(need))
    assert not cdoc.canvas._drag["guide"]["hits"]


def test_the_players_own_walk_never_rings_its_spawn(cdoc):
    raw = cdoc._merged()
    raw["cutscene"][0]["actors"] = ["player", "Mira"]
    raw["cutscene"][0]["steps"][0] = {"walk": [-200, 400], "actor": "player"}
    cdoc._raw = raw
    cdoc._render()
    cdoc._on_step_select(0)
    (hid,) = cdoc.canvas._guides
    reach, others = cdoc.canvas._guides[hid]
    assert reach == crowding.PLAYER_REACH and "the player's spawn" not in [o[0] for o in others]


# =========================================================================== the ink, painted
def _circle_px(canvas, x, z, r):
    """Viewport pixels round a world circle: 72 angles, a pixel either side."""
    out = []
    for k in range(72):
        a = k * math.pi / 36
        sx, sy = canvas._pt(x + r * math.cos(a), z + r * math.sin(a))
        v = canvas.mapFromScene(QPointF(sx, sy))
        out.append([(v.x() + dx, v.y() + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
    return out


@pytest.mark.parametrize("name", sorted(theme.THEMES))
def test_a_clash_ring_clears_the_non_text_floor_in_every_theme(app, name):
    """A third ink on the stage's surface owes its own fence (the ninth-ground law): 3:1 as a drawing. The stage
    round the raider already carries other ink (unit rings, handles, a label), so the fence measures only what
    the CLASH adds: the same view grabbed with the drag clear of the raider and in the clash, compared pixel by
    pixel round the raider's ring. Its first cut sampled every pixel there and passed with no ring at all."""
    pal = theme.THEMES[name]
    d = BehaviorDoc(pal, on_edit=lambda m, lab: None)
    d.resize(1100, 700)
    d.show()
    try:
        c = _drag_post(d, demo_raw(), ("pos", "watchman"))
        c.scale(4.0, 4.0)                               # rings 27px: clear of the screen-fixed markers
        c.centerOn(QPointF(*c._pt(*RAIDER)))
        c._drag_world(RAIDER[0] + 400, RAIDER[1])       # clear: no ring at the raider
        QApplication.processEvents()
        clear = c.viewport().grab().toImage()
        c._drag_world(RAIDER[0] + 60, RAIDER[1])        # the clash: the raider's ring appears
        QApplication.processEvents()
        clash = c.viewport().grab().toImage()
        assert c.viewport().rect().contains(c.mapFromScene(QPointF(*c._pt(*RAIDER)))), "calibration: in view"
        drawn, ink = 0, 0.0
        for spots in _circle_px(c, RAIDER[0], RAIDER[1], 56.0):
            new = [(x, y) for x, y in spots if 0 <= x < clash.width() and 0 <= y < clash.height()
                   and clash.pixel(x, y) != clear.pixel(x, y)]
            if new:
                drawn += 1
                ink = max(ink, max(theme._contrast(QColor(clash.pixel(x, y)).name(), pal["surface"]) for x, y in new))
        assert drawn >= 54, f"{name}: the clash drew a ring at only {drawn} of 72 angles round the raider"
        assert ink >= 3.0, f"{name}: the clash ring is {ink:.2f}:1 on the stage"
    finally:
        d.hide()
        d.deleteLater()


# =========================================================================== the chip and the zoom hint share a line
def test_the_drag_chip_never_runs_into_the_zoom_hint(app):
    """The chip grew a clause ("too close to NPC 'raider'") and ran into the zoom hint's corner on a narrow
    stage (snap-caught at solarized-light 125%). The live chip keeps the line; the idle hint gives way for the
    drag and comes back after it. Judged from the widgets' own geometry, so it holds under any font metrics."""
    raw = demo_raw()
    c = behaviordoc.StageCanvas(theme.pick_palette("mist"))
    c.resize(420, 320)
    c.show()
    try:
        handles = behaviorscan.stage_handles(raw)
        c.set_guides(behaviordoc.post_guides(raw, handles))
        c.set_edit(True)
        c.set_model(behaviorscan.stage_model(raw), None, refit=True, handles=handles)
        QApplication.processEvents()
        assert c._hint.isVisible(), "calibration: the hint shows before the drag"
        i = next(k for k, r in enumerate(c._move_items) if r["handle"]["id"] == ("pos", "watchman"))
        assert c._begin_drag(("handle", i))
        c._drag_world(RAIDER[0] + 60, RAIDER[1])
        QApplication.processEvents()
        assert c._hint_yielded, "calibration: on this narrow stage the chip does reach the hint's corner"
        assert not c._hint.isVisible() and c._coords.isVisible()
        assert c._coords.geometry().right() <= c.viewport().width(), "elided to the stage, never clipped"
        assert "raider" in c._coords.toolTip(), "the whole line stays one hover away"
        c._end_drag()
        assert c._hint.isVisible() and not c._hint_yielded
    finally:
        c.hide()
        c.deleteLater()


def test_a_resize_mid_drag_does_not_bring_the_hint_back_over_the_chip(app, tmp_path):
    """The Cutscene stage re-decides its hint on every resize (it hides on a short stage). A layout pass during
    a drag re-showed it under the chip (snap-caught at light 150%): the resize must keep the drag's yield."""
    d = CutsceneDoc(theme.pick_palette("light"))
    p = tmp_path / "GLEN.field.toml"
    p.write_text(GLEN, encoding="utf-8")
    (tmp_path / "walkmesh.bgi").write_bytes(_mesh_bytes())
    d.resize(900, 700)
    d.show()
    try:
        d.show_field("GLEN", tomllib.loads(GLEN), p)
        d._on_step_select(0)
        QApplication.processEvents()
        c = d.canvas
        c.resize(420, c.height())
        QApplication.processEvents()
        assert c._hint_wanted() and c._hint.isVisible(), "calibration: the stage is tall enough to show it"
        assert c._begin_drag(("handle", 0))
        c._drag_world(250, 420)
        assert c._hint_yielded and not c._hint.isVisible()
        c.resize(430, c.height())                       # a layout pass mid-drag
        QApplication.processEvents()
        assert not c._hint.isVisible(), "the resize kept the drag's yield"
        c._end_drag()
        assert c._hint.isVisible() == c._hint_wanted()
    finally:
        d.hide()
        d.instruments.setParent(None)
        d.deleteLater()


def test_the_cutscene_stage_marks_solid_props_and_chests_and_the_guide_rings_them(cdoc):
    raw = cdoc._merged()
    raw["chest"] = [{"item": "Potion", "pos": [500, 250]}]
    raw["prop"] = [{"name": "keg", "prop": "barrel", "pos": [700, 250]},
                   {"name": "rug", "prop": "barrel", "pos": [300, 250], "collision": False}]
    cdoc._raw = raw
    cdoc._render()
    from ff9mapkit.workspace import cutscenescan
    assert [s["name"] for s in cutscenescan.stage_model(raw, 0)["solids"]] == ["prop 'keg'", "chest #0"]
    tags = [it.data(0) for it in cdoc.canvas._scene.items()]
    assert tags.count("solid") == 2, "a hollow marker for each solid one, none for the rug"
    cdoc._on_step_select(0)
    (hid,) = cdoc.canvas._guides
    names = [o[0] for o in cdoc.canvas._guides[hid][1]]
    assert "chest #0" in names and "prop 'keg'" in names and "prop 'rug'" not in names
    assert cdoc.canvas._begin_drag(("handle", 0))
    cdoc.canvas._drag_world(500, 250 + 100)
    assert [o[0] for o in cdoc.canvas._drag["guide"]["hits"]] == ["chest #0"]


def test_the_chip_names_the_tightest_clash_first(app):
    """Two rows clash at once: the chip names the one the drag sits deepest in (apart / the two reaches, the
    order crowding.crowded lists pairs in), not whichever the host listed first."""
    raw = demo_raw()
    c = behaviordoc.StageCanvas(theme.pick_palette("mist"))
    try:
        handles = behaviorscan.stage_handles(raw)
        hid = ("pos", "watchman")
        c.set_guides({hid: (56.0, [("NPC 'listed first'", 0, 100, 56.0), ("chest #0", 0, -120, 160.0)])})
        c.set_edit(True)
        c.set_model(behaviorscan.stage_model(raw), None, handles=handles)
        i = next(k for k, r in enumerate(c._move_items) if r["handle"]["id"] == hid)
        assert c._begin_drag(("handle", i))
        c._drag_world(0, 0)                              # 100 of 112 from the NPC, 120 of 216 from the chest
        assert [o[0] for o in c._drag["guide"]["hits"]] == ["chest #0", "NPC 'listed first'"]
        assert "too close to chest #0 and 1 more" in c._coords.toolTip()
    finally:
        c.deleteLater()
