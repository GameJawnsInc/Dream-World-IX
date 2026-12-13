"""Fences for the battle FORMATION view: the Qt-free model (``battle.formation``), the painted view
(``workspace.formationview``) and the Battle tab's wiring (drag an enemy -> ``[[scene.enemy]] pos``).

The layout is read through the BUILD's own ``scene_data.apply_scene_edits`` over a synthetic raw16 (the shape
``tests/test_battle.py`` uses, with real enemy model ids so slots resolve to GEO names), so these fences pin
"the view shows what the build writes", not a second copy of its rules. No install anywhere.
"""
from __future__ import annotations

import os
import struct

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit.battle import formation as F                          # noqa: E402


def _raw16(patcount=1, monster_count=2, positions=((0, 400), (300, 700), (-500, 200), (200, 2000))):
    """A synthetic BTL_SCENE raw16: ``patcount`` patterns, slots 0/2/3 -> type 0, slot 1 -> type 1, two enemy
    types whose Geo (@30) is the Goblin (152) and the Fang (151)."""
    hdr = bytes([1, patcount, 2, 0]) + struct.pack("<H", 0) + b"\x00\x00"
    pats = b""
    for _p in range(patcount):
        pat = bytes([10, monster_count, 5, 0]) + struct.pack("<I", 100)
        for slot in range(4):
            x, z = positions[slot]
            pat += bytes([1 if slot == 1 else 0, 1, 0, 0]) + struct.pack("<hhhh", x, 0, z, 0)
        pats += pat
    mons = b""
    for geo in (152, 151):
        m = bytearray(116)
        struct.pack_into("<H", m, 12, 100)                            # MaxHP
        struct.pack_into("<h", m, 30, geo)                            # Geo
        mons += bytes(m)
    return hdr + pats + mons


_MES = b"[STRT=1,1]Goblin[ENDN][STRT=1,1]Fang[ENDN][STRT=1,1]Knife[ENDN]"


# ------------------------------------------------------------------------------------------ the model ---
def test_the_party_stands_where_btl_init_puts_it():
    assert F.party_spots(4) == [948, 316, -316, -948]
    assert F.party_spots(3) == [632, 0, -632]
    assert (F.PARTY_Z_FRONT, F.PARTY_Z_BACK) == (-1560, -1960)


def test_the_unit_mapping_puts_the_enemies_up_and_round_trips_on_the_grid():
    box = (-2400, 2400, -2400, 2400)
    assert F.to_unit(box, 0, 0) == (0.5, 0.5)
    _u, v_enemy = F.to_unit(box, 0, 1000)
    _u, v_party = F.to_unit(box, 0, F.PARTY_Z_FRONT)
    assert v_enemy < 0.5 < v_party, "+z (the enemies) is UP the plan, the party down"
    assert F.from_unit(box, *F.to_unit(box, 123, -457)) == (120, -460), "snapped to the 10-unit grid"
    assert F.from_unit(box, -1.0, 2.0) == (-2400, -2400), "clamped inside the box"


def test_the_stage_box_is_square_and_grows_for_a_far_donor_enemy():
    plain = F.stage_box(None)
    assert plain[1] - plain[0] == plain[3] - plain[2]
    assert plain[0] <= -948 - 200 and plain[2] <= F.PARTY_Z_BACK, "the whole party fits"
    far = F.stage_box(_raw16(positions=((0, 4000), (0, 400), (0, 0), (0, 0))))
    assert far[3] >= 4000 + 500 and far[1] - far[0] == far[3] - far[2]


def test_the_layout_is_what_the_build_writes():
    raw = _raw16(monster_count=2)
    slots, pattern, problem = F.layout(raw, None, _MES)
    assert problem is None and pattern == 0
    assert [(s.slot, s.x, s.z, s.active) for s in slots] == [(0, 0, 400, True), (1, 300, 700, True),
                                                              (2, -500, 200, False), (3, 200, 2000, False)]
    assert (slots[0].geo, slots[0].name) == ("GEO_MON_B3_001", "Goblin")
    assert (slots[1].geo, slots[1].name) == ("GEO_MON_B3_002", "Fang")
    moved, _p, _e = F.layout(raw, {"enemy": [{"slot": 0, "pos": [120, 900]}]}, _MES)
    assert (moved[0].x, moved[0].z) == (120, 900), "a [[scene.enemy]] pos moves its slot"
    three, _p, _e = F.layout(raw, {"enemy": [{"slot": 1, "pos": [5, 77, 6]}]}, _MES)
    assert (three[1].x, three[1].y, three[1].z) == (5, 77, 6), "[x, y, z] sets the height too"
    composed, _p, _e = F.layout(raw, {"monster_count": 3, "enemy": [{"slot": 2, "type": 1}]}, _MES)
    assert composed[2].active and composed[2].name == "Fang", "monster_count composes; type retypes the slot"


def test_a_reskin_row_does_not_break_the_layout():
    """Re-skins resolve against the install at BUILD time; the view drops those keys and shows the donor."""
    slots, _p, problem = F.layout(_raw16(), {"enemy": [{"slot": 0, "model_scene": "EF_R007", "pos": [1, 2]}]})
    assert problem is None and (slots[0].x, slots[0].z) == (1, 2)


def test_edits_the_build_would_refuse_show_the_fork_and_say_why():
    slots, _p, problem = F.layout(_raw16(), {"monster_count": 9})
    assert problem and "monster_count" in problem
    assert (slots[0].x, slots[0].z) == (0, 400), "the fork's own formation, unedited"
    none, _p, problem = F.layout(b"\x00\x01", None)
    assert none == [] and problem


def test_the_shown_pattern_is_the_tuned_one_unless_the_fight_is_composed():
    raw = _raw16(patcount=2)
    assert F.layout(raw, {"pattern": 1})[1] == 1
    assert F.layout(raw, {"pattern": 1, "monster_count": 2})[1] == 0, "composed: every pattern is the same"


def test_with_pos_moves_an_existing_row_or_adds_one():
    rows = [{"slot": 0, "pos": [1, 2]}, {"slot": 1, "pos": [1, 50, 2], "hp": 9}]
    same, created = F.with_pos(rows, 1, 10, 20)
    assert same is rows and not created and rows[1] == {"slot": 1, "pos": [10, 50, 20], "hp": 9}
    _r, created = F.with_pos(rows, 3, 7, 8)
    assert created and rows[-1] == {"slot": 3, "pos": [7, 8]}


def test_the_battle_text_reader_strips_its_markup():
    assert F.mes_strings(_MES) == ["Goblin", "Fang", "Knife"]
    from ff9mapkit.workspace import battledoc
    assert battledoc._mes_strings is F.mes_strings, "one copy, re-exported"


# ------------------------------------------------------------------------------------- the floor plan ---
def test_the_floor_plan_is_framed_exactly_on_the_box(tmp_path, monkeypatch):
    """Pixel (u*size, v*size) of the plan is to_unit(x, z): a floor tile painted at a known spot lands there."""
    pytest.importorskip("PIL")
    tri = {"name": "Group_2", "verts": [(900, 0, 900), (1100, 0, 900), (1100, 0, 1100), (900, 0, 1100)],
           "normals": None, "uvs": [(0, 0)] * 4,
           "submeshes": [{"texture": None, "tris": [[0, 1, 2], [0, 2, 3], [0, 2, 1], [0, 3, 2]]}]}
    box = (-2000, 2000, -2000, 2000)
    img = F.render_map([tri], {}, box, size=200)
    u, v = F.to_unit(box, 1000, 1000)
    assert img.getpixel((int(u * 200), int(v * 200)))[3] > 0, "the tile at (1000, 1000) paints where it maps"
    u, v = F.to_unit(box, -1000, -1000)
    assert img.getpixel((int(u * 200), int(v * 200)))[3] == 0


def test_the_floor_plan_caches_beside_its_box(tmp_path, monkeypatch):
    pytest.importorskip("PIL")
    from ff9mapkit.battle import cardart
    from ff9mapkit.battle import fbx as _fbx
    monkeypatch.setattr(cardart.provision, "cache_dir", lambda: tmp_path / "cache")
    g = {"name": "Group_2", "verts": [(-500, 0, -500), (500, 0, -500), (500, 0, 500), (-500, 0, 500)],
         "normals": None, "uvs": [(0, 0)] * 4, "submeshes": [{"texture": None, "tris": [[0, 1, 2], [0, 2, 1]]}]}
    (tmp_path / "BBG_B013.fbx").write_text(_fbx.emit_fbx([g])[0], encoding="ascii")
    (tmp_path / "battle.toml").write_text('[battlemap]\nbbg = "BBG_B013"\nfbx = "BBG_B013.fbx"\n', encoding="utf-8")
    (tmp_path / "scene").mkdir()
    (tmp_path / "scene" / "dbfile0000.raw16.bytes").write_bytes(_raw16(positions=((0, 4000), (0, 0), (0, 0), (0, 0))))
    toml = tmp_path / "battle.toml"
    png = F.build_map(toml, {})
    assert png and os.path.isfile(png)
    hit = F.cached_map(toml)
    assert hit[0] == png and hit[1] == F.stage_box((tmp_path / "scene" / "dbfile0000.raw16.bytes").read_bytes())


# ============================================================================================ the view ===
QtW = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import QPoint, QPointF, Qt                         # noqa: E402
from PySide6.QtTest import QTest                                       # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit          # noqa: E402

from ff9mapkit.editor.theme import pick_palette                        # noqa: E402
from ff9mapkit.workspace.formationview import FormationView           # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _view(own=None):
    v = FormationView(pick_palette("dark"))
    v.resize(400, 400)
    v.set_plan(None, (-2000, 2000, -2000, 2000))
    v.set_slots(F.layout(_raw16(), None, _MES)[0])
    if own is not None:
        v.set_draggable({own})
    v.show()
    QApplication.processEvents()
    return v


def _px(v, x, z):
    p = v._to_px(x, z)
    return QPoint(round(p.x()), round(p.y()))


def test_a_drag_reports_the_drop_snapped_and_clamped(app):
    v = _view()
    got = []
    v.moved.connect(lambda *a: got.append(a))
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_px(v, 0, 400))
    QTest.mouseMove(v, _px(v, 1003, 1497))
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=_px(v, 1003, 1497))
    assert len(got) == 1 and got[0][0] == 0
    _s, x, z = got[0]
    assert x % 10 == 0 and z % 10 == 0 and abs(x - 1000) <= 20 and abs(z - 1500) <= 20
    got.clear()
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_px(v, x, z))
    QTest.mouseMove(v, QPoint(-50, -50))                              # off the widget's top-left
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=QPoint(-50, -50))
    assert got[0][1:] == (-2000, 2000), "a drop outside the plan clamps to its edge"


def test_a_drag_must_go_through_qts_own_delivery(app):
    """The skill's canvas rule: one fence drives events through QApplication, not the handler directly."""
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtCore import QEvent
    v = _view()
    got = []
    v.moved.connect(lambda *a: got.append(a))
    a, b = QPointF(_px(v, 0, 400)), QPointF(_px(v, -800, 0))
    for typ, at, btns in ((QEvent.Type.MouseButtonPress, a, Qt.MouseButton.LeftButton),
                          (QEvent.Type.MouseMove, b, Qt.MouseButton.LeftButton),
                          (QEvent.Type.MouseButtonRelease, b, Qt.MouseButton.NoButton)):
        ev = QMouseEvent(typ, at, v.mapToGlobal(at), Qt.MouseButton.LeftButton, btns, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(v, ev)
    assert got and got[0][0] == 0 and abs(got[0][1] + 800) <= 20


def test_inactive_and_foreign_slots_do_not_drag(app):
    v = _view(own=1)
    got = []
    v.moved.connect(lambda *a: got.append(a))
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_px(v, 0, 400))   # slot 0: not this node's slot
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=_px(v, 900, 900))
    assert got == []
    assert v.slot_at(QPointF(_px(v, -500, 200))) is None, "a slot that does not spawn is not a target"


def test_arrow_keys_nudge_the_selected_enemy(app):
    v = _view()
    got = []
    v.moved.connect(lambda *a: got.append(a))
    v.set_selected(1)
    v.setFocus()
    QTest.keyClick(v, Qt.Key.Key_Left)
    QTest.keyClick(v, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    assert got == [(1, 200, 700), (1, 200, 710)]


def test_the_view_hears_the_text_size_dial(app):
    v = FormationView(pick_palette("dark"))
    small = v.sizeHint().width()
    f = v.font()
    f.setPointSizeF(f.pointSizeF() * 1.5)
    v.setFont(f)
    assert v.sizeHint().width() > small, "a px constant cannot hear the dial"


@pytest.mark.parametrize("theme", ["mist", "light", "dark", "nord", "dracula", "solarized-dark", "solarized-light",
                                   "gruvbox-dark"])
def test_the_markers_ink_is_a_palette_colour_that_reads_on_its_disc(app, theme):
    """The view painted white digits and labels (a hex no theme chose: test_workspace_style's colour fence went red
    on master). The digit now takes the palette ink that reads best on its disc -- measured, every palette: bold
    digits >= 3 on the draggable (error) disc, text >= 4.5 on the muted one -- and a label is text on a surface
    plate, the Map tab's fenced pair."""
    from ff9mapkit.editor.theme import _contrast
    pal = pick_palette(theme)
    v = FormationView(pal)
    for fill, floor in ((pal["error"], 3.0), (pal["muted"], 4.5)):
        ink = v.ink_on(fill).name()
        assert ink in {pal["text"].lower(), pal["surface"].lower(), pal["accent_fg"].lower()}
        assert _contrast(ink, fill) >= floor, (theme, fill, ink)
    assert _contrast(pal["text"], pal["surface"]) >= 4.5
    ring = v.ring_on_art().name()                       # over its black under-stroke, on any floor art
    assert ring in {pal["text"].lower(), pal["surface"].lower()} and _contrast(ring, "#000000") >= 7.0, (theme, ring)


# ============================================================================ the Battle tab's wiring ===
def _project(tmp_path, extra=""):
    from ff9mapkit.battle import fbx as _fbx
    g = {"name": "Group_2", "verts": [(-500, 0, -500), (500, 0, -500), (500, 0, 500), (-500, 0, 500)],
         "normals": None, "uvs": [(0, 0)] * 4, "submeshes": [{"texture": None, "tris": [[0, 1, 2], [0, 2, 1]]}]}
    (tmp_path / "BBG_B013.fbx").write_text(_fbx.emit_fbx([g])[0], encoding="ascii")
    (tmp_path / "scene" / "mes").mkdir(parents=True)
    (tmp_path / "scene" / "dbfile0000.raw16.bytes").write_bytes(_raw16())
    (tmp_path / "scene" / "mes" / "us.mes").write_bytes(_MES)
    toml = tmp_path / "battle.toml"
    toml.write_text('[battlemap]\nbbg = "BBG_B013"\nfbx = "BBG_B013.fbx"\nscene_id = 5000\nscene_name = "X"\n'
                    + extra, encoding="utf-8")
    return toml


def _doc(monkeypatch):
    from ff9mapkit.battle import locate
    from ff9mapkit.workspace.battledoc import BattleDoc
    monkeypatch.setattr(locate, "cached_map", lambda game=None: None)
    return BattleDoc(pick_palette("dark"), run=lambda *a, **k: True, kit_root=".")


def test_the_formation_node_shows_the_formation_and_a_drop_writes_the_slots_pos(app, tmp_path, monkeypatch):
    doc = _doc(monkeypatch)
    assert doc.load(str(_project(tmp_path)))
    doc.nodes.setCurrentRow(1)                                         # Formation
    view = doc._formation["view"]
    assert [s.slot for s in view._slots if s.active] == [0, 1]
    caption = doc._formation["caption"].text()
    assert "0 Goblin, 1 Fang" in caption and "Slots 2, 3 do" in caption
    view.moved.emit(1, 450, 820)                                       # a drop on slot 1 (no row yet)
    assert doc._enemies() == [{"slot": 1, "pos": [450, 820]}]
    assert doc.has_unsaved(), "a drop is an edit: Save keeps it"
    assert any("Enemy slot 1" in doc.nodes.item(i).text() for i in range(doc.nodes.count()))
    assert doc._nodes[doc.nodes.currentRow()] == ("scene", None), "the Formation stays selected"
    assert (doc._formation["view"]._slots[1].x, doc._formation["view"]._slots[1].z) == (450, 820)
    view = doc._formation["view"]
    view.moved.emit(1, 460, 830)                                       # the row exists now: moved, not duplicated
    assert doc._enemies() == [{"slot": 1, "pos": [460, 830]}]


def test_an_enemy_node_drags_into_its_own_position_box(app, tmp_path, monkeypatch):
    doc = _doc(monkeypatch)
    assert doc.load(str(_project(tmp_path, '\n[[scene.enemy]]\nslot = 0\npos = [0, 400]\n')))
    doc.nodes.setCurrentRow(2)                                         # Enemy slot 0
    fm = doc._formation
    assert fm["own"] == 0 and fm["view"]._draggable == {0}
    fm["view"].moved.emit(0, -300, 600)
    box = fm["getters"]["pos"].__self__
    assert isinstance(box, QLineEdit) and box.text() == "-300, 600"
    assert doc._enemies()[0]["pos"] == [0, 400], "the form owns it until Save folds it"
    assert doc.save() and doc._enemies()[0]["pos"] == [-300, 600]
    box.setText("10, 20")                                              # typing moves the marker too
    assert (doc._formation["view"]._slots[0].x, doc._formation["view"]._slots[0].z) == (10, 20)


def test_double_click_opens_the_slots_node(app, tmp_path, monkeypatch):
    doc = _doc(monkeypatch)
    doc.load(str(_project(tmp_path, '\n[[scene.enemy]]\nslot = 1\nhp = 5\n')))
    doc.nodes.setCurrentRow(1)
    doc._formation["view"].opened.emit(1)
    assert doc._nodes[doc.nodes.currentRow()] == ("enemy", 0)


def test_a_map_only_override_says_why_there_is_no_formation(app, tmp_path, monkeypatch):
    doc = _doc(monkeypatch)
    (tmp_path / "BBG_B013.fbx").write_text("", encoding="ascii")
    (tmp_path / "battle.toml").write_text('[battlemap]\nbbg = "BBG_B013"\n', encoding="utf-8")
    doc.load(str(tmp_path / "battle.toml"))
    doc.nodes.setCurrentRow(1)
    assert doc._formation is None
    assert any("map-only override" in lbl.text() for lbl in doc.host.findChildren(QLabel))


# ================================================================== the card shows the formation it builds ===
def test_the_project_card_stands_enemies_where_the_battle_toml_moves_them(tmp_path, monkeypatch):
    """The Map node's card is the battle THIS FILE builds: a dragged slot redraws it at the new spot."""
    from PIL import Image
    from ff9mapkit.battle import cardart
    monkeypatch.setattr(cardart.provision, "cache_dir", lambda: tmp_path / "cache")
    red = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    red.paste((255, 0, 0, 255), (8, 0, 56, 64))
    monkeypatch.setattr(cardart, "_enemy_preview", lambda geo, ctx: red)
    toml = _project(tmp_path, '\n[[scene.enemy]]\nslot = 0\npos = [-1500, 400]\n')
    fit = cardart.stage_fit(F.stage_box(_raw16()))

    def red_at(png, x, z):
        px, py = cardart.stage_point(fit, x, 0, z)
        return Image.open(png).getpixel((round(px), round(py) - 4))[:3] == (255, 0, 0)

    first = cardart.build_project_card(toml, {})
    assert red_at(first, -1500, 400), "slot 0 where its [[scene.enemy]] pos puts it"
    assert red_at(first, 300, 700), "slot 1 where the fork put it"
    toml.write_text(toml.read_text(encoding="utf-8").replace("[-1500, 400]", "[1500, 400]"), encoding="utf-8")
    os.utime(toml, ns=(os.stat(toml).st_mtime_ns + 10**9,) * 2)
    second = cardart.build_project_card(toml, {})
    assert second != first and red_at(second, 1500, 400) and not red_at(second, -1500, 400)
